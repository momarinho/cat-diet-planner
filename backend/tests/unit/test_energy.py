import pytest

from app.domain.energy import calculate_cat_energy, calculate_rer


def test_rer_formula_exact() -> None:
    assert round(calculate_rer(4.2), 1) == 205.4
    assert round(calculate_rer(4.0), 1) == 198.0


def test_milo_weight_loss_uses_ideal_weight_without_double_counting() -> None:
    result = calculate_cat_energy(
        weight_kg=4.8,
        ideal_weight_kg=4.2,
        life_stage="adult",
        neutered=True,
        bcs=7,
        goal="loss",
        activity_level="sedentary",
    )
    assert result.basis_weight_kg == 4.2
    assert result.basis_weight_source == "ideal"
    assert result.rer_kcal == 205.4
    assert result.der_factor == 0.8
    assert result.der_kcal == 164.3
    assert "IDEAL_WEIGHT_BASIS_USED" in result.warnings
    assert "BCS_OVERWEIGHT_ALERT" in result.warnings
    assert "0.8 * RER = 164.3" in result.formula_used


def test_loss_without_ideal_weight_warns_user() -> None:
    result = calculate_cat_energy(
        weight_kg=5.4,
        life_stage="adult",
        neutered=True,
        bcs=8,
        goal="loss",
    )
    assert result.basis_weight_source == "current"
    assert result.basis_weight_kg == 5.4
    assert result.der_factor == 0.8
    assert "LOSS_WITHOUT_IDEAL_WEIGHT" in result.warnings


@pytest.mark.parametrize(
    ("neutered", "activity_level", "expected_factor"),
    [
        (True, "sedentary", 1.0),
        (True, "moderate", 1.2),
        (True, "active", 1.4),
        (False, "sedentary", 1.2),
        (False, "moderate", 1.4),
        (False, "active", 1.6),
    ],
)
def test_maintenance_factors(
    neutered: bool,
    activity_level: str,
    expected_factor: float,
) -> None:
    result = calculate_cat_energy(
        weight_kg=4.0,
        life_stage="adult",
        neutered=neutered,
        activity_level=activity_level,  # type: ignore[arg-type]
        goal="maintenance",
    )
    assert result.der_factor == expected_factor
    assert result.der_kcal == round(calculate_rer(4.0) * expected_factor, 1)


def test_kitten_life_stages_and_unsafe_loss_warning() -> None:
    young = calculate_cat_energy(weight_kg=1.5, life_stage="kitten_young", neutered=False)
    assert young.der_factor == 2.5

    older = calculate_cat_energy(
        weight_kg=2.4,
        life_stage="kitten_older",
        neutered=True,
        goal="loss",
    )
    assert older.der_factor == 2.0
    assert "KITTEN_WEIGHT_LOSS_UNSAFE" in older.warnings


def test_senior_underweight_and_recovery_warnings() -> None:
    result = calculate_cat_energy(
        weight_kg=2.2,
        life_stage="senior",
        neutered=True,
        bcs=3,
        goal="recovery",
    )
    assert result.der_factor == 1.2
    assert "WEIGHT_LOW_REVIEW" in result.warnings
    assert "BCS_UNDERWEIGHT_VET_CHECK" in result.warnings
    assert "RECOVERY_VET_SUPERVISION" in result.warnings


def test_energy_input_validation() -> None:
    with pytest.raises(ValueError, match="weight_kg"):
        calculate_cat_energy(weight_kg=0.2, life_stage="adult", neutered=True)
    with pytest.raises(ValueError, match="weight_kg"):
        calculate_cat_energy(weight_kg=25.0, life_stage="adult", neutered=True)
    with pytest.raises(ValueError, match="ideal_weight_kg"):
        calculate_cat_energy(
            weight_kg=4.0,
            ideal_weight_kg=0.1,
            life_stage="adult",
            neutered=True,
        )
    with pytest.raises(ValueError, match="bcs"):
        calculate_cat_energy(weight_kg=4.0, life_stage="adult", neutered=True, bcs=10)
    with pytest.raises(ValueError, match="weight_kg"):
        calculate_rer(0.0)
