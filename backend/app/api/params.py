"""Параметры пути и запроса (C52): идентификаторы — только [a-z0-9_]. Всё остальное — 422 без эха присланного."""
from typing import Annotated

from fastapi import Path, Query

ID_PATTERN = r"^[a-z0-9_]+$"

PathId = Annotated[str, Path(min_length=1, max_length=64, pattern=ID_PATTERN)]
QueryId = Annotated[str, Query(min_length=1, max_length=64, pattern=ID_PATTERN)]
