import pytest

from app.domain.feeding import calculate_mixed_feeding, calculate_phosphorus_g_per_1000kcal


def test_milo_mixed_feeding_65_35_matches_spec() -> None:
    result = calculate_mixed_feeding(
        target_kcal=164.3,
        dry_food_kcal_per_100g=360.0,
        wet_food_kcal_per_100g=85.0,
        dry_share_pct=65.0,
        meals_per_day=3,
    )
    assert result.dry_kcal == 106.8
    assert result.wet_kcal == 57.5
    assert result.dry_grams_per_day == 29.7
    assert result.wet_grams_per_day == 67.7
    assert result.dry_grams_per_meal == 9.9
    assert result.wet_grams_per_meal == 22.6
    assert abs(result.total_kcal_check - 164.3) <= 0.2


def test_milo_mixed_feeding_60_40_matches_spec() -> None:
    result = calculate_mixed_feeding(
        target_kcal=164.3,
        dry_food_kcal_per_100g=360.0,
        wet_food_kcal_per_100g=85.0,
        dry_share_pct=60.0,
        meals_per_day=3,
    )
    assert result.dry_grams_per_day == 27.4
    assert result.wet_grams_per_day == 77.3
    assert abs(result.total_kcal_check - 164.3) <= 0.2


def test_all_dry_and_all_wet_edge_cases() -> None:
    all_dry = calculate_mixed_feeding(
        target_kcal=180.0,
        dry_food_kcal_per_100g=360.0,
        wet_food_kcal_per_100g=90.0,
        dry_share_pct=100.0,
        meals_per_day=2,
    )
    assert all_dry.dry_grams_per_day == 50.0
    assert all_dry.wet_grams_per_day == 0.0
    assert all_dry.dry_grams_per_meal == 25.0

    all_wet = calculate_mixed_feeding(
        target_kcal=180.0,
        dry_food_kcal_per_100g=360.0,
        wet_food_kcal_per_100g=90.0,
        dry_share_pct=0.0,
        meals_per_day=4,
    )
    assert all_wet.dry_grams_per_day == 0.0
    assert all_wet.wet_grams_per_day == 200.0
    assert all_wet.wet_grams_per_meal == 50.0


def test_mixed_feeding_validation() -> None:
    with pytest.raises(ValueError, match="target_kcal"):
        calculate_mixed_feeding(
            target_kcal=0,
            dry_food_kcal_per_100g=360,
            wet_food_kcal_per_100g=85,
        )
    with pytest.raises(ValueError, match="dry_food_kcal_per_100g"):
        calculate_mixed_feeding(
            target_kcal=160,
            dry_food_kcal_per_100g=-10,
            wet_food_kcal_per_100g=85,
        )
    with pytest.raises(ValueError, match="wet_food_kcal_per_100g"):
        calculate_mixed_feeding(
            target_kcal=160,
            dry_food_kcal_per_100g=360,
            wet_food_kcal_per_100g=0,
        )
    with pytest.raises(ValueError, match="dry_share_pct"):
        calculate_mixed_feeding(
            target_kcal=160,
            dry_food_kcal_per_100g=360,
            wet_food_kcal_per_100g=85,
            dry_share_pct=120,
        )
    with pytest.raises(ValueError, match="meals_per_day"):
        calculate_mixed_feeding(
            target_kcal=160,
            dry_food_kcal_per_100g=360,
            wet_food_kcal_per_100g=85,
            meals_per_day=1,
        )


def test_phosphorus_conversion() -> None:
    assert calculate_phosphorus_g_per_1000kcal(None, 360.0) is None
    assert calculate_phosphorus_g_per_1000kcal(0.13, 104.0) == 1.25
    assert calculate_phosphorus_g_per_1000kcal(0.9, 360.0) == 2.5
    with pytest.raises(ValueError, match="phosphorus_pct"):
        calculate_phosphorus_g_per_1000kcal(-0.1, 360.0)
    with pytest.raises(ValueError, match="kcal_per_100g"):
        calculate_phosphorus_g_per_1000kcal(0.5, 0.0)
