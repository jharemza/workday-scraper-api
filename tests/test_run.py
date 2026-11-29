import json

from click.testing import CliRunner

import run


def test_scrape_cli_exits_zero_for_complete_run(monkeypatch):
    expected = {
        "success": True,
        "expected_institution_ids": ["Test"],
        "institutions": [{"company": "Test"}],
    }
    monkeypatch.setattr(run, "run_scrape", lambda _targets: expected)

    result = CliRunner().invoke(run.cli, ["scrape", "--companies", "Test"])

    assert result.exit_code == 0
    assert json.loads(result.output) == expected


def test_scrape_cli_exits_nonzero_for_required_institution_failure(monkeypatch):
    expected = {
        "success": False,
        "expected_institution_ids": ["Test"],
        "institutions": [{"company": "Test", "status": "http_failure"}],
    }
    monkeypatch.setattr(run, "run_scrape", lambda _targets: expected)

    result = CliRunner().invoke(run.cli, ["scrape", "--companies", "Test"])

    assert result.exit_code == 1
    assert json.loads(result.output) == expected


def test_scrape_cli_emits_complete_partial_result_before_nonzero_exit(monkeypatch):
    expected = {
        "success": False,
        "expected_institution_ids": ["Healthy", "Failed"],
        "institutions": [
            {
                "company": "Healthy",
                "institution_complete": True,
                "status": "complete",
            },
            {
                "company": "Failed",
                "institution_complete": False,
                "status": "http_failure",
            },
        ],
        "started_at_utc": "2026-11-29T12:00:00+00:00",
        "completed_at_utc": "2026-11-29T12:00:01+00:00",
    }
    monkeypatch.setattr(run, "run_scrape", lambda _targets: expected)

    result = CliRunner().invoke(
        run.cli,
        ["scrape", "--companies", "Healthy", "--companies", "Failed"],
    )

    assert result.exit_code == 1
    assert json.loads(result.output) == expected
