"""Ручки миграции в urb-workbench: что уйдёт в архив, сборка с прогрессом, архивы и их папка.

Сборка не ждёт в запросе: ``POST /build`` отвечает сразу, прогресс читается ``GET /build``. Архив
отдаётся файлом по имени — так его забирает сам браузер, без клиента API и его потолка ожидания.
"""

from __future__ import annotations

from fastapi import APIRouter, Response
from fastapi.responses import FileResponse
from pydantic import BaseModel

from src.core.api import ApiError
from src.core.utils.date import DatetimeUTCStr
from src.modules.research.migration import storage
from src.modules.research.migration.constants import ARCHIVE_MEDIA_TYPE
from src.modules.research.migration.job import (
    BuildAlreadyRunningError,
    BuildState,
    BuildStatus,
    current_status,
    start_build,
)
from src.modules.research.migration.opener import FolderOpenError, open_in_file_manager
from src.modules.research.migration.snapshot import count_snapshot_rows

router = APIRouter(prefix="/migration")


class TableCount(BaseModel):
    name: str
    rows: int


class ArchiveRow(BaseModel):
    name: str
    bytes: int
    created_at: DatetimeUTCStr


class BuildStatusBody(BaseModel):
    state: BuildState
    file_name: str
    started_at: str
    finished_at: str | None
    table: str | None
    rows_done: int
    rows_total: int
    error: str | None


class MigrationOverview(BaseModel):
    """Страница целиком: папка, что уйдёт в архив, собранные архивы и последняя сборка."""

    directory: str
    tables: list[TableCount]
    archives: list[ArchiveRow]
    build: BuildStatusBody | None


@router.get("")
async def migration_overview() -> MigrationOverview:
    counts = await count_snapshot_rows()
    return MigrationOverview(
        directory=str(storage.migration_directory()),
        tables=[TableCount(name=name, rows=rows) for name, rows in counts.items()],
        archives=[
            ArchiveRow(name=info.name, bytes=info.bytes, created_at=info.created_at)
            for info in storage.archive_infos()
        ],
        build=_build_body(current_status()),
    )


@router.post("/build", status_code=202)
async def build_start() -> BuildStatusBody:
    try:
        status = await start_build()
    except BuildAlreadyRunningError as error:
        raise ApiError.conflict("Архив уже собирается", code="migration_build_running") from error
    return _build_body(status)


@router.get("/build")
async def build_status() -> BuildStatusBody | None:
    return _build_body(current_status())


@router.get("/archives/{name}")
async def archive_download(name: str) -> FileResponse:
    try:
        path = storage.archive_path(name)
    except LookupError as error:
        raise ApiError.not_found("Архив не найден") from error
    return FileResponse(path=path, media_type=ARCHIVE_MEDIA_TYPE, filename=path.name)


@router.delete("/archives/{name}", status_code=204)
async def archive_delete(name: str) -> Response:
    try:
        storage.delete_archive(name)
    except LookupError as error:
        raise ApiError.not_found("Архив не найден") from error
    return Response(status_code=204)


@router.post("/open-folder", status_code=204)
def folder_open() -> Response:
    """Синхронная ручка: средство открытия ждётся несколько секунд, а ей место в пуле потоков."""
    directory = storage.migration_directory()
    try:
        open_in_file_manager(directory)
    except FolderOpenError as error:
        raise ApiError.conflict(
            f"Не удалось открыть папку: {error}. Путь: {directory}",
            code="migration_folder_unopened",
        ) from error
    return Response(status_code=204)


def _build_body(status: BuildStatus | None) -> BuildStatusBody | None:
    if status is None:
        return None
    return BuildStatusBody.model_validate(status.model_dump())


__all__ = ["router"]
