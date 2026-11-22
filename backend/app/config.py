from pathlib import Path

from pydantic_settings import BaseSettings
from sqlalchemy.engine import URL


class Settings(BaseSettings):
    # База. Пароля по умолчанию нет: без DATABASE_URL и без POSTGRES_PASSWORD состояние живёт только в памяти
    database_url: str = ""
    postgres_user: str = "nexus"
    postgres_password: str = ""
    postgres_db: str = "nexus"
    postgres_host: str = "localhost"
    postgres_port: int = 5432
    persist_state: bool = True  # сохранять фейковый банк в PostgreSQL; без базы всё равно работает в памяти

    content_dir: Path = Path(__file__).resolve().parents[2] / "content"
    llm_provider: str = "none"  # none | ollama | gigachat
    ollama_url: str = "http://localhost:11434"
    ollama_model: str = "qwen2.5:7b-instruct"
    gigachat_credentials: str = ""  # ключ авторизации из личного кабинета GigaChat API
    gigachat_scope: str = "GIGACHAT_API_PERS"
    gigachat_model: str = "GigaChat"
    gigachat_ca_bundle: str = ""  # путь к сертификату Минцифры, если его нет в системе
    env: str = "dev"  # dev | prod; в prod выключены Swagger и схема API
    cors_origins: str = "http://localhost:5173"  # через запятую; в prod фронтенд и API на одном домене

    # ---- Гигиена (Б3) ----
    max_body_mb: float = 12  # больше любого законного запроса (скриншоты ≤ 7 МБ в base64 ≈ 9,3 МБ)

    # ---- Вход на стенд ----
    site_auth: bool = True  # закрыть весь сайт логином; выключать только для локальной разработки и тестов
    site_users: str = ""  # «логин=хэш,логин=хэш»; хэш делает python -m app.security.users add <логин>
    auth_secret: str = ""  # ключ подписи cookie входа (≥ 32 символов); пусто — случайный до перезапуска
    auth_ttl_hours: int = 12
    cookie_secure: bool = True  # cookie только по HTTPS; false — только если стенд без HTTPS (небезопасно)
    trust_proxy: bool = False  # брать IP клиента из X-Real-IP (только когда бэкенд закрыт за nginx)
    origin_check: bool = True  # изменяющие запросы с чужим Origin отклоняются (защита от CSRF)

    # ---- Сессия демо: доступ только к своему герою (Б5) ----
    demo_session_ttl_hours: int = 12

    # ---- Частота запросов с одного IP (Б5, C31) ----
    rate_limit_enabled: bool = True
    rate_shield_per_minute: int = 20
    rate_assistant_per_minute: int = 20
    rate_session_per_minute: int = 30
    login_max_failures: int = 10  # неудачных входов с одного IP за окно — дальше 429
    login_max_failures_user: int = 30  # неудачных входов в один логин за окно, со всех IP
    login_window_minutes: int = 15
    login_lockout_minutes: int = 30  # на сколько закрыть вход после серии ошибок; ГОСТ Р 57580.1, РД.11 — не меньше 30

    @property
    def db_url(self) -> str | URL | None:
        """Адрес базы: DATABASE_URL или собранный из POSTGRES_* (пароль экранируется). None — базы нет."""
        if self.database_url:
            return self.database_url
        if self.postgres_password:
            return URL.create(
                "postgresql+psycopg",
                username=self.postgres_user,
                password=self.postgres_password,
                host=self.postgres_host,
                port=self.postgres_port,
                database=self.postgres_db,
            )
        return None

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


settings = Settings()
