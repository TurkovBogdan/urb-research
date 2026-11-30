"""Открытие папки: команда без оболочки и с одним аргументом, отказ называет причину.

Настоящий файловый менеджер в тесте не открывается: подменяется поиск программы и запуск процесса,
а проверяется то, что уходит в систему, и то, как читается её ответ.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from src.modules.research.migration import opener
from src.modules.research.migration.opener import FolderOpenError, open_in_file_manager

pytestmark = pytest.mark.pure

FOLDER = Path("/srv/urb-research/runtime/prod/migration")


class _Process:
    """Ответ запущенного средства: код выхода или «ещё работает»."""

    launched: list[tuple[list[str], dict]] = []

    def __init__(self, args, **options):
        type(self).launched.append((args, options))

    def wait(self, timeout=None):
        # «Ещё работает» — только для ожидания с таймаутом: без таймаута процесс дожидаются до
        # конца, и он когда-нибудь выходит.
        still_running = self.exit_code is None and timeout is not None
        if still_running:
            raise subprocess.TimeoutExpired(cmd="opener", timeout=timeout)
        return self.exit_code or 0


@pytest.fixture
def linux(monkeypatch):
    _Process.launched = []
    monkeypatch.setattr(opener.sys, "platform", "linux")
    monkeypatch.setattr(opener.shutil, "which", lambda command: f"/usr/bin/{command}")
    return monkeypatch


def _answering(exit_code):
    return type("Answering", (_Process,), {"exit_code": exit_code})


def test_the_folder_is_the_only_argument_and_no_shell_is_involved(linux):
    linux.setattr(opener.subprocess, "Popen", _answering(0))

    open_in_file_manager(FOLDER)

    [(args, options)] = _Process.launched
    assert args == ["/usr/bin/xdg-open", str(FOLDER)]
    assert options.get("shell") is not True
    assert options["start_new_session"] is True


def test_a_failing_opener_is_reported_with_its_exit_code(linux):
    linux.setattr(opener.subprocess, "Popen", _answering(4))

    with pytest.raises(FolderOpenError, match="xdg-open завершился с кодом 4"):
        open_in_file_manager(FOLDER)


def test_an_opener_still_running_counts_as_launched(linux):
    linux.setattr(opener.subprocess, "Popen", _answering(None))

    open_in_file_manager(FOLDER)

    assert len(_Process.launched) == 1


def test_no_opener_installed_is_reported_before_anything_runs(linux):
    linux.setattr(opener.shutil, "which", lambda command: None)
    linux.setattr(opener.subprocess, "Popen", _answering(0))

    with pytest.raises(FolderOpenError, match="нет xdg-open"):
        open_in_file_manager(FOLDER)
    assert _Process.launched == []


def test_macos_uses_open(linux):
    linux.setattr(opener.sys, "platform", "darwin")
    linux.setattr(opener.subprocess, "Popen", _answering(0))

    open_in_file_manager(FOLDER)

    assert _Process.launched[0][0] == ["/usr/bin/open", str(FOLDER)]
