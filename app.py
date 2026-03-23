"""NexusTravel - Multi-Agent Travel Planning with Real-Time Thought Stream.

Run: streamlit run app.py
"""

from __future__ import annotations

import asyncio
import threading
import time
from datetime import date, timedelta

import streamlit as st
from streamlit_folium import st_folium

from nexustravel.agents.pipeline import Pipeline, PipelineResult
from nexustravel.agents.thought_stream import ThoughtEvent, ThoughtStream
from nexustravel.models.enums import AgentRole, Phase
from nexustravel.models.schemas import TravelQuery
from nexustravel.ui.components import (
    build_phase_tracker_html,
    build_terminal_footer_html,
    build_terminal_header_html,
    build_thought_html,
    build_thought_separator_html,
    build_thinking_pulse_html,
    render_attraction_card,
    render_flight_card,
    render_hotel_card,
    render_itinerary,
    render_landing,
    render_weather_row,
)
from nexustravel.ui.map_builder import build_map
from nexustravel.ui.styles import inject_css

# ── Page Config ─────────────────────────────────────────────────────────

st.set_page_config(
    page_title="NexusTravel",
    page_icon="plane",
    layout="wide",
    initial_sidebar_state="expanded",
)
inject_css()


# ── Background Pipeline Runner ──────────────────────────────────────────


def _run_pipeline(
    query: TravelQuery,
    stream: ThoughtStream,
    holder: dict,
) -> None:
    """Run the full async pipeline in a background thread."""
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        pipeline = Pipeline(stream)
        result = loop.run_until_complete(pipeline.run(query))
        holder["result"] = result
    except Exception as exc:
        holder["error"] = str(exc)
    finally:
        holder["done"] = True
        loop.close()


# ── Sidebar ─────────────────────────────────────────────────────────────

with st.sidebar:
    # Brand header
    st.markdown(
        '<div class="sidebar-brand">'
        '<div class="sidebar-brand-title">NexusTravel</div>'
        '<div class="sidebar-brand-sub">Multi-Agent Travel Planner</div>'
        '</div>',
        unsafe_allow_html=True,
    )

    # Section: Route
    st.markdown(
        '<div class="sidebar-section-label">Route</div>',
        unsafe_allow_html=True,
    )

    with st.form("travel_form"):
        origin = st.text_input(
            "FROM", value="Paris", placeholder="e.g. New York",
            label_visibility="collapsed",
        )
        destination = st.text_input(
            "TO", value="Rome", placeholder="e.g. Tokyo",
            label_visibility="collapsed",
        )

        # Connector line between FROM/TO
        st.markdown(
            '<div class="sidebar-route-labels">'
            '<span class="sidebar-route-dot from-dot"></span>'
            '<span class="sidebar-route-text">FROM</span>'
            '<span class="sidebar-route-line"></span>'
            '<span class="sidebar-route-dot to-dot"></span>'
            '<span class="sidebar-route-text">TO</span>'
            '</div>',
            unsafe_allow_html=True,
        )

        # Section: Dates
        st.markdown(
            '<div class="sidebar-section-label">Travel Dates</div>',
            unsafe_allow_html=True,
        )
        col1, col2 = st.columns(2)
        with col1:
            start_date = st.date_input(
                "DEPARTURE",
                value=date.today() + timedelta(days=7),
                min_value=date.today(),
            )
        with col2:
            end_date = st.date_input(
                "RETURN",
                value=date.today() + timedelta(days=14),
                min_value=date.today() + timedelta(days=1),
            )

        # Section: Budget
        st.markdown(
            '<div class="sidebar-section-label">Budget</div>',
            unsafe_allow_html=True,
        )
        col3, col4 = st.columns([2, 1])
        with col3:
            budget = st.number_input(
                "AMOUNT", min_value=100, value=2000, step=100,
                label_visibility="collapsed",
            )
        with col4:
            currency = st.selectbox(
                "CURRENCY",
                [
                    "USD", "EUR", "GBP", "INR", "JPY",
                    "AUD", "CAD", "CHF", "CNY", "SEK",
                    "NZD", "MXN", "SGD", "HKD", "NOK",
                    "KRW", "TRY", "BRL", "ZAR", "THB",
                    "IDR", "MYR", "PHP", "AED", "SAR",
                    "PLN", "CZK", "HUF", "DKK", "RON",
                    "COP", "CLP", "ILS", "BGN",
                ],
                index=0,
                label_visibility="collapsed",
            )

        # Section: Travelers
        st.markdown(
            '<div class="sidebar-section-label">Travelers</div>',
            unsafe_allow_html=True,
        )
        travelers = st.slider(
            "TRAVELERS", 1, 10, 1, label_visibility="collapsed",
        )

        # Section: Interests
        st.markdown(
            '<div class="sidebar-section-label">Interests</div>',
            unsafe_allow_html=True,
        )
        interests = st.multiselect(
            "INTERESTS",
            [
                "interesting_places",
                "museums",
                "historic",
                "amusements",
                "sport",
                "natural",
                "architecture",
                "cultural",
            ],
            default=["interesting_places"],
            label_visibility="collapsed",
        )

        submitted = st.form_submit_button(
            "Plan My Trip", use_container_width=True
        )

    # Footer
    st.markdown(
        '<div class="sidebar-footer">'
        '<div class="sidebar-footer-text">Powered by Mistral 7B + Multi-Agent Architecture</div>'
        '</div>',
        unsafe_allow_html=True,
    )

