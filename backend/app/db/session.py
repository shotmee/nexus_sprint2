"""Подключение к PostgreSQL."""
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.config import settings

if settings.db_url is None:  # store.enabled() сюда не заходит, но импорт не должен падать
    raise RuntimeError("База не настроена: задайте DATABASE_URL или POSTGRES_PASSWORD")

# connect_timeout — чтобы без поднятой базы (локальный запуск, тесты) не ждать минуту, а сразу уйти в память
engine = create_engine(settings.db_url, pool_pre_ping=True, connect_args={"connect_timeout": 3})
SessionLocal = sessionmaker(bind=engine, autoflush=False)
