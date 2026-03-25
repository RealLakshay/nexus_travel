"""Premium Streamlit UI components for NexusTravel."""

from __future__ import annotations

from typing import Any

import streamlit as st

from nexustravel.agents.thought_stream import ThoughtEvent
from nexustravel.models.enums import AgentRole, Phase, ValidationVerdict
from nexustravel.models.schemas import (
    Attraction,
    ConsensusResult,
    DayPlan,
    FlightOption,
    HotelOption,
    Itinerary,
    IterationRecord,
    Phase1Result,
    ValidationFeedback,
    WeatherForecast,
)
from nexustravel.ui.styles import AGENT_COLORS, AGENT_NAMES, PHASE_META


# ── Phase Progress Tracker ──────────────────────────────────────────────


_PHASE_ORDER = [
    Phase.DATA_GATHERING,
    Phase.PLANNING,
    Phase.VALIDATION,
    Phase.COMPROMISE,
]


def build_phase_tracker_html(
    current_phase: Phase | None,
    visited_phases: set[Phase] | None = None,
) -> str:
    """Build the 4-phase progress bar HTML.

    Args:
        current_phase: The currently active phase.
        visited_phases: Set of phases that have been visited already.
            When iterating back to Phase 2, Phase 3 shows as 'visited'
            instead of 'pending'.
    """
    visited = visited_phases or set()
    if current_phase is None:
        current_idx = -1
    else:
        try:
            current_idx = _PHASE_ORDER.index(current_phase)
        except ValueError:
            current_idx = -1

    parts = []
    parts.append('<div class="phase-tracker">')

    for i, phase in enumerate(_PHASE_ORDER):
        meta = PHASE_META.get(phase.value, (f"Phase {i+1}", ""))

        if i == current_idx:
            state = "active"
        elif phase in visited or i < current_idx:
            state = "complete"
        else:
            state = "pending"

        parts.append(f'<div class="phase-step {state}">')
        parts.append(f'  <div class="phase-dot"></div>')
        parts.append(f'  <div class="phase-num">{meta[0]}</div>')
        parts.append(f'  <div class="phase-name">{meta[1]}</div>')
        parts.append("</div>")

        if i < len(_PHASE_ORDER) - 1:
            if i == current_idx:
                conn_state = "active"
            elif (phase in visited or i < current_idx) and (
                _PHASE_ORDER[i + 1] in visited or i + 1 <= current_idx
            ):
                conn_state = "complete"
            else:
                conn_state = ""
            parts.append(f'<div class="phase-connector {conn_state}"></div>')

    parts.append("</div>")
    return "\n".join(parts)


# ── Thought Stream (Clean Execution Trace) ────────────────────────────

# Agent icons for clean display
_AGENT_ICONS: dict[str, str] = {
    "flights": "\u2708",     # ✈
    "hotels": "\u2302",      # ⌂
    "activities": "\u25C9",  # ◉
    "coordinator": "\u25C8", # ◈
    "budget": "\u25B3",      # △
    "validator": "\u25C7",   # ◇
    "critic": "\u25C7",      # ◇
    "logistics": "\u2699",   # ⚙
}


def build_terminal_header_html() -> str:
    """Open the thought stream container."""
    return '<div class="thought-stream">'


def build_terminal_footer_html() -> str:
    """Close the thought stream container."""
    return '</div>'


def _is_phase_header(message: str) -> bool:
    """Check if a message is a phase header (=== Phase X ===)."""
    return message.startswith("===")


def _clean_phase_header(message: str) -> str:
    """Strip === markers from phase header."""
    return message.strip("= ").strip()


