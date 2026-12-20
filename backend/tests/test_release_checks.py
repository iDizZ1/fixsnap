"""Проверки допуска релиза без сети и доступа к GitHub."""

import importlib.util
import json
from pathlib import Path
from urllib.parse import urlparse

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "ops/deploy/check-github-checks.py"
spec = importlib.util.spec_from_file_location("check_github_checks", SCRIPT)
checks = importlib.util.module_from_spec(spec)
spec.loader.exec_module(checks)
SHA = "a" * 40


class Response:
    def __init__(self, value):
        self.value = value

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def read(self):
        return json.dumps(self.value).encode()


@pytest.fixture
def github(monkeypatch):
    monkeypatch.setenv("GITHUB_REPOSITORY", "example/fixsnap")
    monkeypatch.setenv("GITHUB_SHA", SHA)
    monkeypatch.setenv("GH_TOKEN", "do-not-log-this-token")
    state = {"branch": SHA, "conclusion": "success", "job": "success", "sha": SHA}
    names = list(checks.REQUIRED)

    def request(req, timeout):
        path = urlparse(req.full_url).path
        if path.endswith("/branches/master"):
            return Response({"commit": {"sha": state["branch"]}})
        if "/workflows/" in path:
            workflow = path.split("/workflows/")[1].split("/")[0]
            return Response({"workflow_runs": [{"id": names.index(workflow) + 1,
                "head_sha": state["sha"], "head_branch": "master", "status": "completed",
                "conclusion": state["conclusion"], "run_attempt": 1}]})
        run_id = int(path.split("/runs/")[1].split("/")[0])
        return Response({"jobs": [{"name": name, "conclusion": state["job"]}
                                  for name in checks.REQUIRED[names[run_id - 1]]]})

    monkeypatch.setattr(checks.urllib.request, "urlopen", request)
    return state


def test_release_checks_success(github):
    assert checks.main() == 0


@pytest.mark.parametrize(("field", "value"), [
    ("branch", "b" * 40), ("sha", "b" * 40),
    ("conclusion", "failure"), ("job", "failure"),
])
def test_release_checks_reject_unverified_sha(github, field, value, capsys):
    github[field] = value
    assert checks.main() == 1
    assert "do-not-log-this-token" not in capsys.readouterr().err
