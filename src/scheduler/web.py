"""A small local web demo: a form to create a plan, shown with the plan page.

Built with Claude (AI-assisted) for demos. It is a third shell around the same core as
the CLI (and the API in docs/SYSTEM_DESIGN.md): it reads the form, builds Runner and
RaceGoal, calls PlanGenerator and renders the result. No plan logic lives here.

Run: python -m scheduler.web   (then open http://localhost:8000)
"""

import argparse
import webbrowser
from datetime import date, datetime
from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs
from zoneinfo import ZoneInfo

from scheduler.cli import GOALS, parse_race_time
from scheduler.generator import PlanGenerator
from scheduler.plan import RaceGoal, Runner
from scheduler.report import html_page, render_plan_html

DAY_NAMES = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
GOAL_CHOICES = {"5k": "5k", "10k": "10k", "half": "Half Marathon"}
DEFAULTS = {
    "goal": ["half"],
    "days": ["1", "3", "5", "6"],
    "long_run_day": ["6"],
    "race_time": ["30:00"],
    "race_distance": ["5"],
    "time_zone": ["Europe/London"],
}

FORM_STYLE = """
.form { max-width: 560px; margin: 0 auto; }
.field { display: block; margin-bottom: 22px; }
.field > span { display: block; color: var(--muted); font-size: 14px; margin-bottom: 8px; }
.row { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 0 14px; }
@media (max-width: 480px) { .row { grid-template-columns: minmax(0, 1fr); } }
input[type=date], input[type=text], select {
  width: 100%; min-width: 0; font: inherit; color: var(--text); background: var(--week-bg);
  border: 1.5px solid var(--line); border-radius: 12px; padding: 11px 12px;
}
.chips { display: flex; flex-wrap: wrap; gap: 8px; }
.chip input { position: absolute; opacity: 0; pointer-events: none; }
.chip span {
  display: inline-block; padding: 9px 16px; border-radius: 999px; cursor: pointer;
  border: 1.5px solid var(--line); color: var(--soft); font-weight: 600; font-size: 15px;
}
.chip input:checked + span { background: var(--button-bg); color: var(--button-text); border-color: var(--button-bg); }
.chip input:focus-visible + span { outline: 3px solid var(--accent); outline-offset: 2px; }
.error {
  background: var(--accent); color: #ffffff; border-radius: 12px; padding: 12px 16px;
  margin-bottom: 20px; font-weight: 600;
}
.optional { color: var(--muted); font-size: 13px; margin: -8px 0 14px; }
.form button { width: 100%; padding: 14px; font-size: 17px; }
"""

# Fills in the runner's time zone from the browser.
TIME_ZONE_SCRIPT = """
<script>
  try {
    document.getElementById("time_zone").value =
      Intl.DateTimeFormat().resolvedOptions().timeZone || "Europe/London";
  } catch (e) {}
</script>
"""


def _first(fields: dict[str, list[str]], name: str) -> str:
    return fields.get(name, [""])[0].strip()


def form_page(fields: dict[str, list[str]] | None = None, error: str | None = None) -> str:
    """Returns the 'create a plan' form, keeping any values already entered."""
    fields = {**DEFAULTS, **(fields or {})}
    goal = _first(fields, "goal")
    days = set(fields.get("days", []))
    long_run_day = _first(fields, "long_run_day")

    goal_chips = "".join(
        f'<label class="chip"><input type="radio" name="goal" value="{key}"'
        f"{' checked' if key == goal else ''}><span>{label}</span></label>"
        for key, label in GOAL_CHOICES.items()
    )
    day_chips = "".join(
        f'<label class="chip"><input type="checkbox" name="days" value="{i}"'
        f"{' checked' if str(i) in days else ''}><span>{name}</span></label>"
        for i, name in enumerate(DAY_NAMES)
    )
    long_run_options = "".join(
        f'<option value="{i}"{" selected" if str(i) == long_run_day else ""}>{name}</option>'
        for i, name in enumerate(DAY_NAMES)
    )

    def value(name: str) -> str:
        return escape(_first(fields, name), quote=True)

    error_html = f'<div class="error" role="alert">{escape(error)}</div>' if error else ""
    body = f"""<main class="form">
<header><h1>Create your plan</h1><p>Tell us about your race and your week.</p></header>
<form class="card" method="post" action="/plan">
{error_html}
<div class="field"><span>Goal</span><div class="chips">{goal_chips}</div></div>
<div class="row">
<label class="field"><span>Race date</span>
<input type="date" name="race_date" value="{value("race_date")}" required></label>
<label class="field"><span>Start date</span>
<input type="date" name="start_date" value="{value("start_date")}"></label>
</div>
<div class="field"><span>Training days (at least 3)</span><div class="chips">{day_chips}</div></div>
<label class="field"><span>Long run day</span>
<select name="long_run_day">{long_run_options}</select></label>
<div class="row">
<label class="field"><span>Recent race time (MM:SS)</span>
<input type="text" name="race_time" value="{value("race_time")}"></label>
<label class="field"><span>Recent race distance (km)</span>
<input type="text" name="race_distance" value="{value("race_distance")}"></label>
</div>
<p class="optional">Start date defaults to today. The race result isn't used yet.</p>
<input type="hidden" id="time_zone" name="time_zone" value="{value("time_zone")}">
<button type="submit">Create plan</button>
</form>
</main>
<style>{FORM_STYLE}</style>
{TIME_ZONE_SCRIPT}"""
    return html_page("Create your plan", body)


