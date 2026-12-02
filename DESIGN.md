# Training Plan Scheduler: Design

## 1. Scope

**To build:** 5k, 10k and Half Marathon goals · dated plans ending on race day · training plan rules · missed mileage adaptation (the runner chooses to update the plan or continue)

**Also built:** thin shells around the core for running and demoing it: a CLI, an HTML plan page and a local web demo (see section 4)

**Skip (for now):** weather adaptation · feeling unwell adaptation · auto plan updates · storage · a real UI

## 2. Usage example

```python
runner = Runner(...)
goal = RaceGoal(profile=PLAN_HALF_MARATHON, race_date=date(2027, 3, 8))
rules = DEFAULT_RULES  # coach designed limitations TBC how stored

generator = PlanGenerator(rules)
plan = generator.generate_training_plan(runner, goal, start_date=date(2026, 12, 7))

week = plan.weeks[0]
print(week.total_plan_distance())

# after a week of training
runs = [
    CompletedRun(runner_id="runner-1", source_id="run-1", date=date(2026, 12, 8), distance_km=4.0)
]  # passed in for now, but idea is that app collects it
user_wants_update = True  # the runner's decision

if generator.is_shortfall(week, runs):
    if user_wants_update:
        plan = generator.adapt_training_plan(plan, week_index=0, runs=runs)
    else:
        print("Warning: next week may be a big step up from what you ran.")
```

## 3. Classes

| Class | Holds | Responsibility |
|---|---|---|
| `Runner` | runner id, current race distance and time, training days, long-run day, time zone | Runner's characteristics |
| `GoalProfile` | distance, min/max weeks, taper weeks, start and peak km for long run, easy, tempo and intervals | The coach's training plan characteristics |
| `RaceGoal` | profile, race date | What the runner is aiming for, and when |
| `Session` | date, session type (`Literal["easy", "tempo", "intervals", "long", "race"]`), distance km | One planned run |
| `Week` | start date, sessions | One week of Sessions; `total_plan_distance()`, `total_actual_distance(runs)` |
| `Plan` | weeks | Full training plan, built with Weeks |
| `WeekDistances` | long, easy, tempo and intervals km for one week | The distance each session type gets that week |
| `CompletedRun` | runner id, source id, date, distance km | A run the runner actually did (activity log, kept separate from the plan) |
| `WeekProgress` | km planned so far, km run so far, sessions done, sessions in week, on track | How the runner is doing during the week |
| `PlanGenerator` | rules | Builds a plan that respects the rules; `generate_training_plan(runner, goal, start_date)`, `is_shortfall(week, runs)`, `adapt_training_plan(plan, week_index, runs)`, `week_progress(week, runs, today)` |
| `Rules` | max weekly increase, missed-mileage threshold, max adapt decrease, etc | Rules that each plan has to meet |
 
## 4. Shells

The plan logic only lives in the core (`plan.py`, `config.py`, `distances.py`, `session_rules.py`, `generator.py`). Everything else is a thin shell that collects input and shows results:

| Shell | What it does |
|---|---|
| `cli.py` | Command line: builds `Runner` and `RaceGoal` from arguments, prints the plan or saves it as a page |
| `report.py` | Renders a plan as an HTML page, optionally with completed runs and a before/after view of an adapted plan |
| `web.py` | Local web demo: a form to create a plan, shown with `report.py` |
| `scripts/demo_adaptation.py` | Generates a plan, fakes a week with a shortfall, adapts it and saves a page with the choice to adapt |

The same core could sit behind an API, see [docs/SYSTEM_DESIGN.md](docs/SYSTEM_DESIGN.md).

## 5. Goal profiles

| Profile | Weeks | Taper weeks | Long run km | Easy km | Tempo km | Intervals km |
|---|---|---|---|---|---|---|
| 5k | 8–12 | 1 | 5 → 8 | 3.5 → 5 | 3.5 → 4.5 | 3.5 → 4 |
| 10k | 10–14 | 1 | 6 → 12 | 4 → 6 | 4 → 5.5 | 3.5 → 5 |
| Half | 12–16 | 2 | 6 → 18 | 4.5 → 7 | 4.5 → 6.5 | 4 → 6 |

