"""Слепок целиком: девять таблиц из базы — в архив и обратно, строка в строку.

Архив читается образцом читателя из ``FORMAT.md`` — код берётся прямо из документа, поэтому тест
держит пример в документе работающим: импортёр на той стороне начнёт именно с него.
"""

from __future__ import annotations

import re
from datetime import datetime
from typing import Any

import pytest
from sqlalchemy import insert, literal_column, select

from src.core.database import session_scope, write_scope
from src.core.utils.date import datetime_to_agent
from src.modules.research.migration.constants import (
    ARCHIVE_FORMAT,
    ARCHIVE_FORMAT_VERSION,
    FORMAT_DOCUMENT,
)
from src.modules.research.migration.snapshot import build_snapshot
from src.modules.research.migration.tables import snapshot_tables

pytestmark = pytest.mark.db

MOMENT = datetime(2026, 11, 30, 12, 0, 0)
LINE_SEPARATORS_INSIDE = "a" + chr(0x2028) + "b" + chr(0x2029) + "c" + chr(0x0085) + "d"

PAGE_FILLED = "0" * 21 + "1"
PAGE_EMPTY = "0" * 21 + "2"
PAGE_MISSING = "0" * 21 + "3"
SEARCH = "a" * 22
GROUP = "1111111111"
RESEARCH = "2222222222"
AREA = "3333333333"
NOTE = "4444444444"
QUERY = "5555555555"
SOURCE = "6666666666"
GONE_NOTE = "ffffffffff"


def _seed_rows() -> dict[str, list[dict[str, Any]]]:
    stamps = {"created_at": MOMENT, "updated_at": MOMENT}
    page = {
        "status": "done",
        "fetch_engine": "simple_web_scraper",
        "fetch_access_id": 5,
        "domain": "example.com",
        "title": "Страница",
        "body_hash": "h",
        "error": None,
        "fetched_at": MOMENT,
        **stamps,
    }
    return {
        "web_search_page": [
            # «SOURCE@» с десятью hex в материале — совпадение в чужом тексте, а не ссылка.
            {**page, "code": PAGE_FILLED, "url": "https://example.com/a",
             "body": f"материал {LINE_SEPARATORS_INSIDE} SOURCE@{'9' * 10}"},
            {**page, "code": PAGE_EMPTY, "url": "https://example.com/b", "body": ""},
            {**page, "code": PAGE_MISSING, "url": "https://example.com/c", "body": None,
             "status": "error", "error": "access_denied", "fetched_at": None},
        ],
        "web_search_query": [
            {"code": SEARCH, "search_engine": "xai", "fetch_engine": "simple_web_scraper:5",
             "status": "done", "query": "drag and drop", "params": {"max_results": 10},
             "error": None, "finished_at": MOMENT, **stamps},
        ],
        "web_search_query_result": [
            {"query_code": SEARCH, "page_code": page_code, "rank": rank, "score": 0.5,
             "summary": LINE_SEPARATORS_INSIDE, "meta": {"reason": "ключевой"}, "created_at": MOMENT}
            for rank, page_code in enumerate((PAGE_FILLED, PAGE_EMPTY, PAGE_MISSING), start=1)
        ],
        "research_group": [
            {"code": GROUP, "title": "Группа", "description": "", "icon": "", "color": "",
             "sort": 500, **stamps},
        ],
        "research_index": [
            {"code": RESEARCH, "group_code": GROUP, "title": "Исследование", "description": "Опись",
             "body": f"Вывод по SOURCE@{SOURCE}, см. NOTE@{NOTE} и NOTE@{GONE_NOTE}; поиск SEARCH@{SEARCH}.",
             **stamps},
        ],
        "research_area": [
            {"code": AREA, "research_code": RESEARCH, "title": "Зона", "description": "", "objective": "цель",
             "scope": "границы", "expectations": "итог", "body": "", **stamps},
        ],
        "research_note": [
            {"code": NOTE, "research_code": RESEARCH, "kind": "result", "title": "Заметка",
             "description": "", "body": "# Итог\n\nтекст", **stamps},
        ],
        "research_source_query": [
            {"code": QUERY, "research_code": RESEARCH, "area_code": AREA, "search_code": SEARCH,
             "query": "drag and drop", "created_at": MOMENT},
        ],
        "research_source_document": [
            {"code": SOURCE, "research_code": RESEARCH, "area_code": AREA, "query_code": QUERY,
             "page_code": PAGE_FILLED, "status": "kept", "relevance": 9, "summary": "о странице",
             "note": f"ключевой для AREA@{AREA}", **stamps},
        ],
    }


