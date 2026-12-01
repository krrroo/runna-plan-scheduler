"""Renders a training plan as a self-contained HTML page.

Built with Claude, as a quick way to visualise a generated plan. The styling is
inspired by the Runna app. The plan logic itself lives in the generator.
"""

import re
from datetime import date, timedelta
from html import escape

from scheduler.plan import CompletedRun, Plan, RaceGoal, WeekProgress

SESSION_LABELS = {
    "easy": "Easy Run",
    "tempo": "Tempo",
    "intervals": "Intervals",
    "long": "Long Run",
    "race": "Race",
}

STYLE = """
:root {
  color-scheme: dark;
  --page: #181b21; --card: #252b34; --card-border: #2c333e; --line: #39424f;
  --week-bg: #181b21; --week-border: #262c35; --race-border: #f8fafc; --shadow: none;
  --text: #f8fafc; --soft: #e2e8f0; --muted: #8b95a5;
  --pill-bg: #e2e8f0; --pill-text: #181b21;
  --button-bg: #ffffff; --button-text: #181b21;
  --bar: #213b22; --ghost: rgba(139, 149, 165, 0.16); --ghost-line: #8b95a5;
  --segment: #1d3a18; --segment-done: #3fae4a;
  --easy: linear-gradient(180deg, #e5c30e, #4bba27);
  --intervals: linear-gradient(180deg, #d5312c, #e47c22);
  --tempo: linear-gradient(180deg, #e47c22, #ecc11a);
  --long: linear-gradient(180deg, #9b6fcf, #5c338d);
  --race: linear-gradient(180deg, #e8604a, #f2a07e);
  --accent: #d9583f;
}
@media (prefers-color-scheme: light) {
  :root {
    color-scheme: light;
    --page: #f3f5f7; --card: #ffffff; --card-border: #eceef2; --line: #e4e7ec;
    --week-bg: #ffffff; --week-border: #eceef2; --race-border: #4c9c53;
    --shadow: 0 2px 12px rgba(16, 24, 40, 0.06);
    --text: #16181d; --soft: #2b2f36; --muted: #6b7280;
    --pill-bg: #16181d; --pill-text: #ffffff;
    --button-bg: #16181d; --button-text: #ffffff;
    --bar: #8cc493; --ghost: rgba(107, 114, 128, 0.12); --ghost-line: #4b5563;
    --segment: #d3d7df; --segment-done: #4c9c53;
  }
}
* { box-sizing: border-box; }
body {
  margin: 0; padding: 32px 16px 56px; background: var(--page); color: var(--text);
  font: 16px/1.4 "Inter", -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
  -webkit-font-smoothing: antialiased;
}
main { max-width: 1040px; margin: 0 auto; }
[hidden] { display: none !important; }
header { text-align: center; margin-bottom: 28px; }
header h1 { font-size: 26px; font-weight: 700; margin: 0 0 6px; letter-spacing: -0.01em; }
header p { color: var(--muted); margin: 0; }
.card {
  background: var(--card); border: 1px solid var(--card-border); border-radius: 16px;
  padding: 22px 22px 18px; box-shadow: var(--shadow);
}
.card h2 { font-size: 20px; font-weight: 700; margin: 0 0 18px; }
.overview { max-width: 640px; margin: 0 auto 36px; }
.chart { display: grid; grid-template-columns: 1fr auto; column-gap: 12px; }
.plot {
  display: flex; align-items: flex-end; height: 200px; padding: 8px 6px 0;
  border: 1.5px dashed var(--line); border-radius: 14px;
}
.slot {
  position: relative; flex: 1; height: 100%; display: flex; align-items: flex-end;
  justify-content: center; border-right: 1.5px dashed var(--line); padding: 0 3px;
}
.slot:last-child { border-right: 0; }
.fill {
  position: relative; z-index: 1; width: 100%; max-width: 34px;
  background: var(--bar); border-radius: 6px 6px 0 0;
}
.ghost {
  position: absolute; bottom: 0; left: 50%; transform: translateX(-50%);
  width: calc(100% - 6px); max-width: 34px; background: var(--ghost);
  border: 1.5px dashed var(--ghost-line); border-bottom: 0; border-radius: 6px 6px 0 0;
}
.axis {
  display: flex; flex-direction: column; justify-content: space-between;
  color: var(--muted); font-size: 13px; padding: 2px 0 0; text-align: right;
}
.weeks-axis { display: flex; margin-top: 8px; padding: 0 6px; }
.weeks-axis span { flex: 1; text-align: center; color: var(--muted); font-size: 13px; }
.chart-legend { display: flex; gap: 18px; color: var(--muted); font-size: 13px; margin-top: 12px; }
.chart-legend i {
  display: inline-block; width: 12px; height: 12px; border-radius: 3px;
  margin-right: 6px; vertical-align: -1px;
}
.stat { display: flex; align-items: center; gap: 16px; padding: 14px 0; }
.stat + .stat { border-top: 1px solid var(--line); }
.ring {
  width: 48px; height: 48px; border-radius: 50%; border: 2.5px solid var(--line);
  display: grid; place-items: center; color: var(--soft); flex: none;
}
.stat small { display: block; color: var(--muted); font-size: 14px; }
.stat b { font-size: 19px; }
.weeks { display: grid; grid-template-columns: repeat(auto-fill, minmax(320px, 1fr)); gap: 16px; }
.week { background: var(--week-bg); border: 1px solid var(--week-border); }
.week.race-week { border: 2px solid var(--race-border); }
.dates { color: var(--muted); font-size: 14px; }
.week h3 {
  font-size: 24px; font-weight: 700; margin: 2px 0 14px;
  display: flex; flex-wrap: wrap; gap: 8px; align-items: center;
}
.pill {
  background: var(--pill-bg); color: var(--pill-text); border-radius: 999px; padding: 3px 10px;
  font-size: 11px; font-weight: 700; letter-spacing: 0.04em;
}
.pill.shortfall, .pill.behind { background: var(--accent); color: #ffffff; }
.pill.on-track { background: var(--segment-done); color: #ffffff; }
.pill.this-week { background: transparent; color: var(--text); border: 1.5px solid var(--line); }
.progress { margin-bottom: 20px; }
.progress h2 { display: flex; flex-wrap: wrap; gap: 10px; align-items: center; }
.segments { display: flex; gap: 5px; margin-bottom: 10px; }
.segments span { flex: 1; height: 5px; border-radius: 3px; background: var(--segment); }
.segments span.done { background: var(--segment-done); }
.totals {
  display: flex; flex-wrap: wrap; justify-content: space-between; gap: 4px 12px;
  color: var(--muted); font-size: 14px;
}
.totals span { white-space: nowrap; }
.totals b { color: var(--text); }
.sessions { margin-top: 12px; border-top: 1px solid var(--line); }
.session {
  display: grid; grid-template-columns: 44px 18px 1fr auto; gap: 12px; align-items: center;
  padding: 13px 0; border-bottom: 1px solid var(--line);
}
.session:last-child { border-bottom: 0; }
.session .day { color: var(--muted); }
.square { width: 18px; height: 18px; border-radius: 5px; }
.session .km { color: var(--soft); }
s.old { color: var(--muted); margin-right: 6px; font-size: 14px; }
.empty { color: var(--muted); font-size: 14px; padding: 14px 0 4px; }
.notice { max-width: 640px; margin: 0 auto 20px; padding: 0; overflow: hidden; }
.notice .bar {
  background: var(--accent); color: #ffffff; font-weight: 600; padding: 12px 22px;
  display: flex; align-items: center; gap: 10px;
}
.notice p { margin: 0; padding: 16px 22px 0; color: var(--soft); }
.notice .actions { display: flex; flex-wrap: wrap; gap: 10px; padding: 16px 22px 20px; }
.notice .actions:empty { padding: 0 0 18px; }
button {
  font: inherit; font-weight: 600; border-radius: 999px; padding: 11px 22px; cursor: pointer;
  background: var(--button-bg); color: var(--button-text); border: 1.5px solid var(--button-bg);
}
button.secondary { background: transparent; color: var(--text); border-color: var(--line); }
button:focus-visible { outline: 3px solid var(--accent); outline-offset: 2px; }
.back { color: var(--muted); text-decoration: none; font-weight: 600; font-size: 15px; }
.back:hover { color: var(--text); }
"""

