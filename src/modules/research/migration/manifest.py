"""Манифест слепка — контракт с импортёром на той стороне (``FORMAT.md``, раздел manifest.json).

Колонки таблиц снимаются с метаданных ORM в момент сборки: второе описание схемы рядом с моделью
разошлось бы с ней на первой же миграции.
"""

from __future__ import annotations

from pydantic import BaseModel, Field
from sqlalchemy import Table


class SnapshotColumn(BaseModel):
    name: str
    type: str
    nullable: bool
    primary_key: bool
    foreign_key: str | None = None


class SnapshotTableEntry(BaseModel):
    name: str
    rows: int
    columns: list[SnapshotColumn]
    text_column: str | None = None
    text_directory: str | None = None
    text_files: int = 0
    chunks: list[str] = Field(default_factory=list)


class SnapshotSource(BaseModel):
    """Откуда снят слепок: установка, выпуск и головы миграций — схема, которой следуют строки."""

    install_id: str
    app_version: str
    alembic_heads: list[str] = Field(default_factory=list)
    db_provider: str


class SnapshotFile(BaseModel):
    """Запись инвентаря: путь, размер несжатого содержимого и его sha256."""

    path: str
    bytes: int
    sha256: str


class SnapshotManifest(BaseModel):
    format: str
    format_version: int
    archive_id: str
    file_name: str
    created_at: str
    source: SnapshotSource
    tables: list[SnapshotTableEntry]
    files: list[SnapshotFile]
    dangling_refs: list[str] = Field(default_factory=list)


def table_columns(table: Table) -> list[SnapshotColumn]:
    return [
        SnapshotColumn(
            name=column.name,
            type=str(column.type),
            nullable=bool(column.nullable),
            primary_key=column.primary_key,
            foreign_key=next((key.target_fullname for key in column.foreign_keys), None),
        )
        for column in table.columns
    ]


__all__ = [
    "SnapshotColumn",
    "SnapshotFile",
    "SnapshotManifest",
    "SnapshotSource",
    "SnapshotTableEntry",
    "table_columns",
]
