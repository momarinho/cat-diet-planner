from dataclasses import dataclass
from datetime import date, timedelta

from app.domain.feeding import MAX_MEALS_PER_DAY, MIN_MEALS_PER_DAY

MIN_TRANSITION_DAYS = 4
MAX_TRANSITION_DAYS = 14


@dataclass(frozen=True)
class TransitionDay:
    day: int
    date: date
    old_share_pct: float
    new_share_pct: float
    old_kcal: float
    new_kcal: float
    old_grams_per_day: float
    new_grams_per_day: float
    old_grams_per_meal: float
    new_grams_per_meal: float


def _share_schedule(days: int) -> list[tuple[float, float]]:
    """Return (old_pct, new_pct) tuples for a gradual feline diet transition."""
    if days == 7:
        return [
            (75.0, 25.0),
            (75.0, 25.0),
            (50.0, 50.0),
            (50.0, 50.0),
            (25.0, 75.0),
            (25.0, 75.0),
            (0.0, 100.0),
        ]
    if days == 10:
        return [
            (80.0, 20.0),
            (80.0, 20.0),
            (60.0, 40.0),
            (60.0, 40.0),
            (40.0, 60.0),
            (40.0, 60.0),
            (20.0, 80.0),
            (20.0, 80.0),
            (0.0, 100.0),
            (0.0, 100.0),
        ]

    schedule: list[tuple[float, float]] = []
    for idx in range(days):
        if idx == days - 1:
            schedule.append((0.0, 100.0))
        else:
            raw_new = ((idx + 1) / days) * 100.0
            rounded_new = min(95.0, max(5.0, round(raw_new / 5.0) * 5.0))
            schedule.append((100.0 - rounded_new, rounded_new))
    return schedule


def calculate_transition_schedule(
    *,
    target_kcal_per_day: float,
    old_kcal_per_100g: float,
    new_kcal_per_100g: float,
    days: int = 7,
    meals_per_day: int = 3,
    start_date: date | None = None,
) -> list[TransitionDay]:
    """Deterministically compute daily grams for switching from an old food to a new food."""
    if target_kcal_per_day <= 0:
        raise ValueError("target_kcal_per_day must be positive")
    if old_kcal_per_100g <= 0 or new_kcal_per_100g <= 0:
        raise ValueError("food kcal_per_100g must be positive")
    if not (MIN_TRANSITION_DAYS <= days <= MAX_TRANSITION_DAYS):
        raise ValueError(f"days must be between {MIN_TRANSITION_DAYS} and {MAX_TRANSITION_DAYS}")
    if not (MIN_MEALS_PER_DAY <= meals_per_day <= MAX_MEALS_PER_DAY):
        raise ValueError(
            f"meals_per_day must be between {MIN_MEALS_PER_DAY} and {MAX_MEALS_PER_DAY}"
        )

    base_date = start_date or date.today()
    old_kcal_per_g = old_kcal_per_100g / 100.0
    new_kcal_per_g = new_kcal_per_100g / 100.0
    result: list[TransitionDay] = []

    for offset, (old_pct, new_pct) in enumerate(_share_schedule(days)):
        old_kcal = target_kcal_per_day * (old_pct / 100.0)
        new_kcal = target_kcal_per_day * (new_pct / 100.0)
        old_grams = old_kcal / old_kcal_per_g
        new_grams = new_kcal / new_kcal_per_g
        result.append(
            TransitionDay(
                day=offset + 1,
                date=base_date + timedelta(days=offset),
                old_share_pct=old_pct,
                new_share_pct=new_pct,
                old_kcal=round(old_kcal, 1),
                new_kcal=round(new_kcal, 1),
                old_grams_per_day=round(old_grams, 1),
                new_grams_per_day=round(new_grams, 1),
                old_grams_per_meal=round(old_grams / meals_per_day, 1),
                new_grams_per_meal=round(new_grams / meals_per_day, 1),
            )
        )

    return result