# ── Run Metrics Renderer ────────────────────────────────────────────


def _render_run_metrics(
    result: PipelineResult,
    query: TravelQuery,
    nights: int,
) -> None:
    """Render per-run observable metrics for research analysis."""

    curr = query.currency
    history = result.history

    # Build rate lookup for consistent converted cost rendering.
    rate_map: dict[str, float] = {curr: 1.0}
    for r in result.phase1.currency_rates:
        if r.base == curr:
            rate_map[r.target] = r.rate
        elif r.target == curr and r.rate:
            rate_map[r.base] = 1.0 / r.rate

    def to_budget_currency(amount: float, from_curr: str) -> float:
        if from_curr == curr:
            return amount
        if from_curr in rate_map:
            return amount / rate_map[from_curr]
        return amount

    # ── 1. Convergence Overview ──
    st.markdown("#### Convergence")
    c1, c2, c3, c4 = st.columns(4)
    with c1:
        st.metric("Iterations", str(result.iterations))
    with c2:
        st.metric("Final Score", f"{result.final_consensus.score:.3f}")
    with c3:
        st.metric("Consensus", "Reached" if result.converged else "Not Reached")
    with c4:
        deadlock_count = sum(
            1 for r in history if r.deadlock and r.deadlock.detected
        )
        st.metric("Deadlocks Detected", str(deadlock_count))

    # ── 2. Score Progression (line chart) ──
    st.markdown("#### Score Progression Across Iterations")
    if history:
        import pandas as pd
        scores = []
        for r in history:
            s = r.consensus.score if r.consensus else 0.0
            scores.append({"Iteration": r.iteration, "Score": s})
        df = pd.DataFrame(scores)
        st.line_chart(df, x="Iteration", y="Score", height=250)

    # ── 3. Per-Agent Verdicts Per Iteration ──
    st.markdown("#### Agent Verdicts Per Iteration")
    if history:
        verdict_rows = []
        for r in history:
            if not r.consensus:
                continue
            row: dict = {"Iteration": r.iteration}
            for fb in r.consensus.feedbacks:
                row[fb.agent.value.title()] = fb.verdict.value.upper()
            verdict_rows.append(row)
        if verdict_rows:
            import pandas as pd
            vdf = pd.DataFrame(verdict_rows).set_index("Iteration")
            st.dataframe(vdf, width="stretch")

    # ── 4. Violation Summary ──
    st.markdown("#### Violations Across Iterations")
    if history:
        violation_counts: dict[str, int] = {}
        total_violations = 0
        for r in history:
            if not r.consensus:
                continue
            for fb in r.consensus.feedbacks:
                for v in fb.violations:
                    ct = v.constraint_type.value
                    violation_counts[ct] = violation_counts.get(ct, 0) + 1
                    total_violations += 1

        v1, v2 = st.columns([1, 2])
        with v1:
            st.metric("Total Violations", str(total_violations))
            if violation_counts:
                for ct, count in sorted(
                    violation_counts.items(), key=lambda x: -x[1]
                ):
                    st.markdown(f"- **{ct}**: {count}")
        with v2:
            if violation_counts:
                import pandas as pd
                viol_df = pd.DataFrame(
                    [{"Type": k, "Count": v} for k, v in violation_counts.items()]
                )
                st.bar_chart(viol_df, x="Type", y="Count", height=220)

    # ── 5. Deadlock & Compromise Details ──
    deadlock_records = [
        r for r in history if r.deadlock and r.deadlock.detected
    ]
    if deadlock_records:
        st.markdown("#### Deadlock & Compromise Details")
        for r in deadlock_records:
            dl = r.deadlock
            st.markdown(f"**Iteration {r.iteration}** — Deadlock detected")
            if dl.cycle:
                cycle_str = " → ".join(a.value for a in dl.cycle)
                st.code(f"Conflict cycle: {cycle_str}", language=None)
            if dl.edges:
                st.markdown(
                    f"Conflict edges: {len(dl.edges)} "
                    f"({', '.join(e.constraint_type.value for e in dl.edges)})"
                )

            if r.compromise:
                st.markdown(f"**Compromise:** {r.compromise.rationale}")
                for action in r.compromise.actions:
                    st.markdown(
                        f"- `{action.strategy.value}` → "
                        f"{action.description} *({action.impact})*"
                    )
            st.markdown("")

    # ── 6. Data Retrieval Volumes ──
    st.markdown("#### Data Retrieval")
    d1, d2, d3, d4 = st.columns(4)
    with d1:
        st.metric("Flights Found", str(len(result.phase1.flights)))
    with d2:
        st.metric("Hotels Found", str(len(result.phase1.hotels)))
    with d3:
        st.metric("Attractions Found", str(len(result.phase1.attractions)))
    with d4:
        st.metric("Weather Days", str(len(result.phase1.weather)))

    # ── 7. Budget Breakdown ──
    st.markdown("#### Budget Analysis")
    travelers = query.travelers
    flight_cost = 0.0
    if result.itinerary.selected_flight:
        flight_cost = to_budget_currency(
            result.itinerary.selected_flight.price,
            result.itinerary.selected_flight.currency,
        ) * travelers

    hotel_cost = 0.0
    if result.itinerary.selected_hotel:
        hotel_cost = to_budget_currency(
            result.itinerary.selected_hotel.price_per_night * nights,
            result.itinerary.selected_hotel.currency,
        ) * travelers

    activity_cost = sum(
        to_budget_currency(act.cost, act.currency) * travelers
        for day in result.itinerary.days for act in day.activities
    )
    meal_estimate = to_budget_currency(30.0 * nights * travelers, "USD")

    b1, b2 = st.columns(2)
    with b1:
        st.metric("Input Budget", f"{curr} {query.budget:.0f}")
        st.metric("Planned Cost", f"{curr} {result.itinerary.total_cost:.0f}")
        diff = result.itinerary.total_cost - query.budget
        pct = (diff / query.budget * 100) if query.budget > 0 else 0
        label = "Over" if diff > 0 else "Under"
        st.metric(f"Budget {label}", f"{curr} {abs(diff):.0f} ({abs(pct):.0f}%)")
    with b2:
        st.markdown(f"- **Flight (converted)**: {curr} {flight_cost:.0f}")
        st.markdown(f"- **Hotel (converted)**: {curr} {hotel_cost:.0f}")
        st.markdown(f"- **Activities (converted)**: {curr} {activity_cost:.0f}")
        st.markdown(f"- **Meals estimate**: {curr} {meal_estimate:.0f}")

    # ── 8. Exchange Rates Used ──
    if result.phase1.currency_rates:
        st.markdown("#### Exchange Rates")
        max_cols = min(len(result.phase1.currency_rates), 5)
        rate_cols = st.columns(max_cols)
        for i, rate in enumerate(result.phase1.currency_rates[:max_cols]):
            with rate_cols[i]:
                st.metric(
                    f"{rate.base} → {rate.target}",
                    f"{rate.rate:.4f}",
                )


