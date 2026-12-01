from datetime import date, timedelta

from hypothesis import given
from hypothesis import strategies as st

from scheduler.config import PLAN_5K, PLAN_10K, PLAN_HALF_MARATHON
from scheduler.generator import PlanGenerator, monday_of_week_date
from scheduler.plan import CompletedRun, RaceGoal, Runner, Session, Week

SESSION_TYPES = ["easy", "tempo", "intervals", "long"]


@st.composite
def weeks(draw):
    monday = monday_of_week_date(
        draw(st.dates(min_value=date(2020, 1, 6), max_value=date(2040, 1, 1)))
    )
    days = sorted(draw(st.sets(st.integers(0, 6), max_size=7)))
    sessions = tuple(
        Session(
            date=monday + timedelta(days=d),
            session_type=draw(st.sampled_from(SESSION_TYPES)),
            distance_km=draw(st.floats(3.0, 20.0)),
        )
        for d in days
    )
    return Week(start_date=monday, sessions=sessions)


@st.composite
def week_inputs(draw):
    # runs and today can fall a few days before or after the week
    week = draw(weeks())
    run_days = draw(st.lists(st.integers(-3, 9), max_size=10))
    runs = [
        CompletedRun(
            runner_id="runner-1",
            source_id=f"run-{i}",
            date=week.start_date + timedelta(days=d),
            distance_km=draw(st.floats(0.5, 25.0)),
        )
        for i, d in enumerate(run_days)
    ]
    today = week.start_date + timedelta(days=draw(st.integers(-3, 10)))
    return week, runs, today


@given(week_inputs())
def test_progress_stays_within_limits(inputs):
    week, runs, today = inputs
    progress = PlanGenerator().week_progress(week, runs, today)

    assert progress.sessions_total == len(week.sessions)
    assert 0 <= progress.sessions_done <= progress.sessions_total
    assert 0 <= progress.planned_km <= week.total_plan_distance() + 0.001
    assert progress.actual_km >= 0


@given(week_inputs(), st.integers(1, 7))
def test_progress_never_goes_down_later_in_the_week(inputs, days_later):
    week, runs, today = inputs
    generator = PlanGenerator()
    earlier = generator.week_progress(week, runs, today)
    later = generator.week_progress(week, runs, today + timedelta(days=days_later))

    # small margin for float rounding
    assert later.planned_km >= earlier.planned_km - 0.001
    assert later.actual_km >= earlier.actual_km - 0.001


@given(week_inputs())
def test_progress_after_the_week_matches_is_shortfall(inputs):
    week, runs, _ = inputs
    generator = PlanGenerator()
    progress = generator.week_progress(week, runs, week.start_date + timedelta(days=7))

    assert progress.on_track is not generator.is_shortfall(week, runs)


@given(weeks(), st.integers(0, 6))
def test_runner_who_did_every_session_is_on_track(week, today_index):
    today = week.start_date + timedelta(days=today_index)
    runs = [
        CompletedRun(
            runner_id="runner-1", source_id=f"run-{s.date}", date=s.date, distance_km=s.distance_km
        )
        for s in week.sessions
        if s.date <= today
    ]

    assert PlanGenerator().week_progress(week, runs, today).on_track


# TODO: move build_plan, runners and plan_inputs to a shared tests/property/strategies.py,
# they're copied from test_generator_properties.py
def build_plan(runner, inputs):
    goal, start_date = inputs
    return PlanGenerator().generate_training_plan(runner, goal, start_date)


@st.composite
def runners(draw):
    days = draw(
        st.lists(st.integers(min_value=0, max_value=6), min_size=3, max_size=6, unique=True)
    )
    training_days = tuple(sorted(days))
    long_run_day = draw(st.sampled_from(training_days))
    return Runner(
        runner_id="runner-1",
        current_race_time=timedelta(minutes=30),
        current_race_distance_km=5.0,
        training_days=training_days,
        long_run_day=long_run_day,
        time_zone="Europe/London",
    )


@st.composite
def plan_inputs(draw):
    start_date = draw(st.dates(min_value=date(2020, 1, 1), max_value=date(2040, 12, 31)))
    profile = draw(st.sampled_from([PLAN_5K, PLAN_10K, PLAN_HALF_MARATHON]))
    weeks_to_race = draw(
        st.integers(min_value=profile.min_weeks // 2 + 1, max_value=profile.max_weeks + 3)
    )
    day_in_race_week = draw(st.integers(min_value=0, max_value=6))

    race_date = (
        monday_of_week_date(start_date)
        + timedelta(weeks=weeks_to_race - 1)
        + timedelta(days=day_in_race_week)
    )
    goal = RaceGoal(profile=profile, race_date=race_date)
    return goal, start_date


@given(runners(), plan_inputs(), st.data())
def test_runner_who_did_every_session_of_a_real_plan_is_on_track(runner, inputs, data):
    plan = build_plan(runner, inputs)
    week = data.draw(st.sampled_from(plan.weeks))
    runs = [
        CompletedRun(
            runner_id="runner-1", source_id=f"run-{s.date}", date=s.date, distance_km=s.distance_km
        )
        for s in week.sessions
    ]

    assert PlanGenerator().week_progress(week, runs, week.start_date + timedelta(days=7)).on_track