def build_thought_html(event: ThoughtEvent) -> str:
    """Build HTML for a single thought stream entry.

    Renders different styles depending on content:
    - Phase headers → bold white text
    - Completion events → checkmark with message
    - Error events → red text with icon
    - Regular events → subtle indented line
    """
    agent_key = event.agent.value
    name = AGENT_NAMES.get(agent_key, agent_key.title())
    icon = _AGENT_ICONS.get(agent_key, "\u25CB")  # ○ default

    message = event.message

    # Phase header → bold status message
    if _is_phase_header(message):
        clean = _clean_phase_header(message)
        return f'<div class="thought-phase-title">{_esc(clean)}</div>'

    # Completion event → checkmark
    if event.is_complete:
        detail_html = ""
        if event.detail:
            detail_html = (
                f'<span style="color:#484f58;font-size:0.75rem;'
                f'margin-left:4px;">{_esc(event.detail)}</span>'
            )
        return (
            f'<div class="thought-done">'
            f'<div class="thought-done-icon">\u2713</div>'
            f'{_esc(message)}{detail_html}'
            f'</div>'
        )

    # Error event
    if event.is_error:
        detail_html = ""
        if event.detail:
            detail_html = (
                f'<span class="thought-line-meta">{_esc(event.detail)}</span>'
            )
        return (
            f'<div class="thought-line error">'
            f'<span class="thought-line-icon">\u2717</span>'
            f'<span class="thought-line-text">{_esc(message)}</span>'
            f'{detail_html}'
            f'</div>'
        )

    # Regular thought → clean line with agent icon
    meta_html = ""
    if event.detail:
        meta_html = (
            f'<span class="thought-line-meta">{_esc(event.detail)}</span>'
        )

    return (
        f'<div class="thought-line">'
        f'<span class="thought-line-icon">{icon}</span>'
        f'<span class="thought-line-text">{_esc(message)}</span>'
        f'{meta_html}'
        f'</div>'
    )


def build_thought_separator_html() -> str:
    """Build HTML for a phase-change separator."""
    return '<hr class="thought-separator">'


def build_thinking_pulse_html() -> str:
    """Build HTML for a dotted circle spinner animation."""
    return (
        '<div class="thinking-pulse">'
        '<div class="spinner-ring"></div>'
        '</div>'
    )


# ── Landing / Hero ──────────────────────────────────────────────────────


def render_landing() -> None:
    """Render the premium landing page when no query is submitted."""
    steps = [
        ("Phase 1", "Retrieval",
         "SkyScan, StayFinder, and Places agents search flights, hotels, "
         "and attractions in parallel via live APIs.",
         "#58A6FF"),
        ("Phase 2", "Drafting",
         "The Planner agent uses an LLM to craft a day-by-day itinerary "
         "from the gathered data.",
         "#BC8CFF"),
        ("Phase 3", "Validation",
         "Critic, Budget, and Logistics agents inspect the draft for "
         "logical, cost, and timing violations.",
         "#39D2C0"),
        ("Phase 4", "Resolution",
         "Deadlock detection and compromise resolution iteratively "
         "refine the plan until consensus.",
         "#D29922"),
    ]

    step_cards = ""
    for num, title, desc, color in steps:
        step_cards += (
            f'<div class="hero-step" style="--step-color: {color};">'
            f'<div style="position:absolute;top:0;left:0;right:0;height:2px;'
            f'background:{color};border-radius:16px 16px 0 0;opacity:0.6;"></div>'
            f'<div class="step-num" style="color: {color};">{num}</div>'
            f'<div class="step-title">{title}</div>'
            f'<div class="step-desc">{desc}</div>'
            f'</div>'
        )

    st.markdown(
        f'<div class="hero-container">'
        f'<div class="hero-title">NexusTravel</div>'
        f'<div class="hero-subtitle">'
        f'Multi-agent AI travel planner with real-time constraint negotiation. '
        f'Watch autonomous agents search, plan, validate, and resolve conflicts '
        f'to build your perfect itinerary.'
        f'</div>'
        f'<div class="hero-divider"></div>'
        f'<div class="hero-tagline">Configure your trip in the sidebar, then hit Plan My Trip.</div>'
        f'<div class="hero-grid">{step_cards}</div>'
        f'</div>',
        unsafe_allow_html=True,
    )


