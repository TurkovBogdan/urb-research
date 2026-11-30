"""Папка миграции: собранные архивы, недособранный ``.part``, статус сборки и её замок.

Папка живёт в рантайме установки (``runtime/<env>/migration``), а не во временной: архив лежит, пока
его не удалят, — импортёр на той же машине может читать его на месте. Имя из адреса запроса
попадает в путь только после строгой сверки с формой имени и проверки, что путь не вышел из папки.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from src.core.app_path import AppPath
from src.modules.research.migration.constants import (
    ARCHIVE_EXTENSION,
    LOCK_FILE,
    MIGRATION_DIRECTORY,
    PART_SUFFIX,
    STATUS_FILE,
)
from src.modules.research.migration.naming import is_archive_name


@dataclass(frozen=True)
class ArchiveInfo:
    name: str
    bytes: int
    created_at: datetime


def migration_directory() -> Path:
    directory = AppPath.from_root().root / MIGRATION_DIRECTORY
    directory.mkdir(parents=True, exist_ok=True)
    return directory


def archive_infos() -> list[ArchiveInfo]:
    """Собранные архивы, новые первыми; недособранное и чужие файлы не в счёт."""
    infos = []
    for path in migration_directory().iterdir():
        if not (path.is_file() and is_archive_name(path.name)):
            continue
        stat = path.stat()
        modified = datetime.fromtimestamp(stat.st_mtime, tz=timezone.utc).replace(tzinfo=None)
        infos.append(ArchiveInfo(name=path.name, bytes=stat.st_size, created_at=modified))
    return sorted(infos, key=lambda info: info.created_at, reverse=True)


def archive_path(name: str) -> Path:
    """Путь архива по имени из запроса; чужая форма имени или нет файла — ``LookupError``."""
    if not is_archive_name(name):
        raise LookupError(name)
    directory = migration_directory().resolve()
    path = (directory / name).resolve()
    if not path.is_relative_to(directory) or not path.is_file():
        raise LookupError(name)
    return path


def delete_archive(name: str) -> None:
    archive_path(name).unlink()


def taken_names() -> set[str]:
    """Имена, которые новой сборке брать нельзя: собранные архивы и недособранный."""
    names = set()
    for path in migration_directory().iterdir():
        stem = path.name.removesuffix(PART_SUFFIX)
        if stem.endswith(ARCHIVE_EXTENSION):
            names.add(stem)
    return names


def part_path(name: str) -> Path:
    return migration_directory() / f"{name}{PART_SUFFIX}"


def sweep_parts() -> None:
    """Убрать недособранные архивы — зовётся, когда ни одна сборка не идёт."""
    for path in migration_directory().glob(f"*{ARCHIVE_EXTENSION}{PART_SUFFIX}"):
        path.unlink(missing_ok=True)


def status_path() -> Path:
    return migration_directory() / STATUS_FILE


def lock_path() -> Path:
    return migration_directory() / LOCK_FILE


__all__ = [
    "ArchiveInfo",
    "archive_infos",
    "archive_path",
    "delete_archive",
    "lock_path",
    "migration_directory",
    "part_path",
    "status_path",
    "sweep_parts",
    "taken_names",
]
