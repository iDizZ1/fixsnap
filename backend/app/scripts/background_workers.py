"""Запуск и надзор фоновых задач FixSnap."""

import argparse
import json
import logging
import os
import signal
import subprocess
import sys
from dataclasses import asdict
from pathlib import Path
from subprocess import Popen
from threading import Event
from time import monotonic, time

from app.core.deployment import DeploymentSettings, validate_deployment
from app.modules.notifications.config import stub_enabled
from app.scripts.worker_health import write_heartbeat

INTERVALS = {
    "documents": 2, "notifications": 2, "media-cleanup": 60, "document-cleanup": 300,
    "invitations": 60, "auth-cleanup": 300, "checkout-reminders": 300,
}

logger = logging.getLogger(__name__)
STOP_GRACE_SECONDS = 20


def emit(event, **fields):
    logger.info("%s", json.dumps({"event": event, **fields}, ensure_ascii=False))


def child(args):
    from app.scripts.worker_jobs import factory_for_workers, get_metrics, run_batch

    deployment = DeploymentSettings()
    if deployment.enabled:
        from sqlalchemy import text

        from app.db.schema import expected_head
        from app.db.session import get_engine

        with get_engine().connect() as connection:
            if list(connection.scalars(text("SELECT version_num FROM alembic_version"))) != [
                expected_head(deployment.alembic_config),
            ]:
                raise RuntimeError("Схема базы данных не готова")
    factory = factory_for_workers()
    if args.read_stats:
        print(json.dumps(get_metrics(args.job, factory)), flush=True)
        return 0
    batch = run_batch(args.job, factory, args.limit, args.after_id)
    batch.metrics = get_metrics(args.job, factory)
    print(json.dumps(asdict(batch)), flush=True)
    return 0


def kill_tree(process):
    if os.name == "nt":
        subprocess.run(
            ["taskkill", "/T", "/F", "/PID", str(process.pid)],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=5, check=False,
        )
        if process.poll() is None:
            process.kill()
    else:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass


def run_child(args, stopped, cursor):
    command = [sys.executable, "-m", "app.scripts.background_workers", args.job,
               "--read-stats" if args.stats else "--run-batch", "--limit", str(args.limit)]
    if cursor is not None:
        command.extend(["--after-id", cursor])
    if args.stub:
        command.append("--stub")
    platform = ({"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if os.name == "nt"
                else {"start_new_session": True})
    with Popen(command, stdout=subprocess.PIPE, encoding="utf-8", **platform) as process:
        deadline = monotonic() + args.timeout
        stop_deadline = None
        while True:
            now = monotonic()
            if stopped.is_set() and stop_deadline is None:
                stop_deadline = min(deadline, now + STOP_GRACE_SECONDS)
            remaining = (stop_deadline if stop_deadline is not None else deadline) - now
            if remaining <= 0:
                try:
                    kill_tree(process)
                except (OSError, subprocess.TimeoutExpired):
                    if process.poll() is None:
                        process.kill()
                return None, "STOPPED" if stopped.is_set() else "DEADLINE_EXCEEDED"
            try:
                output, _ = process.communicate(timeout=min(remaining, 0.25))
            except subprocess.TimeoutExpired:
                continue
            if process.returncode:
                return None, "BATCH_FAILED"
            try:
                return json.loads(output), None
            except ValueError:
                return None, "INVALID_BATCH_RESULT"


def supervise(args):
    stopped = Event()

    def stop(_signum, _frame):
        stopped.set()

    signal.signal(signal.SIGINT, stop)
    signal.signal(signal.SIGTERM, stop)
    cursor = None
    last_success = None
    heartbeat = getattr(args, "heartbeat_file", None)
    if heartbeat is not None:
        write_heartbeat(heartbeat, args.job, last_success)
    while not stopped.is_set():
        started = monotonic()
        result, error = run_child(args, stopped, cursor)
        if error == "STOPPED":
            emit("worker_stopped", job=args.job, last_success_at=last_success)
            return 0
        if error:
            emit("worker_error", job=args.job, code=error, errors=1,
                 last_success_at=last_success)
            if not args.poll:
                return 1
        elif args.stats:
            print(json.dumps(result), flush=True)
            return 0
        else:
            if result["errors"] == 0:
                last_success = int(time())
                if heartbeat is not None:
                    write_heartbeat(heartbeat, args.job, last_success)
            cursor = result["next_cursor"]
            emit("worker_batch", job=args.job, counts=result["counts"], errors=result["errors"],
                 metrics=result["metrics"], last_success_at=last_success,
                 elapsed_ms=round((monotonic() - started) * 1000))
            if not args.poll:
                return int(result["errors"] > 0)
            if result["more"]:
                continue
        stopped.wait(args.interval)
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("job", choices=INTERVALS)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--once", action="store_true", help="Выполнить одну пачку")
    mode.add_argument("--poll", action="store_true", help="Обрабатывать пачки непрерывно")
    mode.add_argument("--stats", action="store_true", help="Показать текущее состояние")
    mode.add_argument("--run-batch", action="store_true", help=argparse.SUPPRESS)
    mode.add_argument("--read-stats", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--after-id", help=argparse.SUPPRESS)
    parser.add_argument("--stub", action="store_true", help="Разрешить локальную имитацию")
    parser.add_argument("--heartbeat-file", type=Path,
                        help="Локальный файл последнего успешного цикла --poll")
    parser.add_argument("--limit", type=int, default=20)
    parser.add_argument("--timeout", type=int, default=600, help="Срок выполнения пачки в секундах")
    parser.add_argument("--interval", type=int, help="Пауза после пустой пачки или ошибки")
    args = parser.parse_args()
    if args.interval is None:
        args.interval = INTERVALS[args.job]
    if not (1 <= args.limit <= 500 and 1 <= args.timeout <= 3600
            and 1 <= args.interval <= 3600):
        parser.error("Проверьте предел пачки (1–500) и интервалы (1–3600 с)")
    if args.heartbeat_file is not None and not args.poll:
        parser.error("Heartbeat доступен только в режиме --poll")
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    try:
        diagnostic = args.stats or args.read_stats
        if args.job == "notifications" and not diagnostic and not (args.stub and stub_enabled()):
            parser.error("Для обработки уведомлений нужен явно включённый локальный --stub")
        if args.run_batch or args.read_stats:
            return child(args)
        validate_deployment(DeploymentSettings())
        return supervise(args)
    except Exception as error:
        emit("worker_error", job=args.job, code=type(error).__name__, errors=1)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