ROUTE_ICON = (
    '<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
    'stroke-width="2" stroke-linecap="round"><circle cx="6" cy="5" r="2"/><circle cx="18" '
    'cy="19" r="2"/><path d="M8 5h8a3.5 3.5 0 0 1 0 7H8a3.5 3.5 0 0 0 0 7h8"/></svg>'
)
SHOE_ICON = (
    '<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
    'stroke-width="2" stroke-linejoin="round"><path d="M3 16v-5l4-3 3 3h3l7 3a2 2 0 0 1 1 2v0H3z"/>'
    '<path d="M3 19h18"/></svg>'
)
CLOCK_ICON = (
    '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
    'stroke-width="2.2" stroke-linecap="round"><circle cx="12" cy="13" r="8"/>'
    '<path d="M12 9v4l2.5 2M9 2h6"/></svg>'
)

# Swaps between the plan before and after adaptation
SWITCH_SCRIPT = """
<script>
  const views = { before: document.getElementById("before"), after: document.getElementById("after") };
  function show(name) {
    views.before.hidden = name !== "before";
    views.after.hidden = name !== "after";
    window.scrollTo({ top: 0 });
  }
  document.getElementById("adapt").addEventListener("click", () => show("after"));
  document.getElementById("undo").addEventListener("click", () => show("before"));
  document.getElementById("keep").addEventListener("click", () => {
    document.getElementById("prompt-text").textContent =
      "Your plan stays the same. Next week may feel like a big step up from what you ran, " +
      "so listen to your body.";
    document.getElementById("prompt-actions").replaceChildren();
  });
</script>
"""


