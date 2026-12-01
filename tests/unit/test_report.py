from datetime import date

from scheduler.config import PLAN_5K
from scheduler.plan import CompletedRun, Plan, RaceGoal, Session, Week, WeekProgress
from scheduler.report import _display_name, render_adaptation_html, render_plan_html

RACE_DATE = date(2027, 3, 7)


def make_plan():
    week = Week(
        start_date=date(2027, 3, 1),
        sessions=(
            Session(date=date(2027, 3, 2), session_type="easy", distance_km=4.0),
            Session(date=date(2027, 3, 4), session_type="tempo", distance_km=3.5),
            Session(date=date(2027, 3, 7), session_type="race", distance_km=5.0),
        ),
    )
    return Plan(weeks=(week,))


def test_report_is_a_full_html_page():
    html = render_plan_html(make_plan(), RaceGoal(profile=PLAN_5K, race_date=RACE_DATE))
    assert html.startswith("<!doctype html>")
    assert "</html>" in html


def test_report_shows_every_session_and_the_week_total():
    html = render_plan_html(make_plan(), RaceGoal(profile=PLAN_5K, race_date=RACE_DATE))
    assert "Easy Run" in html
    assert "Tempo" in html
    assert "Race" in html
    assert "4km" in html
    assert "3.5km" in html
    assert "12.50km" in html  # week total: 4.0 + 3.5 + 5.0


def test_report_shows_week_dates_and_marks_the_race_week():
    html = render_plan_html(make_plan(), RaceGoal(profile=PLAN_5K, race_date=RACE_DATE))
    assert "1 Mar - 7 Mar" in html
    assert "RACE WEEK" in html


def test_report_shows_changed_distances_after_adaptation():
    original = make_plan()
    week = original.weeks[0]
    shorter_easy = Session(date=date(2027, 3, 2), session_type="easy", distance_km=3.0)
    adapted = Plan(
        weeks=(Week(start_date=week.start_date, sessions=(shorter_easy,) + week.sessions[1:]),)
    )

    html = render_plan_html(
        adapted,
        RaceGoal(profile=PLAN_5K, race_date=RACE_DATE),
        original=original,
        notice="You ran 70% of week 1.",
        shortfall_week=0,
    )
    assert '<s class="old">4km</s>3km' in html  # old distance struck through
    assert '<s class="old">3.5km</s>' not in html  # unchanged sessions are not marked
    assert "You ran 70% of week 1." in html
    assert "SHORTFALL" in html


def test_report_explains_a_week_without_workouts():
    plan = Plan(weeks=(Week(start_date=date(2027, 3, 1), sessions=()),))
    html = render_plan_html(plan, RaceGoal(profile=PLAN_5K, race_date=RACE_DATE))
    assert "No workouts this week" in html


def test_report_splits_profile_names_into_words():
    assert _display_name("HalfMarathon") == "Half Marathon"
    assert _display_name("5k") == "5k"


def test_report_marks_completed_sessions():
    runs = [
        CompletedRun(
            runner_id="runner-1", source_id="run-1", date=date(2027, 3, 2), distance_km=4.0
        )
    ]
    html = render_plan_html(make_plan(), RaceGoal(profile=PLAN_5K, race_date=RACE_DATE), runs=runs)
    assert html.count('<span class="done"></span>') == 1
    assert "Workouts: <b>1/3</b>" in html


def test_adaptation_page_asks_before_showing_the_adapted_plan():
    plan = make_plan()
    html = render_adaptation_html(
        plan,
        plan,
        RaceGoal(profile=PLAN_5K, race_date=RACE_DATE),
        runs=[],
        shortfall_week=0,
        summary="You ran 7km of 12.5km.",
    )
    assert '<button id="adapt">' in html
    assert '<button id="keep"' in html
    assert '<main id="after" hidden>' in html  # adapted plan only shown after choosing


def test_a_short_run_still_counts_as_done():
    # Done means a run was logged that day; distance shortfalls are handled by is_shortfall
    runs = [
        CompletedRun(
            runner_id="runner-1", source_id="run-1", date=date(2027, 3, 2), distance_km=0.5
        )
    ]
    html = render_plan_html(make_plan(), RaceGoal(profile=PLAN_5K, race_date=RACE_DATE), runs=runs)
    assert "Workouts: <b>1/3</b>" in html


def test_report_shows_progress_so_far_for_this_week():
    progress = WeekProgress(
        planned_km=7.5, actual_km=7.5, sessions_done=2, sessions_total=3, on_track=True
    )
    html = render_plan_html(
        make_plan(),
        RaceGoal(profile=PLAN_5K, race_date=RACE_DATE),
        progress=progress,
        progress_week=0,
    )
    assert "Week 1 so far" in html
    assert "Workouts: <b>2/3</b>" in html
    assert "Distance so far: <b>7.5/7.5km</b>" in html
    assert "ON TRACK" in html
    assert "THIS WEEK" in html


def test_report_shows_when_the_runner_is_falling_behind():
    progress = WeekProgress(
        planned_km=7.5, actual_km=4.0, sessions_done=1, sessions_total=3, on_track=False
    )
    html = render_plan_html(
        make_plan(),
        RaceGoal(profile=PLAN_5K, race_date=RACE_DATE),
        progress=progress,
        progress_week=0,
    )
    assert "FALLING BEHIND" in html