# ── Main Area ───────────────────────────────────────────────────────────

if submitted:
    if end_date <= start_date:
        st.error("Return date must be after departure date.")
        st.stop()

    query = TravelQuery(
        origin=origin,
        destination=destination,
        start_date=start_date,
        end_date=end_date,
        budget=float(budget),
        currency=currency,
        travelers=travelers,
        preferences={"interests": interests},
    )

    stream = ThoughtStream()
    holder: dict = {"done": False}

    thread = threading.Thread(
        target=_run_pipeline, args=(query, stream, holder), daemon=True
    )
    thread.start()

    # ── Execution Header ──
    st.markdown(
        f"### Planning: {query.origin} to {query.destination}"
    )
    st.caption(
        f"{query.start_date} to {query.end_date} / "
        f"{query.currency} {query.budget:.0f} / "
        f"{query.travelers} traveler(s)"
    )

    # ── Phase Progress Tracker ──
    phase_placeholder = st.empty()
    phase_placeholder.markdown(
        build_phase_tracker_html(None), unsafe_allow_html=True
    )

    st.markdown("---")

    # ── Terminal-Style Thought Stream ──
    thought_container = st.container(height=520)

    # Render terminal header inside the container
    with thought_container:
        st.markdown(
            build_terminal_header_html(),
            unsafe_allow_html=True,
        )

    all_thoughts: list[ThoughtEvent] = []
    current_phase: Phase | None = None
    visited_phases: set[Phase] = set()

    while not holder.get("done"):
        events = stream.drain()
        for event in events:
            # Update phase tracker when phase changes
            if event.phase != current_phase:
                if current_phase is not None:
                    visited_phases.add(current_phase)
                    with thought_container:
                        st.markdown(
                            build_thought_separator_html(),
                            unsafe_allow_html=True,
                        )
                current_phase = event.phase
                phase_placeholder.markdown(
                    build_phase_tracker_html(current_phase, visited_phases),
                    unsafe_allow_html=True,
                )

            all_thoughts.append(event)
            with thought_container:
                st.markdown(
                    build_thought_html(event), unsafe_allow_html=True
                )

        time.sleep(0.15)

    # Drain remaining events
    for event in stream.drain():
        if event.phase != current_phase:
            if current_phase is not None:
                visited_phases.add(current_phase)
                with thought_container:
                    st.markdown(
                        build_thought_separator_html(),
                        unsafe_allow_html=True,
                    )
            current_phase = event.phase
            phase_placeholder.markdown(
                build_phase_tracker_html(current_phase, visited_phases),
                unsafe_allow_html=True,
            )
        all_thoughts.append(event)
        with thought_container:
            st.markdown(
                build_thought_html(event), unsafe_allow_html=True
            )

    # Close terminal window
    with thought_container:
        st.markdown(
            build_terminal_footer_html(), unsafe_allow_html=True
        )

    # Mark all phases complete
    all_visited = {Phase.DATA_GATHERING, Phase.PLANNING, Phase.VALIDATION, Phase.COMPROMISE}
    phase_placeholder.markdown(
        build_phase_tracker_html(None, all_visited),
        unsafe_allow_html=True,
    )

    # ── Error Check ──
    if "error" in holder:
        st.error(f"Pipeline error: {holder['error']}")
        st.stop()

    result: PipelineResult = holder["result"]
    st.session_state["pipeline_result"] = result
    # Keep UI metrics aligned with final (possibly compromised) itinerary.
    st.session_state["query"] = result.query
    st.session_state["thought_history"] = all_thoughts

    st.markdown("---")


