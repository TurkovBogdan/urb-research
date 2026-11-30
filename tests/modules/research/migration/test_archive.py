"""Писатель слепка: что ложится в zip, как режутся куски строк и где оказывается текст.

Таблицы здесь свои, маленькие: писателю важны имя таблицы, колонки и то, что выносится в файлы, —
база для этого не нужна.
"""

from __future__ import annotations

import hashlib
import json
import zipfile
from datetime import datetime
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import JSON, Column, DateTime, Integer, MetaData, String, Table, Text

from src.modules.research.migration.archive import SnapshotWriter
from src.modules.research.migration.constants import (
    ARCHIVE_FORMAT,
    ARCHIVE_FORMAT_VERSION,
    ARCHIVE_MEDIA_TYPE,
    FORMAT_DOCUMENT,
    FORMAT_ENTRY,
    MANIFEST_ENTRY,
    MIMETYPE_ENTRY,
)
from src.modules.research.migration.manifest import SnapshotManifest, SnapshotSource
from src.modules.research.migration.tables import SnapshotTable

pytestmark = pytest.mark.pure

# Разделители, на которых рвут строку str.splitlines() и построчные читатели: в материале страниц
# они встречаются живьём, а jsonl обязан пережить их внутри значения. Собраны через chr(), чтобы
# в исходнике не стояли невидимые символы.
LINE_SEPARATORS_INSIDE = "a" + chr(0x2028) + "b" + chr(0x2029) + "c" + chr(0x0085) + "d"

_METADATA = MetaData()
NOTES = SnapshotTable(
    Table(
        "research_note",
        _METADATA,
        Column("code", String(25), primary_key=True),
        Column("title", String(96), nullable=False),
        Column("body", Text, nullable=False),
        Column("created_at", DateTime, nullable=False),
    ),
    code_prefix="NOTE",
    text_column="body",
    text_directory="bodies/research_note",
)
PAGES = SnapshotTable(
    Table(
        "web_search_page",
        _METADATA,
        Column("code", String(25), primary_key=True),
        Column("body", Text, nullable=True),
        Column("meta", JSON, nullable=True),
    ),
    code_prefix="PAGE",
    text_column="body",
    text_directory="pages",
)
RESULTS = SnapshotTable(
    Table(
        "web_search_query_result",
        _METADATA,
        Column("id", Integer, primary_key=True),
        Column("summary", Text, nullable=True),
    )
)


def _write(
    path: Path, content: list[tuple[SnapshotTable, list[dict[str, Any]]]], **writer_options: int
) -> SnapshotManifest:
    writer = SnapshotWriter(path, **writer_options)
    entries = []
    for spec, rows in content:
        writer.add_rows(spec, [dict(row) for row in rows])
        entries.append(writer.close_table(spec))
    manifest = SnapshotManifest(
        format=ARCHIVE_FORMAT,
        format_version=ARCHIVE_FORMAT_VERSION,
        archive_id="01JDZ6K3W7Y4R2M5N8P0Q1S3T5",
        file_name=path.name,
        created_at="2026-12-01 10:30:00",
        source=SnapshotSource(install_id="install", app_version="1.1.0", db_provider="sqlite"),
        tables=entries,
        files=writer.files,
    )
    writer.finish(manifest)
    return manifest


def _lines(archive: zipfile.ZipFile, entry: str) -> list[dict[str, Any]]:
    return [json.loads(line) for line in archive.read(entry).decode("utf-8").split("\n") if line]


def _results(count: int) -> list[dict[str, Any]]:
    return [{"id": number, "summary": f"result {number:03d}"} for number in range(1, count + 1)]


def test_mimetype_comes_first_uncompressed_and_names_the_media_type(tmp_path):
    path = tmp_path / "a.urbk"
    _write(path, [(RESULTS, _results(2))])

    with zipfile.ZipFile(path) as archive:
        first = archive.infolist()[0]
        assert first.filename == MIMETYPE_ENTRY
        assert first.compress_type == zipfile.ZIP_STORED
        assert archive.read(MIMETYPE_ENTRY).decode("ascii") == ARCHIVE_MEDIA_TYPE


def test_the_format_document_inside_is_the_repository_file(tmp_path):
    path = tmp_path / "a.urbk"
    _write(path, [(RESULTS, [])])

    with zipfile.ZipFile(path) as archive:
        assert archive.read(FORMAT_ENTRY) == FORMAT_DOCUMENT.read_bytes()


def test_the_inventory_lists_every_entry_with_its_size_and_sha256(tmp_path):
    path = tmp_path / "a.urbk"
    manifest = _write(path, [(NOTES, [_note("n1", "текст")]), (RESULTS, _results(3))])

    with zipfile.ZipFile(path) as archive:
        listed = {item.path for item in manifest.files}
        assert listed == set(archive.namelist()) - {MIMETYPE_ENTRY, MANIFEST_ENTRY}
        for item in manifest.files:
            payload = archive.read(item.path)
            assert (len(payload), hashlib.sha256(payload).hexdigest()) == (item.bytes, item.sha256)


def test_the_manifest_is_written_last_and_reads_back(tmp_path):
    path = tmp_path / "a.urbk"
    manifest = _write(path, [(RESULTS, _results(1))])

    with zipfile.ZipFile(path) as archive:
        assert archive.namelist()[-1] == MANIFEST_ENTRY
        assert SnapshotManifest.model_validate_json(archive.read(MANIFEST_ENTRY)) == manifest


