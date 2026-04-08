# NexusTravel: A Multi-Agent Architecture with Deadlock-Aware Consensus for Automated Travel Itinerary Planning

---

## Abstract

Automated travel planning requires satisfying multiple interdependent constraints spanning budget, logistics, temporal feasibility, and user preferences — a task that single-pass large language model (LLM) approaches handle poorly. We present **NexusTravel**, a multi-agent system that decomposes travel itinerary generation into four phases: parallel data gathering, LLM-based planning, parallel constraint validation, and deadlock-aware consensus resolution. Our core contribution is a novel consensus loop that detects constraint oscillation and inter-agent conflict cycles using graph-based deadlock monitoring, then invokes a compromise agent that performs minimum constraint relaxation with cross-iteration strategy memory. Unlike existing multi-agent planners that either iterate without convergence guarantees or collapse constraints into a single LLM prompt, NexusTravel provides a principled mechanism for resolving fundamentally unsatisfiable constraint sets. We implement the system using nine specialized agents coordinated through an asynchronous pipeline, with deterministic rule-based validators operating in parallel alongside a single LLM-based planner.

<!-- Evaluation section to be added -->

**Keywords** — multi-agent systems, travel planning, constraint satisfaction, deadlock detection, large language models, consensus mechanisms

---

## I. Introduction

Travel itinerary planning is a multi-constraint optimization problem that demands simultaneous satisfaction of budgetary limits, temporal logistics, weather conditions, user preferences, and real-world availability. While large language models (LLMs) demonstrate impressive natural language understanding and can generate plausible-sounding itineraries, they suffer from well-documented limitations: hallucinated logistics, budget miscalculations, temporal inconsistencies, and inability to verify their outputs against real-world data [1]. Single-pass LLM approaches treat planning as text generation rather than constraint satisfaction, producing outputs that frequently violate hard constraints.

Existing multi-agent approaches to travel planning typically employ a generate-and-critique loop where a planner agent produces itineraries and validator agents provide feedback [2]. However, these systems face a fundamental limitation: when constraints are mutually unsatisfiable — for example, when a user's budget cannot simultaneously accommodate their preferred flight, hotel tier, and activity density — the system enters a deadlock where successive iterations oscillate between satisfying different constraint subsets without converging.

We identify three key challenges unaddressed by prior work:

1. **Constraint Oscillation**: In multi-pass systems, fixing a budget violation may introduce a preference violation, which when fixed reintroduces the budget violation, creating infinite oscillation.
2. **Conflict Opacity**: When multiple validators operate independently, cross-domain conflicts (e.g., budget constraints conflicting with logistics constraints) are invisible to any single agent.
3. **Graceless Degradation**: Most systems either succeed or fail entirely, lacking a principled mechanism for identifying the *minimum* constraint relaxation needed to reach a feasible solution.

NexusTravel addresses these challenges through a four-phase architecture with three novel mechanisms: (i) a **deadlock monitor** that detects oscillation, stagnation, and inter-agent conflict cycles using directed graph analysis; (ii) a **query-conditioned consensus validator** that adapts severity thresholds based on user-specified flexibility; and (iii) a **compromise agent** with cross-iteration strategy memory that computes minimum constraint trade-offs and escalates through progressively more disruptive relaxation strategies.

The remainder of this paper is organized as follows: Section II reviews related work. Section III presents the system architecture. Section IV details each phase. Section V describes the deadlock detection and compromise resolution mechanisms. Section VI discusses the implementation. Section VII is reserved for evaluation. Section VIII concludes.

---

## II. Related Work

### A. LLM-Based Travel Planning

Recent work has explored LLMs as travel planners, leveraging their broad world knowledge and natural language fluency. TravelPlanner [3] benchmarks LLM performance on multi-day travel planning and finds that even GPT-4 achieves low constraint pass rates when used in a single-pass setting. These results motivate multi-pass approaches that separate generation from validation.

### B. Multi-Agent LLM Systems

Multi-agent architectures decompose complex tasks across specialized agents. AutoGen [4] and CrewAI provide general-purpose frameworks for agent collaboration. In the travel domain, systems like TRIP-PAL [5] employ role-based agents (flight searcher, hotel finder, itinerary builder) but typically lack formal convergence mechanisms — they iterate a fixed number of times or until a soft threshold is met, without detecting or resolving deadlocks.

