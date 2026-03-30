"""
Crash-proof evaluation runner for NexusTravel.

Usage:
    # Run full pipeline only (start here, ~2-4 hours):
    python tests/run_evaluation.py --mode full

    # Run ablation modes (after full is done):
    python tests/run_evaluation.py --mode ablation

    # Run everything:
    python tests/run_evaluation.py --mode all

    # Resume from crash (automatic — just re-run the same command):
    python tests/run_evaluation.py --mode full

    # Run specific difficulty only:
    python tests/run_evaluation.py --mode full --difficulty hard extreme

    # Run specific scenarios:
    python tests/run_evaluation.py --mode full --scenarios E01 H03 X01

    # Set per-scenario timeout (default 300s):
    python tests/run_evaluation.py --mode full --timeout 600

    # Batch size for GC cleanup (default 10):
    python tests/run_evaluation.py --mode full --batch-size 5

Features:
    - Saves after EVERY scenario (resume from where you left off)
    - Per-scenario timeout (kills hung Ollama calls)
    - Memory cleanup between batches (prevents OOM)
    - Skip already-completed runs
    - Detailed progress bar and ETA
    - Logs to file for debugging
"""

from __future__ import annotations

import argparse
import asyncio
import gc
import json
import logging
import sys
import time
import os
from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from nexustravel.models.schemas import TravelQuery, IterationRecord
from nexustravel.models.enums import Phase
from nexustravel.agents.pipeline import Pipeline, PipelineResult
from nexustravel.agents.consensus import compute_consensus, ConsensusValidator
from nexustravel.agents.thought_stream import ThoughtStream
from nexustravel.agents.orchestrator import Orchestrator
from nexustravel.agents.planner_agent import PlannerAgent
from nexustravel.agents.critique_orchestrator import CritiqueOrchestrator
from nexustravel.agents.deadlock_monitor import detect_deadlock
from nexustravel.models.schemas import DeadlockSignal, CompromiseProposal

from config.settings import settings
from tests.evaluation_queries import SCENARIOS, EvalScenario, get_by_difficulty

# ── Use Groq API for evaluation (faster than local Ollama) ──────
settings.force_ollama = False

# ── Paths ──────────────────────────────────────────────────────────────
FIGURES_DIR = Path("evaluation_results")
FIGURES_DIR.mkdir(exist_ok=True)
RESULTS_FILE = FIGURES_DIR / "eval_results.json"
LOG_FILE = FIGURES_DIR / "eval_run.log"

# ── Logging ────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler(LOG_FILE, encoding="utf-8"),
        logging.StreamHandler(),
    ],
)
log = logging.getLogger("eval")


# ── Metrics (same dataclass as notebook) ───────────────────────────────
@dataclass
class EvalMetrics:
    scenario_id: str
    scenario_name: str
    difficulty: str
    mode: str

    converged: bool = False
    final_score: float = 0.0
    iterations: int = 0
    score_trajectory: list[float] = field(default_factory=list)
    convergence_iteration: int = 0
    score_improvement_per_iter: list[float] = field(default_factory=list)

    routing_rule_a_count: int = 0
    routing_rule_b_count: int = 0

    deadlocks_detected: int = 0
    deadlock_first_iteration: int = 0
    deadlock_detection_methods: list[str] = field(default_factory=list)

    compromises_made: int = 0
    compromise_strategies: list[str] = field(default_factory=list)
    compromise_escalation_depth: int = 0

    verdict_critic: str = ""
    verdict_budget: str = ""
    verdict_logistics: str = ""
    confidence_critic: float = 0.0
    confidence_budget: float = 0.0
    confidence_logistics: float = 0.0

    total_violations: int = 0
    blocking_violations: int = 0
    v_budget: int = 0
    v_time: int = 0
    v_preference: int = 0
    v_availability: int = 0
    v_logical: int = 0
    time_overlap_count: int = 0
    weather_conflict_count: int = 0

    budget_adherence: float = 0.0
    budget_overage_pct: float = 0.0
    total_cost: float = 0.0
    budget_amount: float = 0.0

    days_planned: int = 0
    days_expected: int = 0
    day_count_correct: bool = False
    total_activities: int = 0
    activities_per_day: float = 0.0
    has_flight: bool = False
    has_hotel: bool = False
    empty_days: int = 0
    used_fallback: bool = False

    flights_found: int = 0
    hotels_found: int = 0
    attractions_found: int = 0
    weather_days: int = 0
    currency_rates: int = 0
    phase1_completeness: float = 0.0

    wall_time_seconds: float = 0.0
    expected_deadlock: bool = False
    error: str = ""


