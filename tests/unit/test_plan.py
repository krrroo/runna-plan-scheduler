from datetime import date, timedelta

import pytest

from scheduler.plan import CompletedRun, Runner, Session, Week


@pytest.fixture
def week():
    sessions = (
        Session(date=date(2026, 12, 8), session_type="easy", distance_km=5.0),
        Session(date=date(2026, 12, 10), session_type="tempo", distance_km=6.5),
        Session(date=date(2026, 12, 12), session_type="long", distance_km=8.0),
    )
    week = Week(start_date=date(2026, 12, 7), sessions=sessions)
    return week


def test_week_total_distance_sums_its_sessions(week):
    total = week.total_plan_distance()
    assert total == pytest.approx(19.5)


def test_week_total_distance_returns_0_when_no_sessions():
    week = Week(start_date=date(2026, 12, 7), sessions=())
    total = week.total_plan_distance()
    assert total == 0


@pytest.mark.parametrize(
    "runs, actual_sum",
    [
        (
            [
                CompletedRun(
                    runner_id="runner-1", source_id="run-1", date=date(2026, 12, 8), distance_km=5.1
                ),
                CompletedRun(
                    runner_id="runner-1",
                    source_id="run-2",
                    date=date(2026, 12, 10),
                    distance_km=6.3,
                ),
                CompletedRun(
                    runner_id="runner-1",
                    source_id="run-3",
                    date=date(2026, 12, 12),
                    distance_km=8.03,
                ),
            ],
            19.43,
        ),
        (
            [
                CompletedRun(
                    runner_id="runner-1", source_id="run-1", date=date(2026, 11, 8), distance_km=5.1
                ),
                CompletedRun(
                    runner_id="runner-1",
                    source_id="run-2",
                    date=date(2026, 11, 10),
                    distance_km=6.3,
                ),
                CompletedRun(
                    runner_id="runner-1",
                    source_id="run-3",
                    date=date(2026, 11, 12),
                    distance_km=8.03,
                ),
            ],
            0,
        ),
        (
            [
                CompletedRun(
                    runner_id="runner-1", source_id="run-1", date=date(2026, 12, 8), distance_km=5.1
                ),
                CompletedRun(
                    runner_id="runner-1",
                    source_id="run-2",
                    date=date(2026, 12, 10),
                    distance_km=6.3,
                ),
                CompletedRun(
                    runner_id="runner-1",
                    source_id="run-3",
                    date=date(2026, 11, 12),
                    distance_km=8.03,
                ),
            ],
            11.4,
        ),
    ],
)
def test_week_actual_distance_returns_correct_sum(week, runs, actual_sum):
    actual = week.total_actual_distance(runs=runs)
    assert actual == pytest.approx(actual_sum)


def test_week_actual_distance_returns_zero(week):
    runs = []
    actual = week.total_actual_distance(runs=runs)
    assert actual == 0


@pytest.mark.parametrize(
    "training_days, long_run_day, message",
    [
        ((1, 6), 6, "Choose at least 3"),
        ((4, 5, 1), 5, "Training days must be in weekday order"),
        ((1, 3, 5), 6, "Long run day"),
        ((1, 1, 3, 6), 6, "Each training day can only be chosen once"),
        ((1, 3, 7), 7, "Training days must be between"),
    ],
)
def test_runner_rejects_invalid_training_days(training_days, long_run_day, message):
    with pytest.raises(ValueError, match=message):
        Runner(
            runner_id="runner-1",
            current_race_time=timedelta(minutes=30, seconds=12),
            current_race_distance_km=5.0,
            training_days=training_days,
            long_run_day=long_run_day,
            time_zone="Europe/London",
        )


def test_runner_accepts_valid_training_days():
    runner = Runner(
        runner_id="runner-1",
        current_race_time=timedelta(minutes=30, seconds=12),
        current_race_distance_km=5.0,
        training_days=(1, 3, 6),
        long_run_day=6,
        time_zone="Europe/London",
    )
    assert runner.training_days == (1, 3, 6)


@pytest.mark.parametrize(
    "race_distance_km, race_time, message",
    [
        (0.0, timedelta(minutes=30), "Race distance"),
        (-5.0, timedelta(minutes=30), "Race distance"),
        (5.0, timedelta(0), "Race time"),
        (5.0, timedelta(minutes=-30), "Race time"),
        (float("nan"), timedelta(minutes=30), "Race distance"),
    ],
    ids=["zero_distance", "negative_distance", "zero_time", "negative_time", "nan_distance"],
)
def test_runner_rejects_invalid_values(race_distance_km, race_time, message):
    with pytest.raises(ValueError, match=message):
        Runner(
            runner_id="runner-1",
            current_race_distance_km=race_distance_km,
            current_race_time=race_time,
            training_days=(1, 3, 6),
            long_run_day=6,
            time_zone="Europe/London",
        )


@pytest.mark.parametrize("time_zone", ["Mars/Base", "", "not a zone"])
def test_runner_rejects_unknown_time_zone(time_zone):
    with pytest.raises(ValueError, match="Unknown time zone"):
        Runner(
            runner_id="runner-1",
            current_race_distance_km=5.0,
            current_race_time=timedelta(minutes=30),
            training_days=(1, 3, 6),
            long_run_day=6,
            time_zone=time_zone,
        )
