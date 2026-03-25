"""Evaluation query bank for NexusTravel research paper.

100 research-grade evaluation scenarios designed to systematically test:

Coverage Dimensions:
  - Geography: 6 continents, 60+ distinct city pairs, domestic + intercontinental
  - Budget: generous -> moderate -> tight -> impossible
  - Duration: 2-day micro-trip -> 14-day marathon
  - Group size: solo (1) -> pair (2) -> family (3-4) -> large group (5-6)
  - Currency: USD, EUR, INR, GBP, JPY, AUD, THB, CAD, SGD, CHF, NZD, ZAR
  - Preferences: single interest -> 6 interests, budget_flexible flag

Deadlock Provocation:
  - Budget deadlock: cost >> budget forces RELAX_BUDGET compromise
  - Stagnation deadlock: critique -> re-draft cycle without improvement
  - Oscillation deadlock: conflicting constraints that toggle on/off
  - Cycle deadlock: circular agent dependencies (budget <-> logistics <-> critic)

Distribution:
  - Easy:    20 scenarios (converge in 1-2 iterations, no deadlocks)
  - Medium:  30 scenarios (2-3 iterations, mild budget/scheduling pressure)
  - Hard:    30 scenarios (3-4 iterations, deadlocks probable)
  - Extreme: 20 scenarios (guaranteed deadlocks, max iterations)

Research Paper Metrics Tested:
  - Convergence rate, iteration count, consensus score trajectory
  - Routing Rule A vs B distribution
  - Per-validator verdict patterns (Critic, Budget, Logistics)
  - Deadlock detection method effectiveness (oscillation, stagnation, cycle)
  - Compromise strategy selection and escalation
  - Budget adherence, cost breakdown ratios
  - LLM vs rule-based fallback usage
  - Phase 1 data completeness (API success rates)
  - Consensus conditioning impact (dampening factor evolution)
"""

from __future__ import annotations

from datetime import date, timedelta
from dataclasses import dataclass, field
from typing import Any

from nexustravel.models.schemas import TravelQuery


@dataclass
class EvalScenario:
    """A single evaluation scenario with research metadata."""
    id: str
    name: str
    description: str
    query: TravelQuery
    difficulty: str                              # "easy", "medium", "hard", "extreme"
    focus: list[str] = field(default_factory=list)
    expected_deadlock: bool = False              # whether deadlock is likely
    expected_compromise: list[str] = field(default_factory=list)  # expected strategies
    tests_component: list[str] = field(default_factory=list)     # which system components this targets


# ── Helper to create dates relative to a base ────────────────────────
_BASE = date(2026, 5, 1)


def _d(offset: int) -> date:
    return _BASE + timedelta(days=offset)


# =====================================================================
#  EVALUATION SCENARIOS (100 total)
#  Layout: 20 Easy / 30 Medium / 30 Hard / 20 Extreme
# =====================================================================

