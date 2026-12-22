from datetime import date

import pytest

from app.domain.transition import calculate_transition_schedule


def test_transition_schedule_7_days_standard_curve() -> None:
    start = date(2026, 12, 22)
    schedule = calculate_transition_schedule(
        target_kcal_per_day=180.0,
        old_kcal_per_100g=360.0,
        new_kcal_per_100g=300.0,
        days=7,
        meals_per_day=3,
        start_date=start,
    )
    assert len(schedule) == 7
    assert schedule[0].old_share_pct == 75.0
    assert schedule[0].new_share_pct == 25.0
    assert schedule[0].old_grams_per_day == 37.5  # 135 / 3.6
    assert schedule[0].new_grams_per_day == 15.0  # 45 / 3.0
    assert schedule[0].old_grams_per_meal == 12.5
    assert schedule[0].new_grams_per_meal == 5.0
    assert schedule[-1].date == date(2026, 12, 28)
    assert schedule[-1].old_share_pct == 0.0
    assert schedule[-1].new_share_pct == 100.0
    assert schedule[-1].new_grams_per_day == 60.0


def test_transition_schedule_10_days_and_custom_duration() -> None:
    sched10 = calculate_transition_schedule(
        target_kcal_per_day=200.0,
        old_kcal_per_100g=400.0,
        new_kcal_per_100g=400.0,
        days=10,
        meals_per_day=2,
    )
    assert len(sched10) == 10
    assert sched10[0].old_share_pct == 80.0
    assert sched10[4].old_share_pct == 40.0
    assert sched10[-1].new_share_pct == 100.0

    sched5 = calculate_transition_schedule(
        target_kcal_per_day=160.0,
        old_kcal_per_100g=320.0,
        new_kcal_per_100g=320.0,
        days=5,
        meals_per_day=4,
    )
    assert len(sched5) == 5
    assert sched5[-1].new_share_pct == 100.0


def test_transition_schedule_rejects_invalid_inputs() -> None:
    with pytest.raises(ValueError, match="days"):
        calculate_transition_schedule(
            target_kcal_per_day=180.0,
            old_kcal_per_100g=360.0,
            new_kcal_per_100g=350.0,
            days=2,
        )
    with pytest.raises(ValueError, match="positive"):
        calculate_transition_schedule(
            target_kcal_per_day=0.0,
            old_kcal_per_100g=360.0,
            new_kcal_per_100g=350.0,
            days=7,
        )
