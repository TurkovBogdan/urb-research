"""Имя архива: ``urb-research-YYYY-MM-DD-HHMM.urbk`` по местному времени установки.

Имя — для человека в папке загрузок: источник в начале, время сборки следом. Две сборки в одну
минуту получают ``-2``, ``-3``. Разбор строгий: имя приходит в ручки скачивания и удаления из
адреса запроса и попадает в путь на диске.
"""

from __future__ import annotations

import re
from collections.abc import Collection
from datetime import datetime

from src.modules.research.migration.constants import ARCHIVE_EXTENSION, ARCHIVE_NAME_PREFIX

ARCHIVE_NAME = re.compile(
    rf"^{re.escape(ARCHIVE_NAME_PREFIX)}\d{{4}}-\d{{2}}-\d{{2}}-\d{{4}}(?:-\d{{1,3}})?"
    rf"{re.escape(ARCHIVE_EXTENSION)}$"
)


def archive_name(moment: datetime, taken: Collection[str]) -> str:
    """Имя для сборки, начатой в ``moment``; занятые имена пропускаются суффиксом."""
    stem = f"{ARCHIVE_NAME_PREFIX}{moment:%Y-%m-%d-%H%M}"
    candidate = f"{stem}{ARCHIVE_EXTENSION}"
    attempt = 1
    while candidate in taken:
        attempt += 1
        candidate = f"{stem}-{attempt}{ARCHIVE_EXTENSION}"
    return candidate


def is_archive_name(name: str) -> bool:
    return ARCHIVE_NAME.fullmatch(name) is not None


__all__ = ["ARCHIVE_NAME", "archive_name", "is_archive_name"]