SCENARIOS: list[EvalScenario] = [

    # ═══════════════════════════════════════════════════════════════════
    #  EASY (20) - Should converge in 1-2 iterations, no deadlocks
    #  Purpose: baseline convergence, verify system works on normal input
    # ═══════════════════════════════════════════════════════════════════

    EvalScenario(
        id="E01", name="Paris Weekend Getaway",
        description="Short European hop, generous budget, simple interests",
        query=TravelQuery(
            origin="London", destination="Paris",
            start_date=_d(0), end_date=_d(3),
            budget=800, currency="EUR", travelers=1,
            preferences={"interests": ["museums", "historic"]},
        ),
        difficulty="easy",
        focus=["short_trip", "europe", "solo"],
        tests_component=["planner", "critic", "budget"],
    ),
    EvalScenario(
        id="E02", name="NYC Culture Trip",
        description="Domestic US, pair travelers, 3 interests, comfortable budget",
        query=TravelQuery(
            origin="Chicago", destination="New York",
            start_date=_d(5), end_date=_d(10),
            budget=2500, currency="USD", travelers=2,
            preferences={"interests": ["museums", "food", "architecture"]},
        ),
        difficulty="easy",
        focus=["domestic", "pair", "multi_interest"],
        tests_component=["planner", "critic", "budget"],
    ),
    EvalScenario(
        id="E03", name="Tokyo Spring Visit",
        description="Asia short-haul, JPY currency, nature-focused",
        query=TravelQuery(
            origin="Seoul", destination="Tokyo",
            start_date=_d(0), end_date=_d(7),
            budget=300000, currency="JPY", travelers=2,
            preferences={"interests": ["nature", "food", "historic"]},
        ),
        difficulty="easy",
        focus=["asia", "jpy", "nature"],
        tests_component=["planner", "currency_conversion"],
    ),
    EvalScenario(
        id="E04", name="Sydney Beach Holiday",
        description="Domestic Australia, relaxed pace, 2 simple interests",
        query=TravelQuery(
            origin="Melbourne", destination="Sydney",
            start_date=_d(10), end_date=_d(15),
            budget=2000, currency="AUD", travelers=2,
            preferences={"interests": ["nature", "beaches"]},
        ),
        difficulty="easy",
        focus=["oceania", "domestic", "aud"],
        tests_component=["planner", "logistics"],
    ),
    EvalScenario(
        id="E05", name="Amsterdam Long Weekend",
        description="Short intra-Europe trip, generous solo budget",
        query=TravelQuery(
            origin="Brussels", destination="Amsterdam",
            start_date=_d(0), end_date=_d(4),
            budget=1200, currency="EUR", travelers=1,
            preferences={"interests": ["museums", "architecture"]},
        ),
        difficulty="easy",
        focus=["europe", "short_trip", "solo"],
        tests_component=["planner", "critic"],
    ),
    EvalScenario(
        id="E06", name="Kyoto Cultural Immersion",
        description="Japan domestic equivalent, generous JPY",
        query=TravelQuery(
            origin="Osaka", destination="Kyoto",
            start_date=_d(2), end_date=_d(6),
            budget=200000, currency="JPY", travelers=1,
            preferences={"interests": ["historic", "nature"]},
        ),
        difficulty="easy",
        focus=["asia", "jpy", "domestic_equiv"],
        tests_component=["planner", "places_agent"],
    ),
    EvalScenario(
        id="E07", name="Berlin Weekend Art Tour",
        description="Intra-Europe short trip, single art interest, generous budget",
        query=TravelQuery(
            origin="Prague", destination="Berlin",
            start_date=_d(3), end_date=_d(6),
            budget=900, currency="EUR", travelers=1,
            preferences={"interests": ["art", "museums"]},
        ),
        difficulty="easy",
        focus=["europe", "short_trip", "solo", "art_focus"],
        tests_component=["planner", "places_agent"],
    ),
    EvalScenario(
        id="E08", name="San Francisco Tech Tour",
        description="Domestic US, solo, generous budget, 2 interests",
        query=TravelQuery(
            origin="Seattle", destination="San Francisco",
            start_date=_d(0), end_date=_d(5),
            budget=2000, currency="USD", travelers=1,
            preferences={"interests": ["architecture", "food"]},
        ),
        difficulty="easy",
        focus=["domestic", "us_west", "solo"],
        tests_component=["planner", "critic"],
    ),
    EvalScenario(
        id="E09", name="Singapore Stopover",
        description="Short 3-day visit, generous budget, food focus",
        query=TravelQuery(
            origin="Kuala Lumpur", destination="Singapore",
            start_date=_d(5), end_date=_d(8),
            budget=1500, currency="SGD", travelers=2,
            preferences={"interests": ["food", "architecture"]},
        ),
        difficulty="easy",
        focus=["southeast_asia", "sgd", "short_trip"],
        tests_component=["planner", "currency_conversion"],
    ),
    EvalScenario(
        id="E10", name="Toronto Summer Break",
        description="Domestic Canada, pair, generous CAD budget",
        query=TravelQuery(
            origin="Montreal", destination="Toronto",
            start_date=_d(10), end_date=_d(15),
            budget=2500, currency="CAD", travelers=2,
            preferences={"interests": ["food", "museums"]},
        ),
        difficulty="easy",
        focus=["north_america", "cad", "domestic"],
        tests_component=["planner", "budget"],
    ),
    EvalScenario(
        id="E11", name="Vienna Classical Music",
        description="Short cultural trip, single niche interest, comfortable budget",
        query=TravelQuery(
            origin="Munich", destination="Vienna",
            start_date=_d(0), end_date=_d(4),
            budget=800, currency="EUR", travelers=1,
            preferences={"interests": ["museums", "music"]},
        ),
        difficulty="easy",
        focus=["europe", "niche_interest", "solo"],
        tests_component=["planner", "places_agent"],
    ),
    EvalScenario(
        id="E12", name="Bali Relaxation",
        description="Short-haul from Australia, generous AUD, beach focus",
        query=TravelQuery(
            origin="Perth", destination="Bali",
            start_date=_d(5), end_date=_d(10),
            budget=3000, currency="AUD", travelers=2,
            preferences={"interests": ["beaches", "nature"]},
        ),
        difficulty="easy",
        focus=["oceania_to_asia", "aud", "beach_focus"],
        tests_component=["planner", "logistics"],
    ),
    EvalScenario(
        id="E13", name="Hong Kong Shopping Trip",
        description="Weekend getaway, generous budget, urban focus",
        query=TravelQuery(
            origin="Taipei", destination="Hong Kong",
            start_date=_d(7), end_date=_d(11),
            budget=8000, currency="USD", travelers=2,
            preferences={"interests": ["food", "architecture"]},
        ),
        difficulty="easy",
        focus=["east_asia", "short_haul", "urban"],
        tests_component=["planner", "budget"],
    ),
    EvalScenario(
        id="E14", name="Edinburgh History Walk",
        description="Domestic UK, solo, comfortable GBP budget",
        query=TravelQuery(
            origin="London", destination="Edinburgh",
            start_date=_d(0), end_date=_d(5),
            budget=800, currency="GBP", travelers=1,
            preferences={"interests": ["historic", "nature"]},
        ),
        difficulty="easy",
        focus=["uk_domestic", "gbp", "solo"],
        tests_component=["planner", "logistics"],
    ),
    EvalScenario(
        id="E15", name="Athens Ancient Ruins",
        description="Short intra-Europe, generous EUR, history focus",
        query=TravelQuery(
            origin="Rome", destination="Athens",
            start_date=_d(3), end_date=_d(8),
            budget=1400, currency="EUR", travelers=2,
            preferences={"interests": ["historic", "architecture"]},
        ),
        difficulty="easy",
        focus=["mediterranean", "eur", "history_focus"],
        tests_component=["planner", "places_agent"],
    ),
    EvalScenario(
        id="E16", name="Hanoi Street Food Tour",
        description="Short-haul from Bangkok, solo, food-only interest",
        query=TravelQuery(
            origin="Bangkok", destination="Hanoi",
            start_date=_d(0), end_date=_d(5),
            budget=20000, currency="THB", travelers=1,
            preferences={"interests": ["food"]},
        ),
        difficulty="easy",
        focus=["southeast_asia", "thb", "single_interest"],
        tests_component=["planner", "places_agent"],
    ),
    EvalScenario(
        id="E17", name="Queenstown Adventure",
        description="Domestic NZ, generous NZD budget, nature focus",
        query=TravelQuery(
            origin="Auckland", destination="Queenstown",
            start_date=_d(5), end_date=_d(10),
            budget=3000, currency="NZD", travelers=2,
            preferences={"interests": ["nature", "sports"]},
        ),
        difficulty="easy",
        focus=["oceania", "nzd", "adventure"],
        tests_component=["planner", "logistics"],
    ),
    EvalScenario(
        id="E18", name="Bruges Day Trip Extended",
        description="Ultra-short 3-day trip, minimal planning needed",
        query=TravelQuery(
            origin="Paris", destination="Bruges",
            start_date=_d(0), end_date=_d(3),
            budget=600, currency="EUR", travelers=1,
            preferences={"interests": ["historic", "food"]},
        ),
        difficulty="easy",
        focus=["europe", "micro_trip", "solo"],
        tests_component=["planner", "critic"],
    ),
    EvalScenario(
        id="E19", name="Jaipur Heritage Tour",
        description="Domestic India, generous INR budget, heritage focus",
        query=TravelQuery(
            origin="Delhi", destination="Jaipur",
            start_date=_d(0), end_date=_d(4),
            budget=30000, currency="INR", travelers=2,
            preferences={"interests": ["historic", "architecture"]},
        ),
        difficulty="easy",
        focus=["india_domestic", "inr", "heritage"],
        tests_component=["planner", "places_agent"],
    ),
    EvalScenario(
        id="E20", name="Dubrovnik Coastal Getaway",
        description="Intra-Europe, generous EUR, beaches + history",
        query=TravelQuery(
            origin="Vienna", destination="Dubrovnik",
            start_date=_d(10), end_date=_d(15),
            budget=1500, currency="EUR", travelers=2,
            preferences={"interests": ["beaches", "historic"]},
        ),
        difficulty="easy",
        focus=["europe", "adriatic", "beach_history"],
        tests_component=["planner", "logistics"],
    ),

    # ═══════════════════════════════════════════════════════════════════
    #  MEDIUM (30) - May need 2-3 iterations, mild budget/scheduling pressure
    #  Purpose: test validation loop, critique-driven re-drafting
    # ═══════════════════════════════════════════════════════════════════

    EvalScenario(
        id="M01", name="Rome Historical Deep Dive",
        description="Week in Rome, pair travelers, 4 interests push activity density",
        query=TravelQuery(
            origin="Berlin", destination="Rome",
            start_date=_d(0), end_date=_d(7),
            budget=1500, currency="EUR", travelers=2,
            preferences={"interests": ["historic", "architecture", "museums", "food"]},
        ),
        difficulty="medium",
        focus=["europe", "multi_interest", "density_pressure"],
        tests_component=["planner", "critic", "logistics"],
    ),
    EvalScenario(
        id="M02", name="Bangkok on INR Budget",
        description="Cross-continent INR, 10-day stretch, currency conversion stress",
        query=TravelQuery(
            origin="Mumbai", destination="Bangkok",
            start_date=_d(0), end_date=_d(10),
            budget=50000, currency="INR", travelers=1,
            preferences={"interests": ["food", "historic", "nature"]},
        ),
        difficulty="medium",
        focus=["cross_continent", "inr", "long_trip", "currency_conversion"],
        tests_component=["budget_agent", "currency_conversion", "planner"],
    ),
    EvalScenario(
        id="M03", name="Barcelona Art & Beach",
        description="Mix of indoor/outdoor activities tests weather-aware scheduling",
        query=TravelQuery(
            origin="Amsterdam", destination="Barcelona",
            start_date=_d(3), end_date=_d(9),
            budget=1200, currency="EUR", travelers=1,
            preferences={"interests": ["art", "beaches", "architecture", "food"]},
        ),
        difficulty="medium",
        focus=["europe", "mixed_indoor_outdoor", "weather_sensitivity"],
        tests_component=["logistics", "planner"],
    ),
    EvalScenario(
        id="M04", name="Istanbul Crossroads",
        description="Cross-region destination, tests geocoding and data availability",
        query=TravelQuery(
            origin="Athens", destination="Istanbul",
            start_date=_d(7), end_date=_d(12),
            budget=1000, currency="EUR", travelers=2,
            preferences={"interests": ["historic", "food", "architecture"]},
        ),
        difficulty="medium",
        focus=["cross_region", "geocoding_edge", "cultural_diversity"],
        tests_component=["orchestrator", "nominatim", "planner"],
    ),
    EvalScenario(
        id="M05", name="Dubai Luxury Lite",
        description="Expensive destination on moderate GBP budget creates mild budget tension",
        query=TravelQuery(
            origin="London", destination="Dubai",
            start_date=_d(5), end_date=_d(9),
            budget=1500, currency="GBP", travelers=2,
            preferences={"interests": ["architecture", "food"]},
        ),
        difficulty="medium",
        focus=["middle_east", "gbp", "budget_pressure"],
        tests_component=["budget_agent", "planner"],
    ),
    EvalScenario(
        id="M06", name="Lisbon Week",
        description="Solo traveler, 4 interests, moderate budget tests preference satisfaction",
        query=TravelQuery(
            origin="Madrid", destination="Lisbon",
            start_date=_d(0), end_date=_d(7),
            budget=1100, currency="EUR", travelers=1,
            preferences={"interests": ["historic", "food", "nature", "art"]},
        ),
        difficulty="medium",
        focus=["iberia", "solo", "preference_coverage"],
        tests_component=["planner", "places_agent"],
    ),
    EvalScenario(
        id="M07", name="Cape Town Explorer",
        description="Africa destination - tests data sparsity (fewer OSM POIs)",
        query=TravelQuery(
            origin="London", destination="Cape Town",
            start_date=_d(0), end_date=_d(7),
            budget=2000, currency="GBP", travelers=2,
            preferences={"interests": ["nature", "historic"]},
        ),
        difficulty="medium",
        focus=["africa", "data_sparsity", "long_haul"],
        tests_component=["orchestrator", "places_agent", "overpass"],
    ),
    EvalScenario(
        id="M08", name="Mexico City Foodie",
        description="Latin America, food-heavy preference, tests category filtering",
        query=TravelQuery(
            origin="Houston", destination="Mexico City",
            start_date=_d(3), end_date=_d(8),
            budget=1500, currency="USD", travelers=2,
            preferences={"interests": ["food", "historic", "art"]},
        ),
        difficulty="medium",
        focus=["latin_america", "food_focus", "category_filtering"],
        tests_component=["places_agent", "planner"],
    ),
    EvalScenario(
        id="M09", name="Seoul K-Culture Week",
        description="Asia medium-haul, 3 interests, moderate JPY budget for pair",
        query=TravelQuery(
            origin="Tokyo", destination="Seoul",
            start_date=_d(0), end_date=_d(6),
            budget=250000, currency="JPY", travelers=2,
            preferences={"interests": ["food", "architecture", "art"]},
        ),
        difficulty="medium",
        focus=["east_asia", "jpy", "cultural"],
        tests_component=["planner", "budget_agent", "currency_conversion"],
    ),
    EvalScenario(
        id="M10", name="Cusco Inca Trail Prep",
        description="South America, nature-heavy, moderate budget, altitude destination",
        query=TravelQuery(
            origin="Lima", destination="Cusco",
            start_date=_d(5), end_date=_d(11),
            budget=1200, currency="USD", travelers=2,
            preferences={"interests": ["nature", "historic", "sports"]},
        ),
        difficulty="medium",
        focus=["south_america", "nature_heavy", "adventure"],
        tests_component=["planner", "logistics", "places_agent"],
    ),
    EvalScenario(
        id="M11", name="Marrakech Medina Tour",
        description="North Africa, EUR budget, culture + food, tests data availability",
        query=TravelQuery(
            origin="Madrid", destination="Marrakech",
            start_date=_d(3), end_date=_d(8),
            budget=900, currency="EUR", travelers=1,
            preferences={"interests": ["food", "historic", "architecture"]},
        ),
        difficulty="medium",
        focus=["africa", "eur", "cultural_diversity"],
        tests_component=["orchestrator", "places_agent"],
    ),
    EvalScenario(
        id="M12", name="Vancouver Nature Escape",
        description="Domestic North America, nature focus, pair on CAD",
        query=TravelQuery(
            origin="Calgary", destination="Vancouver",
            start_date=_d(10), end_date=_d(16),
            budget=2000, currency="CAD", travelers=2,
            preferences={"interests": ["nature", "food"]},
        ),
        difficulty="medium",
        focus=["north_america", "cad", "nature"],
        tests_component=["planner", "logistics"],
    ),
    EvalScenario(
        id="M13", name="Florence Renaissance Tour",
        description="Dense cultural city, 4 interests, moderate budget creates scheduling pressure",
        query=TravelQuery(
            origin="Zurich", destination="Florence",
            start_date=_d(0), end_date=_d(6),
            budget=1100, currency="EUR", travelers=2,
            preferences={"interests": ["art", "architecture", "food", "historic"]},
        ),
        difficulty="medium",
        focus=["europe", "dense_city", "multi_interest"],
        tests_component=["planner", "critic", "logistics"],
    ),
    EvalScenario(
        id="M14", name="Chiang Mai Wellness Retreat",
        description="Southeast Asia, THB budget, mix of nature and food",
        query=TravelQuery(
            origin="Bangkok", destination="Chiang Mai",
            start_date=_d(5), end_date=_d(12),
            budget=25000, currency="THB", travelers=1,
            preferences={"interests": ["nature", "food", "historic"]},
        ),
        difficulty="medium",
        focus=["southeast_asia", "thb", "wellness"],
        tests_component=["planner", "currency_conversion"],
    ),
    EvalScenario(
        id="M15", name="Santorini Honeymoon",
        description="Expensive Greek island, pair, moderate EUR budget",
        query=TravelQuery(
            origin="Athens", destination="Santorini",
            start_date=_d(0), end_date=_d(5),
            budget=1200, currency="EUR", travelers=2,
            preferences={"interests": ["beaches", "food", "nature"]},
        ),
        difficulty="medium",
        focus=["mediterranean", "island", "romantic"],
        tests_component=["planner", "budget_agent"],
    ),
    EvalScenario(
        id="M16", name="Prague Beer & History",
        description="Central Europe, solo, 3 interests, comfortable-but-not-lavish budget",
        query=TravelQuery(
            origin="Vienna", destination="Prague",
            start_date=_d(3), end_date=_d(8),
            budget=700, currency="EUR", travelers=1,
            preferences={"interests": ["historic", "food", "architecture"]},
        ),
        difficulty="medium",
        focus=["central_europe", "solo", "moderate_budget"],
        tests_component=["planner", "critic"],
    ),
    EvalScenario(
        id="M17", name="Petra & Amman Explorer",
        description="Middle East, tests data sparsity for Jordan, pair on USD",
        query=TravelQuery(
            origin="Istanbul", destination="Amman",
            start_date=_d(0), end_date=_d(6),
            budget=1800, currency="USD", travelers=2,
            preferences={"interests": ["historic", "nature"]},
        ),
        difficulty="medium",
        focus=["middle_east", "data_sparsity", "archaeological"],
        tests_component=["orchestrator", "places_agent"],
    ),
    EvalScenario(
        id="M18", name="Havana Cultural Discovery",
        description="Caribbean, tests limited data coverage, moderate USD budget",
        query=TravelQuery(
            origin="Miami", destination="Havana",
            start_date=_d(5), end_date=_d(10),
            budget=1200, currency="USD", travelers=1,
            preferences={"interests": ["historic", "food", "art"]},
        ),
        difficulty="medium",
        focus=["caribbean", "data_sparsity", "cultural"],
        tests_component=["orchestrator", "planner"],
    ),
    EvalScenario(
        id="M19", name="Lake Como Italian Escape",
        description="Italy domestic, pair, nature + food, EUR moderate budget",
        query=TravelQuery(
            origin="Milan", destination="Como",
            start_date=_d(7), end_date=_d(11),
            budget=900, currency="EUR", travelers=2,
            preferences={"interests": ["nature", "food"]},
        ),
        difficulty="medium",
        focus=["europe", "domestic", "lakeside"],
        tests_component=["planner", "logistics"],
    ),
    EvalScenario(
        id="M20", name="Taipei Night Market Tour",
        description="East Asia, solo, food-heavy, moderate USD budget",
        query=TravelQuery(
            origin="Hong Kong", destination="Taipei",
            start_date=_d(0), end_date=_d(5),
            budget=1000, currency="USD", travelers=1,
            preferences={"interests": ["food", "nature", "historic"]},
        ),
        difficulty="medium",
        focus=["east_asia", "food_focus", "night_culture"],
        tests_component=["planner", "places_agent"],
    ),
    EvalScenario(
        id="M21", name="Family Pair London Museums",
        description="Pair trip to London, 4 interests, moderate GBP budget",
        query=TravelQuery(
            origin="Dublin", destination="London",
            start_date=_d(0), end_date=_d(6),
            budget=1200, currency="GBP", travelers=2,
            preferences={"interests": ["museums", "historic", "food", "architecture"]},
        ),
        difficulty="medium",
        focus=["uk", "gbp", "multi_interest"],
        tests_component=["planner", "critic", "budget_agent"],
    ),
    EvalScenario(
        id="M22", name="Krakow on a Dime",
        description="Budget-conscious solo trip, moderate EUR for cheap destination",
        query=TravelQuery(
            origin="Berlin", destination="Krakow",
            start_date=_d(3), end_date=_d(7),
            budget=400, currency="EUR", travelers=1,
            preferences={"interests": ["historic", "food"]},
        ),
        difficulty="medium",
        focus=["eastern_europe", "budget_conscious", "solo"],
        tests_component=["planner", "budget_agent"],
    ),
    EvalScenario(
        id="M23", name="Colombo Sri Lanka",
        description="South Asia, INR budget, cultural + beach interests",
        query=TravelQuery(
            origin="Chennai", destination="Colombo",
            start_date=_d(5), end_date=_d(11),
            budget=40000, currency="INR", travelers=1,
            preferences={"interests": ["historic", "beaches", "nature"]},
        ),
        difficulty="medium",
        focus=["south_asia", "inr", "island_nation"],
        tests_component=["planner", "currency_conversion"],
    ),
    EvalScenario(
        id="M24", name="Copenhagen Design Week",
        description="Scandinavian city, architecture focus, moderate EUR",
        query=TravelQuery(
            origin="Hamburg", destination="Copenhagen",
            start_date=_d(0), end_date=_d(5),
            budget=1000, currency="EUR", travelers=2,
            preferences={"interests": ["architecture", "food", "art"]},
        ),
        difficulty="medium",
        focus=["scandinavia", "design", "moderate_budget"],
        tests_component=["planner", "places_agent"],
    ),
    EvalScenario(
        id="M25", name="Family of 3 to Bali",
        description="Small family, AUD budget, 3 interests, moderate per-person",
        query=TravelQuery(
            origin="Sydney", destination="Bali",
            start_date=_d(0), end_date=_d(7),
            budget=4500, currency="AUD", travelers=3,
            preferences={"interests": ["beaches", "nature", "food"]},
        ),
        difficulty="medium",
        focus=["oceania_to_asia", "family", "aud"],
        tests_component=["budget_agent", "planner"],
    ),
    EvalScenario(
        id="M26", name="Oslo Fjords & Museums",
        description="Expensive Scandinavian city, moderate EUR, pair",
        query=TravelQuery(
            origin="Stockholm", destination="Oslo",
            start_date=_d(7), end_date=_d(12),
            budget=1100, currency="EUR", travelers=2,
            preferences={"interests": ["nature", "museums"]},
        ),
        difficulty="medium",
        focus=["scandinavia", "expensive_city", "nature"],
        tests_component=["budget_agent", "planner"],
    ),
    EvalScenario(
        id="M27", name="Phoenix Desert Escape",
        description="Domestic US, hot weather tests logistics agent scheduling",
        query=TravelQuery(
            origin="Los Angeles", destination="Phoenix",
            start_date=_d(60), end_date=_d(65),  # July - very hot
            budget=1500, currency="USD", travelers=2,
            preferences={"interests": ["nature", "sports"]},
        ),
        difficulty="medium",
        focus=["us_domestic", "hot_weather", "scheduling"],
        tests_component=["logistics", "planner"],
    ),
    EvalScenario(
        id="M28", name="Budapest Thermal Baths",
        description="Central Europe, wellness + history, moderate EUR pair budget",
        query=TravelQuery(
            origin="Vienna", destination="Budapest",
            start_date=_d(0), end_date=_d(5),
            budget=800, currency="EUR", travelers=2,
            preferences={"interests": ["historic", "food", "nature"]},
        ),
        difficulty="medium",
        focus=["central_europe", "wellness", "moderate_budget"],
        tests_component=["planner", "critic"],
    ),
    EvalScenario(
        id="M29", name="Phuket Beach Week",
        description="Southeast Asia beach destination, THB budget, pair",
        query=TravelQuery(
            origin="Singapore", destination="Phuket",
            start_date=_d(3), end_date=_d(10),
            budget=30000, currency="THB", travelers=2,
            preferences={"interests": ["beaches", "food", "nature"]},
        ),
        difficulty="medium",
        focus=["southeast_asia", "thb", "beach_focus"],
        tests_component=["planner", "logistics"],
    ),
    EvalScenario(
        id="M30", name="Reykjavik Northern Lights",
        description="Expensive small-country destination, GBP moderate, nature focus",
        query=TravelQuery(
            origin="London", destination="Reykjavik",
            start_date=_d(0), end_date=_d(5),
            budget=1300, currency="GBP", travelers=2,
            preferences={"interests": ["nature"]},
        ),
        difficulty="medium",
        focus=["nordic", "expensive_destination", "nature_only"],
        tests_component=["budget_agent", "planner"],
    ),

    # ═══════════════════════════════════════════════════════════════════
    #  HARD (30) - Likely 3-4 iterations, budget deadlocks probable
    #  Purpose: test deadlock detection, routing rules, compromise
    # ═══════════════════════════════════════════════════════════════════

    EvalScenario(
        id="H01", name="Bangalore to London (Tight INR)",
        description="Intercontinental on ~$950 USD equiv. Flight alone may exceed budget. "
                    "Forces budget deadlock -> DOWNGRADE/RELAX_BUDGET compromise.",
        query=TravelQuery(
            origin="Bangalore", destination="London",
            start_date=_d(0), end_date=_d(7),
            budget=80000, currency="INR", travelers=1,
            preferences={"interests": ["museums", "historic"]},
        ),
        difficulty="hard",
        expected_deadlock=True,
        expected_compromise=["downgrade", "relax_budget"],
        focus=["cross_continent", "inr", "budget_deadlock"],
        tests_component=["deadlock_monitor", "compromise_agent", "budget_agent"],
    ),
    EvalScenario(
        id="H02", name="Backpacker Buenos Aires",
        description="10-day long-haul on $1200 USD. Hotel + flight squeeze budget. "
                    "Tests stagnation detection.",
        query=TravelQuery(
            origin="New York", destination="Buenos Aires",
            start_date=_d(0), end_date=_d(10),
            budget=1200, currency="USD", travelers=1,
            preferences={"interests": ["nature", "food", "historic"]},
        ),
        difficulty="hard",
        expected_deadlock=True,
        expected_compromise=["downgrade", "drop_activity"],
        focus=["south_america", "long_haul", "stagnation_likely"],
        tests_component=["deadlock_monitor", "compromise_agent", "planner"],
    ),
    EvalScenario(
        id="H03", name="Family Tokyo Trip",
        description="4 travelers multiplies all costs by 4x. Budget per person = $1250. "
                    "Forces multi-constraint tension.",
        query=TravelQuery(
            origin="San Francisco", destination="Tokyo",
            start_date=_d(0), end_date=_d(7),
            budget=5000, currency="USD", travelers=4,
            preferences={"interests": ["nature", "food", "museums"]},
        ),
        difficulty="hard",
        expected_deadlock=True,
        expected_compromise=["drop_activity", "relax_budget"],
        focus=["transpacific", "family", "per_person_squeeze"],
        tests_component=["deadlock_monitor", "compromise_agent", "budget_agent", "critic"],
    ),
    EvalScenario(
        id="H04", name="Marrakech Dense Adventure",
        description="5 interest categories for pair on EUR 900. Dense scheduling + "
                    "budget tension creates circular conflict.",
        query=TravelQuery(
            origin="Paris", destination="Marrakech",
            start_date=_d(2), end_date=_d(8),
            budget=900, currency="EUR", travelers=2,
            preferences={"interests": ["historic", "food", "nature", "architecture", "art"]},
        ),
        difficulty="hard",
        expected_deadlock=True,
        expected_compromise=["drop_activity", "substitute"],
        focus=["africa", "many_interests", "cycle_deadlock_likely"],
        tests_component=["deadlock_monitor", "consensus", "compromise_agent"],
    ),
    EvalScenario(
        id="H05", name="Singapore 3-Day Sprint",
        description="Very short trip with 3 interests. Short-trip time-strictness "
                    "plus dense scheduling creates oscillation risk.",
        query=TravelQuery(
            origin="Bangkok", destination="Singapore",
            start_date=_d(0), end_date=_d(3),
            budget=800, currency="USD", travelers=2,
            preferences={"interests": ["food", "architecture", "nature"]},
        ),
        difficulty="hard",
        expected_deadlock=True,
        expected_compromise=["drop_activity"],
        focus=["southeast_asia", "micro_trip", "oscillation_risk"],
        tests_component=["deadlock_monitor", "critic", "consensus"],
    ),
    EvalScenario(
        id="H06", name="Nairobi Safari Budget",
        description="Africa long-haul from UK, pair on GBP 1000. Data sparsity + budget pressure.",
        query=TravelQuery(
            origin="London", destination="Nairobi",
            start_date=_d(0), end_date=_d(6),
            budget=1000, currency="GBP", travelers=2,
            preferences={"interests": ["nature", "historic"]},
        ),
        difficulty="hard",
        expected_deadlock=True,
        expected_compromise=["relax_budget"],
        focus=["africa", "data_sparsity", "budget_deadlock"],
        tests_component=["deadlock_monitor", "compromise_agent", "orchestrator"],
    ),
    EvalScenario(
        id="H07", name="Bangkok Monsoon Week",
        description="10-day trip in monsoon season. Outdoor activities trigger logistics violations "
                    "that oscillate as planner swaps indoor/outdoor.",
        query=TravelQuery(
            origin="Delhi", destination="Bangkok",
            start_date=_d(60), end_date=_d(70),  # July - monsoon
            budget=40000, currency="INR", travelers=1,
            preferences={"interests": ["nature", "food", "sightseeing"]},
        ),
        difficulty="hard",
        expected_deadlock=True,
        expected_compromise=["substitute", "drop_activity"],
        focus=["weather_deadlock", "oscillation_likely", "outdoor_rain_conflict"],
        tests_component=["deadlock_monitor", "logistics", "compromise_agent"],
    ),
    EvalScenario(
        id="H08", name="Rio Carnival Budget",
        description="Pair on tight budget with many outdoor interests. "
                    "Budget + weather + density triple constraint.",
        query=TravelQuery(
            origin="Miami", destination="Rio de Janeiro",
            start_date=_d(0), end_date=_d(7),
            budget=1500, currency="USD", travelers=2,
            preferences={"interests": ["nature", "food", "beaches", "historic"]},
        ),
        difficulty="hard",
        expected_deadlock=True,
        expected_compromise=["downgrade", "drop_activity"],
        focus=["south_america", "triple_constraint", "budget_weather_density"],
        tests_component=["deadlock_monitor", "budget_agent", "logistics", "critic"],
    ),
    EvalScenario(
        id="H09", name="Trio to Hawaii",
        description="3 travelers, moderate USD but expensive island destination. "
                    "Per-person squeeze with 4 interests creates iteration pressure.",
        query=TravelQuery(
            origin="Los Angeles", destination="Honolulu",
            start_date=_d(0), end_date=_d(7),
            budget=4000, currency="USD", travelers=3,
            preferences={"interests": ["beaches", "nature", "food", "sports"]},
        ),
        difficulty="hard",
        expected_deadlock=True,
        expected_compromise=["drop_activity", "downgrade"],
        focus=["pacific", "island", "trio", "per_person_squeeze"],
        tests_component=["deadlock_monitor", "budget_agent", "planner"],
    ),
    EvalScenario(
        id="H10", name="Dubai Group Shopping",
        description="4 travelers to expensive Dubai on moderate EUR budget. "
                    "Hotels and activities drain budget fast.",
        query=TravelQuery(
            origin="Frankfurt", destination="Dubai",
            start_date=_d(5), end_date=_d(10),
            budget=3000, currency="EUR", travelers=4,
            preferences={"interests": ["architecture", "food"]},
        ),
        difficulty="hard",
        expected_deadlock=True,
        expected_compromise=["downgrade", "relax_budget"],
        focus=["middle_east", "group", "expensive_destination"],
        tests_component=["deadlock_monitor", "budget_agent", "compromise_agent"],
    ),
    EvalScenario(
        id="H11", name="Solo Patagonia Trek",
        description="Remote destination, 9-day nature trip, tight USD budget. "
                    "Data sparsity + budget pressure.",
        query=TravelQuery(
            origin="Buenos Aires", destination="El Calafate",
            start_date=_d(0), end_date=_d(9),
            budget=1000, currency="USD", travelers=1,
            preferences={"interests": ["nature", "sports"]},
        ),
        difficulty="hard",
        expected_deadlock=True,
        expected_compromise=["relax_budget"],
        focus=["south_america", "remote", "data_sparsity", "nature_heavy"],
        tests_component=["deadlock_monitor", "places_agent", "orchestrator"],
    ),
    EvalScenario(
        id="H12", name="Pair to Maldives Budget",
        description="Luxury island destination on tight budget. "
                    "Hotels alone may exceed entire budget.",
        query=TravelQuery(
            origin="Colombo", destination="Male",
            start_date=_d(3), end_date=_d(8),
            budget=1500, currency="USD", travelers=2,
            preferences={"interests": ["beaches", "nature"]},
        ),
        difficulty="hard",
        expected_deadlock=True,
        expected_compromise=["downgrade", "relax_budget"],
        focus=["island", "luxury_destination", "hotel_squeeze"],
        tests_component=["deadlock_monitor", "budget_agent", "compromise_agent"],
    ),
    EvalScenario(
        id="H13", name="Family of 4 Madrid Week",
        description="4 travelers, EUR 2000 total, week in Madrid. ~EUR 70/person/day is tight.",
        query=TravelQuery(
            origin="London", destination="Madrid",
            start_date=_d(0), end_date=_d(7),
            budget=2000, currency="EUR", travelers=4,
            preferences={"interests": ["food", "historic", "art"]},
        ),
        difficulty="hard",
        expected_deadlock=True,
        expected_compromise=["downgrade", "drop_activity"],
        focus=["europe", "family", "per_person_tight"],
        tests_component=["deadlock_monitor", "budget_agent", "planner"],
    ),
    EvalScenario(
        id="H14", name="Solo Nepal Trek",
        description="Remote Himalayan destination on INR budget, nature-only. "
                    "Tests data sparsity for Kathmandu + budget constraint.",
        query=TravelQuery(
            origin="Delhi", destination="Kathmandu",
            start_date=_d(0), end_date=_d(8),
            budget=25000, currency="INR", travelers=1,
            preferences={"interests": ["nature", "historic"]},
        ),
        difficulty="hard",
        expected_deadlock=True,
        expected_compromise=["relax_budget"],
        focus=["south_asia", "remote", "inr", "trekking"],
        tests_component=["deadlock_monitor", "places_agent", "budget_agent"],
    ),
    EvalScenario(
        id="H15", name="Pair Swiss Alps Week",
        description="Switzerland is Europe's most expensive. CHF 1500 for 2 = tight.",
        query=TravelQuery(
            origin="Paris", destination="Interlaken",
            start_date=_d(0), end_date=_d(7),
            budget=1500, currency="CHF", travelers=2,
            preferences={"interests": ["nature", "sports"]},
        ),
        difficulty="hard",
        expected_deadlock=True,
        expected_compromise=["downgrade", "relax_budget"],
        focus=["europe", "most_expensive", "chf", "alps"],
        tests_component=["deadlock_monitor", "budget_agent", "compromise_agent"],
    ),
    EvalScenario(
        id="H16", name="3-Day Hong Kong Dense",
        description="3-day micro-trip, 4 interests, pair. Time-strictness amplified "
                    "for <=2-day effective sightseeing + dense scheduling.",
        query=TravelQuery(
            origin="Tokyo", destination="Hong Kong",
            start_date=_d(0), end_date=_d(3),
            budget=1500, currency="USD", travelers=2,
            preferences={"interests": ["food", "architecture", "historic", "art"]},
        ),
        difficulty="hard",
        expected_deadlock=True,
        expected_compromise=["drop_activity"],
        focus=["east_asia", "micro_trip", "density_pressure", "time_strictness"],
        tests_component=["deadlock_monitor", "critic", "consensus"],
    ),
    EvalScenario(
        id="H17", name="Morocco Family Tour",
        description="Family of 3 on EUR budget to Morocco. Mix of budget + data sparsity.",
        query=TravelQuery(
            origin="Barcelona", destination="Fez",
            start_date=_d(5), end_date=_d(11),
            budget=1800, currency="EUR", travelers=3,
            preferences={"interests": ["historic", "food", "nature"]},
        ),
        difficulty="hard",
        expected_deadlock=True,
        expected_compromise=["downgrade"],
        focus=["africa", "family", "data_sparsity", "cross_region"],
        tests_component=["deadlock_monitor", "orchestrator", "budget_agent"],
    ),
    EvalScenario(
        id="H18", name="LA to Cancun Spring Break",
        description="3 travelers, moderate USD, beach + party interests. "
                    "Budget squeeze with 3 travelers.",
        query=TravelQuery(
            origin="Los Angeles", destination="Cancun",
            start_date=_d(0), end_date=_d(7),
            budget=2500, currency="USD", travelers=3,
            preferences={"interests": ["beaches", "food", "nature"]},
        ),
        difficulty="hard",
        expected_deadlock=True,
        expected_compromise=["downgrade"],
        focus=["americas", "beach", "trio", "spring_break"],
        tests_component=["deadlock_monitor", "budget_agent", "planner"],
    ),
    EvalScenario(
        id="H19", name="Pair Iceland Ring Road",
        description="8-day Iceland trip, GBP 1200 for pair. Expensive destination, "
                    "nature-only creates outdoor-weather conflict.",
        query=TravelQuery(
            origin="London", destination="Reykjavik",
            start_date=_d(0), end_date=_d(8),
            budget=1200, currency="GBP", travelers=2,
            preferences={"interests": ["nature"]},
        ),
        difficulty="hard",
        expected_deadlock=True,
        expected_compromise=["relax_budget"],
        focus=["nordic", "expensive", "nature_only", "weather_risk"],
        tests_component=["deadlock_monitor", "budget_agent", "logistics"],
    ),
    EvalScenario(
        id="H20", name="Delhi to Sydney on INR",
        description="Long-haul intercontinental, INR 120k (~$1440). "
                    "Flight to Australia is most of the budget.",
        query=TravelQuery(
            origin="Delhi", destination="Sydney",
            start_date=_d(0), end_date=_d(7),
            budget=120000, currency="INR", travelers=1,
            preferences={"interests": ["nature", "food"]},
        ),
        difficulty="hard",
        expected_deadlock=True,
        expected_compromise=["relax_budget", "downgrade"],
        focus=["cross_continent", "inr", "long_haul", "flight_dominant"],
        tests_component=["deadlock_monitor", "budget_agent", "compromise_agent"],
    ),
    EvalScenario(
        id="H21", name="Trio European Christmas Markets",
        description="3 travelers, 5 interests, December trip. Cold weather + dense scheduling.",
        query=TravelQuery(
            origin="London", destination="Vienna",
            start_date=_d(200), end_date=_d(207),  # ~Nov/Dec
            budget=2500, currency="EUR", travelers=3,
            preferences={"interests": ["food", "historic", "architecture", "art", "museums"]},
        ),
        difficulty="hard",
        expected_deadlock=True,
        expected_compromise=["drop_activity", "substitute"],
        focus=["europe", "winter", "trio", "many_interests"],
        tests_component=["deadlock_monitor", "logistics", "critic"],
    ),
    EvalScenario(
        id="H22", name="Johannesburg Budget Pair",
        description="South Africa, GBP 1200 pair, long-haul with data sparsity. "
                    "Tests compromise when few alternatives exist.",
        query=TravelQuery(
            origin="London", destination="Johannesburg",
            start_date=_d(0), end_date=_d(7),
            budget=1200, currency="GBP", travelers=2,
            preferences={"interests": ["nature", "historic"]},
        ),
        difficulty="hard",
        expected_deadlock=True,
        expected_compromise=["relax_budget"],
        focus=["africa", "long_haul", "data_sparsity"],
        tests_component=["deadlock_monitor", "compromise_agent", "orchestrator"],
    ),
    EvalScenario(
        id="H23", name="Pair to Vancouver 10-Day",
        description="Long trip, 4 interests, moderate CAD. Duration increases hotel costs.",
        query=TravelQuery(
            origin="Toronto", destination="Vancouver",
            start_date=_d(0), end_date=_d(10),
            budget=2500, currency="CAD", travelers=2,
            preferences={"interests": ["nature", "food", "art", "sports"]},
        ),
        difficulty="hard",
        expected_deadlock=True,
        expected_compromise=["downgrade", "drop_activity"],
        focus=["north_america", "long_trip", "cad", "multi_interest"],
        tests_component=["deadlock_monitor", "budget_agent", "planner"],
    ),
    EvalScenario(
        id="H24", name="Athens Dense Cultural",
        description="Pair, 5 interests in 5 days, EUR 800. Dense scheduling "
                    "creates critic-logistics conflict cycle.",
        query=TravelQuery(
            origin="Rome", destination="Athens",
            start_date=_d(3), end_date=_d(8),
            budget=800, currency="EUR", travelers=2,
            preferences={"interests": ["historic", "food", "museums", "architecture", "nature"]},
        ),
        difficulty="hard",
        expected_deadlock=True,
        expected_compromise=["drop_activity"],
        focus=["mediterranean", "many_interests", "cycle_deadlock"],
        tests_component=["deadlock_monitor", "critic", "logistics", "consensus"],
    ),
    EvalScenario(
        id="H25", name="Trio Lima Food Tour",
        description="3 travelers, food + culture heavy, USD 2000 tight for South America.",
        query=TravelQuery(
            origin="Miami", destination="Lima",
            start_date=_d(5), end_date=_d(11),
            budget=2000, currency="USD", travelers=3,
            preferences={"interests": ["food", "historic", "nature"]},
        ),
        difficulty="hard",
        expected_deadlock=True,
        expected_compromise=["downgrade"],
        focus=["south_america", "trio", "food_focus"],
        tests_component=["deadlock_monitor", "budget_agent", "planner"],
    ),
    EvalScenario(
        id="H26", name="Solo 10-Day India Golden Triangle",
        description="Long domestic trip, INR 25000 for 10 days. Budget very thin per day.",
        query=TravelQuery(
            origin="Mumbai", destination="Delhi",
            start_date=_d(0), end_date=_d(10),
            budget=25000, currency="INR", travelers=1,
            preferences={"interests": ["historic", "food", "architecture"]},
        ),
        difficulty="hard",
        expected_deadlock=True,
        expected_compromise=["downgrade"],
        focus=["india", "inr", "long_trip", "thin_daily_budget"],
        tests_component=["deadlock_monitor", "budget_agent", "planner"],
    ),
    EvalScenario(
        id="H27", name="Pair Lisbon 10-Day Cultural",
        description="Long trip, 4 interests, EUR 1500 for 2 people. ~EUR 75/person/day.",
        query=TravelQuery(
            origin="Paris", destination="Lisbon",
            start_date=_d(0), end_date=_d(10),
            budget=1500, currency="EUR", travelers=2,
            preferences={"interests": ["food", "historic", "art", "architecture"]},
        ),
        difficulty="hard",
        expected_deadlock=True,
        expected_compromise=["drop_activity", "downgrade"],
        focus=["europe", "long_trip", "per_person_tight"],
        tests_component=["deadlock_monitor", "budget_agent", "critic"],
    ),
    EvalScenario(
        id="H28", name="Family Bangkok Week",
        description="4 travelers on THB 40000 total. ~THB 1430/person/day for Bangkok.",
        query=TravelQuery(
            origin="Hong Kong", destination="Bangkok",
            start_date=_d(0), end_date=_d(7),
            budget=40000, currency="THB", travelers=4,
            preferences={"interests": ["food", "historic", "nature"]},
        ),
        difficulty="hard",
        expected_deadlock=True,
        expected_compromise=["downgrade", "relax_budget"],
        focus=["southeast_asia", "family", "thb", "per_person_squeeze"],
        tests_component=["deadlock_monitor", "budget_agent", "compromise_agent"],
    ),
    EvalScenario(
        id="H29", name="Solo Moscow Winter",
        description="Cold-weather destination with outdoor interests. "
                    "Logistics conflicts with nature activities in winter.",
        query=TravelQuery(
            origin="Helsinki", destination="Moscow",
            start_date=_d(200), end_date=_d(206),  # ~Nov/Dec winter
            budget=800, currency="EUR", travelers=1,
            preferences={"interests": ["historic", "nature", "architecture"]},
        ),
        difficulty="hard",
        expected_deadlock=True,
        expected_compromise=["substitute"],
        focus=["russia", "winter", "weather_conflict", "outdoor_indoor_tension"],
        tests_component=["deadlock_monitor", "logistics", "planner"],
    ),
    EvalScenario(
        id="H30", name="Pair to Kyoto Golden Week",
        description="Popular travel period, JPY 200k for pair, 7 days. "
                    "Moderate squeeze with 4 interests.",
        query=TravelQuery(
            origin="Shanghai", destination="Kyoto",
            start_date=_d(0), end_date=_d(7),
            budget=200000, currency="JPY", travelers=2,
            preferences={"interests": ["historic", "nature", "food", "art"]},
        ),
        difficulty="hard",
        expected_deadlock=True,
        expected_compromise=["drop_activity"],
        focus=["east_asia", "jpy", "multi_interest", "peak_season"],
        tests_component=["deadlock_monitor", "planner", "critic"],
    ),

    # ═══════════════════════════════════════════════════════════════════
    #  EXTREME (20) - Guaranteed deadlocks, max iterations likely
    #  Purpose: stress-test all novelty components, measure graceful degradation
    # ═══════════════════════════════════════════════════════════════════

    EvalScenario(
        id="X01", name="Impossible Budget Delhi-London",
        description="INR 20,000 (~$240 USD) for London trip. Flight alone costs 5-10x budget. "
                    "GUARANTEED budget deadlock. Tests full escalation chain.",
        query=TravelQuery(
            origin="Delhi", destination="London",
            start_date=_d(0), end_date=_d(5),
            budget=20000, currency="INR", travelers=1,
            preferences={"interests": ["museums"]},
        ),
        difficulty="extreme",
        expected_deadlock=True,
        expected_compromise=["relax_budget"],
        focus=["impossible_budget", "deadlock_guaranteed", "full_escalation"],
        tests_component=["deadlock_monitor", "compromise_agent", "consensus"],
    ),
    EvalScenario(
        id="X02", name="Large Group Bali",
        description="6 travelers, AUD 3000 total = AUD 500/person for 7 days intercontinental. "
                    "Tests group cost multiplication deadlock.",
        query=TravelQuery(
            origin="Sydney", destination="Bali",
            start_date=_d(0), end_date=_d(7),
            budget=3000, currency="AUD", travelers=6,
            preferences={"interests": ["beaches", "nature", "food"]},
        ),
        difficulty="extreme",
        expected_deadlock=True,
        expected_compromise=["relax_budget", "drop_activity"],
        focus=["large_group", "per_person_extreme", "traveler_multiplier"],
        tests_component=["deadlock_monitor", "compromise_agent", "budget_agent"],
    ),
    EvalScenario(
        id="X03", name="Two-Week Europe Marathon",
        description="14-day trip with $2000 budget and 6 interest categories. "
                    "Stresses LLM output length and iteration convergence.",
        query=TravelQuery(
            origin="New York", destination="Prague",
            start_date=_d(0), end_date=_d(14),
            budget=2000, currency="USD", travelers=1,
            preferences={"interests": ["historic", "museums", "food", "architecture", "art", "nature"]},
        ),
        difficulty="extreme",
        expected_deadlock=True,
        expected_compromise=["drop_activity", "relax_budget"],
        focus=["very_long_trip", "many_interests", "llm_stress"],
        tests_component=["deadlock_monitor", "planner", "consensus", "compromise_agent"],
    ),
    EvalScenario(
        id="X04", name="Flexible Budget Reykjavik",
        description="budget_flexible=True activates consensus conditioning "
                    "(budget severity dampened to 0.6). Tests whether conditioning "
                    "allows convergence that fixed thresholds would reject.",
        query=TravelQuery(
            origin="London", destination="Reykjavik",
            start_date=_d(0), end_date=_d(5),
            budget=1000, currency="GBP", travelers=2,
            preferences={"interests": ["nature"], "budget_flexible": True},
        ),
        difficulty="extreme",
        expected_deadlock=False,  # conditioning should prevent deadlock
        expected_compromise=[],
        focus=["consensus_conditioning", "budget_flexible", "dampening_test"],
        tests_component=["consensus", "deadlock_monitor"],
    ),
    EvalScenario(
        id="X05", name="2-Day Vienna Micro-Trip",
        description="2-day trip triggers short-trip time strictness (dampening 1.2x). "
                    "Amplified time constraint severity.",
        query=TravelQuery(
            origin="Munich", destination="Vienna",
            start_date=_d(0), end_date=_d(2),
            budget=400, currency="EUR", travelers=1,
            preferences={"interests": ["museums", "music"]},
        ),
        difficulty="extreme",
        expected_deadlock=True,
        expected_compromise=["drop_activity"],
        focus=["micro_trip", "time_strictness_amplified", "2_day_edge_case"],
        tests_component=["consensus", "critic", "deadlock_monitor"],
    ),
    EvalScenario(
        id="X06", name="Mumbai to NYC Impossible",
        description="INR 30,000 (~$360 USD) for 7-day NYC trip with 3 travelers. "
                    "$120/person for intercontinental trip. Maximum escalation.",
        query=TravelQuery(
            origin="Mumbai", destination="New York",
            start_date=_d(0), end_date=_d(7),
            budget=30000, currency="INR", travelers=3,
            preferences={"interests": ["museums", "food", "architecture"]},
        ),
        difficulty="extreme",
        expected_deadlock=True,
        expected_compromise=["relax_budget"],
        focus=["impossible_budget", "group_multiplier", "max_escalation"],
        tests_component=["deadlock_monitor", "compromise_agent", "consensus"],
    ),
    EvalScenario(
        id="X07", name="Many-Interest Overload Bangkok",
        description="6 interest categories on THB budget. Tests preference satisfaction "
                    "with many competing interests and consensus conditioning.",
        query=TravelQuery(
            origin="Singapore", destination="Bangkok",
            start_date=_d(0), end_date=_d(5),
            budget=15000, currency="THB", travelers=1,
            preferences={"interests": ["food", "historic", "nature", "art", "architecture", "beaches"]},
        ),
        difficulty="extreme",
        expected_deadlock=True,
        expected_compromise=["drop_activity", "substitute"],
        focus=["many_interests", "preference_dampening", "thb_currency"],
        tests_component=["consensus", "planner", "logistics"],
    ),
    EvalScenario(
        id="X08", name="Stress Test: Max Constraints Zurich",
        description="4 travelers, 14 days, 5 interests, tight EUR budget for expensive "
                    "destination. Stresses every system component simultaneously.",
        query=TravelQuery(
            origin="New York", destination="Zurich",
            start_date=_d(0), end_date=_d(14),
            budget=3000, currency="EUR", travelers=4,
            preferences={"interests": ["museums", "nature", "food", "architecture", "historic"]},
        ),
        difficulty="extreme",
        expected_deadlock=True,
        expected_compromise=["relax_budget", "drop_activity", "downgrade"],
        focus=["max_stress", "all_components", "full_escalation_chain"],
        tests_component=[
            "deadlock_monitor", "compromise_agent", "consensus",
            "planner", "budget_agent", "critic", "logistics",
        ],
    ),
    EvalScenario(
        id="X09", name="6-Person Tokyo Impossible",
        description="6 travelers, JPY 200000 (~$1333 USD) for Tokyo. "
                    "$222/person for one of the world's most expensive cities.",
        query=TravelQuery(
            origin="Los Angeles", destination="Tokyo",
            start_date=_d(0), end_date=_d(7),
            budget=200000, currency="JPY", travelers=6,
            preferences={"interests": ["food", "nature", "museums"]},
        ),
        difficulty="extreme",
        expected_deadlock=True,
        expected_compromise=["relax_budget", "drop_activity", "downgrade"],
        focus=["large_group", "jpy", "impossible_per_person"],
        tests_component=["deadlock_monitor", "compromise_agent", "budget_agent"],
    ),
    EvalScenario(
        id="X10", name="Solo 14-Day India Marathon",
        description="14-day domestic trip, INR 15000 total (~$180). "
                    "~$13/day for everything. Tests absolute minimum budget handling.",
        query=TravelQuery(
            origin="Mumbai", destination="Delhi",
            start_date=_d(0), end_date=_d(14),
            budget=15000, currency="INR", travelers=1,
            preferences={"interests": ["historic", "food", "nature", "architecture"]},
        ),
        difficulty="extreme",
        expected_deadlock=True,
        expected_compromise=["relax_budget", "downgrade", "drop_activity"],
        focus=["very_long_trip", "impossible_budget", "inr", "marathon"],
        tests_component=["deadlock_monitor", "compromise_agent", "planner"],
    ),
    EvalScenario(
        id="X11", name="Flexible Many-Interest Paris",
        description="budget_flexible=True + 5 interests + moderate budget. "
                    "Tests conditioning interaction with many-interest dampening.",
        query=TravelQuery(
            origin="New York", destination="Paris",
            start_date=_d(0), end_date=_d(7),
            budget=2000, currency="USD", travelers=2,
            preferences={
                "interests": ["museums", "food", "architecture", "art", "historic"],
                "budget_flexible": True,
            },
        ),
        difficulty="extreme",
        expected_deadlock=False,  # double conditioning should help
        expected_compromise=[],
        focus=["consensus_conditioning", "double_dampening", "many_interests"],
        tests_component=["consensus", "deadlock_monitor", "planner"],
    ),
    EvalScenario(
        id="X12", name="Family 5 to London",
        description="5 travelers, GBP 2000 total for London week. "
                    "GBP 57/person/day in expensive London.",
        query=TravelQuery(
            origin="Dublin", destination="London",
            start_date=_d(0), end_date=_d(7),
            budget=2000, currency="GBP", travelers=5,
            preferences={"interests": ["museums", "historic", "food"]},
        ),
        difficulty="extreme",
        expected_deadlock=True,
        expected_compromise=["relax_budget", "downgrade"],
        focus=["large_group", "gbp", "expensive_city", "per_person_extreme"],
        tests_component=["deadlock_monitor", "compromise_agent", "budget_agent"],
    ),
    EvalScenario(
        id="X13", name="2-Day Barcelona Sprint",
        description="2-day micro-trip with 4 interests. Arrival + departure leaves "
                    "zero full sightseeing days. Tests edge case handling.",
        query=TravelQuery(
            origin="Madrid", destination="Barcelona",
            start_date=_d(0), end_date=_d(2),
            budget=300, currency="EUR", travelers=1,
            preferences={"interests": ["art", "food", "beaches", "architecture"]},
        ),
        difficulty="extreme",
        expected_deadlock=True,
        expected_compromise=["drop_activity"],
        focus=["micro_trip", "zero_full_days", "many_interests_short"],
        tests_component=["critic", "consensus", "deadlock_monitor"],
    ),
    EvalScenario(
        id="X14", name="Group Safari Kenya Impossible",
        description="4 travelers, GBP 1500 for Nairobi safari. Data sparsity + "
                    "budget impossibility + group multiplier.",
        query=TravelQuery(
            origin="London", destination="Nairobi",
            start_date=_d(0), end_date=_d(7),
            budget=1500, currency="GBP", travelers=4,
            preferences={"interests": ["nature", "historic"]},
        ),
        difficulty="extreme",
        expected_deadlock=True,
        expected_compromise=["relax_budget"],
        focus=["africa", "group", "data_sparsity", "impossible_budget"],
        tests_component=["deadlock_monitor", "compromise_agent", "orchestrator"],
    ),
    EvalScenario(
        id="X15", name="INR Zurich Solo",
        description="INR 50000 (~$600) for Switzerland solo week. "
                    "One of the cheapest-budget to most-expensive-city combos.",
        query=TravelQuery(
            origin="Delhi", destination="Zurich",
            start_date=_d(0), end_date=_d(7),
            budget=50000, currency="INR", travelers=1,
            preferences={"interests": ["nature", "museums"]},
        ),
        difficulty="extreme",
        expected_deadlock=True,
        expected_compromise=["relax_budget", "downgrade"],
        focus=["cross_continent", "inr", "expensive_destination", "budget_extreme"],
        tests_component=["deadlock_monitor", "compromise_agent", "budget_agent"],
    ),
    EvalScenario(
        id="X16", name="Monsoon Mumbai to Bali Group",
        description="5 travelers, AUD 2000, monsoon season Bali. "
                    "Weather + budget + group = triple impossible.",
        query=TravelQuery(
            origin="Sydney", destination="Bali",
            start_date=_d(60), end_date=_d(67),  # July - wet season
            budget=2000, currency="AUD", travelers=5,
            preferences={"interests": ["beaches", "nature"]},
        ),
        difficulty="extreme",
        expected_deadlock=True,
        expected_compromise=["relax_budget", "substitute"],
        focus=["monsoon", "large_group", "weather_budget_combo"],
        tests_component=["deadlock_monitor", "logistics", "compromise_agent", "budget_agent"],
    ),
    EvalScenario(
        id="X17", name="Trio 12-Day South America",
        description="3 travelers, 12 days, USD 2500. ~$70/person/day for "
                    "intercontinental with 5 interests.",
        query=TravelQuery(
            origin="New York", destination="Santiago",
            start_date=_d(0), end_date=_d(12),
            budget=2500, currency="USD", travelers=3,
            preferences={"interests": ["nature", "food", "historic", "art", "sports"]},
        ),
        difficulty="extreme",
        expected_deadlock=True,
        expected_compromise=["relax_budget", "drop_activity", "downgrade"],
        focus=["south_america", "trio", "long_trip", "many_interests"],
        tests_component=["deadlock_monitor", "compromise_agent", "planner", "consensus"],
    ),
    EvalScenario(
        id="X18", name="Short-Trip Flexible Singapore",
        description="2-day trip with budget_flexible=True. Tests interaction between "
                    "short-trip strictness (1.2x) and budget flexibility (0.6x).",
        query=TravelQuery(
            origin="Kuala Lumpur", destination="Singapore",
            start_date=_d(0), end_date=_d(2),
            budget=300, currency="SGD", travelers=1,
            preferences={"interests": ["food", "architecture"], "budget_flexible": True},
        ),
        difficulty="extreme",
        expected_deadlock=False,  # flexibility should offset strictness
        expected_compromise=[],
        focus=["micro_trip", "budget_flexible", "conditioning_interaction"],
        tests_component=["consensus", "critic", "deadlock_monitor"],
    ),
    EvalScenario(
        id="X19", name="Family 6 to Dubai All-Interest",
        description="6 travelers, EUR 2000 for Dubai, 6 interests. "
                    "Maximum stress on every dimension simultaneously.",
        query=TravelQuery(
            origin="Frankfurt", destination="Dubai",
            start_date=_d(0), end_date=_d(7),
            budget=2000, currency="EUR", travelers=6,
            preferences={"interests": ["architecture", "food", "beaches", "nature", "sports", "art"]},
        ),
        difficulty="extreme",
        expected_deadlock=True,
        expected_compromise=["relax_budget", "drop_activity", "downgrade", "substitute"],
        focus=["max_stress", "large_group", "many_interests", "expensive_destination"],
        tests_component=[
            "deadlock_monitor", "compromise_agent", "consensus",
            "planner", "budget_agent", "critic", "logistics",
        ],
    ),
    EvalScenario(
        id="X20", name="THB Micro-Budget Tokyo",
        description="THB 10000 (~$280) for Tokyo solo. Tests currency conversion "
                    "on impossibly small cross-currency budget.",
        query=TravelQuery(
            origin="Bangkok", destination="Tokyo",
            start_date=_d(0), end_date=_d(5),
            budget=10000, currency="THB", travelers=1,
            preferences={"interests": ["food", "nature"]},
        ),
        difficulty="extreme",
        expected_deadlock=True,
        expected_compromise=["relax_budget"],
        focus=["impossible_budget", "thb", "currency_conversion_extreme"],
        tests_component=["deadlock_monitor", "compromise_agent", "currency_conversion"],
    ),
]