def _km(value: float) -> str:
    """Formats 5.0 as '5km' and 4.5 as '4.5km', like the app."""
    return f"{round(value, 2):g}km"


def _date_range(start: date) -> str:
    end = start + timedelta(days=6)
    return f"{start.day} {start:%b} - {end.day} {end:%b}"


def _display_name(name: str) -> str:
    """Turns a profile name like 'HalfMarathon' into 'Half Marathon'."""
    return re.sub(r"(?<=[a-z])(?=[A-Z])", " ", name)


def _changed(old: float | None, new: float, fmt, bold: bool = False) -> str:
    """Formats `new`; if it differs from `old`, shows the old value struck through first."""
    text = f"<b>{fmt(new)}</b>" if bold else fmt(new)
    if old is None or abs(old - new) < 0.01:
        return text
    return f'<s class="old">{fmt(old)}</s>{text}'


def _week_card(
    number: int,
    week,
    original_week,
    run_dates: set[date] | None,
    is_race_week: bool,
    is_shortfall: bool,
    is_this_week: bool = False,
) -> str:
    total = week.total_plan_distance()
    old_km = {s.date: s.distance_km for s in original_week.sessions} if original_week else {}
    old_total = original_week.total_plan_distance() if original_week else None
    done = [s for s in week.sessions if run_dates and s.date in run_dates]

    if week.sessions:
        segments = "".join(
            '<span class="done"></span>' if s in done else "<span></span>" for s in week.sessions
        )
        segments = f'<div class="segments">{segments}</div>'
        rows = "".join(
            f'<div class="session"><span class="day">{s.date:%a}</span>'
            f'<span class="square" style="background: var(--{s.session_type})"></span>'
            f"<span>{escape(SESSION_LABELS.get(s.session_type, s.session_type))}</span>"
            f'<span class="km">{_changed(old_km.get(s.date), s.distance_km, _km)}</span></div>'
            for s in week.sessions
        )
    else:
        segments = ""
        rows = '<div class="empty">No workouts this week: the plan starts next week.</div>'

    pills = ""
    if is_this_week:
        pills += '<span class="pill this-week">THIS WEEK</span>'
    if is_race_week:
        pills += '<span class="pill">RACE WEEK</span>'
    if is_shortfall:
        pills += '<span class="pill shortfall">SHORTFALL</span>'
    workouts = f"{len(done)}/{len(week.sessions)}" if run_dates is not None else len(week.sessions)
    total_text = _changed(old_total, total, lambda km: f"{km:.2f}km", bold=True)
    classes = "card week" + (" race-week" if is_race_week else "")
    return (
        f'<section class="{classes}">'
        f'<div class="dates">{_date_range(week.start_date)}</div>'
        f"<h3>Week {number}{pills}</h3>"
        f"{segments}"
        f'<div class="totals"><span>Workouts: <b>{workouts}</b></span>'
        f"<span>Distance: {total_text}</span></div>"
        f'<div class="sessions">{rows}</div></section>'
    )