def _distance(text: str) -> float:
    try:
        return float(text or 5)
    except ValueError:
        raise ValueError(f"Race distance '{text}' isn't a number of km.") from None


def _day(text: str) -> int:
    """Turns a day number from the form ('0' = Monday) into an int."""
    if text not in {str(i) for i in range(7)}:
        raise ValueError(f"'{text}' isn't a valid day. Please pick days from the list.")
    return int(text)


def handle_form(fields: dict[str, list[str]]) -> tuple[int, str]:
    """Turns submitted form fields into a plan page (200) or the form with an error (400)."""
    try:
        goal_profile = GOALS.get(_first(fields, "goal"))
        if goal_profile is None:
            raise ValueError("Please choose a goal.")
        if not _first(fields, "race_date"):
            raise ValueError("Please choose a race date.")
        race_date = date.fromisoformat(_first(fields, "race_date"))
        training_days = tuple(sorted(_day(day) for day in fields.get("days", [])))
        runner = Runner(
            runner_id="web-demo",
            current_race_distance_km=_distance(_first(fields, "race_distance")),
            current_race_time=parse_race_time(_first(fields, "race_time") or "30:00"),
            training_days=training_days,
            long_run_day=_day(_first(fields, "long_run_day") or "6"),
            time_zone=_first(fields, "time_zone") or "Europe/London",
        )
        start_text = _first(fields, "start_date")
        start_date = (
            date.fromisoformat(start_text)
            if start_text
            else datetime.now(ZoneInfo(runner.time_zone)).date()
        )
        goal = RaceGoal(profile=goal_profile, race_date=race_date)
        plan = PlanGenerator().generate_training_plan(runner, goal, start_date)
    except (ValueError, argparse.ArgumentTypeError) as error:
        return 400, form_page(fields, str(error))
    return 200, render_plan_html(plan, goal, back_href="/")


class DemoHandler(BaseHTTPRequestHandler):
    def _send(self, status: int, html: str) -> None:
        body = html.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        if self.path in ("/", "/plan"):
            self._send(200, form_page())
        else:
            self._send(404, html_page("Not found", "<main><h1>Not found</h1></main>"))

    def do_POST(self) -> None:
        try:
            length = int(self.headers.get("Content-Length", 0))
            if length < 0:
                raise ValueError
        except ValueError:
            self._send(400, form_page(error="Something went wrong sending the form. Try again."))
            return
        fields = parse_qs(self.rfile.read(length).decode("utf-8"))
        self._send(*handle_form(fields))

    def log_message(self, format: str, *args) -> None:  # keep the terminal quiet
        pass


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="scheduler.web", description="Run the plan demo.")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--no-browser", action="store_true", help="don't open a browser")
    args = parser.parse_args(argv)

    try:
        server = ThreadingHTTPServer(("127.0.0.1", args.port), DemoHandler)
    except OSError:
        raise SystemExit(
            f"Port {args.port} is already in use. Try another one, e.g. --port {args.port + 1}"
        ) from None
    url = f"http://localhost:{args.port}"
    print(f"Plan demo running at {url} (Ctrl+C to stop)")
    if not args.no_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")


if __name__ == "__main__":
    main()
