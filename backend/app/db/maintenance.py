"""Ограниченные изменения фоновых задач под блокировкой PostgreSQL."""

from sqlalchemy import delete, select


def delete_batch(db, table, condition, limit):
    query = delete(table).where(condition)
    if limit is not None:
        ids = (select(table.c.id).where(condition).order_by(table.c.id)
               .limit(limit).with_for_update(skip_locked=True))
        query = query.where(table.c.id.in_(ids))
    return db.execute(query).rowcount
