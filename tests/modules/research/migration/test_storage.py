"""Папка миграции: какие файлы считаются архивами и чем отвечает имя, пришедшее из адреса."""

from __future__ import annotations

import os

import pytest

from src.modules.research.migration import storage

pytestmark = pytest.mark.pure


@pytest.fixture
def directory(tmp_path, monkeypatch):
    folder = tmp_path / "migration"
    folder.mkdir()
    monkeypatch.setattr(storage, "migration_directory", lambda: folder)
    return folder


def test_only_finished_archives_are_listed_newest_first(directory):
    older = directory / "urb-research-2026-12-01-1530.urbk"
    newer = directory / "urb-research-2026-12-01-1545.urbk"
    older.write_bytes(b"old")
    newer.write_bytes(b"newer")
    os.utime(older, (1_800_000_000, 1_800_000_000))
    os.utime(newer, (1_800_000_600, 1_800_000_600))
    for noise in ("urb-research-2026-12-01-1600.urbk.part", "build.json", "build.lock", "notes.txt"):
        (directory / noise).write_text("x")

    listed = storage.archive_infos()

    assert [(info.name, info.bytes) for info in listed] == [(newer.name, 5), (older.name, 3)]


@pytest.mark.parametrize(
    "name",
    ["../migration/urb-research-2026-12-01-1530.urbk", "urb-research-2026-12-01-1530.urbk.part", "build.json"],
    ids=["traversal", "part", "status"],
)
def test_a_name_outside_the_archive_form_is_never_resolved(directory, name):
    (directory / "urb-research-2026-12-01-1530.urbk").write_bytes(b"x")
    (directory / "urb-research-2026-12-01-1530.urbk.part").write_bytes(b"x")

    with pytest.raises(LookupError):
        storage.archive_path(name)


def test_a_missing_archive_is_not_found(directory):
    with pytest.raises(LookupError):
        storage.archive_path("urb-research-2026-12-01-1530.urbk")


def test_delete_removes_exactly_the_named_archive(directory):
    kept = directory / "urb-research-2026-12-01-1530.urbk"
    dropped = directory / "urb-research-2026-12-01-1531.urbk"
    kept.write_bytes(b"x")
    dropped.write_bytes(b"x")

    storage.delete_archive(dropped.name)

    assert sorted(path.name for path in directory.iterdir()) == [kept.name]


def test_a_build_in_progress_holds_its_name(directory):
    (directory / "urb-research-2026-12-01-1530.urbk").write_bytes(b"x")
    (directory / "urb-research-2026-12-01-1530-2.urbk.part").write_bytes(b"x")

    assert storage.taken_names() == {
        "urb-research-2026-12-01-1530.urbk",
        "urb-research-2026-12-01-1530-2.urbk",
    }


def test_the_sweep_removes_unfinished_archives_only(directory):
    finished = directory / "urb-research-2026-12-01-1530.urbk"
    finished.write_bytes(b"x")
    (directory / "urb-research-2026-12-01-1531.urbk.part").write_bytes(b"x")

    storage.sweep_parts()

    assert [path.name for path in directory.iterdir()] == [finished.name]