@pytest.fixture
async def seeded(db):
    rows = _seed_rows()
    async with write_scope() as session:
        for spec in snapshot_tables():
            await session.execute(insert(spec.table), rows[spec.name])
    return rows


@pytest.fixture
def sample_reader() -> dict[str, Any]:
    document = FORMAT_DOCUMENT.read_text(encoding="utf-8")
    code = re.search(r"### Sample reader.*?```python\n(.*?)```", document, re.DOTALL).group(1)
    namespace: dict[str, Any] = {"__name__": "sample_reader"}
    exec(compile(code, "FORMAT.md#sample-reader", "exec"), namespace)
    return namespace


async def _database_rows() -> dict[str, list[dict[str, Any]]]:
    rows = {}
    async with session_scope() as session:
        for spec in snapshot_tables():
            result = await session.execute(select(spec.table).order_by(literal_column("rowid")))
            rows[spec.name] = [
                {name: datetime_to_agent(value) if isinstance(value, datetime) else value
                 for name, value in row.items()}
                for row in result.mappings()
            ]
    return rows


async def test_every_row_of_every_table_comes_back_from_the_archive(seeded, sample_reader, tmp_path):
    path = tmp_path / "urb-research-2026-11-30-1700.urbk"
    await build_snapshot(path, file_name=path.name, on_progress=_ignore_progress)

    archive, manifest = sample_reader["open_snapshot"](path)
    sample_reader["verify_entries"](archive, manifest)
    from_archive = {
        table["name"]: list(sample_reader["table_rows"](archive, table)) for table in manifest["tables"]
    }

    assert from_archive == await _database_rows()


async def test_the_manifest_describes_the_snapshot(seeded, tmp_path):
    path = tmp_path / "urb-research-2026-11-30-1700.urbk"

    manifest = await build_snapshot(path, file_name=path.name, on_progress=_ignore_progress)

    assert (manifest.format, manifest.format_version) == (ARCHIVE_FORMAT, ARCHIVE_FORMAT_VERSION)
    assert manifest.file_name == path.name
    assert manifest.source.db_provider == "sqlite"
    assert [table.name for table in manifest.tables] == [spec.name for spec in snapshot_tables()]
    assert {table.name: table.rows for table in manifest.tables} == {
        name: len(rows) for name, rows in seeded.items()
    }
    text_files = {table.name: table.text_files for table in manifest.tables if table.text_column}
    assert text_files == {"web_search_page": 2, "research_index": 1, "research_area": 0, "research_note": 1}


async def test_only_references_without_a_target_are_dangling(seeded, tmp_path):
    path = tmp_path / "urb-research-2026-11-30-1700.urbk"

    manifest = await build_snapshot(path, file_name=path.name, on_progress=_ignore_progress)

    assert manifest.dangling_refs == [f"NOTE@{GONE_NOTE}"]


async def test_progress_runs_from_zero_to_the_total(seeded, tmp_path):
    seen: list[tuple[str, int, int]] = []

    async def record(table: str, rows_done: int, rows_total: int) -> None:
        seen.append((table, rows_done, rows_total))

    path = tmp_path / "urb-research-2026-11-30-1700.urbk"
    await build_snapshot(path, file_name=path.name, on_progress=record)

    total = sum(len(rows) for rows in seeded.values())
    done = [rows_done for _, rows_done, _ in seen]
    assert seen[0] == ("", 0, total)
    assert done == sorted(done) and done[-1] == total
    assert {table for table, _, _ in seen[1:]} == set(seeded)


async def test_an_empty_database_still_gives_a_readable_archive(db, sample_reader, tmp_path):
    path = tmp_path / "urb-research-2026-11-30-1700.urbk"
    await build_snapshot(path, file_name=path.name, on_progress=_ignore_progress)

    archive, manifest = sample_reader["open_snapshot"](path)
    sample_reader["verify_entries"](archive, manifest)

    assert all(table["rows"] == 0 and table["chunks"] == [] for table in manifest["tables"])


async def _ignore_progress(table: str, rows_done: int, rows_total: int) -> None:
    return None
