"""Offline contract for daily source checks and fail-closed preview publication."""
from pathlib import Path
import yaml

ROOT = Path(__file__).resolve().parents[1]
def config():
    return yaml.load((ROOT / ".github/workflows/main.yml").read_text(), Loader=yaml.BaseLoader)

def test_daily_cadence_matches_36_hour_readiness_gate():
    schedule = config()["on"]["schedule"]
    assert schedule == [{"cron": "17 5 * * *"}]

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