### C. Constraint Satisfaction and Negotiation

Classical constraint satisfaction problems (CSPs) employ techniques such as arc consistency, backtracking, and constraint relaxation [6]. Multi-agent negotiation protocols from distributed AI provide frameworks for agents with competing objectives to reach agreements [7]. NexusTravel bridges these traditions by combining LLM-based planning with deterministic constraint validation and graph-based conflict detection, applying CSP concepts (constraint relaxation, conflict graph analysis) within a multi-agent LLM pipeline.

### D. Deadlock Detection

Deadlock detection in distributed systems traditionally relies on wait-for graphs and cycle detection [8]. We adapt these concepts to multi-agent validation, constructing conflict graphs from cross-domain constraint violations and detecting cycles that indicate fundamentally unresolvable constraint configurations.

---

## III. System Architecture

NexusTravel employs a four-phase pipeline architecture coordinated by an asynchronous orchestration layer. Fig. 1 presents the complete system architecture.

### A. Design Principles

The architecture is governed by five design principles:

1. **Separation of generation and validation**: The LLM is used exclusively for creative itinerary generation (Phase 2). All validation is deterministic and rule-based, ensuring reproducible and auditable constraint checking.

2. **Parallel-first execution**: Independent operations execute concurrently via asynchronous I/O. Data gathering agents (Phase 1) and validation agents (Phase 3) run in parallel, reducing end-to-end latency.

3. **Graceful degradation**: Every external API call has a deterministic fallback. If the flight API is unreachable, distance-based estimates are generated. If the LLM fails, a rule-based planner constructs a valid (if less creative) itinerary. Individual agent failures do not halt the pipeline.

4. **Query-conditioned adaptivity**: The consensus mechanism adapts its strictness based on user-specified flexibility, avoiding over-constraining queries where the user has indicated tolerance.

5. **Minimum intervention compromise**: When constraints are unsatisfiable, the system identifies the smallest relaxation that enables convergence, preserving maximum fidelity to original user intent.

### B. Agent Taxonomy

The system comprises nine agents organized by function:

| Agent | Phase | LLM | Role |
|:------|:-----:|:---:|:-----|
| Orchestrator | 1 | No | Coordinates parallel data gathering |
| SkyScan | 1 | No | Flight search and estimation |
| StayFinder | 1 | No | Accommodation search and estimation |
| Places | 1 | No | Attraction discovery with category filtering |
| Planner | 2 | Yes | LLM-based itinerary generation with fallback |
| Critic | 3 | No | Logical consistency validation |
| Budget | 3 | No | Cost constraint validation |
| Logistics | 3 | No | Weather and temporal feasibility validation |
| Compromise | 4 | No | Minimum constraint relaxation |

All agents inherit from a common `BaseAgent` interface providing:
- Asynchronous `execute(query, context)` method
- Structured thought emission for observability
- Phase and role metadata for pipeline coordination

### C. Pipeline Overview

The pipeline processes a `TravelQuery` — specifying origin, destination, dates, budget, currency, traveler count, and preferences — through four sequential phases with an iteration loop:

1. **Phase 1 (Data Gathering)**: The Orchestrator dispatches SkyScan, StayFinder, and Places agents in parallel, along with weather and currency services. Results are aggregated into a `Phase1Result` containing flights, hotels, attractions, weather forecasts, and exchange rates.

2. **Phase 2 (Planning)**: The Planner agent selects optimal flight and hotel options within budget constraints, then prompts an LLM to generate a day-by-day itinerary. A JSON repair pipeline handles malformed LLM output, with a deterministic fallback if the LLM fails entirely.

3. **Phase 3 (Validation)**: Three validators (Critic, Budget, Logistics) evaluate the itinerary in parallel. Each produces a `ValidationFeedback` containing a verdict (PASS/WARN/FAIL), constraint violations with severity scores, and suggestions.

