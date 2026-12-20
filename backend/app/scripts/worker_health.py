"""Локальный heartbeat worker; не содержит доменных данных или секретов."""

import argparse
import json
import os
from pathlib import Path
from time import time


def write_heartbeat(path: Path, job: str, last_success_at: int | None) -> None:
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps({
        "job": job, "last_success_at": last_success_at,
    }), encoding="utf-8")
    os.replace(temporary, path)


def healthy(path: Path, job: str, max_age: int, now: float) -> bool:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
        last_success = payload["last_success_at"]
        return (
            payload["job"] == job and type(last_success) is int
            and 0 <= now - last_success <= max_age
        )
    except (OSError, ValueError, TypeError, KeyError):
        return False


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("job")
    parser.add_argument("heartbeat", type=Path)
    parser.add_argument("--max-age", type=int, default=960)
    args = parser.parse_args()
    if args.max_age <= 0:
        parser.error("Возраст heartbeat должен быть положительным")
    return 0 if healthy(args.heartbeat, args.job, args.max_age, time()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
