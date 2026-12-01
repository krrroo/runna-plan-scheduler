"""Demo: how a plan adapts after a week with missed distance.

Built with Claude for a simple demo. It calls the scheduler's own functions:
generate a plan, log runs for the first weeks (all done, then a week where one run is
skipped and the rest are cut short), check for a shortfall, adapt the plan, check the
current week's progress so far, and save a page that asks the runner whether to adapt.

Run: python scripts/demo_adaptation.py [output.html]
"""

import sys
from datetime import date, timedelta
from pathlib import Path

from scheduler.config import PLAN_HALF_MARATHON
from scheduler.generator import PlanGenerator
from scheduler.plan import CompletedRun, RaceGoal, Runner
from scheduler.report import render_adaptation_html

MISSED_WEEK = 4  # 0-based, so the runner's fifth week
THIS_WEEK = MISSED_WEEK + 1  # "today" is Thursday of the week after, with Tuesday's run done
SHORT_RUN_SHARE = 0.9  # in the missed week, the runs that did happen were 90% of planned


def run_for(runner: Runner, session, share: float = 1.0) -> CompletedRun:
    return CompletedRun(
        runner_id=runner.runner_id,
        source_id=f"demo-{session.date}",
        date=session.date,
        distance_km=round(session.distance_km * share, 1),
    )


def main(output: str = "adaptation_demo.html") -> None:
    runner = Runner(
        runner_id="demo-runner",
        current_race_distance_km=10.0,
        current_race_time=timedelta(minutes=55),
        training_days=(1, 3, 5, 6),
        long_run_day=6,
        time_zone="Europe/London",
    )
    goal = RaceGoal(profile=PLAN_HALF_MARATHON, race_date=date(2027, 3, 14))
    generator = PlanGenerator()
    plan = generator.generate_training_plan(runner, goal, start_date=date(2026, 12, 7))

    # Every session done before the missed week.
    runs = [run_for(runner, s) for week in plan.weeks[:MISSED_WEEK] for s in week.sessions]
    # The missed week: the first run skipped, the others cut short.
    week = plan.weeks[MISSED_WEEK]
    week_runs = [run_for(runner, s, SHORT_RUN_SHARE) for s in week.sessions[1:]]
    runs += week_runs
    # This week so far: today is Thursday, and only the first session (Tuesday) is done.
    this_week = plan.weeks[THIS_WEEK]
    today = this_week.start_date + timedelta(days=3)
    runs += [run_for(runner, s) for s in this_week.sessions if s.date < today][:1]

    if not generator.is_shortfall(week, week_runs):
        raise SystemExit("The demo week is not a shortfall: lower SHORT_RUN_SHARE.")
    adapted = generator.adapt_training_plan(plan, week_index=MISSED_WEEK, runs=week_runs)

    planned = week.total_plan_distance()
    done = week.total_actual_distance(week_runs)
    summary = f"You ran {done:.1f}km of the planned {planned:.1f}km ({done / planned:.0%})."
    html = render_adaptation_html(
        plan,
        adapted,
        goal,
        runs=runs,
        shortfall_week=MISSED_WEEK,
        summary=summary,
        progress_before=generator.week_progress(this_week, runs, today),
        progress_after=generator.week_progress(adapted.weeks[THIS_WEEK], runs, today),
        progress_week=THIS_WEEK,
    )
    path = Path(output)
    path.write_text(html, encoding="utf-8")
    print(f"Saved to {path.resolve()}")


if __name__ == "__main__":
    main(*sys.argv[1:2])