# ── Convenience accessors ─────────────────────────────────────────────

def get_scenario(scenario_id: str) -> EvalScenario:
    """Get a scenario by ID (e.g., 'E01', 'H03')."""
    for s in SCENARIOS:
        if s.id == scenario_id:
            return s
    raise KeyError(f"Scenario '{scenario_id}' not found")


def get_by_difficulty(difficulty: str) -> list[EvalScenario]:
    """Get all scenarios for a given difficulty level."""
    return [s for s in SCENARIOS if s.difficulty == difficulty]


def get_by_focus(focus_tag: str) -> list[EvalScenario]:
    """Get all scenarios containing a specific focus tag."""
    return [s for s in SCENARIOS if focus_tag in s.focus]


def get_deadlock_scenarios() -> list[EvalScenario]:
    """Get all scenarios expected to trigger deadlocks."""
    return [s for s in SCENARIOS if s.expected_deadlock]


# Quick summary for display
SCENARIO_SUMMARY = [
    {
        "id": s.id,
        "name": s.name,
        "route": f"{s.query.origin} -> {s.query.destination}",
        "days": (s.query.end_date - s.query.start_date).days,
        "budget": f"{s.query.currency} {s.query.budget:,.0f}",
        "travelers": s.query.travelers,
        "difficulty": s.difficulty,
        "expected_deadlock": s.expected_deadlock,
        "interests": len(s.query.preferences.get("interests", [])),
    }
    for s in SCENARIOS
]