def extract_metrics(scenario: EvalScenario, result: PipelineResult, mode: str, wall: float) -> EvalMetrics:
    """Extract all metrics from a pipeline result."""
    q = scenario.query
    m = EvalMetrics(
        scenario_id=scenario.id,
        scenario_name=scenario.name,
        difficulty=scenario.difficulty,
        mode=mode,
        wall_time_seconds=round(wall, 2),
        expected_deadlock=scenario.expected_deadlock,
    )

    fc = result.final_consensus
    itin = result.itinerary
    history = result.history

    # Convergence
    m.converged = fc.reached if fc else False
    m.final_score = round(fc.score, 4) if fc else 0.0
    m.iterations = len(history)

    scores = [h.consensus.score for h in history if h.consensus]
    m.score_trajectory = [round(s, 4) for s in scores]
    prev_score = 0.0
    for i, s in enumerate(scores):
        m.score_improvement_per_iter.append(round(s - prev_score, 4))
        prev_score = s
        if s >= 0.8 and m.convergence_iteration == 0:
            m.convergence_iteration = i + 1

    # Routing rules & deadlock & compromise
    for h in history:
        if h.deadlock and h.deadlock.detected:
            m.deadlocks_detected += 1
            m.routing_rule_b_count += 1
            if m.deadlock_first_iteration == 0:
                m.deadlock_first_iteration = h.iteration
        elif h.consensus and not h.consensus.reached:
            # Consensus not reached and no deadlock → Rule A (critique → re-draft)
            # Don't count the final iteration (loop ended, no re-draft happened)
            if h.iteration < m.iterations:
                m.routing_rule_a_count += 1

        if h.compromise and h.compromise.actions:
            m.compromises_made += 1
            for a in h.compromise.actions:
                strat = a.strategy.value if hasattr(a.strategy, "value") else str(a.strategy)
                m.compromise_strategies.append(strat)

    m.compromise_escalation_depth = len(set(m.compromise_strategies))

    for h in history:
        if h.deadlock and h.deadlock.detected and h.deadlock.edges:
            for e in h.deadlock.edges:
                method = e.description if hasattr(e, "description") else ""
                if method and method not in m.deadlock_detection_methods:
                    m.deadlock_detection_methods.append(method)

    # Per-validator verdicts
    if fc and fc.feedbacks:
        role_map = {"critic": "critic", "budget": "budget", "logistics": "logistics", "validator": "logistics"}
        for fb in fc.feedbacks:
            role_key = fb.agent.value if hasattr(fb.agent, "value") else str(fb.agent)
            mapped = role_map.get(role_key, "")
            if mapped:
                setattr(m, f"verdict_{mapped}", fb.verdict.value if hasattr(fb.verdict, "value") else str(fb.verdict))
                setattr(m, f"confidence_{mapped}", round(fb.confidence, 3))

    # Violations
    if fc:
        m.total_violations = sum(len(fb.violations) for fb in fc.feedbacks)
        for fb in fc.feedbacks:
            for v in fb.violations:
                ct = v.constraint_type.value if hasattr(v.constraint_type, "value") else str(v.constraint_type)
                if ct == "budget":
                    m.v_budget += 1
                elif ct == "time":
                    m.v_time += 1
                    if "overlap" in v.description.lower():
                        m.time_overlap_count += 1
                elif ct == "preference":
                    m.v_preference += 1
                    if "outdoor" in v.description.lower() or "weather" in v.description.lower():
                        m.weather_conflict_count += 1
                elif ct == "availability":
                    m.v_availability += 1
                elif ct == "logical":
                    m.v_logical += 1
        m.blocking_violations = len(fc.blocking_violations)

    # Budget & cost
    m.total_cost = itin.total_cost
    m.budget_amount = q.budget
    if q.budget > 0:
        m.budget_adherence = round(itin.total_cost / q.budget, 3)
        m.budget_overage_pct = round((itin.total_cost - q.budget) / q.budget * 100, 1)

    # Quality
    m.days_planned = len(itin.days)
    m.days_expected = (q.end_date - q.start_date).days
    m.day_count_correct = m.days_planned == m.days_expected
    m.total_activities = sum(len(d.activities) for d in itin.days)
    m.activities_per_day = round(m.total_activities / max(m.days_planned, 1), 2)
    m.has_flight = itin.selected_flight is not None
    m.has_hotel = itin.selected_hotel is not None
    m.empty_days = sum(1 for d in itin.days if not d.activities)
    m.used_fallback = "fallback" in (itin.notes or "").lower()

    # Phase 1
    p1 = result.phase1
    m.flights_found = len(p1.flights)
    m.hotels_found = len(p1.hotels)
    m.attractions_found = len(p1.attractions)
    m.weather_days = len(p1.weather)
    m.currency_rates = len(p1.currency_rates)
    sources = sum([m.flights_found > 0, m.hotels_found > 0, m.attractions_found > 0, m.weather_days > 0, m.currency_rates > 0])
    m.phase1_completeness = round(sources / 5, 2)

    return m


