import logging
import threading
from urllib.parse import urlsplit

from fastapi import FastAPI, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api import assistant, avatar, channels, demo, learning, metrics, payments, session, shield, sos
from app.config import settings
from app.security import AccessDenied, access_denied_handler, auth, denied_response
from app.services import pii, store
from app.services.bank import bank, set_owner

pii.install_log_filter()  # ПДн не попадают в журнал приложения (docs/security/claims.md)


def _configure_app_logging() -> None:
    """Журнал приложения в stdout контейнера, уровень INFO (C64: входы на стенд, предупреждения безопасности).

    Без этого Python выводит только WARNING и выше, и строки «Вход на стенд: …» молча терялись. Маскировка ПДн
    (C50) срабатывает раньше — при создании записи, — поэтому в вывод попадает уже маскированный текст.
    """
    for name in ("app", "start"):
        logger = logging.getLogger(name)
        if not logger.handlers:
            handler = logging.StreamHandler()
            handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
            logger.addHandler(handler)
        logger.setLevel(logging.INFO)
        logger.propagate = False


_configure_app_logging()

# В prod схема API и Swagger не публикуются (docs/security/claims.md, C36)
_docs = {} if settings.env != "prod" else {"docs_url": None, "redoc_url": None, "openapi_url": None}
app = FastAPI(title="nexus · Старт", version="0.2.0", description="Контракты: docs/api.md", **_docs)
app.add_exception_handler(AccessDenied, access_denied_handler)


@app.exception_handler(RequestValidationError)
async def validation_error(_: Request, exc: RequestValidationError):
    """422 без эха присланных данных: в ответ не попадают ПДн, мегабайты base64 и значения вроде inf,
    которые не превращаются в JSON (раньше такой ответ падал с 500)."""
    errors = [{"loc": list(e.get("loc", ())), "msg": str(e.get("msg", "")), "type": e.get("type")} for e in exc.errors()]
    return JSONResponse({"detail": errors, "code": "invalid_request"}, status_code=422)

for module in (auth, session, demo, payments, sos, shield, learning, avatar, assistant, channels, metrics):
    app.include_router(module.router)

UNSAFE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}


@app.middleware("http")
async def persist_bank(request: Request, call_next):
    """Запрос работает с копиями героев своего логина стенда; после изменяющего запроса сохраняем их в PostgreSQL."""
    set_owner(auth.current_user(request))
    response = await call_next(request)
    if request.method != "GET":
        await run_in_threadpool(store.save, bank.take_touched())
    return response


def _same_origin(request: Request) -> bool:
    """Origin изменяющего запроса совпадает с адресом стенда или есть в CORS_ORIGINS. Без Origin — не браузер, пускаем:
    cookie и так SameSite=Strict, а этот шаг закрывает CSRF и в старых браузерах."""
    origin = request.headers.get("origin")
    if not origin:
        return True
    if origin in settings.cors_origin_list:
        return True
    return urlsplit(origin).netloc.lower() == request.headers.get("host", "").lower()


@app.middleware("http")
async def guard(request: Request, call_next):
    """Вход на стенд и защита от CSRF — до любого обработчика, для любого пути (закрыто по умолчанию).

    Путь берём только из scope["path"] — по нему же идёт маршрутизация. request.url собирается из заголовка Host,
    и Host вида «x?» или «x#» делает request.url.path пустым: так проверку можно было обойти (C60)."""
    try:
        if settings.origin_check and request.method in UNSAFE_METHODS and not _same_origin(request):
            raise AccessDenied(403, "bad_origin", "Запрос с чужого сайта отклонён")
        auth.require_site_auth(request)
    except AccessDenied as e:
        return denied_response(e)
    return await call_next(request)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    """Ответы API не кэшируются и не угадываются по содержимому. Остальные заголовки ставит nginx."""
    response = await call_next(request)
    if request.scope["path"].startswith("/api"):
        response.headers.setdefault("Cache-Control", "no-store")
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["X-Frame-Options"] = "DENY"
    return response


class BodySizeLimit:
    """Тело запроса больше MAX_BODY_MB — 413 (C52), и с Content-Length, и без него (chunked).

    С Content-Length отвечаем сразу, не читая тело. Без него считаем байты по мере чтения: как только лимит
    превышен, приложению отдаём пустой конец тела (дальше не читаем), а его ответ подменяем на 413.
    Исключение бросать нельзя: FastAPI превращает любую ошибку чтения тела в 400."""

    HEADERS = {"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff", "Referrer-Policy": "no-referrer", "X-Frame-Options": "DENY"}

    def __init__(self, app_) -> None:
        self.app = app_

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        limit = int(settings.max_body_mb * 1024 * 1024)
        declared = dict(scope.get("headers") or []).get(b"content-length")
        if declared is not None and declared.isdigit() and int(declared) > limit:
            return await self._reject(scope, receive, send)

        received, too_large, replied = 0, False, False

        async def limited_receive():
            nonlocal received, too_large
            if too_large:
                return {"type": "http.disconnect"}
            message = await receive()
            if message["type"] == "http.request":
                received += len(message.get("body", b""))
                if received > limit:
                    too_large = True
                    return {"type": "http.request", "body": b"", "more_body": False}
            return message

        async def guarded_send(message):
            nonlocal replied
            if not too_large:
                return await send(message)
            if not replied:  # вместо ответа приложения — один ответ 413
                replied = True
                await self._reject(scope, receive, send)

        await self.app(scope, limited_receive, guarded_send)
        if too_large and not replied:
            await self._reject(scope, receive, send)

    @classmethod
    async def _reject(cls, scope, receive, send):
        response = JSONResponse(
            {"detail": "Запрос слишком большой", "code": "too_large"}, status_code=413, headers=cls.HEADERS
        )
        await response(scope, receive, send)


# CORS — только для источников из CORS_ORIGINS (в prod пусто: фронт и API на одном домене), C36. Cookie чужим
# источникам не передаём: фронт ходит в API с того же адреса (nginx или прокси Vite)
if settings.cors_origin_list:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type"],
    )
app.add_middleware(BodySizeLimit)


@app.on_event("startup")
def check_auth_configuration():
    """Вход включён, а пользователей нет — бэкенд не стартует (закрыто по умолчанию)."""
    auth.check_configuration()


@app.on_event("startup")
def warm_up_ocr():
    """Модель распознавания скриншотов грузится ~20 с — делаем это в фоне при старте, а не на первом запросе."""
    from app.services import shield

    def load():
        try:
            shield._ocr_reader()
        except shield.OcrUnavailable:
            pass

    threading.Thread(target=load, daemon=True).start()


@app.get("/api/health")
def health():
    return {"status": "ok"}
