from datetime import datetime
from typing import Optional
from fastapi import HTTPException, status

VALID_MEAL_STATUSES = {"FULL", "HALF", "SKIPPED"}
MEAL_CATEGORIES = [
    "BREAKFAST",
    "MORNING_SNACK",
    "LUNCH",
    "EVENING_SNACK",
    "DINNER",
    "BEDTIME",
]


def resolve_date_param(date: Optional[str]) -> str:
    """Return YYYY-MM-DD, defaulting to today. Invalid values raise HTTP 400."""
    if not date:
        return datetime.today().strftime("%Y-%m-%d")
    try:
        parsed = datetime.strptime(date, "%Y-%m-%d")
    except (TypeError, ValueError):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid date. Use YYYY-MM-DD.",
        )
    if parsed.strftime("%Y-%m-%d") != date:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid date. Use YYYY-MM-DD.",
        )
    return date


def validate_meal_status(status_value: Optional[str]) -> str:
    if not status_value or str(status_value).upper() not in VALID_MEAL_STATUSES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Meal status must be FULL, HALF, or SKIPPED.",
        )
    return str(status_value).upper()
