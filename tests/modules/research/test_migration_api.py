"""HTTP-поверхность миграции: сборка фоном с прогрессом, архивы, папка в файловом менеджере.

Папка миграции уводится в ``tmp_path``: ручки пишут архивы на диск, а тест не вправе оставлять их
в рантайме установки.
"""

from __future__ import annotations

import asyncio
import io
import json
import time
import zipfile

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from src.core.api import register_exception_handlers
from src.core.config import Config
from src.core.database import close_database, init_database
from src.core.database.runtime import Base
from src.modules.research.api import router
from src.modules.research.crud import research as research_crud
from src.modules.research.migration import api as migration_api
from src.modules.research.migration import job, storage
from src.modules.research.migration.constants import ARCHIVE_MEDIA_TYPE, MIMETYPE_ENTRY
from src.modules.research.migration.opener import FolderOpenError

pytestmark = pytest.mark.db

BASE = "/internal/research/migration"
# Такого pid в системе не бывает — сборка «его» процесса брошена.
GONE_PID = 2**31 - 1


@pytest.fixture
async def folder(tmp_path, monkeypatch):
    directory = tmp_path / "migration"
    directory.mkdir()
    monkeypatch.setattr(storage, "migration_directory", lambda: directory)
    return directory


@pytest.fixture
async def client(config: Config, folder):
    engine = await init_database(config)
    import src.modules.research.models  # noqa: F401 — register research tables
    import src.modules.web_search.models  # noqa: F401 — register web_search tables

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    app = FastAPI()
    register_exception_handlers(app)
    app.include_router(router, prefix="/internal/research")
    try:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as http:
            yield http
    finally:
        await close_database()


async def _finished(client: AsyncClient) -> dict:
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        status = (await client.get(f"{BASE}/build")).json()
        if status["state"] != "running":
            return status
        await asyncio.sleep(0.02)
    raise AssertionError("сборка не закончилась за 10 секунд")


async def test_the_overview_counts_every_table_before_any_build(client, folder):
    await research_crud.research_create(title="Исследование")

    overview = (await client.get(BASE)).json()

    counts = {table["name"]: table["rows"] for table in overview["tables"]}
    assert len(counts) == 9
    assert counts["research_index"] == 1
    assert (overview["archives"], overview["build"]) == ([], None)
    assert overview["directory"] == str(folder)


async def test_a_build_runs_in_the_background_and_its_archive_downloads(client, folder):
    await research_crud.research_create(title="Исследование")

    started = await client.post(f"{BASE}/build")
    assert started.status_code == 202
    assert started.json()["state"] == "running"

    finished = await _finished(client)
    assert finished["state"] == "done"
    assert finished["rows_done"] == finished["rows_total"] >= 1

    [archive] = (await client.get(BASE)).json()["archives"]
    assert archive["name"] == finished["file_name"]
    download = await client.get(f"{BASE}/archives/{archive['name']}")
    assert download.status_code == 200
    assert download.headers["content-type"] == ARCHIVE_MEDIA_TYPE
    assert archive["name"] in download.headers["content-disposition"]
    with zipfile.ZipFile(io.BytesIO(download.content)) as zipped:
        assert zipped.namelist()[0] == MIMETYPE_ENTRY
    assert sorted(path.name for path in folder.iterdir()) == sorted([archive["name"], "build.json"])


async def test_a_second_build_is_refused_while_the_first_runs(client, folder, monkeypatch):
    release = asyncio.Event()

    async def slow_build(path, *, file_name, on_progress):
        await release.wait()
        path.write_bytes(b"archive")

    monkeypatch.setattr(job, "build_snapshot", slow_build)

    first = await client.post(f"{BASE}/build")
    second = await client.post(f"{BASE}/build")
    release.set()

    assert first.status_code == 202
    assert second.status_code == 409
    assert second.json()["code"] == "migration_build_running"
    assert (await _finished(client))["state"] == "done"


async def test_a_failed_build_reports_its_reason_and_leaves_no_file(client, folder, monkeypatch):
    async def broken_build(path, *, file_name, on_progress):
        path.write_bytes(b"half")
        raise OSError("диск заполнен")

    monkeypatch.setattr(job, "build_snapshot", broken_build)

    await client.post(f"{BASE}/build")
    finished = await _finished(client)

    assert finished["state"] == "failed"
    assert finished["error"] == "OSError: диск заполнен"
    assert sorted(path.name for path in folder.iterdir()) == ["build.json"]


async def test_a_build_whose_process_is_gone_reads_as_interrupted(client, folder):
    name = "urb-research-2026-11-30-1700.urbk"
    (folder / f"{name}.part").write_bytes(b"half")
    (folder / "build.lock").write_text(json.dumps({"pid": GONE_PID, "process_started_at": 1.0}))
    (folder / "build.json").write_text(
        json.dumps({"state": "running", "file_name": name, "started_at": "2026-11-30 12:00:00",
                    "pid": GONE_PID, "process_started_at": 1.0})
    )

    status = (await client.get(f"{BASE}/build")).json()

    assert status["state"] == "interrupted"
    assert sorted(path.name for path in folder.iterdir()) == ["build.json"]
    assert (await client.post(f"{BASE}/build")).status_code == 202


async def test_an_archive_is_deleted_by_its_name(client, folder):
    name = "urb-research-2026-11-30-1700.urbk"
    (folder / name).write_bytes(b"archive")

    assert (await client.delete(f"{BASE}/archives/{name}")).status_code == 204
    assert (await client.get(f"{BASE}/archives/{name}")).status_code == 404


@pytest.mark.parametrize(
    "name", ["build.json", "urb-research-2026-11-30-1700.urbk.part", "urb-research-2026-11-30-1701.urbk"]
)
async def test_anything_but_an_existing_archive_is_not_found(client, folder, name):
    (folder / "build.json").write_text("{}")
    (folder / "urb-research-2026-11-30-1700.urbk.part").write_bytes(b"half")

    assert (await client.get(f"{BASE}/archives/{name}")).status_code == 404
    assert (await client.delete(f"{BASE}/archives/{name}")).status_code == 404


async def test_open_folder_hands_the_migration_folder_to_the_file_manager(client, folder, monkeypatch):
    opened = []
    monkeypatch.setattr(migration_api, "open_in_file_manager", opened.append)

    response = await client.post(f"{BASE}/open-folder")

    assert response.status_code == 204
    assert opened == [folder]


async def test_open_folder_without_a_desktop_answers_with_the_path(client, folder, monkeypatch):
    def no_desktop(path):
        raise FolderOpenError("xdg-open завершился с кодом 3")

    monkeypatch.setattr(migration_api, "open_in_file_manager", no_desktop)

    response = await client.post(f"{BASE}/open-folder")

    assert response.status_code == 409
    body = response.json()
    assert body["code"] == "migration_folder_unopened"
    assert str(folder) in body["error"]