4. **Phase 4 (Consensus & Resolution)**: A `ConsensusValidator` computes a weighted score from validator feedbacks. If consensus is reached, the itinerary is finalized. Otherwise, a `DeadlockMonitor` examines iteration history. If no deadlock is detected (Routing Rule A), critiques are fed back to the Planner for re-drafting with the same Phase 1 data. If deadlock is detected (Routing Rule B), the Compromise agent modifies the query, consensus thresholds are updated, and Phases 1-2 are re-executed with fresh data.

The iteration loop runs up to a configurable maximum (default: 5 iterations).

---

## IV. Phase Design

### A. Phase 1: Data Gathering

The Orchestrator coordinates five concurrent data retrieval operations:

**SkyScan Agent**: Queries the ADSB.lol API for live aircraft positions, geocodes origin and destination cities via Nominatim, and extracts route-aligned aircraft as flight candidates. A haversine-based pricing model provides fallback estimates when live data is unavailable: base cost of $50 plus $0.08 per kilometer, scaled by estimated airline tier. The agent filters and ranks results by stop count and price.

**StayFinder Agent**: Queries the OpenStreetMap Overpass API for accommodations within a computed bounding box around the destination. It parses OSM tags to extract accommodation type, star ratings, and amenities. A seeded random number generator produces nine tiers of fallback estimates (from hostels at $25/night to luxury resorts at $500/night) when API results are insufficient.

**Places Agent**: Queries OpenTripMap for attractions within a configurable radius, filtering by user interest categories (museums, historic sites, natural attractions, cultural venues, etc.). Compromise-driven broadening expands both the category set and search radius. Results are deduplicated by name.

**Weather Service**: Retrieves daily forecasts from Open-Meteo (temperature, condition, precipitation probability) for the trip duration. For dates beyond the 16-day forecast window, climate-based estimates are used.

**Currency Service**: Fetches exchange rates from the Frankfurter API (backed by European Central Bank data) for converting between the user's budget currency and local currencies.

All API clients share a common base implementing:
- Asynchronous HTTP via `aiohttp`
- Automatic retries with exponential backoff via `tenacity`
- Per-API rate limiting via `aiolimiter`
- Disk-based response caching with SHA-256 keys and configurable TTL
- HTTP 429 handling with `Retry-After` header respect

Failures in individual agents are caught and do not propagate, ensuring the pipeline continues with available data:

```python
results = await asyncio.gather(
    skyscan.execute(...),
    stayfinder.execute(...),
    places.execute(...),
    return_exceptions=True
)
```

### B. Phase 2: Planning

The Planner agent is the sole LLM-consuming component. It operates in three stages:

**Stage 1 — Option Selection**: Flights are filtered to those costing at most 40% of the total budget, then sorted by (stops ascending, price ascending). Hotels are filtered to those with per-night cost within 40% of the remaining budget divided by trip nights, then sorted by (rating descending, price ascending). If the compromise agent has set a `max_hotel_price` preference, this ceiling is enforced.

**Stage 2 — LLM Generation**: A structured prompt is constructed containing:
- System message: Planning rules (2-3 activities per day, avoid outdoor activities during rain, HH:MM time format, stay within budget)
- User message: Trip parameters, top 15 attractions with descriptions, daily weather forecasts, and the target JSON schema

The LLM (Mistral 7B via Ollama locally, or Groq cloud) generates a JSON itinerary. A multi-stage JSON repair pipeline handles common LLM output issues:
1. Markdown fence stripping
2. Truncation after the last closing bracket
3. Comment removal
4. Unquoted key repair (`{key: val}` to `{"key": val}`)
5. Bracket balancing
6. Trailing comma removal
7. Pydantic schema validation

If parsing fails, the LLM is re-prompted up to 3 times with incrementally increased temperature (+0.1 per retry).

**Stage 3 — Deterministic Fallback**: If all LLM attempts fail, a rule-based planner constructs a valid itinerary: Day 1 has arrival plus one afternoon activity, middle days have configurable activities per day (skipping outdoor activities when precipitation exceeds 50%), and the final day has only departure. This guarantees the pipeline always produces a structurally valid output.

**Cost Calculation**: The total cost is computed as:

