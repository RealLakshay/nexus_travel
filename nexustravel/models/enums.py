from __future__ import annotations

from enum import Enum


class AgentRole(str, Enum):
    FLIGHTS = "flights"
    HOTELS = "hotels"
    ACTIVITIES = "activities"
    BUDGET = "budget"
    VALIDATOR = "validator"
    CRITIC = "critic"
    LOGISTICS = "logistics"
    COORDINATOR = "coordinator"


class Phase(str, Enum):
    DATA_GATHERING = "data_gathering"
    PLANNING = "planning"
    VALIDATION = "validation"
    COMPROMISE = "compromise"


class ValidationVerdict(str, Enum):
    PASS = "pass"
    FAIL = "fail"
    WARN = "warn"


class ConstraintType(str, Enum):
    BUDGET = "budget"
    TIME = "time"
    PREFERENCE = "preference"
    AVAILABILITY = "availability"
    LOGICAL = "logical"


class CompromiseStrategy(str, Enum):
    RELAX_BUDGET = "relax_budget"
    SHIFT_DATES = "shift_dates"
    DOWNGRADE = "downgrade"
    DROP_ACTIVITY = "drop_activity"
    SUBSTITUTE = "substitute"


class TravelMode(str, Enum):
    FLIGHT = "flight"
    TRAIN = "train"
    BUS = "bus"
    CAR = "car"
    WALK = "walk"
    FERRY = "ferry"


class AccommodationType(str, Enum):
    HOTEL = "hotel"
    HOSTEL = "hostel"
    APARTMENT = "apartment"
    RESORT = "resort"


class MealType(str, Enum):
    BREAKFAST = "breakfast"
    LUNCH = "lunch"
    DINNER = "dinner"
    SNACK = "snack"
