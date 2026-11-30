"""Писатель слепка ``.urbk``: записи по одной прямо в zip на диске, суммы на лету, манифест последним.

Работает синхронно и зовётся из сборки через ``asyncio.to_thread`` порциями: сжатие zlib отпускает
GIL, и цикл событий тем временем отвечает здоровью и MCP. Опознавательная запись ``mimetype``
идёт первой и без сжатия — тип файла узнаётся по фиксированному смещению, а не по расширению.
"""

from __future__ import annotations

import hashlib
import json
import zipfile
from datetime import datetime
from pathlib import Path
from typing import Any

from src.core.utils.date import datetime_to_agent
from src.modules.research.migration.constants import (
    ARCHIVE_MEDIA_TYPE,
    FORMAT_DOCUMENT,
    FORMAT_ENTRY,
    MANIFEST_ENTRY,
    MAX_CHUNK_BYTES,
    MIMETYPE_ENTRY,
    chunk_entry,
    text_entry,
)
from src.modules.research.migration.manifest import (
    SnapshotFile,
    SnapshotManifest,
    SnapshotTableEntry,
    table_columns,
)
from src.modules.research.migration.tables import SnapshotTable


class SnapshotWriter:
    """Пишущая сторона. Таблицы идут по одной: ``add_rows`` порциями, затем ``close_table``."""

    def __init__(self, path: Path, *, chunk_limit: int = MAX_CHUNK_BYTES) -> None:
        self._zip = zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED)
        self._chunk_limit = chunk_limit
        self.files: list[SnapshotFile] = []
        self._start_table()
        self._zip.writestr(
            zipfile.ZipInfo(MIMETYPE_ENTRY), ARCHIVE_MEDIA_TYPE, compress_type=zipfile.ZIP_STORED
        )
        self._add(FORMAT_ENTRY, FORMAT_DOCUMENT.read_bytes())

    def add_rows(self, spec: SnapshotTable, rows: list[dict[str, Any]]) -> None:
        """Положить порцию строк; текстовая колонка уходит из строки в свой файл."""
        for row in rows:
            if spec.text_column is not None:
                self._add_text(spec, row["code"], row.pop(spec.text_column))
            self._add_line(spec.name, _encoded_line(row))
            self._rows += 1

    def close_table(self, spec: SnapshotTable) -> SnapshotTableEntry:
        self._flush_chunk(spec.name)
        entry = SnapshotTableEntry(
            name=spec.name,
            rows=self._rows,
            columns=table_columns(spec.table),
            text_column=spec.text_column,
            text_directory=spec.text_directory,
            text_files=self._text_files,
            chunks=self._chunks,
        )
        self._start_table()
        return entry

    def finish(self, manifest: SnapshotManifest) -> None:
        self._zip.writestr(MANIFEST_ENTRY, manifest.model_dump_json(indent=2).encode("utf-8"))
        self._zip.close()

    def abort(self) -> None:
        self._zip.close()

    def _start_table(self) -> None:
        self._rows = 0
        self._text_files = 0
        self._chunks: list[str] = []
        self._pending: list[bytes] = []
        self._pending_bytes = 0

    def _add_text(self, spec: SnapshotTable, code: str, value: str | None) -> None:
        # Файла нет — значит NULL у колонки, допускающей его, и пустая строка у NOT NULL: так
        # слепок не плодит тысячи пустых файлов и ничего не теряет (FORMAT.md, «Text columns»).
        stored_as_file = value is not None and (spec.text_nullable or value != "")
        if not stored_as_file:
            return
        self._add(text_entry(spec.text_directory, code), value.encode("utf-8"))
        self._text_files += 1

    def _add_line(self, table: str, line: bytes) -> None:
        if self._pending and self._pending_bytes + len(line) > self._chunk_limit:
            self._flush_chunk(table)
        self._pending.append(line)
        self._pending_bytes += len(line)

    def _flush_chunk(self, table: str) -> None:
        if not self._pending:
            return
        entry = chunk_entry(table, len(self._chunks) + 1)
        self._add(entry, b"".join(self._pending))
        self._chunks.append(entry)
        self._pending = []
        self._pending_bytes = 0

    def _add(self, entry: str, payload: bytes) -> None:
        self._zip.writestr(entry, payload)
        self.files.append(
            SnapshotFile(path=entry, bytes=len(payload), sha256=hashlib.sha256(payload).hexdigest())
        )


def _encoded_line(row: dict[str, Any]) -> bytes:
    values = {name: _json_value(value) for name, value in row.items()}
    return (json.dumps(values, ensure_ascii=False) + "\n").encode("utf-8")


def _json_value(value: Any) -> Any:
    return datetime_to_agent(value) if isinstance(value, datetime) else value


__all__ = ["SnapshotWriter"]
