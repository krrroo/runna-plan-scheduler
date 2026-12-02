# runna-plan-scheduler

![tests](https://github.com/krrroo/runna-plan-scheduler/actions/workflows/tests.yml/badge.svg)

The project: a training-plan scheduler. Given a goal (5k, 10k or half marathon), a race date and available training days, it generates a dated plan week by week. If a runner completes less than 90% of a week's planned distance, they get offered an adapted plan with shorter sessions for the following weeks.

| Create a plan | The plan | Adapting after a missed week |
|---|---|---|
| ![Form to create a plan](docs/images/plan-form.png) | ![Generated plan](docs/images/plan.png) | ![Adaptation demo](docs/images/adaptation.png) |

## Set it up

Needs Python 3.10 or newer.

```bash
git clone https://github.com/krrroo/runna-plan-scheduler.git
cd runna-plan-scheduler
python -m venv .venv
```

Activate the virtual environment:

- macOS / Linux: `source .venv/bin/activate`
- Windows (PowerShell): `.venv\Scripts\Activate.ps1`

Install:

```bash
pip install -e ".[dev]"
```

## Try the demos

**Web demo:** a form to create a plan. Opens in the browser at http://localhost:8000. Use `--port 8001` if the port is busy, and Ctrl+C to stop.

```bash
python -m scheduler.web
```

**Adaptation demo:** a plan where the runner fell short in week 5, with the option to adapt it. Open the `adaptation_demo.html` file it creates.

```bash
python scripts/demo_adaptation.py
```

## Run it from the command line

```bash
python -m scheduler --goal half --race-date 2027-03-14 --days tue,thu,sat,sun --long-run-day sun --start-date 2026-12-07
```

Options:

- `--goal`: the race distance
  - 5k: `5k` or `5km`
  - 10k: `10k` or `10km`
  - Half marathon: `half`, `half-marathon`, `21k`, `21km`, `21.1k`, `21.1km` or `"half marathon"`
- `--race-date`: `YYYY-MM-DD`
- `--days`: training days, min 3, `tue,thu,sun` or `tuesday,thursday,sunday`
- `--long-run-day`: one of the training days, e.g. `sun`
- `--start-date`: `YYYY-MM-DD`, default: today in the runner's time zone
- `--time-zone`: default: `Europe/London`
- `--race-time`: default: 30:00
- `--race-distance`: default: 5 km
- `--html`: saves the plan as a page instead of printing it, e.g. `--html plan.html`

Run `python -m scheduler --help` for details.

## Test it

```bash
pytest
ruff format --check . && ruff check .
```

Unit tests check the plan rules (mostly on the 5k plan). Property tests (Hypothesis) generate hundreds of runners, goals and dates and check every plan follows key rules: no back-to-back hard sessions, no sessions outside the plan dates, plan length and intervals ≤ tempo ≤ easy. Week progress also has property tests. CI runs Ruff and pytest on every pull request.

## How it's organised

```
src/scheduler/
  plan.py           Runner, RaceGoal, Session, Week, Plan, CompletedRun
  config.py         goal profiles and rules (coach-tunable numbers, no logic)
  distances.py      how each session type's distance progresses and tapers
  session_rules.py  which session goes on which day
  generator.py      builds plans, checks for shortfalls, adapts plans
  cli.py            command line            ┐
  web.py            local web demo          ├ thin shells around the core
  report.py         HTML plan page          ┘
scripts/demo_adaptation.py
tests/unit/         tests for each module
tests/property/     Hypothesis property tests
```

The plan logic only lives in the core modules. The command line, web demo and HTML page just collect input and show results, so the same engine could sit behind an API.

- [DESIGN.md](DESIGN.md): code design, plan rules and open questions
- [docs/SYSTEM_DESIGN.md](docs/SYSTEM_DESIGN.md): how this would run as a service on AWS

## Known limitations

- The 10% weekly increase rule isn't enforced yet.
- The taper follows Monday–Sunday weeks, not the race date, so a plan for a Monday race can miss its peak long run. For an early week race last long run can land 1-2 days before the race.
- 4+ day plans get two quality sessions every week, including race week. This needs coach input.
- The minimum plan length is counted in calendar weeks so a plan starting late in a week can be a few days shorter than the minimum.
- The runner's race time is collected for pace suggestions, which aren't built yet.
- A plan's starting distances don't depend on the runner's current fitness.

## How I used AI

I built the core of this project myself: the plan model, session rules, distance progression, adaptation logic and the core tests. I used AI (Claude) to work faster and to check my thinking:

- **Design partner:** I talked through the core logic with Claude before coding, e.g. how distances progress, how adaptation should cut volume and which rules a plan must follow. I made the decisions and wrote the code.
- **Tests:** the core unit tests and first property tests were written by me. To speed up the work, the rest of the tests (CLI, web demo, plan page, week progress) were written by Claude, then reviewed and adjusted by me.
- **PR review:** pull requests that change code get an automated Claude review (`.github/workflows/claude-review.yml`), added from PR #6. A few review runs failed and before PR #25 it didn't re-run after fix commits. It flagged real bugs, e.g. adaptation shrinking sessions to 0 km and a divide-by-zero for weeks with no sessions. I decided which suggestions to implement and which to leave out.
- **Demos built by Claude:** the HTML plan page (`report.py`), the web demo (`web.py`) and the adaptation demo script, so I could spend my time on the core logic.
- **CLI:** built by Claude from my requirements (inputs, defaults, error handling), then reviewed and adjusted by me.
- **System design:** I worked through the design with Claude as a sounding board. It proposed options based on my thinking and the context I gave it: what I know about the app and how I imagine the system working. It also challenged my choices. I made the decisions and wrote the final document in my own words.
- **Codebase review:** I ran a full review of the repo with Claude, then fixed some of the flagged issues.

The demo pages' styling is inspired by the Runna app, to show how the engine's output could look in a product. Personal project, not affiliated with Runna.