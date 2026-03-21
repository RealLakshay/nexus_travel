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

*Built for academic research. All APIs free. LLM runs locally.*

<br/>

[Getting Started](#-getting-started) &bull; [Architecture](#-architecture) &bull; [How It Works](#-how-it-works) &bull; [Agents](#-agent-roster) &bull; [Tech Stack](#-tech-stack)

---

</div>

<br/>

## The Problem

Traditional AI travel planners generate a single itinerary and call it done. When constraints conflict -- a tight budget clashing with premium hotel preferences, or outdoor activities scheduled during a rainstorm -- they silently produce a flawed plan with no mechanism to detect or resolve these issues.

## The Solution

**NexusTravel** uses a multi-agent system where specialized AI agents collaborate, critique, and negotiate to produce validated travel itineraries. When agents reach a deadlock (e.g., fixing the budget breaks the schedule, and fixing the schedule re-breaks the budget), a novel **deadlock detection and compromise resolution** system kicks in to find the minimum relaxation needed to converge on a valid plan.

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

### Deadlock Detection (Core Novelty)
- Constraint oscillation tracking (T-F-T patterns)
- Score stagnation detection (<0.02 improvement)
- Conflict graph cycle detection via NetworkX
- Activates automatically after 2+ failed iterations

</td>
<td width="50%">

### Compromise Resolution (Core Novelty)
- Minimum constraint relaxation strategy
- Priority-ordered compromise actions per constraint type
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
The **Orchestrator** geocodes the destination once, then dispatches 5 agents in parallel via `asyncio.gather`:

| Agent | API | Data |
|:------|:----|:-----|
| SkyScanAgent | OpenSky Network | Real flight departures/arrivals with distance-based price estimation |
| StayFinderAgent | OSM Overpass | Hotels, hostels, apartments with star ratings and amenities |
| PlacesAgent | OpenTripMap | Attractions filtered by user interest categories |
| Weather | Open-Meteo | Daily forecasts (temp, conditions, precipitation) |
| Currency | Frankfurter | Live exchange rates for multi-currency budgeting |

Graceful degradation: if any agent fails, the others continue with partial data.

### Phase 2 -- Planning
The **PlannerAgent** selects the optimal flight (fewest stops, within budget) and hotel (highest rated, affordable), then constructs a structured prompt for **Mistral 7B** via Ollama. The LLM generates a day-by-day itinerary with time slots, activities, and meals. Includes a JSON repair pipeline (strip markdown fences, balance brackets, fix trailing commas) and automatic temperature bumping on retry. Falls back to a deterministic rule-based planner if the LLM is unavailable.

### Phase 3 -- Validation
The **CritiqueOrchestrator** fans out the itinerary to 3 deterministic validators in parallel:

| Validator | Checks |
|:----------|:-------|
| **CriticAgent** | Day count, time overlaps, activity hours (06:00-23:00), empty days, flight/hotel selected |
| **BudgetAgent** | Total cost breakdown with currency conversion, tiered severity (>120% = FAIL) |
| **LogisticsAgent** | Outdoor activities in bad weather, extreme temperatures, activity density |

The **ConsensusValidator** evaluates results with query-conditioned severity dampening (e.g., `budget_flexible: true` dampens budget violations to 60%).

### Phase 4 -- Resolution (Core Novelty)

**No deadlock?** Critique feedback is formatted and sent back to the PlannerAgent for a re-draft. Same data, smarter plan.

**Deadlock detected?** The system deploys a 3-method detection approach:

1. **Constraint Oscillation** -- A violation appears, disappears, then reappears (T-F-T pattern)
2. **Score Stagnation** -- Consensus score improves by less than 0.02 across iterations
3. **Conflict Graph Cycles** -- NetworkX detects circular dependencies between agents

When deadlock is confirmed, the **CompromiseAgent** selects the least-disruptive relaxation strategy:

| Constraint | Strategy Priority (least to most disruptive) |
|:-----------|:----------------------------------------------|
| Budget | Downgrade hotel --> Drop expensive activity --> Relax budget |
| Time | Drop activity --> Shift dates |
| Preference | Substitute activity --> Drop activity |
| Availability | Substitute --> Shift dates |

Consensus thresholds are dynamically adjusted, the query is modified, and the pipeline re-fetches fresh API data before re-planning.

<br/>

## Agent Roster

| # | Agent | Phase | LLM? | Role |
|:-:|:------|:-----:|:----:|:-----|
| 1 | **Orchestrator** | 1 | No | Parallel data gathering coordinator |
| 2 | **SkyScanAgent** | 1 | No | Flight search with ICAO lookup and distance estimation |
| 3 | **StayFinderAgent** | 1 | No | Accommodation search via OpenStreetMap |
| 4 | **PlacesAgent** | 1 | No | Attraction discovery with category filtering |
| 5 | **PlannerAgent** | 2 | **Yes** | LLM-powered itinerary generation |
| 6 | **CriticAgent** | 3 | No | Logical consistency validation |
| 7 | **BudgetAgent** | 3 | No | Cost validation with currency conversion |
| 8 | **LogisticsAgent** | 3 | No | Weather and timing validation |
| 9 | **CompromiseAgent** | 4 | No | Minimum constraint relaxation |

Supporting components: **CritiqueOrchestrator** (Phase 3 fan-out), **ConsensusValidator** (query-conditioned scoring), **DeadlockMonitor** (3-method detection), **Pipeline** (routing rules orchestration).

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
| **Frontend** | Streamlit | Real-time thought stream, glassmorphism UI |
| **Maps** | Folium + Leaflet | Interactive maps with hotel/attraction markers |
| **Charts** | Plotly | Convergence plots, violation analysis |
| **Caching** | Custom disk cache | SHA-256 keyed, TTL-based expiry |
| **Config** | pydantic-settings | Environment variable management |

### External APIs (All Free)

| API | Data | Rate Limit |
|:----|:-----|:-----------|
| [OpenSky Network](https://opensky-network.org) | Live flight data | 1 req/s |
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
    │   ├── skyscan_agent.py        # Phase 1: Flights (OpenSky)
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
    │   ├── ollama_client.py        # LLM wrapper with JSON repair
    │   ├── nominatim.py            # Geocoding (30+ city corrections)
    │   ├── opensky.py              # Flight data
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
        ├── styles.py               # Glassmorphism dark theme CSS
        ├── components.py           # Timeline, cards, thought stream
        └── map_builder.py          # Folium interactive maps
```

<br/>

## Research Novelty

This project introduces **8 novel components** for multi-agent travel planning:

1. **Multi-Method Deadlock Detection** -- Combines constraint oscillation tracking, score stagnation analysis, and conflict graph cycle detection (via NetworkX) for robust deadlock identification
2. **Minimum Constraint Relaxation** -- Priority-ordered compromise strategies that find the least-disruptive modification to resolve deadlocks
3. **Query-Conditioned Consensus** -- Validation severity dynamically adjusted based on user preferences (e.g., flexible budget reduces budget violation severity)
4. **Dynamic Consensus Threshold Update** -- Consensus thresholds adjusted post-compromise to match relaxed constraints
5. **Dual Routing Architecture** -- Distinct feedback loops for standard iterations (critique -> re-draft) vs deadlock iterations (compromise -> re-fetch -> re-plan)
6. **Constraint Conflict Graphs** -- Directed graph modeling of inter-agent constraint dependencies with cycle detection
7. **Explainable Compromise** -- Generated rationale with conflict cycle descriptions for transparency
8. **Full Iteration Tracing** -- Per-iteration snapshots of plans, consensus scores, deadlock signals, and compromise actions

<br/>

## UI

The frontend features a premium dark theme (`#09090b`) with glassmorphism cards, a real-time ChatGPT-style execution trace showing agent thoughts as they happen, a vertical timeline itinerary display, interactive Folium maps, and a dedicated Run Metrics tab with convergence plots for research analysis.

<br/>

<div align="center">


</div>