Each session type progresses in equal steps from its start to its peak (start → peak), then drops 20% each taper week. Plans shorter than the minimum start part-way up (see open questions).

## 6. Rules

Plan rules are checked by unit tests and some are also checked by Hypothesis property tests.

| Rule | If broken |
|---|---|
| Every full week has a long run (except the race week, a partial start week, and the week before a Monday race). Tempo/intervals are added when the training days allow it | Bug in the generator (caught by tests) |
| Race week ends with a race session. | Bug in the generator |
| The day before and the day after a long run are easy | Bug in the generator (caught by tests) |
| No two hard sessions (tempo, intervals, long run, race) on consecutive days, including across weeks | Bug in the generator (caught by unit and property tests) |
| At most 2 tempo/interval sessions a week, or 1 on 3-day plans | Bug in the generator (caught by tests) |
| The day before the race is easy, including when it falls in the previous week (e.g. a Monday race) | Bug in the generator (caught by unit tests) |
| Weekly km rises by at most 10% | Not enforced yet (see open questions) · Warning to the user if they continue after missing mileage |
| Volume tapers down in the final weeks | Bug in the generator (caught by unit tests of the distance progression) |
| A plan is only created if there are more than half the profile's minimum weeks before the race (e.g. more than 4 weeks for a 5k) counted in calendar weeks | Raise error with info for the user |
| Tempo and intervals alternate (week to week on 3-day plans) | Bug in the generator (tests check both types appear) |
| Intervals ≤ tempo ≤ easy distance, every week | Config error (caught by tests) |
| No session below 3.5 km outside the taper, in generated plans (adapted plans may go below) | Config error (caught by tests) |
| Long run is the same for every runner on the same plan, whatever their training days | Bug in the generator (caught by tests) |
| Runner is offered adaptation only if they completed under 90% of a week's planned km, and only adapts if they choose to | `is_shortfall` returns False · no adaptation offered |
| Adapting cuts each later week's total by the shortfall, capped at 20% (+/- rounding); sessions never drop below 2 km; long runs and the race stay the same; the missed week and earlier weeks are unchanged | Bug in the generator (caught by tests) |
| Adaptation called without a shortfall/for a week with no sessions/for a week not in the plan. | Raise error |
| Runner has at least 3 training days in weekday order, a long-run day that's one of them, a race time and distance above zero and a valid time zone | Raise error with info for the user |
| During the week, the runner is on track if they've run at least 90% of the km planned so far (sessions before today, plus today's once a run is logged) | Bug in the generator (caught by unit and property tests) |
 
 
## 7. Open questions

- Pace suggestions (based on the runner's race time): where and how are they calculated?
- What happens when a plan breaks the 10% weekly rule?
- Limit adaptation: max number of adaptations, minimum weeks between them, or a floor relative to the original plan (for now 2km minimum stops from shrinking)?
- Before a Monday race with a Sunday long-run day, the week before loses its long run. Move it to an earlier training day instead?
- Short plans start part-way up the curve: is that safe for every runner, or should they start lower?

## 8. Next steps

- Evaluation framework: generate plans for a fixed set of simulated runners and score them (biggest weekly increase, taper, easy share, long-run share), to compare configs before a rule change goes live. It would also show how often plans break the 10% rule.
- Evaluate adaptation with simulated runners who miss sessions.
- Simulate a missed week in the web demo.

## 9. Future feature ideas
 
- Count other sports towards fatigue? If user had long bike ride or intense swim, the next day session could turn into easy session or shorter distance. This would require a general activity log.
- Match a goal described in free text (e.g. "I want my easy-run heart rate to come down") to the closest goal profile? The text would only choose a profile, so every plan still comes from coach-designed config and passes the same rules. This would require creating other plan profiles - not just race oriented.