"""Сборка слепка: девять таблиц из одного снимка базы — в один архив ``.urbk``.

Все строки читаются в одной читающей транзакции: на SQLite отложенный ``BEGIN`` держит один
WAL-снимок до конца сессии, на PostgreSQL то же даёт ``REPEATABLE READ``. Обычный CRUD тут не
годится — каждая его функция открывает свою сессию, и девять таблиц легли бы девятью снимками.
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession
from ulid import ULID

from src.core.database import get_engine, session_scope
from src.core.database.table_stream import count_rows, stream_rows
from src.core.utils.date import datetime_to_agent, utc_now
from src.core.version import app_version
from src.modules.research.crud import transfer as transfer_crud
from src.modules.research.migration.archive import SnapshotWriter
from src.modules.research.migration.constants import ARCHIVE_FORMAT, ARCHIVE_FORMAT_VERSION
from src.modules.research.migration.manifest import (
    SnapshotManifest,
    SnapshotSource,
    SnapshotTableEntry,
)
from src.modules.research.migration.tables import SnapshotTable, snapshot_tables
from src.modules.research.transfer.export import install_id
from src.modules.research.transfer.refs import collect_references

# (таблица, строк записано, строк всего) — сборка зовёт его после каждой порции.
ProgressCallback = Callable[[str, int, int], Awaitable[None]]


class SnapshotInconsistentError(RuntimeError):
    """Прочитано не столько строк, сколько насчитано тем же снимком — снимок не удержался."""


class ReferenceTracker:
    """Коды, которые есть в слепке, и коды, на которые ссылаются тексты агента."""

    def __init__(self) -> None:
        self._present: set[tuple[str, str]] = set()
        self._mentioned: set[tuple[str, str]] = set()

    def observe(self, spec: SnapshotTable, rows: list[dict[str, Any]]) -> None:
        for row in rows:
            if spec.code_prefix is not None:
                self._present.add((spec.code_prefix, row["code"]))
            for column in spec.reference_columns:
                self._mentioned |= collect_references(row[column])

    def dangling(self) -> list[str]:
        return sorted(f"{prefix}@{code}" for prefix, code in self._mentioned - self._present)


async def count_snapshot_rows() -> dict[str, int]:
    """Сколько строк уйдёт в архив, по таблицам — одним снимком, для страницы миграции."""
    async with session_scope() as session:
        return {spec.name: await count_rows(session, spec.table) for spec in snapshot_tables()}


async def build_snapshot(
    path: Path, *, file_name: str, on_progress: ProgressCallback
) -> SnapshotManifest:
    """Собрать архив по пути ``path``; вернуть его манифест."""
    source = SnapshotSource(
        install_id=await install_id(),
        app_version=app_version(),
        alembic_heads=await transfer_crud.alembic_heads(),
        db_provider=get_engine().dialect.name,
    )
    created_at = datetime_to_agent(utc_now())
    writer = await asyncio.to_thread(SnapshotWriter, path)
    try:
        entries, dangling_refs = await _write_tables(writer, snapshot_tables(), on_progress)
        manifest = SnapshotManifest(
            format=ARCHIVE_FORMAT,
            format_version=ARCHIVE_FORMAT_VERSION,
            archive_id=str(ULID()),
            file_name=file_name,
            created_at=created_at,
            source=source,
            tables=entries,
            files=writer.files,
            dangling_refs=dangling_refs,
        )
        await asyncio.to_thread(writer.finish, manifest)
    except BaseException:
        writer.abort()
        raise
    return manifest


async def _write_tables(
    writer: SnapshotWriter, tables: tuple[SnapshotTable, ...], on_progress: ProgressCallback
) -> tuple[list[SnapshotTableEntry], list[str]]:
    tracker = ReferenceTracker()
    entries: list[SnapshotTableEntry] = []
    async with session_scope() as session:
        await _hold_one_snapshot(session)
        expected = {spec.name: await count_rows(session, spec.table) for spec in tables}
        rows_total = sum(expected.values())
        rows_done = 0
        await on_progress("", rows_done, rows_total)
        for spec in tables:
            async for rows in stream_rows(session, spec.table, partition=spec.partition):
                await asyncio.to_thread(_write_partition, writer, tracker, spec, rows)
                rows_done += len(rows)
                await on_progress(spec.name, rows_done, rows_total)
            entry = await asyncio.to_thread(writer.close_table, spec)
            if entry.rows != expected[spec.name]:
                raise SnapshotInconsistentError(
                    f"{spec.name}: насчитано {expected[spec.name]}, прочитано {entry.rows}"
                )
            entries.append(entry)
    return entries, tracker.dangling()


async def _hold_one_snapshot(session: AsyncSession) -> None:
    """PostgreSQL по умолчанию видит свежие данные на каждом операторе — снимок просится явно.

    Уровень ставится до первого оператора сессии, пока транзакция ещё не началась. SQLite этого не
    требует: отложенный ``BEGIN`` закрепляет снимок на первом чтении.
    """
    if get_engine().dialect.name == "postgresql":
        await session.connection(execution_options={"isolation_level": "REPEATABLE READ"})


def _write_partition(
    writer: SnapshotWriter,
    tracker: ReferenceTracker,
    spec: SnapshotTable,
    rows: list[dict[str, Any]],
) -> None:
    # Ссылки собираются до записи: писатель забирает текстовую колонку из строки в файл.
    tracker.observe(spec, rows)
    writer.add_rows(spec, rows)


__all__ = [
    "ProgressCallback",
    "ReferenceTracker",
    "SnapshotInconsistentError",
    "build_snapshot",
    "count_snapshot_rows",
]