# ── Result Cards ────────────────────────────────────────────────────────


def render_flight_card(flight: FlightOption, index: int = 0) -> None:
    """Render a flight option as a glass card."""
    color = AGENT_COLORS["flights"]
    stops = "Direct" if flight.stops == 0 else f"{flight.stops} stop(s)"
    dur = (
        f"{flight.duration_minutes // 60}h {flight.duration_minutes % 60}m"
        if flight.duration_minutes else ""
    )
    dep = flight.departure[:16] if flight.departure else ""

    meta_parts = [stops]
    if dur:
        meta_parts.append(dur)
    if dep:
        meta_parts.append(dep)
    meta_str = " / ".join(meta_parts)

    st.markdown(
        f'<div class="glass-card" style="border-left: 3px solid {color};">'
        f'<h4>{_esc(flight.airline)} -- {_esc(flight.flight_number or "N/A")}</h4>'
        f'<div class="card-row">'
        f'<div>'
        f'<div><strong>{_esc(flight.origin)}</strong> to '
        f'<strong>{_esc(flight.destination)}</strong></div>'
        f'<div class="card-meta">{_esc(meta_str)}</div>'
        f'</div>'
        f'<div class="card-price" style="color: {color};">'
        f'{flight.currency} {flight.price:.0f}</div>'
        f'</div></div>',
        unsafe_allow_html=True,
    )


def render_hotel_card(hotel: HotelOption, index: int = 0) -> None:
    """Render a hotel option as a glass card."""
    color = AGENT_COLORS["hotels"]
    rating = f"{hotel.rating} stars" if hotel.rating else "No rating"
    amenities = " / ".join(hotel.amenities[:4]) if hotel.amenities else ""

    amenities_html = ""
    if amenities:
        amenities_html = f'<div class="card-meta">{_esc(amenities)}</div>'

    st.markdown(
        f'<div class="glass-card" style="border-left: 3px solid {color};">'
        f'<h4>{_esc(hotel.name)}</h4>'
        f'<div class="card-row">'
        f'<div>'
        f'<div class="card-meta">'
        f'{hotel.accommodation_type.value.title()} / {rating}</div>'
        f'{amenities_html}'
        f'</div>'
        f'<div>'
        f'<div class="card-price" style="color: {color};">'
        f'{hotel.currency} {hotel.price_per_night:.0f}</div>'
        f'<div class="card-meta">per night</div>'
        f'</div></div></div>',
        unsafe_allow_html=True,
    )


def render_attraction_card(attraction: Attraction, index: int = 0) -> None:
    """Render an attraction as a glass card."""
    color = AGENT_COLORS["activities"]
    dur = f"{attraction.estimated_duration_minutes} min" if attraction.estimated_duration_minutes else ""
    price = f"{attraction.currency} {attraction.price:.0f}" if attraction.price > 0 else "Free"
    desc = _esc(attraction.description[:100]) if attraction.description else ""

    desc_html = ""
    if desc:
        desc_html = f'<div class="card-meta">{desc}</div>'

    cat_parts = [_esc(attraction.category.title())]
    if dur:
        cat_parts.append(dur)

    st.markdown(
        f'<div class="glass-card" style="border-left: 3px solid {color};">'
        f'<h4>{_esc(attraction.name)}</h4>'
        f'<div class="card-row">'
        f'<div>'
        f'<div class="card-meta">{" / ".join(cat_parts)}</div>'
        f'{desc_html}'
        f'</div>'
        f'<div class="card-price" style="color: {color};">{price}</div>'
        f'</div></div>',
        unsafe_allow_html=True,
    )


