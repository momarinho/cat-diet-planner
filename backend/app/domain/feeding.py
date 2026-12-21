from dataclasses import dataclass

MIN_MEALS_PER_DAY = 2
MAX_MEALS_PER_DAY = 6


@dataclass(frozen=True)
class MixedFeedingResult:
    target_kcal: float
    dry_share_pct: float
    wet_share_pct: float
    dry_kcal: float
    wet_kcal: float
    dry_grams_per_day: float
    wet_grams_per_day: float
    dry_grams_per_meal: float
    wet_grams_per_meal: float
    meals_per_day: int
    total_kcal_check: float


def calculate_mixed_feeding(
    *,
    target_kcal: float,
    dry_food_kcal_per_100g: float,
    wet_food_kcal_per_100g: float,
    dry_share_pct: float = 65.0,
    meals_per_day: int = 3,
) -> MixedFeedingResult:
    """Deterministically compute daily and per-meal grams for dry/wet mixed feeding."""
    if target_kcal <= 0:
        raise ValueError("target_kcal must be positive")
    if dry_food_kcal_per_100g <= 0:
        raise ValueError("dry_food_kcal_per_100g must be positive")
    if wet_food_kcal_per_100g <= 0:
        raise ValueError("wet_food_kcal_per_100g must be positive")
    if not (0.0 <= dry_share_pct <= 100.0):
        raise ValueError("dry_share_pct must be between 0 and 100")
    if not (MIN_MEALS_PER_DAY <= meals_per_day <= MAX_MEALS_PER_DAY):
        raise ValueError(
            f"meals_per_day must be between {MIN_MEALS_PER_DAY} and {MAX_MEALS_PER_DAY}"
        )

    wet_share_pct = 100.0 - dry_share_pct
    dry_kcal_raw = target_kcal * (dry_share_pct / 100.0)
    wet_kcal_raw = target_kcal * (wet_share_pct / 100.0)

    dry_g_day_raw = (dry_kcal_raw * 100.0) / dry_food_kcal_per_100g
    wet_g_day_raw = (wet_kcal_raw * 100.0) / wet_food_kcal_per_100g

    dry_g_day = round(dry_g_day_raw, 1)
    wet_g_day = round(wet_g_day_raw, 1)
    dry_g_meal = round(dry_g_day_raw / meals_per_day, 1)
    wet_g_meal = round(wet_g_day_raw / meals_per_day, 1)

    total_kcal_check = round(
        (dry_g_day * dry_food_kcal_per_100g / 100.0) + (wet_g_day * wet_food_kcal_per_100g / 100.0),
        1,
    )

    return MixedFeedingResult(
        target_kcal=round(target_kcal, 1),
        dry_share_pct=round(dry_share_pct, 1),
        wet_share_pct=round(wet_share_pct, 1),
        dry_kcal=round(dry_kcal_raw, 1),
        wet_kcal=round(wet_kcal_raw, 1),
        dry_grams_per_day=dry_g_day,
        wet_grams_per_day=wet_g_day,
        dry_grams_per_meal=dry_g_meal,
        wet_grams_per_meal=wet_g_meal,
        meals_per_day=meals_per_day,
        total_kcal_check=total_kcal_check,
    )


def calculate_phosphorus_g_per_1000kcal(
    phosphorus_pct: float | None,
    kcal_per_100g: float,
) -> float | None:
    """Convert guaranteed phosphorus (% as fed) into g per 1000 kcal."""
    if phosphorus_pct is None:
        return None
    if phosphorus_pct < 0:
        raise ValueError("phosphorus_pct cannot be negative")
    if kcal_per_100g <= 0:
        raise ValueError("kcal_per_100g must be positive")
    # phosphorus_pct g per 100g -> multiply by 1000 / kcal_per_100g
    return round((phosphorus_pct * 1000.0) / kcal_per_100g, 2)
