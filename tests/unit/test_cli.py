import pytest

from scheduler.__main__ import main
from scheduler.cli import build_parser

BASE_ARGS = [
    "--goal",
    "5k",
    "--race-date",
    "2027-03-07",
    "--days",
    "tue,thu,sun",
    "--long-run-day",
    "sun",
]


def test_cli_prints_plan(capsys):
    code = main(BASE_ARGS + ["--start-date", "2026-12-14"])
    output = capsys.readouterr().out
    assert code == 0
    assert "Week 1" in output
    assert "race" in output


def test_cli_accepts_full_day_names_and_half_marathon(capsys):
    code = main(
        [
            "--goal",
            "half marathon",
            "--race-date",
            "2027-03-14",
            "--days",
            "tuesday,thursday,saturday,sunday",
            "--long-run-day",
            "sunday",
            "--start-date",
            "2026-12-07",
        ]
    )
    assert code == 0
    assert "HalfMarathon plan" in capsys.readouterr().out


def test_cli_reports_race_too_soon(capsys):
    # 4 weeks before a 5k race: at or below half the 8-week minimum
    code = main(BASE_ARGS + ["--start-date", "2027-02-14"])
    error = capsys.readouterr().err
    assert code == 1
    assert "too soon" in error


def test_cli_rejects_unknown_day():
    with pytest.raises(SystemExit) as exit_info:
        main(
            [
                "--goal",
                "5k",
                "--race-date",
                "2027-03-07",
                "--days",
                "tue,funday",
                "--long-run-day",
                "sun",
            ]
        )
    assert exit_info.value.code == 2


def test_cli_rejects_unsupported_goal(capsys):
    with pytest.raises(SystemExit) as exit_info:
        main(
            [
                "--goal",
                "marathon",
                "--race-date",
                "2027-03-07",
                "--days",
                "tue,thu,sun",
                "--long-run-day",
                "sun",
            ]
        )
    assert exit_info.value.code == 2
    assert "Please choose a different goal than 'marathon'" in capsys.readouterr().err


def test_cli_reports_zero_race_time(capsys):
    code = main(BASE_ARGS + ["--race-time", "0:00"])
    assert code == 1
    assert "Race time" in capsys.readouterr().err


def test_cli_reports_unknown_time_zone(capsys):
    code = main(BASE_ARGS + ["--time-zone", "Mars/Base"])
    assert code == 1
    assert "Unknown time zone" in capsys.readouterr().err


def test_cli_accepts_non_default_time_zone(capsys):
    code = main(BASE_ARGS + ["--start-date", "2026-12-14", "--time-zone", "Australia/Sydney"])
    assert code == 0
    assert "Week 1" in capsys.readouterr().out


def test_cli_time_zone_defaults_to_london():
    args = build_parser().parse_args(BASE_ARGS)
    assert args.time_zone == "Europe/London"


def test_cli_writes_html_plan(tmp_path, capsys):
    output = tmp_path / "plan.html"
    code = main(BASE_ARGS + ["--start-date", "2026-12-14", "--html", str(output)])
    assert code == 0
    assert "Race" in output.read_text(encoding="utf-8")
    assert "Plan saved" in capsys.readouterr().out


def test_cli_reports_unwritable_html_path(tmp_path, capsys):
    output = tmp_path / "missing-folder" / "plan.html"
    code = main(BASE_ARGS + ["--start-date", "2026-12-14", "--html", str(output)])
    assert code == 1
    assert "couldn't save the plan" in capsys.readouterr().err


def test_cli_rejects_seconds_over_59(capsys):
    with pytest.raises(SystemExit):
        main(BASE_ARGS + ["--race-time", "5:99"])
    assert "Seconds must be under 60" in capsys.readouterr().err


def test_cli_reports_duplicate_training_days(capsys):
    args = BASE_ARGS.copy()
    args[args.index("tue,thu,sun")] = "tue,tue,thu,sun"
    code = main(args + ["--start-date", "2026-12-14"])
    assert code == 1
    assert "Each training day can only be chosen once" in capsys.readouterr().err


def test_cli_notes_when_the_plan_starts_later(capsys):
    code = main(BASE_ARGS + ["--start-date", "2026-11-02"])
    assert code == 0
    assert "plans are at most 12 weeks" in capsys.readouterr().err


def test_cli_does_not_note_when_the_plan_starts_as_requested(capsys):
    code = main(BASE_ARGS + ["--start-date", "2026-12-14"])
    assert code == 0
    assert "Note:" not in capsys.readouterr().err


def test_cli_rejects_minutes_over_59_in_hours_format(capsys):
    with pytest.raises(SystemExit):
        main(BASE_ARGS + ["--race-time", "1:75:00"])
    assert "Minutes and seconds must be under 60" in capsys.readouterr().err