def test_rows_go_into_numbered_chunks_under_the_limit_in_their_order(tmp_path):
    path = tmp_path / "a.urbk"
    rows = _results(40)
    manifest = _write(path, [(RESULTS, rows)], chunk_limit=300)

    chunks = manifest.tables[0].chunks
    assert len(chunks) > 1
    assert chunks == [f"tables/web_search_query_result/{n:05d}.jsonl" for n in range(1, len(chunks) + 1)]
    with zipfile.ZipFile(path) as archive:
        assert all(len(archive.read(chunk)) <= 300 for chunk in chunks)
        assert [row for chunk in chunks for row in _lines(archive, chunk)] == rows


def test_a_row_heavier_than_the_limit_takes_a_chunk_of_its_own(tmp_path):
    path = tmp_path / "a.urbk"
    heavy = {"id": 2, "summary": "x" * 1000}
    manifest = _write(path, [(RESULTS, [_results(1)[0], heavy, {"id": 3, "summary": "y"}])], chunk_limit=300)

    with zipfile.ZipFile(path) as archive:
        per_chunk = [_lines(archive, chunk) for chunk in manifest.tables[0].chunks]
    assert per_chunk == [[{"id": 1, "summary": "result 001"}], [heavy], [{"id": 3, "summary": "y"}]]


def test_the_text_column_leaves_the_row_for_its_own_file(tmp_path):
    path = tmp_path / "a.urbk"
    manifest = _write(path, [(NOTES, [_note("0123456789", "# Итог\n\nтекст")])])

    with zipfile.ZipFile(path) as archive:
        assert archive.read("bodies/research_note/0123456789.md").decode("utf-8") == "# Итог\n\nтекст"
        [row] = _lines(archive, manifest.tables[0].chunks[0])
    assert "body" not in row
    assert manifest.tables[0].text_files == 1


def test_no_file_means_empty_for_a_not_null_column_and_null_for_a_nullable_one(tmp_path):
    path = tmp_path / "a.urbk"
    manifest = _write(
        path,
        [
            (NOTES, [_note("aaaaaaaaaa", "")]),
            (PAGES, [_page("absent", None), _page("empty", ""), _page("filled", "материал")]),
        ],
    )

    with zipfile.ZipFile(path) as archive:
        names = set(archive.namelist())
        assert "bodies/research_note/aaaaaaaaaa.md" not in names
        assert "pages/absent.md" not in names
        assert archive.read("pages/empty.md") == b""
        assert archive.read("pages/filled.md").decode("utf-8") == "материал"
    assert [table.text_files for table in manifest.tables] == [0, 2]


def test_unicode_line_separators_survive_in_rows_and_in_files(tmp_path):
    path = tmp_path / "a.urbk"
    manifest = _write(
        path,
        [
            (PAGES, [_page("page", LINE_SEPARATORS_INSIDE)]),
            (RESULTS, [{"id": 1, "summary": LINE_SEPARATORS_INSIDE}, {"id": 2, "summary": "z"}]),
        ],
    )

    with zipfile.ZipFile(path) as archive:
        assert archive.read("pages/page.md").decode("utf-8") == LINE_SEPARATORS_INSIDE
        rows = _lines(archive, manifest.tables[1].chunks[0])
    assert rows == [{"id": 1, "summary": LINE_SEPARATORS_INSIDE}, {"id": 2, "summary": "z"}]


def test_datetimes_go_in_sql_format_and_json_columns_stay_objects(tmp_path):
    path = tmp_path / "a.urbk"
    manifest = _write(
        path,
        [
            (NOTES, [_note("bbbbbbbbbb", "x", created_at=datetime(2026, 12, 1, 10, 30, 5))]),
            (PAGES, [{"code": "p", "body": None, "meta": {"reason": "ключевой", "rank": [1, 2]}}]),
        ],
    )

    with zipfile.ZipFile(path) as archive:
        [note] = _lines(archive, manifest.tables[0].chunks[0])
        [page] = _lines(archive, manifest.tables[1].chunks[0])
    assert note["created_at"] == "2026-12-01 10:30:05"
    assert page["meta"] == {"reason": "ключевой", "rank": [1, 2]}


def test_an_empty_table_has_no_chunks(tmp_path):
    manifest = _write(tmp_path / "a.urbk", [(RESULTS, [])])

    assert (manifest.tables[0].rows, manifest.tables[0].chunks) == (0, [])


def test_columns_of_the_manifest_come_from_the_table(tmp_path):
    manifest = _write(tmp_path / "a.urbk", [(NOTES, [])])

    columns = {column.name: column for column in manifest.tables[0].columns}
    assert list(columns) == ["code", "title", "body", "created_at"]
    assert columns["code"].primary_key and not columns["code"].nullable
    assert columns["title"].type == "VARCHAR(96)"


def _note(code: str, body: str, *, created_at: datetime = datetime(2026, 12, 1, 10, 0)) -> dict[str, Any]:
    return {"code": code, "title": "Заметка", "body": body, "created_at": created_at}


def _page(code: str, body: str | None) -> dict[str, Any]:
    return {"code": code, "body": body, "meta": None}