$$C_{total} = (C_{flight} \times N_{travelers}) + (C_{hotel/night} \times N_{nights} \times N_{travelers}) + \sum_{i} C_{activity_i} \times N_{travelers} + (C_{meals/day} \times N_{nights} \times N_{travelers})$$

where $C_{meals/day}$ defaults to $30 USD. All costs are converted to the budget currency using Phase 1 exchange rates.

### C. Phase 3: Parallel Validation

Three deterministic validators evaluate the itinerary independently and concurrently. Each produces a `ValidationFeedback` with verdict, violations, suggestions, and a confidence score.

**Critic Agent (Logical Consistency)**:
- Verifies day count matches the query date range
- Detects time overlaps between activities within each day
- Ensures activities fall within the 06:00-23:00 window
- Flags empty days with no activities
- Confirms flight and hotel selection
- Verdict: FAIL if maximum violation severity $\geq 0.7$, WARN if $\geq 0.3$, else PASS

**Budget Agent (Cost Validation)**:
- Independently recalculates total cost using the same formula as Phase 2
- Performs multi-currency conversion using Phase 1 exchange rates
- Computes budget ratio $r = C_{total} / B_{user}$
- Verdict thresholds: $r > 1.20 \rightarrow$ FAIL (severity $= \min(1.0, r - 1)$), $1.0 < r \leq 1.20 \rightarrow$ WARN (severity $= 0.3$), $r \leq 1.0 \rightarrow$ PASS
- Generates targeted suggestions (e.g., "Consider a cheaper hotel to save $X/night")

**Logistics Agent (Weather & Timing)**:
- Flags outdoor activities scheduled during adverse weather (precipitation $> 60\%$, storms, snow)
- Alerts on extreme temperatures ($> 40°C$ or $< -5°C$)
- Detects over-packed days ($> 5$ activities)
- Verdict: FAIL if $\geq 3$ high-severity violations, else WARN or PASS

### D. Validation Data Model

Each validator's output follows a structured schema:

```
ValidationFeedback:
  agent: AgentRole          # Which validator
  verdict: PASS | WARN | FAIL
  violations: [
    ConstraintViolation:
      constraint_type: BUDGET | TIME | PREFERENCE | AVAILABILITY | LOGICAL
      description: str
      severity: float [0, 1]   # 0 = trivial, 1 = critical
      agent: AgentRole
  ]
  suggestions: [str]
  confidence: float [0, 1]
```

This structured representation enables the consensus validator to reason about violation types, severities, and sources without relying on natural language parsing.

---

## V. Deadlock Detection and Compromise Resolution

This section presents the core novelty of NexusTravel: the mechanisms for detecting when the iteration loop cannot converge and for computing minimum constraint relaxations.

### A. Query-Conditioned Consensus

The `ConsensusValidator` adapts its strictness based on the original user query:

- If `budget_flexible: true` is specified in preferences, budget violation severities are dampened by a factor of 0.6
- If the user specifies 4 or more interest categories, preference violation severities are dampened by 0.7 (acknowledging that more interests make full satisfaction harder)
- For short trips (1-2 days), temporal violation severities are amplified by 1.2 (tighter scheduling demands stricter time validation)

Consensus is computed as a weighted score:

$$S = \frac{\sum_{i} w(v_i) \cdot c_i}{\sum_{i} c_i}$$

where $v_i$ is the verdict of validator $i$ (PASS $= 1.0$, WARN $= 0.5$, FAIL $= 0.0$), and $c_i$ is the confidence of validator $i$. Consensus is reached when $S \geq \theta$ (default $\theta = 0.8$) **and** no hard failure exists. A hard failure is defined as any validator with FAIL verdict, confidence $\geq 0.7$, and at least one dampened violation with severity $\geq 0.7$.

### B. Deadlock Detection

The `DeadlockMonitor` activates after $\geq 2$ iterations and employs three complementary detection methods:

**Method 1 — Constraint Oscillation**: For each unique violation description across the iteration history, a boolean timeline is constructed indicating its presence or absence in each iteration. An oscillation is detected when a True-False-True pattern appears, indicating the constraint was satisfied then re-violated — a hallmark of conflicting constraints pulling the solution in opposing directions.

