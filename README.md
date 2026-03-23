<div align="center">

# NexusTravel

### Multi-Agent AI Travel Planner with Deadlock Detection & Compromise Resolution

[![Python](https://img.shields.io/badge/Python-3.10+-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://python.org)
[![Streamlit](https://img.shields.io/badge/Streamlit-1.40+-FF4B4B?style=for-the-badge&logo=streamlit&logoColor=white)](https://streamlit.io)
[![Pydantic](https://img.shields.io/badge/Pydantic-v2-E92063?style=for-the-badge&logo=pydantic&logoColor=white)](https://docs.pydantic.dev)
[![Ollama](https://img.shields.io/badge/Ollama-Mistral%207B-000000?style=for-the-badge&logo=ollama&logoColor=white)](https://ollama.com)
[![License](https://img.shields.io/badge/License-MIT-22C55E?style=for-the-badge)](LICENSE)

[![NetworkX](https://img.shields.io/badge/NetworkX-Graph%20Analysis-4C8CBF?style=flat-square&logo=python&logoColor=white)](https://networkx.org)
[![aiohttp](https://img.shields.io/badge/aiohttp-Async%20HTTP-2C5BB4?style=flat-square&logo=aiohttp&logoColor=white)](https://docs.aiohttp.org)
[![Folium](https://img.shields.io/badge/Folium-Interactive%20Maps-77B829?style=flat-square&logo=leaflet&logoColor=white)](https://python-visualization.github.io/folium)
[![Plotly](https://img.shields.io/badge/Plotly-Charts-3F4F75?style=flat-square&logo=plotly&logoColor=white)](https://plotly.com)

<br/>

**9 autonomous agents** | **7 real-time APIs** | **4-phase pipeline** | **3 deadlock detection methods**

*All APIs free. LLM runs locally. Your data never leaves your machine.*

</div>

<br/>

## Table of Contents

- [The Problem](#the-problem)
- [The Solution](#the-solution)
- [Key Features](#key-features)
- [Architecture](#architecture)
- [How It Works](#how-it-works)
  - [Phase 1 -- Data Gathering](#phase-1----data-gathering)
  - [Phase 2 -- Planning](#phase-2----planning)
  - [Phase 3 -- Validation](#phase-3----validation)
  - [Phase 4 -- Resolution](#phase-4----resolution)
- [Consensus](#consensus)
- [Agent Roster](#agent-roster)
- [Getting Started](#getting-started)
- [Tech Stack](#tech-stack)
- [Project Structure](#project-structure)

---

<br/>

## The Problem

Traditional AI travel planners generate a single itinerary and call it done. When constraints conflict -- a tight budget clashing with premium hotel preferences, or outdoor activities scheduled during a rainstorm -- they silently produce a flawed plan with no mechanism to detect or resolve these issues.

## The Solution

**NexusTravel** uses a multi-agent system where specialized AI agents collaborate, critique, and negotiate to produce validated travel itineraries. When agents reach a deadlock (e.g., fixing the budget breaks the schedule, and fixing the schedule re-breaks the budget), a deadlock detection and compromise resolution system kicks in to find the minimum relaxation needed to converge on a valid plan.

<br/>

## Key Features

<table>
<tr>
<td width="50%">

### Intelligent Planning
- LLM-powered itinerary generation (Mistral 7B)
- Budget-constrained flight & hotel selection
- Weather-aware activity scheduling
- Multi-currency support with live exchange rates

</td>
<td width="50%">

### Multi-Agent Validation
- 3 parallel validators (logic, budget, weather/timing)
- Query-conditioned consensus with severity dampening
- Deterministic, reproducible, explainable validation
- Iterative refinement with critique feedback loops

</td>
</tr>
<tr>
<td width="50%">

### Deadlock Detection
- Constraint oscillation tracking (T-F-T patterns)
- Score stagnation detection (<0.02 improvement)
- Conflict graph cycle detection via NetworkX
- Activates automatically after 2+ failed iterations

</td>
<td width="50%">

### Compromise Resolution
- Minimum constraint relaxation strategy
- Priority-ordered compromise actions per constraint type
- Cross-iteration strategy memory (avoids repeating already-tried compromises)
- Dynamic consensus threshold adjustment
- Full re-fetch of API data with modified parameters

</td>
</tr>
</table>

<br/>

## Architecture

<div align="center">
<img src="Docs/Nexustravel_Architecture.png" alt="NexusTravel Architecture" width="800"/>
</div>

<br/>

## How It Works

### Phase 1 -- Data Gathering

The **Orchestrator** geocodes the destination once using Nominatim (with a built-in correction dictionary for 30+ common misspellings like "Banglore" -> "Bangalore, India"), then dispatches 5 agents in parallel via `asyncio.gather`:

| Agent | API | What it does |
|:------|:----|:-------------|
| **SkyScanAgent** | ADSB.lol | Looks up ICAO codes for origin/destination airports, queries ADSB.lol live traffic near origin, and converts route-aligned aircraft into flight candidates (estimated duration/price). Falls back to distance-based flight estimates when live data cannot yield route matches. Sorts by price. |
| **StayFinderAgent** | OSM Overpass | Uses the geocoded bounding box to query OpenStreetMap for hotels, hostels, and apartments. Parses OSM tags for star ratings, amenities, and estimates prices from stars. |
| **PlacesAgent** | OpenTripMap | Searches within a radius of the destination coordinates. Filters by user interest categories (museums, historic, nature, etc.). When compromise sets `broaden_search`, expands categories + search radius/limit. Fetches details and deduplicates by name. |
| **Weather** | Open-Meteo | Fetches daily forecasts for the destination coordinates and trip date range. Returns high/low temps, conditions, precipitation %. |
| **Currency** | Frankfurter | Fetches live exchange rates from the user's currency to common currencies (USD, EUR, GBP, JPY, INR). Used for multi-currency cost validation. |

**Graceful degradation**: `asyncio.gather(return_exceptions=True)` ensures that if any agent fails (API timeout, rate limit, etc.), the others still return data. Failed agents produce empty lists; the pipeline continues with partial data.

---

### Phase 2 -- Planning

The **PlannerAgent** handles flight and hotel selection deterministically, then delegates itinerary generation to the LLM:

**Flight selection**: Filters to affordable flights (<=40% of budget), sorts by (stops ascending, price ascending), picks the best. If no affordable options, picks from the top 5 overall.

**Hotel selection**: Calculates max per-night price from budget (40% of budget / nights), filters affordable hotels, sorts by (rating descending, price ascending). Respects `max_hotel_price` preference when set by the compromise agent.

**LLM itinerary generation**: Constructs a structured prompt containing trip parameters, pre-selected flight/hotel (marked as locked), top 15 attractions, and full weather forecast. Sends to Mistral 7B via Ollama's `/api/generate` endpoint with the full Pydantic JSON schema injected.

**JSON repair pipeline**: The raw LLM response goes through: strip markdown fences -> truncate trailing text -> remove `//` comments -> fix unquoted keys -> balance brackets -> remove trailing commas -> Pydantic validation. Retries up to 3 times with temperature bump (+0.1 per attempt) on parse failure.

**Rule-based fallback**: If the LLM times out or produces unparseable output after 3 retries, a deterministic fallback generates the itinerary: Day 1 arrival + 1 activity, middle days use configurable activity caps (`max_activities_per_day`, default 3), last day check-out + departure. Weather-aware: skips outdoor activities on rainy days (>50% precipitation).

**Cost calculation**: All costs (flights, hotel, activities, meal estimate at $30/day/person) are converted to the user's budget currency using Phase 1 exchange rates before summing. This matches the BudgetAgent validation formula.

---

### Phase 3 -- Validation

The **CritiqueOrchestrator** fans out the itinerary to 3 deterministic validators in parallel. No validator modifies the itinerary -- they only observe and report issues.

| Validator | What it checks | Severity logic |
|:----------|:---------------|:---------------|
| **CriticAgent** | Day count matches query dates, no time overlaps within days, activities within 06:00-23:00, no empty days, flight selected, hotel selected | max_severity >= 0.7 -> FAIL, >= 0.3 -> WARN, else PASS |
| **BudgetAgent** | Calculates total: flights + hotel\*nights + activities + meals ($30/day/person). Converts all currencies via rate_map from Phase 1. Computes budget_ratio = total/budget. | >120% over -> FAIL, 100-120% -> WARN, <100% -> PASS |
| **LogisticsAgent** | Outdoor activities during bad weather (>60% rain, storm, snow), extreme temperatures (>40C or <-5C), activity density >5/day, average density >4/day | >=3 high-severity violations -> FAIL, any -> WARN, else PASS |

All three validators are deterministic rule-based (no LLM). This is intentional: validators act as objective quality inspectors using deterministic math, while the Planner (LLM) is the creative agent that generates and revises plans.

---

### Phase 4 -- Resolution

The pipeline checks if consensus was reached. If not, it enters the resolution phase:

**No deadlock detected** (Routing Rule A): All validator critiques are formatted into a structured `critique_feedback` string and sent back to the PlannerAgent. The LLM sees exactly what went wrong ("PREVIOUS DRAFT FAILED VALIDATION: [BUDGET] CRITICAL: Over budget by 40%...") and generates a corrected draft. Phase 1 data is reused -- only the plan is re-shuffled.

**Deadlock detected** (Routing Rule B): The **DeadlockMonitor** checks the iteration history using three methods:

| Method | How it works |
|:-------|:-------------|
| **Constraint Oscillation** | Tracks each violation description across iterations as a boolean timeline. Detects True-False-True patterns where violations keep appearing and disappearing. |
| **Score Stagnation** | Checks last 2-3 consensus scores. If maximum improvement < 0.02, the system is stagnant. |
| **Conflict Graph Cycles** | Builds a NetworkX directed graph where edges represent cross-domain constraint violations. Uses `nx.simple_cycles()` to detect circular dependencies. |

When deadlock is confirmed, the **CompromiseAgent** selects the least-disruptive relaxation strategy. It tracks previously tried strategies across iterations, avoids repeating already-used strategies, and escalates when earlier approaches didn't work:

| Constraint | Strategy Priority (least to most disruptive) |
|:-----------|:----------------------------------------------|
| Budget | Downgrade hotel -> Drop expensive activity -> Relax budget |
| Time | Drop activity -> Shift dates |
| Preference | Substitute activity -> Drop activity |
| Availability | Substitute -> Shift dates |

For massive budget gaps (>3x over budget), the agent skips incremental strategies and goes straight to budget relaxation using the BudgetAgent's actual calculated total in the user's currency.

After compromise:
1. Consensus thresholds are dampened (e.g., RELAX_BUDGET -> budget severity \* 0.6)
2. The query is modified via `model_copy(update=...)` (e.g., increased budget, `max_hotel_price` set, `max_activities_per_day`, `broaden_search`, shifted dates)
3. Phase 1 re-runs with modified parameters (genuinely new API data)
4. Phase 2 re-runs with fresh data + critique context

The loop continues until consensus is reached or max iterations (5) are exhausted.

<br/>

## Consensus

The **ConsensusValidator** is initialized with the user's `TravelQuery` and derives per-constraint severity dampening factors:

| Query characteristic | Effect |
|:---------------------|:-------|
| `budget_flexible: true` in preferences | Budget violations dampened to 60% severity |
| 4+ interest categories provided | Preference mismatches dampened to 70% |
| Short trips (1-2 days) | Time constraint strictness increased to 120% |

**Scoring**: Each validator's verdict is scored (PASS=1.0, WARN=0.5, FAIL=0.0), weighted by confidence, and averaged. Blocking violations are identified by applying the dampening factors to violation severities.

**Consensus is reached when**:
- Weighted score >= threshold (default 0.8), AND
- No hard fail (any agent gave FAIL with confidence >= 0.7 AND that agent's dampened violations >= 0.7 severity)

**After compromise**, the validator's thresholds update dynamically:
- RELAX_BUDGET -> budget severity \* 0.6
- DOWNGRADE -> preference severity \* 0.7
- DROP_ACTIVITY -> time/preference severity \* 0.8
- SHIFT_DATES -> availability severity \* 0.7

This ensures the next consensus evaluation uses relaxed expectations matching the compromise.

<br/>

## Agent Roster

| # | Agent | Phase | LLM? | What it does |
|:-:|:------|:-----:|:----:|:-------------|
| 1 | **Orchestrator** | 1 | No | Geocodes once, shares context, dispatches all Phase 1 agents in parallel via `asyncio.gather` |
| 2 | **SkyScanAgent** | 1 | No | ICAO airport lookup, ADSB.lol live traffic route-candidate extraction, distance-based price/duration estimation fallback |
| 3 | **StayFinderAgent** | 1 | No | OSM Overpass hotel search within bounding box, star rating and amenity parsing |
| 4 | **PlacesAgent** | 1 | No | OpenTripMap radius search, category filtering, compromise-aware broadened search, deduplication by name |
| 5 | **PlannerAgent** | 2 | **Yes** | Structured prompt engineering, JSON repair pipeline, rule-based fallback, currency-aware cost calculation |
| 6 | **CriticAgent** | 3 | No | 6 logical consistency checks (day count, time overlaps, activity hours, empty days, selections) |
| 7 | **BudgetAgent** | 3 | No | Full cost breakdown with multi-currency conversion, tiered severity thresholds |
| 8 | **LogisticsAgent** | 3 | No | Weather conflict detection, extreme temperature checks, activity density analysis |
| 9 | **CompromiseAgent** | 4 | No | Minimum constraint relaxation with strategy escalation, budget-aware via BudgetAgent totals |

**Supporting components**: CritiqueOrchestrator (Phase 3 parallel fan-out), ConsensusValidator (query-conditioned scoring with dynamic threshold updates), DeadlockMonitor (3-method detection), Pipeline (routing rules and iteration orchestration).

<br/>

## Getting Started

### Prerequisites

- **Python 3.10+**
- **Ollama** with Mistral 7B model pulled locally
- **OpenTripMap API key** (free at [opentripmap.io](https://opentripmap.io))

### Installation

```bash
# Clone the repository
git clone https://github.com/KAshyapk07/NexusTravel.git
cd NexusTravel

# Install dependencies
pip install -r requirements.txt

# Pull the LLM model
ollama pull mistral
```

### Configuration

Create a `.env` file in the project root:

```env
OPENTRIPMAP_API_KEY=your_api_key_here
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=mistral
# Optional (default shown):
# ADSB_BASE_URL=https://api.adsb.lol
```

### Run

```bash
streamlit run app.py
```

<br/>

## Tech Stack

| Layer | Technology | Purpose |
|:------|:-----------|:--------|
| **Language** | Python 3.10+ | Async-first with type hints |
| **LLM** | Mistral 7B via Ollama | Local inference, structured JSON output |
| **Data Models** | Pydantic v2 | 20+ validated schemas across all phases |
| **Async HTTP** | aiohttp + tenacity + aiolimiter | Retry logic, per-API rate limiting |
| **Graph Analysis** | NetworkX | Conflict graph construction and cycle detection |
| **Frontend** | Streamlit | Real-time agent thought stream |
| **Maps** | Folium + Leaflet | Interactive maps with hotel/attraction markers |
| **Charts** | Plotly | Convergence plots, violation analysis |
| **Caching** | Custom disk cache | SHA-256 keyed, TTL-based expiry |
| **Config** | pydantic-settings | Environment variable management |

### External APIs (All Free)

| API | Data | Rate Limit |
|:----|:-----|:-----------|
| [ADSB.lol](https://api.adsb.lol/docs) | Live ADS-B traffic (used for flight candidate extraction) | 2 req/s |
| [OSM Overpass](https://overpass-api.de) | Hotel/accommodation data | 2 req/s |
| [OpenTripMap](https://opentripmap.io) | Points of interest | 5 req/s |
| [Open-Meteo](https://open-meteo.com) | Weather forecasts | 5 req/s |
| [Frankfurter](https://www.frankfurter.app) | Exchange rates | 5 req/s |
| [Nominatim](https://nominatim.openstreetmap.org) | Geocoding | 1 req/s |
| [Ollama](https://ollama.com) | Local LLM inference | Local |

<br/>

## Project Structure

```
NexusTravel/
├── app.py                          # Streamlit entry point
├── requirements.txt                # Pinned dependencies
├── .env                            # API keys & Ollama config
│
├── config/
│   └── settings.py                 # Pydantic BaseSettings singleton
│
└── nexustravel/
    ├── agents/
    │   ├── orchestrator.py         # Phase 1: Parallel data gathering
    │   ├── skyscan_agent.py        # Phase 1: Flights (ADSB.lol + fallback estimates)
    │   ├── stayfinder_agent.py     # Phase 1: Hotels (Overpass)
    │   ├── places_agent.py         # Phase 1: Attractions (OpenTripMap)
    │   ├── planner_agent.py        # Phase 2: LLM itinerary generation
    │   ├── critique_orchestrator.py# Phase 3: Validation fan-out
    │   ├── critic_agent.py         # Phase 3: Logic validation
    │   ├── budget_agent.py         # Phase 3: Cost validation
    │   ├── logistics_agent.py      # Phase 3: Weather/timing validation
    │   ├── consensus.py            # Phase 3-4: Query-conditioned consensus
    │   ├── deadlock_monitor.py     # Phase 4: 3-method deadlock detection
    │   ├── compromise_agent.py     # Phase 4: Constraint relaxation
    │   ├── pipeline.py             # Full pipeline with routing rules
    │   ├── base_agent.py           # Abstract base with thought emission
    │   └── thought_stream.py       # Thread-safe agent-to-UI messaging
    │
    ├── apis/
    │   ├── base_client.py          # Async HTTP: retry, rate limit, cache
    │   ├── adsb.py                 # Flight data (ADSB.lol v2 point API)
    │   ├── ollama_client.py        # LLM wrapper with JSON repair
    │   ├── nominatim.py            # Geocoding (30+ city corrections)
    │   ├── opensky.py              # Legacy/alternative flight API client
    │   ├── overpass.py             # Hotel data (OSM)
    │   ├── opentripmap.py          # Attraction data
    │   ├── open_meteo.py           # Weather forecasts
    │   └── frankfurter.py          # Currency exchange rates
    │
    ├── models/
    │   ├── enums.py                # 8 enum classes
    │   └── schemas.py              # 20+ Pydantic v2 models
    │
    └── ui/
        ├── styles.py               # Dark theme CSS
        ├── components.py           # Timeline, cards, thought stream
        └── map_builder.py          # Folium interactive maps
```

<br/>


</div>