def _plan_view(
    plan: Plan,
    goal: RaceGoal,
    *,
    original: Plan | None,
    runs: list[CompletedRun] | None,
    shortfall_week: int | None,
    top: str,
    progress: WeekProgress | None = None,
    progress_week: int | None = None,
) -> str:
    """The page body for one plan: optional cards on top, the overview and the weeks."""
    week_totals = [week.total_plan_distance() for week in plan.weeks]
    old_totals = [week.total_plan_distance() for week in original.weeks] if original else []
    peak = max(week_totals + old_totals, default=0.0)
    session_count = sum(len(week.sessions) for week in plan.weeks)
    run_dates = {run.date for run in runs} if runs is not None else None

    def height(km: float) -> str:
        return f"{(km / peak * 100) if peak else 0:.1f}%"

    bars = ""
    for n, total in enumerate(week_totals, start=1):
        ghost = ""
        if original and abs(old_totals[n - 1] - total) >= 0.01:
            ghost = f'<div class="ghost" style="height: {height(old_totals[n - 1])}"></div>'
        bars += (
            f'<div class="slot" title="Week {n}: {total:.1f}km">{ghost}'
            f'<div class="fill" style="height: {height(total)}"></div></div>'
        )
    week_numbers = "".join(f"<span>{n}</span>" for n in range(1, len(plan.weeks) + 1))
    axis = f"<span>{peak:.0f}km</span><span>{peak / 2:.0f}km</span><span>0km</span>"
    legend = (
        '<div class="chart-legend"><span><i style="background: var(--bar)"></i>Adapted plan</span>'
        '<span><i style="background: var(--ghost); border: 1.5px dashed var(--ghost-line)">'
        "</i>Original plan</span></div>"
        if original
        else ""
    )
    weeks = "".join(
        _week_card(
            n,
            week,
            original.weeks[n - 1] if original else None,
            run_dates,
            is_race_week=(n == len(plan.weeks)),
            is_shortfall=(shortfall_week == n - 1),
            is_this_week=(progress is not None and progress_week == n - 1),
        )
        for n, week in enumerate(plan.weeks, start=1)
    )
    progress_card = (
        _progress_card(progress_week + 1, progress)
        if progress is not None and progress_week is not None
        else ""
    )
    distance = sum(week_totals)
    distance_text = _changed(
        sum(old_totals) if original else None, distance, lambda km: f"{km:.0f}km"
    )
    return f"""
<header>
<h1>{escape(_display_name(goal.profile.name))} plan</h1>
<p>Race on {goal.race_date:%A} {goal.race_date.day} {goal.race_date:%B %Y}</p>
</header>
{top}
{progress_card}
<section class="card overview">
<h2>Plan overview</h2>
<div class="chart">
<div class="plot">{bars}</div><div class="axis">{axis}</div>
<div class="weeks-axis">{week_numbers}</div><span></span>
</div>
{legend}
<div class="stat"><span class="ring">{SHOE_ICON}</span>
<span><small>Plan</small><b>{len(plan.weeks)} weeks · {session_count} workouts</b></span></div>
<div class="stat"><span class="ring">{ROUTE_ICON}</span>
<span><small>Plan distance</small><b>{distance_text}</b></span></div>
</section>
<div class="weeks">{weeks}</div>
"""


def _progress_card(number: int, progress: WeekProgress) -> str:
    """The 'this week so far' card, from a WeekProgress the generator worked out."""
    status = (
        '<span class="pill on-track">ON TRACK</span>'
        if progress.on_track
        else '<span class="pill behind">FALLING BEHIND</span>'
    )
    segments = "".join(
        '<span class="done"></span>' if i < progress.sessions_done else "<span></span>"
        for i in range(progress.sessions_total)
    )
    distance = f"{round(progress.actual_km, 2):g}/{round(progress.planned_km, 2):g}km"
    return (
        f'<section class="card overview progress"><h2>Week {number} so far{status}</h2>'
        f'<div class="segments">{segments}</div>'
        f'<div class="totals"><span>Workouts: <b>{progress.sessions_done}/'
        f"{progress.sessions_total}</b></span>"
        f"<span>Distance so far: <b>{distance}</b></span></div></section>"
    )


