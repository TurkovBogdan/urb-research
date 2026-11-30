"""Таблица потоком: порции заданного размера, порядок вставки, счёт в той же сессии."""

from __future__ import annotations

from datetime import datetime

import pytest
from sqlalchemy import Column, DateTime, MetaData, String, Table, insert

from src.core.config import Config
from src.core.database import close_database, init_database, session_scope, write_scope
from src.core.database.table_stream import count_rows, stream_rows

pytestmark = pytest.mark.db

_METADATA = MetaData()
PROBE = Table(
    "table_stream_probe",
    _METADATA,
    Column("code", String(10), primary_key=True),
    Column("created_at", DateTime, nullable=False),
)
# Одна секунда на всех: порядок вставки различает их только rowid.
SAME_SECOND = datetime(2026, 11, 30, 12, 0, 0)


@pytest.fixture
async def probe(config: Config):
    engine = await init_database(config)
    async with engine.begin() as conn:
        await conn.run_sync(_METADATA.create_all)
    try:
        yield
    finally:
        await close_database()


async def test_rows_come_in_partitions_in_the_order_they_were_inserted(probe):
    codes = ["zz", "aa", "mm", "bb", "yy"]
    async with write_scope() as session:
        await session.execute(insert(PROBE), [{"code": code, "created_at": SAME_SECOND} for code in codes])

    async with session_scope() as session:
        partitions = [rows async for rows in stream_rows(session, PROBE, partition=2)]
        total = await count_rows(session, PROBE)

    assert [len(rows) for rows in partitions] == [2, 2, 1]
    assert [row["code"] for rows in partitions for row in rows] == codes
    assert partitions[0][0] == {"code": "zz", "created_at": SAME_SECOND}
    assert total == 5


async def test_an_empty_table_yields_nothing(probe):
    async with session_scope() as session:
        partitions = [rows async for rows in stream_rows(session, PROBE, partition=2)]
        total = await count_rows(session, PROBE)

    assert (partitions, total) == ([], 0)
