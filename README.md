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

Unit tests check each plan rule. Property tests (Hypothesis) generate hundreds of runners, goals and dates and check every plan follows the rules. CI runs Ruff and pytest on every pull request.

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
## How I used AI

I built the core of this project myself: the plan model, session rules, distance progression, adaptation logic and most of the tests. I used AI (Claude) to work faster and to check my thinking:

- **Design partner:** I talked through the core logic with Claude before coding, e.g. how distances progress, how adaptation should cut volume and which rules a plan must follow. I made the decisions and wrote the code.
- **Tests:** to speed up the work, some tests were written with AI help, then reviewed and adjusted by me.
- **PR review:** every pull request gets an automated Claude review (`.github/workflows/claude-review.yml`). It flagged real bugs, e.g. a divide-by-zero in the distance progression. I decided which suggestions to implement and which to leave out.
- **Demos built by Claude:** the HTML plan page (`report.py`), the web demo (`web.py`) and the adaptation demo script, so I could spend my time on the core logic.
- **CLI:** built by Claude from my requirements (inputs, defaults, error handling), then reviewed and adjusted by me.
- **System design:** I worked through the design with Claude as a sounding board. It proposed options based on my thinking and the context I gave it: what I know about the app and how I imagine the system working. It also challenged my choices. I made the decisions and wrote the final document in my own words.

The demo pages' styling is inspired by the Runna app, to show how the engine's output could look in a product. Personal project, not affiliated with Runna.