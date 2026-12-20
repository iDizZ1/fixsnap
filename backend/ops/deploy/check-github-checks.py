#!/usr/bin/env python3
"""Проверить последний push-запуск каждого обязательного workflow для SHA."""

import json
import os
import re
import sys
import urllib.error
import urllib.request

REQUIRED = {
    "python-ci.yml": {"Backend checks"},
    "android-ci.yml": {"Lint", "Tests", "Instrumented Tests on emulator", "Build debug APK"},
    "image-checks.yml": {"Container build and scan"},
}


def pages(url, field, headers):
    for page in range(1, 21):
        separator = "&" if "?" in url else "?"
        page_url = f"{url}{separator}per_page=100&page={page}"
        request = urllib.request.Request(page_url, headers=headers)
        with urllib.request.urlopen(request, timeout=15) as response:
            rows = json.load(response)[field]
        yield from rows
        if len(rows) < 100:
            return
    raise ValueError("Слишком много страниц")


def main():
    repo, sha = os.environ["GITHUB_REPOSITORY"], os.environ["GITHUB_SHA"]
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repo):
        raise ValueError("Некорректный репозиторий")
    if not re.fullmatch(r"[0-9a-f]{40}", sha):
        raise ValueError("Некорректный SHA")
    root = os.environ.get("GITHUB_API_URL", "https://api.github.com")
    headers = {"Authorization": f"Bearer {os.environ['GH_TOKEN']}",
               "Accept": "application/vnd.github+json"}
    branch_url = f"{root}/repos/{repo}/branches/master"
    branch_request = urllib.request.Request(branch_url, headers=headers)
    with urllib.request.urlopen(branch_request, timeout=15) as res:
        if json.load(res)["commit"]["sha"] != sha:
            print("SHA больше не является вершиной master", file=sys.stderr)
            return 1
    base = f"{root}/repos/{repo}/actions"
    for workflow, required in REQUIRED.items():
        url = f"{base}/workflows/{workflow}/runs?head_sha={sha}&event=push&branch=master"
        runs = [r for r in pages(url, "workflow_runs", headers)
                if r.get("head_sha") == sha and r.get("head_branch") == "master"]
        if not runs:
            print(f"Нет запуска {workflow} для выбранного SHA", file=sys.stderr)
            return 1
        run = max(runs, key=lambda row: row["id"])
        if run["status"] != "completed" or run["conclusion"] != "success":
            print(f"Последний запуск {workflow} не прошёл", file=sys.stderr)
            return 1
        jobs_url = f"{base}/runs/{run['id']}/attempts/{run['run_attempt']}/jobs"
        jobs = {j["name"]: j for j in pages(jobs_url, "jobs", headers)}
        if any(name not in jobs or jobs[name]["conclusion"] != "success" for name in required):
            print(f"Не пройдены обязательные задания {workflow}", file=sys.stderr)
            return 1
    print("Все обязательные проверки данного SHA прошли")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (KeyError, ValueError, OSError, urllib.error.URLError):
        print("Не удалось подтвердить проверки GitHub", file=sys.stderr)
        raise SystemExit(1) from None