def render_weather_row(forecast: WeatherForecast) -> None:
    """Render a weather day as a compact styled row."""
    precip = f"{forecast.precipitation_pct:.0f}% rain" if forecast.precipitation_pct > 0 else ""
    st.markdown(
        f'<div class="weather-row">'
        f'<div class="day-label">{forecast.date.strftime("%a %b %d")}</div>'
        f'<div class="condition">{_esc(forecast.condition)}</div>'
        f'<div>'
        f'<span class="temp-high">{forecast.temp_high_c:.0f}C</span> / '
        f'<span class="temp-low">{forecast.temp_low_c:.0f}C</span>'
        f'</div>'
        f'<div class="precip">{precip}</div>'
        f'</div>',
        unsafe_allow_html=True,
    )


# ── Itinerary (Vertical Timeline) ─────────────────────────────────────


def render_selected_flight_hotel(itinerary: Itinerary) -> None:
    """Render the selected flight and hotel as summary selection cards."""
    curr = itinerary.query.currency
    cols = st.columns(2, gap="medium")

    with cols[0]:
        if itinerary.selected_flight:
            f = itinerary.selected_flight
            color = AGENT_COLORS["flights"]
            stops = "Direct" if f.stops == 0 else f"{f.stops} stop(s)"
            st.markdown(
                f'<div class="selection-card" style="border-left: 3px solid {color};">'
                f'<div class="selection-label">Selected Flight</div>'
                f'<h4>{_esc(f.airline)} {_esc(f.flight_number or "")}</h4>'
                f'<div style="color:var(--text-secondary);font-size:0.88rem;">'
                f'{_esc(f.origin)} to {_esc(f.destination)} / {stops}</div>'
                f'<div class="card-price" style="color:{color};margin-top:10px;">'
                f'{curr} {f.price:.0f}</div></div>',
                unsafe_allow_html=True,
            )
        else:
            st.info("No flight selected")

    with cols[1]:
        if itinerary.selected_hotel:
            h = itinerary.selected_hotel
            color = AGENT_COLORS["hotels"]
            nights = (itinerary.query.end_date - itinerary.query.start_date).days
            rating = f" / {h.rating} stars" if h.rating else ""
            st.markdown(
                f'<div class="selection-card" style="border-left: 3px solid {color};">'
                f'<div class="selection-label">Selected Hotel</div>'
                f'<h4>{_esc(h.name)}</h4>'
                f'<div style="color:var(--text-secondary);font-size:0.88rem;">'
                f'{h.accommodation_type.value.title()}{rating}</div>'
                f'<div class="card-price" style="color:{color};margin-top:10px;">'
                f'{curr} {h.price_per_night:.0f}/night '
                f'<span class="card-meta">({curr} {h.price_per_night * nights:.0f} total)</span>'
                f'</div></div>',
                unsafe_allow_html=True,
            )
        else:
            st.info("No hotel selected")


def render_itinerary_day_timeline(
    day: DayPlan, weather_condition: str = "", currency: str = "USD"
) -> str:
    """Build HTML for a single day in the vertical timeline."""
    weather_html = ""
    if weather_condition:
        weather_html = f'<span class="timeline-day-weather">{_esc(weather_condition)}</span>'

    activities_html = ""
    for act in day.activities:
        cost_html = (
            f'<div class="timeline-activity-cost">{currency} {act.cost:.0f}</div>'
            if act.cost > 0 else ""
        )
        loc_html = ""
        if act.location and act.location != act.title:
            loc_html = f" / {_esc(act.location)}"

        activities_html += (
            f'<div class="timeline-activity">'
            f'<div class="timeline-activity-time">{act.start_time} - {act.end_time}</div>'
            f'<div class="timeline-activity-info">'
            f'<div class="timeline-activity-title">{_esc(act.title)}</div>'
            f'<div class="timeline-activity-cat">{_esc(act.category)}{loc_html}</div>'
            f'</div>'
            f'{cost_html}'
            f'</div>'
        )

    accom_html = ""
    if day.accommodation:
        accom_html = (
            f'<div style="margin-top:10px;padding-top:10px;'
            f'border-top:1px solid rgba(255,255,255,0.04);'
            f'color:var(--text-muted);font-size:0.8rem;">'
            f'Accommodation: {_esc(day.accommodation)}</div>'
        )

    return (
        f'<div class="timeline-day">'
        f'<div class="timeline-day-card">'
        f'<div class="timeline-day-header">'
        f'<div class="timeline-day-title">{day.date.strftime("%A, %b %d")}</div>'
        f'<div class="timeline-day-meta">'
        f'<span class="timeline-day-cost">{currency} {day.day_cost:.0f}</span>'
        f'{weather_html}'
        f'</div>'
        f'</div>'
        f'{activities_html}'
        f'{accom_html}'
        f'</div></div>'
    )


