"""Константы слепка ``.urbk`` — формат, раскладка записей, пределы, место на диске.

Писатель архива, хранилище и ``FORMAT.md`` опираются на одни и те же строки: расхождение любой из
них означает архив, который не совпадает со своим же описанием.
"""

from __future__ import annotations

from pathlib import Path

ARCHIVE_EXTENSION = ".urbk"
ARCHIVE_MEDIA_TYPE = "application/vnd.uroboros.research-snapshot+zip"
ARCHIVE_FORMAT = "uroboros.research.snapshot"

# Растёт только тогда, когда читатель прошлой версии разобрал бы архив неправильно: новая колонка
# в строках терпится обеими сторонами и номер не двигает.
ARCHIVE_FORMAT_VERSION = 1

ARCHIVE_NAME_PREFIX = "urb-research-"

MIMETYPE_ENTRY = "mimetype"
MANIFEST_ENTRY = "manifest.json"
FORMAT_ENTRY = "FORMAT.md"
FORMAT_DOCUMENT = Path(__file__).resolve().parent / FORMAT_ENTRY

# Кусок строк держится под пределом записи у читателей: 64 МБ у ``.urch`` и у core_transfer
# urb-workbench. Строка тяжелее предела уходит в кусок одна — резать строку нельзя.
MAX_CHUNK_BYTES = 16 * 1024 * 1024

ROW_PARTITION = 2000
# Таблица с текстовой колонкой несёт материал страниц до мегабайт на строку — порция меньше.
TEXT_PARTITION = 200

MIGRATION_DIRECTORY = "migration"
STATUS_FILE = "build.json"
LOCK_FILE = "build.lock"
PART_SUFFIX = ".part"


def chunk_entry(table: str, number: int) -> str:
    return f"tables/{table}/{number:05d}.jsonl"


def text_entry(directory: str, code: str) -> str:
    return f"{directory}/{code}.md"


__all__ = [
    "ARCHIVE_EXTENSION",
    "ARCHIVE_FORMAT",
    "ARCHIVE_FORMAT_VERSION",
    "ARCHIVE_MEDIA_TYPE",
    "ARCHIVE_NAME_PREFIX",
    "FORMAT_DOCUMENT",
    "FORMAT_ENTRY",
    "LOCK_FILE",
    "MANIFEST_ENTRY",
    "MAX_CHUNK_BYTES",
    "MIGRATION_DIRECTORY",
    "MIMETYPE_ENTRY",
    "PART_SUFFIX",
    "ROW_PARTITION",
    "STATUS_FILE",
    "TEXT_PARTITION",
    "chunk_entry",
    "text_entry",
]
