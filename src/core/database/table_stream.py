"""Таблица целиком, потоком: счёт строк и чтение порциями внутри уже открытой сессии.

Для выгрузок, которым нужна вся таблица за один снимок: вызывающий держит одну сессию на все
таблицы, а сюда приходит за строками. Строки — словари по именам колонок (Core, не ORM): долгое
чтение не копит объекты в сессии, и выгрузка получает ровно то, что лежит в колонках.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Any

from sqlalchemy import ColumnElement, Table, func, literal_column, select
from sqlalchemy.ext.asyncio import AsyncSession


async def count_rows(session: AsyncSession, table: Table) -> int:
    return (await session.execute(select(func.count()).select_from(table))).scalar_one()


async def stream_rows(
    session: AsyncSession, table: Table, *, partition: int
) -> AsyncIterator[list[dict[str, Any]]]:
    """Строки таблицы порциями по ``partition`` в порядке вставки, насколько база его знает."""
    statement = select(table).order_by(*_insertion_order(session, table))
    result = await session.stream(statement.execution_options(yield_per=partition))
    async for rows in result.mappings().partitions(partition):
        yield [dict(row) for row in rows]


def _insertion_order(session: AsyncSession, table: Table) -> tuple[ColumnElement[Any], ...]:
    """SQLite помнит порядок вставки в ``rowid``; у PostgreSQL его нет — время создания и ключ.

    У строк одной секунды время совпадает (база хранит секунды), и только ``rowid`` разводит их
    в том порядке, в каком они появились.
    """
    if session.bind is not None and session.bind.dialect.name == "sqlite":
        return (literal_column("rowid"),)
    created_at = table.columns.get("created_at")
    leading = (created_at,) if created_at is not None else ()
    return (*leading, *table.primary_key.columns)


__all__ = ["count_rows", "stream_rows"]
