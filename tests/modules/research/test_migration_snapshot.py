"""Один снимок на весь архив: строка, записанная посреди сборки, в архив не попадает.

Запись делается, пока читается первая таблица, а пишется в одну из последних: отдельный снимок на
таблицу (или чтение без транзакции) эту строку увидел бы. Проверка идёт на файловой базе — только
там транзакции настоящие; база в памяти живёт в одном соединении драйвера, снимка у неё нет
(``AGENTS/work/workflow/testing.md``).
"""

from __future__ import annotations

import json
import zipfile

import pytest
from sqlalchemy import insert

from src.core.config import Config
from src.core.database import close_database, create_all, init_database, session_scope, write_scope
from src.core.database.table_stream import count_rows
from src.core.utils.date import utc_now
from src.modules.research.migration import tables as tables_module
from src.modules.research.migration.snapshot import build_snapshot
from src.modules.research.models.research import Research
from src.modules.web_search.models.page import WebSearchPage

pytestmark = pytest.mark.db

WRITTEN_DURING_BUILD = "9999999999"


@pytest.fixture
async def file_database(tmp_path, monkeypatch):
    engine = await init_database(Config(db_provider="sqlite", db_path=str(tmp_path / "snapshot.sqlite3")))
    import src.modules.research.models  # noqa: F401 — register research tables
    import src.modules.web_search.models  # noqa: F401 — register web_search tables

    await create_all(engine)
    # По странице на порцию: запись приходится на середину чтения первой таблицы.
    monkeypatch.setattr(tables_module, "TEXT_PARTITION", 1)
    try:
        yield
    finally:
        await close_database()


async def _add_research(code: str) -> None:
    now = utc_now()
    async with write_scope() as session:
        await session.execute(
            insert(Research.__table__).values(
                code=code, group_code=None, title=code, description="", body="",
                created_at=now, updated_at=now,
            )
        )


async def _add_page(code: str) -> None:
    now = utc_now()
    async with write_scope() as session:
        await session.execute(
            insert(WebSearchPage.__table__).values(
                code=code, status="done", url=f"https://example.com/{code}", body="материал",
                created_at=now, updated_at=now,
            )
        )


async def _archived_codes(path, table_entry) -> list[str]:
    with zipfile.ZipFile(path) as archive:
        return [
            json.loads(line)["code"]
            for chunk in table_entry.chunks
            for line in archive.read(chunk).decode("utf-8").split("\n")
            if line
        ]


async def test_a_row_written_during_the_build_stays_out_of_the_archive(file_database, tmp_path):
    for number in range(2):
        await _add_page(f"{number:022d}")
    for number in range(3):
        await _add_research(f"{number:010d}")
    writes: list[str] = []

    async def write_while_pages_are_read(table: str, rows_done: int, rows_total: int) -> None:
        if table == "web_search_page" and not writes:
            await _add_research(WRITTEN_DURING_BUILD)
            writes.append(WRITTEN_DURING_BUILD)

    path = tmp_path / "urb-research-2026-11-30-1700.urbk"
    manifest = await build_snapshot(path, file_name=path.name, on_progress=write_while_pages_are_read)

    research = next(table for table in manifest.tables if table.name == "research_index")
    archived = await _archived_codes(path, research)
    async with session_scope() as session:
        in_database = await count_rows(session, Research.__table__)

    assert writes == [WRITTEN_DURING_BUILD]
    assert research.rows == len(archived) == 3
    assert WRITTEN_DURING_BUILD not in archived
    assert in_database == 4
