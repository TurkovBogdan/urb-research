"""Фоновая сборка слепка: одна на установку, прогресс на диске, брошенная сборка опознаётся.

Планировщика на установке может не быть (бекенд, поднятый MCP-шимом, работает с ``--no-worker``),
а запрос не переживёт десятки секунд сборки — поэтому сборка идёт задачей asyncio в процессе
бекенда. Её состояние лежит файлом рядом с архивом: прогресс видят и перезагруженная страница, и
соседний процесс сервера. Замок — файл, созданный эксклюзивно: двойной клик и второй процесс
получают отказ, а замок умершего процесса снимается следующим запуском.
"""

from __future__ import annotations

import asyncio
import json
import os
import time
from collections.abc import Coroutine
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ValidationError

from src.core.loggers import get_logger
from src.core.process_table import Liveness, process_liveness, process_start_time
from src.core.utils.date import datetime_to_agent, utc_now
from src.modules.research.migration.naming import archive_name
from src.modules.research.migration.snapshot import build_snapshot
from src.modules.research.migration.storage import (
    lock_path,
    part_path,
    status_path,
    sweep_parts,
    taken_names,
)

_LOG = get_logger("research")

BuildState = Literal["running", "done", "failed", "interrupted"]

# Статус пишется на диск не чаще: порция строк уходит за миллисекунды, а странице хватает
# полсекунды свежести.
_PROGRESS_INTERVAL_SECONDS = 0.5

_BUILD_TASKS: set[asyncio.Task[None]] = set()


class BuildStatus(BaseModel):
    state: BuildState
    file_name: str
    started_at: str
    finished_at: str | None = None
    table: str | None = None
    rows_done: int = 0
    rows_total: int = 0
    error: str | None = None
    pid: int
    process_started_at: float | None = None


class BuildAlreadyRunningError(RuntimeError):
    """Сборка уже идёт — в этом процессе или в соседнем."""


async def start_build() -> BuildStatus:
    """Занять замок, назвать архив и запустить сборку фоном; ответить сразу."""
    pid = os.getpid()
    process_started_at = process_start_time(pid)
    _acquire_lock(pid, process_started_at)
    try:
        sweep_parts()
        status = BuildStatus(
            state="running",
            file_name=archive_name(datetime.now().astimezone(), taken_names()),
            started_at=datetime_to_agent(utc_now()),
            pid=pid,
            process_started_at=process_started_at,
        )
        _write_status(status)
    except BaseException:
        lock_path().unlink(missing_ok=True)
        raise
    _schedule(_run_build(status))
    return status


def current_status() -> BuildStatus | None:
    """Последняя сборка; «идёт» у процесса, которого больше нет, — прервана, следы убираются."""
    status = _read_status()
    if status is None or status.state != "running":
        return status
    if _process_alive(status.pid, status.process_started_at):
        return status
    interrupted = status.model_copy(
        update={"state": "interrupted", "finished_at": datetime_to_agent(utc_now())}
    )
    part_path(status.file_name).unlink(missing_ok=True)
    _write_status(interrupted)
    _drop_stale_lock()
    return interrupted


async def _run_build(status: BuildStatus) -> None:
    part = part_path(status.file_name)
    progress = _ProgressWriter(status)
    try:
        await build_snapshot(part, file_name=status.file_name, on_progress=progress.update)
        part.replace(part.with_name(status.file_name))
        progress.finish("done")
    except asyncio.CancelledError:
        part.unlink(missing_ok=True)
        progress.finish("interrupted")
        raise
    except Exception as error:
        _LOG.exception("research.migration: сборка %s упала", status.file_name)
        part.unlink(missing_ok=True)
        progress.finish("failed", error=f"{type(error).__name__}: {error}")
    finally:
        lock_path().unlink(missing_ok=True)


class _ProgressWriter:
    def __init__(self, status: BuildStatus) -> None:
        self._status = status
        self._written_at = 0.0

    async def update(self, table: str, rows_done: int, rows_total: int) -> None:
        self._status = self._status.model_copy(
            update={"table": table or None, "rows_done": rows_done, "rows_total": rows_total}
        )
        now = time.monotonic()
        if now - self._written_at < _PROGRESS_INTERVAL_SECONDS:
            return
        self._written_at = now
        await asyncio.to_thread(_write_status, self._status)

    def finish(self, state: BuildState, *, error: str | None = None) -> None:
        self._status = self._status.model_copy(
            update={"state": state, "error": error, "finished_at": datetime_to_agent(utc_now())}
        )
        _write_status(self._status)


def _schedule(coroutine: Coroutine[Any, Any, None]) -> None:
    task = asyncio.create_task(coroutine)
    _BUILD_TASKS.add(task)
    task.add_done_callback(_BUILD_TASKS.discard)


def _acquire_lock(pid: int, process_started_at: float | None) -> None:
    path = lock_path()
    for _ in range(2):
        try:
            descriptor = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        except FileExistsError:
            if _lock_holder_alive():
                raise BuildAlreadyRunningError from None
            path.unlink(missing_ok=True)
            continue
        with os.fdopen(descriptor, "w", encoding="utf-8") as lock:
            json.dump({"pid": pid, "process_started_at": process_started_at}, lock)
        return
    raise BuildAlreadyRunningError


def _lock_holder_alive() -> bool:
    """Жив ли тот, кто держит замок; нечитаемый замок — его только что создают, он занят."""
    try:
        holder = json.loads(lock_path().read_text(encoding="utf-8"))
    except FileNotFoundError:
        return False
    except (OSError, ValueError):
        return True
    return _process_alive(holder.get("pid", 0), holder.get("process_started_at"))


def _drop_stale_lock() -> None:
    if not _lock_holder_alive():
        lock_path().unlink(missing_ok=True)


def _process_alive(pid: int, process_started_at: float | None) -> bool:
    return pid > 0 and process_liveness(pid, start_time=process_started_at) is Liveness.ALIVE


def _read_status() -> BuildStatus | None:
    try:
        return BuildStatus.model_validate_json(status_path().read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None
    except (OSError, ValidationError):
        _LOG.warning("research.migration: статус сборки не читается — считаю, что сборок не было")
        return None


def _write_status(status: BuildStatus) -> None:
    """Через временный файл и переименование: соседний запрос не прочтёт статус наполовину."""
    path = status_path()
    staged = path.with_name(f"{path.name}.tmp")
    staged.write_text(status.model_dump_json(indent=2), encoding="utf-8")
    staged.replace(path)


__all__ = ["BuildAlreadyRunningError", "BuildState", "BuildStatus", "current_status", "start_build"]