def render_itinerary(itinerary: Itinerary, weather_map: dict | None = None) -> None:
    """Render the full itinerary: flight/hotel summary + vertical timeline."""
    weather_map = weather_map or {}

    render_selected_flight_hotel(itinerary)

    st.markdown("")

    curr = itinerary.query.currency

    st.markdown("---")
    st.markdown("#### Day-by-Day Plan")

    # Build all day cards as a single timeline
    timeline_html = '<div class="timeline">'
    for day in itinerary.days:
        condition = ""
        w = weather_map.get(day.date)
        if w:
            condition = f"{w.condition} {w.temp_high_c:.0f}/{w.temp_low_c:.0f}C"
        timeline_html += render_itinerary_day_timeline(day, condition, curr)
    timeline_html += '</div>'

    st.markdown(timeline_html, unsafe_allow_html=True)

    if itinerary.notes:
        st.caption(itinerary.notes)


# ── Validation Results ──────────────────────────────────────────────────


_VERDICT_CSS = {
    ValidationVerdict.PASS: ("PASS", "verdict-pass", "pass"),
    ValidationVerdict.WARN: ("WARN", "verdict-warn", "warning"),
    ValidationVerdict.FAIL: ("FAIL", "verdict-fail", "critical"),
}


def render_validation_results(consensus: ConsensusResult) -> None:
    """Render consensus score and per-agent feedback."""

    score_color = "#3FB950" if consensus.reached else "#F85149"
    reached_text = "REACHED" if consensus.reached else "NOT REACHED"
    badge_cls = "pass" if consensus.reached else "critical"

    st.markdown(
        f'<div class="glass-card">'
        f'<div class="card-row">'
        f'<div>'
        f'<div class="card-meta" style="margin-bottom:4px;">CONSENSUS STATUS</div>'
        f'<span class="severity-badge {badge_cls}">'
        f'{reached_text}</span>'
        f'</div>'
        f'<div class="card-price" style="color:{score_color};">'
        f'{consensus.score:.2f}</div>'
        f'</div></div>',
        unsafe_allow_html=True,
    )

    st.progress(consensus.score)

    for fb in consensus.feedbacks:
        label, css_cls, badge_cls = _VERDICT_CSS.get(
            fb.verdict, ("???", "", "minor")
        )

        with st.expander(
            f"**{fb.agent.value.title()}** -- {label} "
            f"({len(fb.violations)} issue(s), {fb.confidence:.0%} confidence)"
        ):
            if fb.violations:
                for v in fb.violations:
                    if v.severity >= 0.7:
                        sev_cls = "critical"
                        sev_label = "CRITICAL"
                    elif v.severity >= 0.3:
                        sev_cls = "warning"
                        sev_label = "WARNING"
                    else:
                        sev_cls = "minor"
                        sev_label = "MINOR"

                    st.markdown(
                        f'<span class="severity-badge {sev_cls}">{sev_label}</span> '
                        f"**{v.constraint_type.value}**: {_esc(v.description)}",
                        unsafe_allow_html=True,
                    )
            else:
                st.markdown("All checks passed.")

            if fb.suggestions:
                st.markdown("**Suggestions:**")
                for s in fb.suggestions:
                    st.markdown(f"- {_esc(s)}")

    if consensus.blocking_violations:
        st.markdown("---")
        st.markdown("**Blocking Violations:**")
        for v in consensus.blocking_violations:
            st.error(
                f"[{v.constraint_type.value}] {v.description} "
                f"(severity: {v.severity:.1f})"
            )


