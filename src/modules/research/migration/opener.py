"""Открыть папку в файловом менеджере той машины, где работает установка.

Установка локальная: бекенд и браузер человека — на одной машине, поэтому папку открывает
бекенд системным средством (``xdg-open``, ``open``, ``os.startfile``). Аргумент один — путь папки
миграции, ввода из запроса в команде нет. Без рабочего стола средство падает или его нет вовсе —
тогда отказ с понятной причиной, а страница показывает путь.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import threading
from pathlib import Path

# Сколько ждать ответа средства открытия: ``xdg-open`` при успехе выходит за доли секунды, а
# зависший без рабочего стола не должен держать запрос.
_OPENER_WAIT_SECONDS = 3


class FolderOpenError(RuntimeError):
    """Папку открыть не удалось — причина в сообщении."""


def open_in_file_manager(path: Path) -> None:
    if sys.platform == "win32":
        _start_on_windows(path)
        return
    command = "open" if sys.platform == "darwin" else "xdg-open"
    executable = shutil.which(command)
    if executable is None:
        raise FolderOpenError(f"в системе нет {command}")
    process = subprocess.Popen(
        [executable, str(path)],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )
    try:
        exit_code = process.wait(timeout=_OPENER_WAIT_SECONDS)
    except subprocess.TimeoutExpired:
        # Средство ещё работает — окно, скорее всего, открывается. Дождаться его выхода нужно
        # всё равно, иначе процесс останется зомби у бекенда.
        threading.Thread(target=process.wait, daemon=True).start()
        return
    if exit_code != 0:
        raise FolderOpenError(f"{command} завершился с кодом {exit_code}")


def _start_on_windows(path: Path) -> None:
    try:
        os.startfile(path)  # type: ignore[attr-defined]
    except OSError as error:
        raise FolderOpenError(str(error)) from error


__all__ = ["FolderOpenError", "open_in_file_manager"]