def _notice(
    title: str, text: str, actions: str = "", text_id: str = "", actions_id: str = ""
) -> str:
    text_attr = f' id="{text_id}"' if text_id else ""
    actions_attr = f' id="{actions_id}"' if actions_id else ""
    return (
        f'<section class="card notice"><div class="bar">{CLOCK_ICON}{escape(title)}</div>'
        f"<p{text_attr}>{escape(text)}</p>"
        f'<div class="actions"{actions_attr}>{actions}</div></section>'
    )


def html_page(title: str, body: str) -> str:
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(title)}</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;600;700&display=swap" rel="stylesheet">
<style>{STYLE}</style>
</head>
<body>
{body}
</body>
</html>
"""


def render_plan_html(
    plan: Plan,
    goal: RaceGoal,
    *,
    runs: list[CompletedRun] | None = None,
    original: Plan | None = None,
    notice: str | None = None,
    shortfall_week: int | None = None,
    back_href: str | None = None,
    progress: WeekProgress | None = None,
    progress_week: int | None = None,
) -> str:
    """Returns a full HTML page showing the plan overview and each week's sessions.

    `runs` marks completed sessions (a run on the session's date). For an adapted plan,
    pass the plan before adaptation as `original`: changed distances are shown with the
    old value struck through. `notice` adds a banner, and `shortfall_week` (0-based)
    marks the week that was missed. `back_href` adds a link back, e.g. to a form.
    `progress` (from `PlanGenerator.week_progress`) adds a "so far" card for week
    `progress_week` (0-based).
    """
    top = _notice("Plan adapted", notice) if notice else ""
    body = _plan_view(
        plan,
        goal,
        original=original,
        runs=runs,
        shortfall_week=shortfall_week,
        top=top,
        progress=progress,
        progress_week=progress_week,
    )
    back = f'<a class="back" href="{escape(back_href)}">&larr; New plan</a>' if back_href else ""
    return html_page(f"{_display_name(goal.profile.name)} plan", f"<main>{back}{body}</main>")


def render_adaptation_html(
    plan: Plan,
    adapted: Plan,
    goal: RaceGoal,
    *,
    runs: list[CompletedRun],
    shortfall_week: int,
    summary: str,
    progress_before: WeekProgress | None = None,
    progress_after: WeekProgress | None = None,
    progress_week: int | None = None,
) -> str:
    """Returns a demo page that asks the runner whether to adapt after a shortfall.

    `progress_before` and `progress_after` are the current week's progress against the
    original and the adapted plan, shown as a "so far" card for week `progress_week`.

    Both plans are already computed by the generator. "Adapt plan" switches to the
    adapted one, "Keep my plan" keeps the original, and "Back" returns to the question.
    """
    question = _notice(
        f"Week {shortfall_week + 1}: you ran less than planned",
        f"{summary} Do you want to adapt the rest of your plan? Easy, tempo and interval "
        "runs get shorter; long runs and the race stay the same.",
        actions='<button id="adapt">Adapt plan</button>'
        '<button id="keep" class="secondary">Keep my plan</button>',
        text_id="prompt-text",
        actions_id="prompt-actions",
    )
    answer = _notice(
        "Plan adapted",
        f"{summary} The rest of your plan is now shorter, so you can build back up safely.",
        actions='<button id="undo" class="secondary">Back to the question</button>',
    )
    before = _plan_view(
        plan,
        goal,
        original=None,
        runs=runs,
        shortfall_week=shortfall_week,
        top=question,
        progress=progress_before,
        progress_week=progress_week,
    )
    after = _plan_view(
        adapted,
        goal,
        original=plan,
        runs=runs,
        shortfall_week=shortfall_week,
        top=answer,
        progress=progress_after,
        progress_week=progress_week,
    )
    body = f'<main id="before">{before}</main><main id="after" hidden>{after}</main>{SWITCH_SCRIPT}'
    return html_page(f"{_display_name(goal.profile.name)} plan", body)
