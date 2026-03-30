from __future__ import annotations

from datetime import date
from typing import Any

from pydantic import BaseModel, Field, field_validator

from nexustravel.models.enums import (
    AccommodationType,
    AgentRole,
    CompromiseStrategy,
    ConstraintType,
    MealType,
    Phase,
    TravelMode,
    ValidationVerdict,
)


# ── Input ───────────────────────────────────────────────────


class TravelQuery(BaseModel):
    origin: str
    destination: str
    start_date: date
    end_date: date
    budget: float = Field(gt=0)
    currency: str = "USD"
    travelers: int = Field(default=1, ge=1)
    preferences: dict[str, Any] = Field(default_factory=dict)


# ── Data models ─────────────────────────────────────────────


class GeoLocation(BaseModel):
    lat: float
    lon: float
    name: str = ""


class FlightOption(BaseModel):
    airline: str
    flight_number: str = ""
    origin: str
    destination: str
    departure: str
    arrival: str
    price: float
    currency: str = "USD"
    duration_minutes: int | None = None
    stops: int = 0


class HotelOption(BaseModel):
    name: str
    location: GeoLocation | None = None
    accommodation_type: AccommodationType = AccommodationType.HOTEL
    price_per_night: float
    currency: str = "USD"
    rating: float | None = None
    amenities: list[str] = Field(default_factory=list)

    @field_validator("amenities", mode="before")
    @classmethod
    def _coerce_amenities(cls, v: object) -> list[str]:
        return v if isinstance(v, list) else []


class Attraction(BaseModel):
    name: str
    location: GeoLocation | None = None
    category: str = ""
    estimated_duration_minutes: int = 60
    price: float = 0.0
    currency: str = "USD"
    description: str = ""


class WeatherForecast(BaseModel):
    date: date
    location: str
    temp_high_c: float
    temp_low_c: float
    condition: str
    precipitation_pct: float = 0.0


class CurrencyRate(BaseModel):
    base: str
    target: str
    rate: float
    timestamp: str = ""


# ── Phase 1 output ──────────────────────────────────────────


class Phase1Result(BaseModel):
    flights: list[FlightOption] = Field(default_factory=list)
    hotels: list[HotelOption] = Field(default_factory=list)
    attractions: list[Attraction] = Field(default_factory=list)
    weather: list[WeatherForecast] = Field(default_factory=list)
    currency_rates: list[CurrencyRate] = Field(default_factory=list)


# ── Itinerary ───────────────────────────────────────────────


class ActivitySlot(BaseModel):
    start_time: str = Field(description="HH:MM format (string, not parsed)")
    end_time: str = Field(description="HH:MM format (string, not parsed)")
    title: str
    category: str = ""
    location: str = ""
    travel_mode: TravelMode | None = None
    cost: float = 0.0
    currency: str = "USD"
    notes: str = ""


class DayPlan(BaseModel):
    date: date
    activities: list[ActivitySlot] = Field(default_factory=list)
    meals: list[MealType] = Field(default_factory=list)
    accommodation: str | None = ""
    day_cost: float = 0.0


class Itinerary(BaseModel):
    query: TravelQuery
    days: list[DayPlan] = Field(default_factory=list)
    selected_flight: FlightOption | None = None
    selected_hotel: HotelOption | None = None
    total_cost: float = 0.0
    currency: str = "USD"
    notes: str = ""


# ── Validation ──────────────────────────────────────────────


class ConstraintViolation(BaseModel):
    constraint_type: ConstraintType
    description: str
    severity: float = Field(ge=0.0, le=1.0, description="0 = trivial, 1 = critical")
    agent: AgentRole | None = None


class ValidationFeedback(BaseModel):
    agent: AgentRole
    verdict: ValidationVerdict
    violations: list[ConstraintViolation] = Field(default_factory=list)
    suggestions: list[str] = Field(default_factory=list)
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)


class ConsensusResult(BaseModel):
    reached: bool
    score: float = Field(ge=0.0, le=1.0)
    feedbacks: list[ValidationFeedback] = Field(default_factory=list)
    blocking_violations: list[ConstraintViolation] = Field(default_factory=list)


# ── Deadlock / Compromise ───────────────────────────────────


class ConflictEdge(BaseModel):
    from_agent: AgentRole
    to_agent: AgentRole
    constraint_type: ConstraintType
    description: str


class DeadlockSignal(BaseModel):
    detected: bool = False
    cycle: list[AgentRole] = Field(default_factory=list)
    edges: list[ConflictEdge] = Field(default_factory=list)
    iteration: int = 0


class CompromiseAction(BaseModel):
    strategy: CompromiseStrategy
    target_agent: AgentRole
    description: str
    impact: str = ""


class CompromiseProposal(BaseModel):
    deadlock: DeadlockSignal
    actions: list[CompromiseAction] = Field(default_factory=list)
    rationale: str = ""


class IterationRecord(BaseModel):
    iteration: int
    phase: Phase
    itinerary: Itinerary | None = None
    consensus: ConsensusResult | None = None
    deadlock: DeadlockSignal | None = None
    compromise: CompromiseProposal | None = None
