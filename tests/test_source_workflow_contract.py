"""Offline contract for daily source checks and fail-closed preview publication."""
from pathlib import Path
import yaml

ROOT = Path(__file__).resolve().parents[1]
def config():
    return yaml.load((ROOT / ".github/workflows/main.yml").read_text(), Loader=yaml.BaseLoader)

def test_daily_cadence_matches_36_hour_readiness_gate():
    schedule = config()["on"]["schedule"]
    assert schedule == [{"cron": "17 5 * * 1"}, {"cron": "17 5 * * 0,2-6"}]


def test_railway_release_only_on_weekly_schedule_or_explicit_run():
    jobs = config()["jobs"]
    gate = "(github.event_name != 'schedule' || github.event.schedule == '17 5 * * 1')"
    release = jobs["railway-release"]["if"]
    assert gate in release and "needs.sync.result == 'success'" in release
    sync_steps = jobs["sync"]["steps"]
    release_source = next(step for step in sync_steps if step.get("id") == "release_source")
    status_artifact = next(step for step in sync_steps if step.get("uses") == "actions/upload-artifact@v4")
    for step in (release_source, status_artifact):
        assert gate in step["if"] and "vars.SEPA_RAILWAY_RELEASE_ENABLED == 'true'" in step["if"]
    browser = [step for step in jobs["test"]["steps"] if step.get("name") in ("Navegador para las pruebas de interfaz", "Pruebas de interfaz en navegador")]
    assert len(browser) == 2 and all(step["if"] == gate for step in browser)

def test_integrity_precedes_commit_and_preview():
    steps = config()["jobs"]["sync"]["steps"]
    runs = [step.get("run", "") for step in steps]
    check = runs.index("python -m sepa_tools selftest")
    commit = next(i for i, run in enumerate(runs) if "git commit" in run)
    build = next(i for i, run in enumerate(runs) if "site/build_site.py" in run)
    built = next(i for i, step in enumerate(steps) if step.get("id") == "built")
    alert = runs.index("python -m sepa_tools check-run")
    assert check < commit < build < built < alert
    assert "continue-on-error" not in steps[check]
    assert "if" not in steps[check]
    assert steps[alert]["if"] == "always()"
    assert "git diff --cached --quiet" in runs[commit]

def test_pr_no_source_writes_and_preview_gate_remains():
    workflow = config()
    assert workflow["jobs"]["sync"]["if"] == "github.event_name != 'pull_request' && github.ref == 'refs/heads/main'"
    deploy = workflow["jobs"]["deploy"]
    assert deploy["environment"]["name"] == "github-pages"
    assert "needs.sync.outputs.built == 'true'" in deploy["if"]
