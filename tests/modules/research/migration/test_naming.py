"""Имя архива: читается человеком в папке загрузок и строго разбирается, когда приходит из адреса."""

from __future__ import annotations

from datetime import datetime

import pytest

from src.modules.research.migration.naming import archive_name, is_archive_name

pytestmark = pytest.mark.pure


def test_name_carries_the_source_and_the_minute_of_the_build():
    assert archive_name(datetime(2026, 12, 1, 15, 30, 59), taken=()) == "urb-research-2026-12-01-1530.urbk"


def test_a_second_build_within_one_minute_gets_the_next_free_suffix():
    taken = {"urb-research-2026-12-01-1530.urbk", "urb-research-2026-12-01-1530-2.urbk"}

    assert archive_name(datetime(2026, 12, 1, 15, 30), taken) == "urb-research-2026-12-01-1530-3.urbk"


@pytest.mark.parametrize(
    "name",
    ["urb-research-2026-12-01-1530.urbk", "urb-research-2026-12-01-1530-2.urbk", "urb-research-2026-12-01-0005-117.urbk"],
)
def test_names_the_builder_gives_are_recognised(name):
    assert is_archive_name(name)


@pytest.mark.parametrize(
    "name",
    [
        "../../etc/passwd",
        "urb-research-2026-12-01-1530.urbk.part",
        "urb-research-2026-12-01-1530.urbk/../build.json",
        "urb-research-2026-12-01-1530.zip",
        "urb-research-2026-12-01-1530.urbk\n",
        "URB-research-2026-12-01-1530.urbk",
        "urb-research-2026-12-01.urbk",
        "build.json",
    ],
    ids=["traversal", "part", "nested", "extension", "newline", "case", "no-time", "status"],
)
def test_any_other_name_is_refused(name):
    assert not is_archive_name(name)