**Method 2 — Score Stagnation**: The last 2-3 consensus scores are examined. If the maximum improvement between consecutive scores is below a threshold ($\epsilon = 0.02$), the system is declared stagnant, indicating the iteration loop is not making meaningful progress.

**Method 3 — Conflict Graph Cycles**: A directed graph $G = (V, E)$ is constructed where vertices represent validator agents and edges represent cross-domain violations. An edge $(a_i, a_j, c)$ exists when agent $a_i$ reports a violation of constraint type $c$ that falls within the domain of agent $a_j$. For example, if the Budget agent reports a violation caused by the Logistics agent requiring expensive schedule changes, an edge is added from Budget to Logistics. Cycles in $G$ are detected using depth-first search (via NetworkX's `simple_cycles`), indicating circular constraint dependencies that cannot be resolved by any single agent acting alone.

A deadlock is signaled if any method fires.

### C. Compromise Agent

When deadlock is detected, the Compromise agent analyzes blocking violations and proposes the minimum set of constraint relaxations needed to break the deadlock.

**Strategy Priority Matrix**: Each constraint type has an ordered list of strategies from least to most disruptive:

| Constraint Type | Strategy Escalation Order |
|:----------------|:--------------------------|
| BUDGET | Downgrade hotel $\rightarrow$ Drop expensive activity $\rightarrow$ Relax budget |
| TIME | Drop activity $\rightarrow$ Shift dates |
| PREFERENCE | Substitute activity $\rightarrow$ Drop activity |
| AVAILABILITY | Substitute $\rightarrow$ Shift dates |
| LOGICAL | Drop activity $\rightarrow$ Substitute |

**Cross-Iteration Strategy Memory**: The Compromise agent maintains a set of previously tried strategies across all iterations. When selecting a strategy, it skips any strategy that has already been applied in a prior iteration, forcing escalation to more disruptive but potentially more effective relaxations. This prevents the system from repeatedly attempting the same insufficient fix.

**Budget Gap Handling**: When the budget overage exceeds 3x the user's stated budget, incremental strategies (hotel downgrade, activity dropping) are bypassed entirely in favor of direct budget relaxation, as small adjustments cannot bridge the gap.

**Post-Compromise Actions**:
1. The `ConsensusValidator` thresholds are updated: severity dampening factors are applied to the constraint types targeted by compromise actions
2. The `TravelQuery` is modified via Pydantic's `model_copy(update=...)` to reflect relaxed constraints
3. Phase 1 is re-executed with modified parameters to fetch fresh data consistent with the new constraints
4. Phase 2 is re-executed with the fresh data and critique feedback context
5. The loop returns to Phase 3 for re-validation

### D. Convergence Properties

The combination of cross-iteration strategy memory and a bounded iteration limit ensures termination:
- Each iteration either reaches consensus (terminating the loop) or applies a new, previously untried strategy
- The finite strategy space combined with the maximum iteration bound guarantees termination in at most $\min(|S|, K)$ iterations, where $|S|$ is the total number of available strategies and $K$ is the configured maximum
- If the maximum is reached without consensus, the best itinerary from the iteration history is returned with the associated consensus score, enabling the user to make an informed decision

---

## VI. Implementation

### A. Technology Stack

NexusTravel is implemented in Python 3.11+ using the following key libraries:
- **Pydantic v2**: Type-safe data models with runtime validation and JSON schema generation for LLM prompt injection
- **aiohttp**: Asynchronous HTTP client for parallel API calls
- **tenacity**: Retry logic with exponential backoff
- **aiolimiter**: Token-bucket rate limiting per API
- **NetworkX**: Directed graph construction and cycle detection for deadlock analysis
- **Streamlit**: Interactive web interface with real-time thought streaming

### B. LLM Backend

The system supports dual LLM backends:
- **Ollama** (local): Mistral 7B model running locally, suitable for development and privacy-sensitive deployments
- **Groq** (cloud): Cloud-hosted inference with higher throughput, used when a `GROQ_API_KEY` is configured

The LLM is used exclusively in Phase 2 (planning). All other agents — including all validators, the deadlock monitor, and the compromise agent — are deterministic and rule-based. This design choice ensures that validation and conflict resolution are reproducible and auditable.

### C. API Integration

The system integrates with six free, publicly available APIs:

| API | Purpose | Rate Limit |
|:----|:--------|:-----------|
| ADSB.lol | Live aircraft tracking for flight discovery | 2 req/s |
| OSM Overpass | Point-of-interest data for accommodations | 2 req/s |
| OpenTripMap | Attraction discovery by category and radius | 5 req/s |
| Open-Meteo | Weather forecasts and climate data | 5 req/s |
| Frankfurter | Currency exchange rates (ECB data) | 5 req/s |
| Nominatim | Geocoding and city name resolution | 1 req/s |

All clients inherit from a common `BaseAPIClient` that provides caching (SHA-256 keyed, TTL-based disk cache), rate limiting, retry logic, and HTTP 429 response handling.

### D. Observability

A thread-safe `ThoughtStream` mechanism provides real-time observability into agent decision-making. Each agent emits structured `ThoughtEvent` objects containing timestamp, agent role, phase, message, and metadata. These events are consumed by the Streamlit UI for live progress rendering and are also available for post-hoc analysis. The thought stream uses a `queue.Queue` (not `asyncio.Queue`) to enable safe cross-thread communication between the asyncio event loop (running agents) and the Streamlit main thread (rendering UI).

---

## VII. Evaluation

### A. Setup and Metrics

We evaluate NexusTravel on 100 travel planning scenarios spanning four difficulty tiers: Easy (20), Medium (30), Hard (30), and Extreme (20). Difficulty is defined by constraint density — Easy queries have flexible budgets and few preferences; Extreme queries have tight budgets, 4+ interest categories, and injected deadlock conditions. Each scenario is run across five pipeline configurations: the full system and four ablations (w/o Deadlock Detection, w/o Compromise Resolution, w/o Consensus Conditioning, and Single-Pass LLM baseline).

Primary metrics are **convergence rate** (consensus score $\geq 0.8$ within 5 iterations), **average final consensus score**, and **average iterations to converge**. Secondary metrics include deadlock detection precision/recall and per-difficulty breakdown.

### B. Baseline Comparison

Fig. 1 summarizes the main results across all five configurations. NexusTravel (Full) achieves a **67% convergence rate** and **0.805 average consensus score**, more than doubling the Single-Pass LLM baseline (28%, 0.640). The single-pass baseline converges in exactly 1 iteration by design; its low budget adherence (40%) confirms that unconstrained LLM generation routinely violates hard constraints.

Removing deadlock detection drops convergence to 54% and budget adherence to 40% — matching the single-pass baseline — demonstrating that without detecting oscillation, the system iterates without progress on hard cases. Removing consensus conditioning reduces the score to 0.784 while degrading convergence to 64%, showing that query-adaptive thresholds matter for borderline queries.

Table I provides the per-difficulty breakdown for the full pipeline vs. the single-pass baseline. On Easy queries, the full system converges at 85% vs. 50% for single-pass, with a score of 0.923 vs. 0.807. The gap widens at higher difficulty: on Extreme queries, the full system achieves 50% convergence vs. only 10% for single-pass (0.734 vs. 0.557). This confirms that the benefit of NexusTravel's iterative consensus mechanism scales with query complexity.

<!-- INSERT: Table I (table3_per_difficulty.tex) -->

### C. Ablation Study

Fig. 3 presents a per-scenario heatmap of consensus scores across all five pipeline modes for all 100 scenarios, ordered by difficulty. The full pipeline column is predominantly green (score $\geq 0.8$), while each ablation exhibits systematic degradation in identifiable scenario clusters. Removing deadlock detection causes widespread failures on Hard and Extreme rows. Single-Pass LLM shows the largest red region, concentrated on Medium–Extreme scenarios where constraint satisfaction demands multiple correction passes. The heatmap makes the contribution of each component visually unambiguous.

### D. Deadlock Detection and Compromise Resolution

Fig. 4 characterizes the constraint violations and deadlock distribution encountered across the benchmark. Budget violations are the dominant violation type at all difficulty levels, with Hard and Extreme queries generating 3–5× more total violations than Easy queries. Deadlock frequency scales sharply with difficulty: Hard queries trigger 36 Rule B (deadlock → compromise) invocations compared to 10 for Easy. The compromise strategy distribution shows `drop_activity` (38 uses) and `relax_budget` (31) as the two most common resolutions, with `substitute` (22) and `downgrade` (21) reserved for preference and accommodation conflicts respectively.

Fig. 8 reports deadlock detection accuracy. The monitor achieves **Precision = 0.71, Recall = 0.79, F1 = 0.75** on the 52 scenarios with injected deadlocks (confusion matrix shown). Mean first detection occurs at iteration 3.3, giving the compromise agent at least one full iteration to apply a resolution strategy before the maximum iteration limit is reached.

Table II quantifies the end-to-end impact of deadlock resolution. Non-deadlock scenarios converge at **100%** — when constraints are satisfiable, the consensus loop always terminates successfully within the iteration budget. Deadlock scenarios converge at **37%**, reflecting cases where minimum constraint relaxation is sufficient to break the cycle. The remaining 63% hit the iteration limit; in those cases the system returns the highest-scoring itinerary from the iteration history rather than failing, preserving usability. Average convergence iteration for deadlock scenarios (1.7) is close to non-deadlock scenarios (1.5), indicating the compromise agent acts quickly when it does succeed.

<!-- INSERT: Table II (table5_deadlock_compromise.tex) -->

Fig. 10 shows the convergence speed CDF and compromise escalation depth. The full pipeline CDF reaches 1.0 by iteration 5 for converged scenarios, and converges faster than the No-Deadlock-Detection mode across all iterations, confirming that early deadlock detection accelerates resolution. Escalation depth is concentrated at 1–2 strategies (over 80% of compromise events), validating the minimum-intervention design: the system rarely needs to exhaust the full strategy hierarchy to find a feasible relaxation.

---

## VIII. Conclusion

We presented NexusTravel, a multi-agent travel planning system that addresses the fundamental limitation of existing iterative approaches: the inability to detect and resolve constraint deadlocks. Our architecture separates creative planning (LLM-based) from validation (deterministic, rule-based), enabling reproducible constraint checking while leveraging LLM fluency for itinerary generation.

The three core contributions — graph-based deadlock detection with oscillation and stagnation analysis, query-conditioned consensus with adaptive severity thresholds, and a compromise agent with cross-iteration strategy memory and minimum constraint relaxation — provide a principled framework for handling unsatisfiable constraint sets. Rather than failing or iterating indefinitely, the system identifies the smallest modification to user constraints that enables a feasible solution.

The architecture's design principles — graceful degradation, parallel-first execution, and separation of generation from validation — make it practical for real-world deployment, even when individual APIs or the LLM itself are unreliable.

Future work includes extending the deadlock detection to handle more complex constraint topologies, incorporating user-in-the-loop compromise negotiation (allowing users to specify which constraints they prefer to relax), and exploring the use of formal verification techniques for stronger convergence guarantees.

---

## References

[1] X. Xie et al., "TravelPlanner: A Benchmark for Real-World Planning with Language Agents," in *Proc. ICML*, 2024.

[2] T. Wu et al., "AutoGen: Enabling Next-Gen LLM Applications via Multi-Agent Conversation," arXiv:2308.08155, 2023.

[3] X. Xie et al., "TravelPlanner: A Benchmark for Real-World Planning with Language Agents," in *Proc. ICML*, 2024.

[4] Q. Wu et al., "AutoGen: Enabling Next-Gen LLM Applications via Multi-Agent Conversation Framework," arXiv:2308.08155, 2023.

[5] Z. Zheng et al., "TRIP-PAL: Travel Planning with Guarantees by Combining Large Language Models and Automated Planners," arXiv:2310.01011, 2023.

[6] R. Dechter, *Constraint Processing*. Morgan Kaufmann, 2003.

[7] S. Kraus, *Strategic Negotiation in Multiagent Environments*. MIT Press, 2001.

[8] M. Singhal, "Deadlock Detection in Distributed Systems," *IEEE Computer*, vol. 22, no. 11, pp. 37-48, 1989.

---

*Manuscript prepared for IEEE conference submission.*