# ── Pipeline Runners ───────────────────────────────────────────────────

async def run_full(query: TravelQuery) -> PipelineResult:
    stream = ThoughtStream()
    pipeline = Pipeline(thought_stream=stream)
    return await pipeline.run(query)


async def run_no_deadlock(query: TravelQuery) -> PipelineResult:
    import nexustravel.agents.pipeline as pipe_mod
    stream = ThoughtStream()
    pipeline = Pipeline(thought_stream=stream)
    original = pipe_mod.detect_deadlock

    def _no_dl(history, consensus):
        return DeadlockSignal(detected=False, iteration=len(history))

    pipe_mod.detect_deadlock = _no_dl
    try:
        return await pipeline.run(query)
    finally:
        pipe_mod.detect_deadlock = original


async def run_no_compromise(query: TravelQuery) -> PipelineResult:
    stream = ThoughtStream()
    pipeline = Pipeline(thought_stream=stream)
    original = pipeline._compromise

    async def _empty(deadlock, consensus, itinerary, phase1, tried=None):
        return CompromiseProposal(deadlock=deadlock, actions=[], rationale="Disabled")

    pipeline._compromise = _empty
    try:
        return await pipeline.run(query)
    finally:
        pipeline._compromise = original


async def run_no_conditioning(query: TravelQuery) -> PipelineResult:
    import nexustravel.agents.pipeline as pipe_mod
    stream = ThoughtStream()
    pipeline = Pipeline(thought_stream=stream)
    OrigCV = pipe_mod.ConsensusValidator

    class FixedCV:
        def __init__(self, query, base_threshold=0.8):
            self._threshold = base_threshold
        def evaluate(self, feedbacks):
            return compute_consensus(feedbacks, self._threshold)
        def update_after_compromise(self, proposal):
            pass

    pipe_mod.ConsensusValidator = FixedCV
    try:
        return await pipeline.run(query)
    finally:
        pipe_mod.ConsensusValidator = OrigCV