# ── Results ─────────────────────────────────────────────────────────────

if "pipeline_result" in st.session_state:
    result: PipelineResult = st.session_state["pipeline_result"]
    query_res = st.session_state["query"]
    nights = (query_res.end_date - query_res.start_date).days

    # ── Summary Metrics ──
    st.markdown(
        f"### Results: {query_res.origin} to {query_res.destination}"
    )

    mcols = st.columns(4)
    with mcols[0]:
        st.metric("Total Cost", f"{query_res.currency} {result.itinerary.total_cost:.0f}")
    with mcols[1]:
        st.metric("Duration", f"{len(result.itinerary.days)} days")
    with mcols[2]:
        st.metric("Travelers", str(query_res.travelers))
    with mcols[3]:
        score_str = f"{result.final_consensus.score:.0%}"
        status = "Optimized" if result.converged else f"Best effort"
        st.metric("Plan Quality", f"{score_str} ({status})")

    st.markdown("---")

    # ── Tabbed Results ──
    tabs = st.tabs([
        "Itinerary",
        "Alternatives",
        "Weather & Map",
        "Run Metrics",
    ])

    # Tab 0: Itinerary (the main output)
    with tabs[0]:
        weather_map = {w.date: w for w in result.phase1.weather}
        render_itinerary(result.itinerary, weather_map)

    # Tab 1: Alternative options (top 5 flights/hotels, top attractions)
    with tabs[1]:
        st.markdown("#### Alternative Flights")
        if result.phase1.flights:
            # Show top 5 flights sorted by price
            alt_flights = sorted(result.phase1.flights, key=lambda f: f.price)
            for i, flight in enumerate(alt_flights[:5]):
                render_flight_card(flight, i)
        else:
            st.info("No alternative flights found.")

        st.markdown("---")
        st.markdown("#### Alternative Hotels")
        if result.phase1.hotels:
            for i, hotel in enumerate(result.phase1.hotels[:5]):
                render_hotel_card(hotel, i)
        else:
            st.info("No alternative hotels found.")

        st.markdown("---")
        st.markdown("#### Top Attractions")
        if result.phase1.attractions:
            for i, attr in enumerate(result.phase1.attractions[:8]):
                render_attraction_card(attr, i)
        else:
            st.info("No attractions found.")

    # Tab 2: Weather & Map
    with tabs[2]:
        col_w, col_m = st.columns([1, 2], gap="medium")

        with col_w:
            st.markdown("#### Forecast")
            if result.phase1.weather:
                for forecast in result.phase1.weather:
                    render_weather_row(forecast)
            else:
                st.info("No weather data.")

        with col_m:
            st.markdown("#### Map")
            center = None
            for hotel in result.phase1.hotels:
                if hotel.location:
                    center = hotel.location
                    break
            if not center:
                for attr in result.phase1.attractions:
                    if attr.location:
                        center = attr.location
                        break
            if center:
                m = build_map(
                    center,
                    hotels=result.phase1.hotels,
                    attractions=result.phase1.attractions,
                )
                st_folium(m, use_container_width=True, height=460)
            else:
                st.info("No location data available for map.")

    # Tab 3: Run Metrics (for research paper)
    with tabs[3]:
        _render_run_metrics(result, query_res, nights)

elif not submitted:
    render_landing()
