"""Ожидаемая версия схемы из миграций той же сборки."""

from functools import lru_cache
from pathlib import Path

from alembic.config import Config
from alembic.script import ScriptDirectory


def migration_config(path: Path) -> Config:
    if not path.is_file():
        raise RuntimeError("Не найден файл настроек Alembic")
    config = Config(str(path))
    heads = ScriptDirectory.from_config(config).get_heads()
    if len(heads) != 1:
        raise RuntimeError("Ожидается единственная вершина миграций")
    return config


@lru_cache(maxsize=8)
def expected_head(path: Path) -> str:
    config = migration_config(path)
    return ScriptDirectory.from_config(config).get_current_head()
