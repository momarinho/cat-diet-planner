from dataclasses import dataclass
from typing import Literal

LifeStage = Literal["kitten_young", "kitten_older", "adult", "senior"]
ActivityLevel = Literal["sedentary", "moderate", "active"]
DietGoal = Literal["maintenance", "loss", "gain", "recovery", "senior_support"]
BasisWeightSource = Literal["current", "ideal"]

MIN_WEIGHT_KG = 0.5
MAX_WEIGHT_KG = 20.0
MIN_BCS = 1
MAX_BCS = 9

# Single transparent factor table (WSAVA/FEDIAF-aligned; no hidden stacked nudges).
_MAINTENANCE_FACTORS: dict[tuple[bool, ActivityLevel], float] = {
    (True, "sedentary"): 1.0,
    (True, "moderate"): 1.2,
    (True, "active"): 1.4,
    (False, "sedentary"): 1.2,
    (False, "moderate"): 1.4,
    (False, "active"): 1.6,
}


@dataclass(frozen=True)
class EnergyCalculationResult:
    basis_weight_kg: float
    basis_weight_source: BasisWeightSource
    rer_kcal: float
    der_factor: float
    der_kcal: float
    formula_used: str
    warnings: tuple[str, ...]


def calculate_rer(weight_kg: float) -> float:
    """Resting Energy Requirement: RER = 70 * (weight_kg ^ 0.75)."""
    if not (MIN_WEIGHT_KG <= weight_kg <= MAX_WEIGHT_KG):
        raise ValueError(f"weight_kg must be between {MIN_WEIGHT_KG} and {MAX_WEIGHT_KG}")
    return float(70.0 * (weight_kg**0.75))


def _select_der_factor(
    *,
    life_stage: LifeStage,
    neutered: bool,
    activity_level: ActivityLevel,
    goal: DietGoal,
) -> float:
    if life_stage == "kitten_young":
        return 2.5
    if life_stage == "kitten_older":
        return 2.0

    if goal == "loss":
        return 0.8
    if goal == "gain":
        return 1.2 if neutered else 1.4
    if goal == "recovery":
        return 1.2
    if goal == "senior_support":
        return 1.1

    return _MAINTENANCE_FACTORS[(neutered, activity_level)]


def calculate_cat_energy(
    *,
    weight_kg: float,
    life_stage: LifeStage,
    neutered: bool,
    bcs: int | None = None,
    goal: DietGoal = "maintenance",
    ideal_weight_kg: float | None = None,
    activity_level: ActivityLevel = "moderate",
) -> EnergyCalculationResult:
    """Deterministically compute RER/DER without double-counting adjustment factors."""
    if not (MIN_WEIGHT_KG <= weight_kg <= MAX_WEIGHT_KG):
        raise ValueError(f"weight_kg must be between {MIN_WEIGHT_KG} and {MAX_WEIGHT_KG}")
    if ideal_weight_kg is not None and not (MIN_WEIGHT_KG <= ideal_weight_kg <= MAX_WEIGHT_KG):
        raise ValueError(f"ideal_weight_kg must be between {MIN_WEIGHT_KG} and {MAX_WEIGHT_KG}")
    if bcs is not None and not (MIN_BCS <= bcs <= MAX_BCS):
        raise ValueError(f"bcs must be between {MIN_BCS} and {MAX_BCS}")

    warnings: list[str] = []

    if life_stage in {"kitten_young", "kitten_older"} and goal == "loss":
        warnings.append("KITTEN_WEIGHT_LOSS_UNSAFE")

    if weight_kg < 2.5 and life_stage in {"adult", "senior"}:
        warnings.append("WEIGHT_LOW_REVIEW")
    elif weight_kg > 6.5:
        warnings.append("WEIGHT_HIGH_MONITOR")

    if bcs is not None:
        if bcs <= 3:
            warnings.append("BCS_UNDERWEIGHT_VET_CHECK")
        elif bcs >= 7:
            warnings.append("BCS_OVERWEIGHT_ALERT")

    if goal == "recovery":
        warnings.append("RECOVERY_VET_SUPERVISION")

    use_ideal_basis = (
        ideal_weight_kg is not None
        and ideal_weight_kg < weight_kg
        and (goal == "loss" or (bcs is not None and bcs >= 7))
        and life_stage in {"adult", "senior"}
    )

    if use_ideal_basis and ideal_weight_kg is not None:
        basis_weight_kg = ideal_weight_kg
        basis_weight_source: BasisWeightSource = "ideal"
        warnings.append("IDEAL_WEIGHT_BASIS_USED")
    else:
        basis_weight_kg = weight_kg
        basis_weight_source = "current"
        if goal == "loss" and bcs is not None and bcs >= 7 and ideal_weight_kg is None:
            warnings.append("LOSS_WITHOUT_IDEAL_WEIGHT")

    raw_rer = calculate_rer(basis_weight_kg)
    der_factor = _select_der_factor(
        life_stage=life_stage,
        neutered=neutered,
        activity_level=activity_level,
        goal=goal,
    )
    raw_der = raw_rer * der_factor

    rer_kcal = round(raw_rer, 1)
    der_kcal = round(raw_der, 1)
    formula_used = (
        f"RER = 70 * ({basis_weight_kg:.2f} ^ 0.75) = {rer_kcal:.1f} kcal; "
        f"DER = {der_factor:.1f} * RER = {der_kcal:.1f} kcal/day"
    )

    return EnergyCalculationResult(
        basis_weight_kg=round(basis_weight_kg, 2),
        basis_weight_source=basis_weight_source,
        rer_kcal=rer_kcal,
        der_factor=der_factor,
        der_kcal=der_kcal,
        formula_used=formula_used,
        warnings=tuple(warnings),
    )