async def run_single_pass(query: TravelQuery) -> PipelineResult:
    stream = ThoughtStream()
    orchestrator = Orchestrator(stream)
    planner = PlannerAgent(stream)

    phase1 = await orchestrator.run_phase1(query)
    itinerary = await planner.execute(query, {"phase1": phase1})

    critique = CritiqueOrchestrator(stream)
    feedbacks = await critique.run_validation(itinerary, phase1)
    consensus = compute_consensus(feedbacks, 0.8)

    record = IterationRecord(iteration=1, phase=Phase.VALIDATION, itinerary=itinerary, consensus=consensus)
    return PipelineResult(query=query, phase1=phase1, itinerary=itinerary, history=[record], final_consensus=consensus)


RUNNERS = {
    "full": run_full,
    "no_deadlock": run_no_deadlock,
    "no_compromise": run_no_compromise,
    "no_conditioning": run_no_conditioning,
    "single_pass": run_single_pass,
}


# ── Save / Load ────────────────────────────────────────────────────────

def save_results(metrics: list[EvalMetrics]):
    data = [asdict(m) for m in metrics]
    # Write to temp file first, then rename (atomic on same filesystem)
    tmp = RESULTS_FILE.with_suffix(".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, default=str)
    tmp.replace(RESULTS_FILE)


def load_results() -> list[EvalMetrics]:
    if not RESULTS_FILE.exists():
        return []
    with open(RESULTS_FILE, encoding="utf-8") as f:
        data = json.load(f)
    out = []
    for d in data:
        m = EvalMetrics(**{k: v for k, v in d.items() if k in EvalMetrics.__dataclass_fields__})
        out.append(m)
    return out


# ── Main Runner ────────────────────────────────────────────────────────

async def run_one(scenario: EvalScenario, mode: str, timeout: float) -> EvalMetrics:
    """Run a single scenario with timeout."""
    runner = RUNNERS[mode]
    t0 = time.time()
    try:
        result = await asyncio.wait_for(runner(scenario.query), timeout=timeout)
        wall = time.time() - t0
        return extract_metrics(scenario, result, mode, wall)
    except asyncio.TimeoutError:
        wall = time.time() - t0
        log.warning(f"  TIMEOUT after {wall:.0f}s")
        return EvalMetrics(
            scenario_id=scenario.id, scenario_name=scenario.name,
            difficulty=scenario.difficulty, mode=mode,
            wall_time_seconds=round(wall, 2),
            expected_deadlock=scenario.expected_deadlock,
            error=f"Timeout after {wall:.0f}s",
        )
    except Exception as e:
        wall = time.time() - t0
        log.error(f"  ERROR: {type(e).__name__}: {e}")
        return EvalMetrics(
            scenario_id=scenario.id, scenario_name=scenario.name,
            difficulty=scenario.difficulty, mode=mode,
            wall_time_seconds=round(wall, 2),
            expected_deadlock=scenario.expected_deadlock,
            error=f"{type(e).__name__}: {str(e)[:200]}",
        )


async def main(args):
    # Determine modes to run
    if args.mode == "full":
        modes = ["full"]
    elif args.mode == "ablation":
        modes = ["single_pass", "no_deadlock", "no_compromise", "no_conditioning"]
    elif args.mode == "all":
        modes = ["full", "single_pass", "no_deadlock", "no_compromise", "no_conditioning"]
    else:
        modes = [args.mode]

    # Filter scenarios
    if args.scenarios:
        scenarios = [s for s in SCENARIOS if s.id in args.scenarios]
    elif args.difficulty:
        scenarios = []
        for d in args.difficulty:
            scenarios.extend(get_by_difficulty(d))
    else:
        scenarios = list(SCENARIOS)

    # Load existing results for skip
    existing = load_results()
    existing_keys = {(m.scenario_id, m.mode) for m in existing}
    all_metrics = list(existing)

    # Build work list
    work = []
    for s in scenarios:
        for mode in modes:
            if (s.id, mode) not in existing_keys:
                work.append((s, mode))

    total_work = len(work)
    already_done = len(scenarios) * len(modes) - total_work

    log.info(f"=" * 60)
    log.info(f"NexusTravel Evaluation Runner")
    log.info(f"=" * 60)
    backend = f"Groq ({settings.groq_model})" if settings.groq_api_key.strip() and not settings.force_ollama else f"Ollama ({settings.ollama_model})"
    log.info(f"LLM backend:   {backend}")
    log.info(f"Scenarios:     {len(scenarios)}")
    log.info(f"Modes:         {modes}")
    log.info(f"Total runs:    {len(scenarios) * len(modes)}")
    log.info(f"Already done:  {already_done}")
    log.info(f"Remaining:     {total_work}")
    log.info(f"Timeout/run:   {args.timeout}s")
    log.info(f"Results file:  {RESULTS_FILE}")
    log.info(f"=" * 60)

    if total_work == 0:
        log.info("Nothing to do — all runs already completed!")
        return

    completed = 0
    failed = 0
    times = []
    start_time = time.time()

    for i, (scenario, mode) in enumerate(work):
        # Progress
        elapsed = time.time() - start_time
        if times:
            avg_time = sum(times) / len(times)
            remaining = (total_work - i) * avg_time
            eta = datetime.now() + timedelta(seconds=remaining)
            eta_str = f" | ETA: {eta.strftime('%H:%M:%S')} (~{remaining/60:.0f}min left)"
        else:
            eta_str = ""

        log.info(f"")
        log.info(f"[{i+1}/{total_work}] {scenario.id} ({mode}) — {scenario.name}{eta_str}")
        log.info(f"  {scenario.query.origin} -> {scenario.query.destination} | "
                 f"{scenario.query.currency} {scenario.query.budget:,.0f} | "
                 f"{scenario.difficulty}")

        m = await run_one(scenario, mode, args.timeout)

        if m.error:
            failed += 1
            log.warning(f"  FAILED: {m.error[:100]}")
        else:
            completed += 1
            log.info(f"  OK: converged={m.converged}, score={m.final_score:.3f}, "
                     f"iters={m.iterations}, time={m.wall_time_seconds:.1f}s")

        times.append(m.wall_time_seconds)
        all_metrics.append(m)
        save_results(all_metrics)

        # Memory cleanup every batch_size runs
        if (i + 1) % args.batch_size == 0:
            gc.collect()
            log.info(f"  [GC] Memory cleanup after {i+1} runs")

        # Cooldown between scenarios to respect API rate limits
        if i < total_work - 1:
            await asyncio.sleep(3)

    total_elapsed = time.time() - start_time
    log.info(f"")
    log.info(f"{'=' * 60}")
    log.info(f"EVALUATION COMPLETE")
    log.info(f"{'=' * 60}")
    log.info(f"  Completed:    {completed}")
    log.info(f"  Failed:       {failed}")
    log.info(f"  Skipped:      {already_done}")
    log.info(f"  Total saved:  {len(all_metrics)}")
    log.info(f"  Time:         {total_elapsed/60:.1f} minutes")
    log.info(f"  Avg/run:      {total_elapsed/max(completed+failed,1):.1f}s")
    log.info(f"  Results:      {RESULTS_FILE}")
    log.info(f"{'=' * 60}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="NexusTravel Evaluation Runner")
    parser.add_argument("--mode", default="full",
                        choices=["full", "ablation", "all", "single_pass",
                                 "no_deadlock", "no_compromise", "no_conditioning"],
                        help="Which pipeline mode(s) to run")
    parser.add_argument("--scenarios", nargs="*", help="Specific scenario IDs (e.g., E01 H03)")
    parser.add_argument("--difficulty", nargs="*", choices=["easy", "medium", "hard", "extreme"],
                        help="Filter by difficulty")
    parser.add_argument("--timeout", type=float, default=600,
                        help="Timeout per scenario in seconds (default: 600)")
    parser.add_argument("--batch-size", type=int, default=10,
                        help="GC cleanup interval (default: 10)")

    args = parser.parse_args()

    # Windows event loop policy
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

    asyncio.run(main(args))