# ── Iteration Trace ─────────────────────────────────────────────────────


def render_iteration_trace(history: list[IterationRecord]) -> None:
    """Render iteration history as a visual convergence trace."""
    if not history:
        st.info("No iteration history available.")
        return

    st.markdown(f"**{len(history)} iteration(s) completed**")
    st.markdown("")

    for record in history:
        score = record.consensus.score if record.consensus else 0
        reached = record.consensus.reached if record.consensus else False

        if reached:
            status_badge = '<span class="severity-badge pass">CONVERGED</span>'
            score_color = "#3FB950"
        else:
            status_badge = '<span class="severity-badge warning">ITERATING</span>'
            score_color = "#D29922"

        st.markdown(
            f'<div class="iter-card">'
            f'<div class="iter-header">'
            f'<div class="iter-num">Iteration {record.iteration}</div>'
            f'<div>'
            f'{status_badge} '
            f'<span class="iter-score" style="color:{score_color};">'
            f'{score:.2f}</span>'
            f'</div></div></div>',
            unsafe_allow_html=True,
        )

        if record.consensus:
            st.progress(score)
            for fb in record.consensus.feedbacks:
                label, _, _ = _VERDICT_CSS.get(fb.verdict, ("???", "", ""))
                st.markdown(
                    f"- **{fb.agent.value}**: {label} "
                    f"({len(fb.violations)} issue(s))"
                )

        if record.deadlock and record.deadlock.detected:
            st.warning(
                f"Deadlock detected at iteration {record.deadlock.iteration}"
            )
            if record.deadlock.cycle:
                cycle = " -> ".join(a.value for a in record.deadlock.cycle)
                st.code(f"Conflict cycle: {cycle}", language=None)

        if record.compromise:
            st.markdown(f"**Compromise:** {_esc(record.compromise.rationale)}")
            for action in record.compromise.actions:
                st.markdown(
                    f"- `{action.strategy.value}`: {_esc(action.description)} "
                    f"*({_esc(action.impact)})*"
                )

        st.markdown("")


# ── Cost Summary ────────────────────────────────────────────────────────


def render_cost_summary(
    result: Phase1Result, nights: int, currency: str = "USD"
) -> None:
    """Render cost estimate summary with metrics."""
    cheapest_flight = min((f.price for f in result.flights), default=0)
    cheapest_hotel = min((h.price_per_night for h in result.hotels), default=0)
    hotel_total = cheapest_hotel * nights
    estimated = cheapest_flight + hotel_total

    cols = st.columns(4)
    with cols[0]:
        st.metric("Cheapest Flight", f"{currency} {cheapest_flight:.0f}")
    with cols[1]:
        st.metric("Cheapest Hotel/Night", f"{currency} {cheapest_hotel:.0f}")
    with cols[2]:
        st.metric(f"Hotel ({nights} nights)", f"{currency} {hotel_total:.0f}")
    with cols[3]:
        st.metric("Est. Minimum Total", f"{currency} {estimated:.0f}")

    if result.currency_rates:
        st.markdown("**Exchange Rates:**")
        rate_cols = st.columns(min(len(result.currency_rates), 5))
        for i, rate in enumerate(result.currency_rates):
            with rate_cols[i]:
                st.metric(f"{rate.base} to {rate.target}", f"{rate.rate:.4f}")


# ── Helpers ─────────────────────────────────────────────────────────────


def _esc(text: str) -> str:
    """Minimal HTML escape for user-generated content."""
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )
