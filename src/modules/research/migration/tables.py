"""Состав слепка: девять таблиц в порядке зависимостей и то, как каждая ложится в архив.

Порядок — порядок записи у импортёра: от таблиц, которые ни на что не ссылаются, к зависимым.
Таблицы web_search отдаёт их владелец (``web_search.services.transfer.snapshot_tables``);
здесь к ним добавляется только то, что знает research: префикс кода в текстах и вынос материала.
"""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import Table

from src.modules.research.constants import (
    AREA_CODE_PREFIX,
    GROUP_CODE_PREFIX,
    NOTE_CODE_PREFIX,
    PAGE_CODE_PREFIX,
    RESEARCH_CODE_PREFIX,
    SEARCH_CODE_PREFIX,
    SOURCE_DOCUMENT_CODE_PREFIX,
    SOURCE_QUERY_CODE_PREFIX,
)
from src.modules.research.migration.constants import ROW_PARTITION, TEXT_PARTITION
from src.modules.research.models.area import ResearchArea
from src.modules.research.models.group import ResearchGroup
from src.modules.research.models.note import ResearchNote
from src.modules.research.models.research import Research
from src.modules.research.models.source_document import ResearchSourceDocument
from src.modules.research.models.source_query import ResearchSourceQuery
from src.modules.web_search.services import transfer as web_search_transfer


@dataclass(frozen=True)
class SnapshotTable:
    """Таблица слепка: чьи коды она даёт ссылкам, что выносит в файлы, где пишет агент."""

    table: Table
    code_prefix: str | None = None
    text_column: str | None = None
    text_directory: str | None = None
    reference_columns: tuple[str, ...] = ()

    @property
    def name(self) -> str:
        return self.table.name

    @property
    def partition(self) -> int:
        return TEXT_PARTITION if self.text_column else ROW_PARTITION

    @property
    def text_nullable(self) -> bool:
        return self.text_column is not None and bool(self.table.columns[self.text_column].nullable)


def snapshot_tables() -> tuple[SnapshotTable, ...]:
    web_search = {table.name: table for table in web_search_transfer.snapshot_tables()}
    return (
        SnapshotTable(
            web_search["web_search_page"],
            code_prefix=PAGE_CODE_PREFIX,
            text_column="body",
            text_directory="pages",
        ),
        SnapshotTable(web_search["web_search_query"], code_prefix=SEARCH_CODE_PREFIX),
        SnapshotTable(web_search["web_search_query_result"]),
        SnapshotTable(
            ResearchGroup.__table__,
            code_prefix=GROUP_CODE_PREFIX,
            reference_columns=("description",),
        ),
        SnapshotTable(
            Research.__table__,
            code_prefix=RESEARCH_CODE_PREFIX,
            text_column="body",
            text_directory="bodies/research_index",
            reference_columns=("body", "description"),
        ),
        SnapshotTable(
            ResearchArea.__table__,
            code_prefix=AREA_CODE_PREFIX,
            text_column="body",
            text_directory="bodies/research_area",
            reference_columns=("body", "description", "objective", "scope", "expectations"),
        ),
        SnapshotTable(
            ResearchNote.__table__,
            code_prefix=NOTE_CODE_PREFIX,
            text_column="body",
            text_directory="bodies/research_note",
            reference_columns=("body", "description"),
        ),
        SnapshotTable(
            ResearchSourceQuery.__table__,
            code_prefix=SOURCE_QUERY_CODE_PREFIX,
            reference_columns=("query",),
        ),
        SnapshotTable(
            ResearchSourceDocument.__table__,
            code_prefix=SOURCE_DOCUMENT_CODE_PREFIX,
            reference_columns=("summary", "note"),
        ),
    )


__all__ = ["SnapshotTable", "snapshot_tables"]
