"""Тесты на утверждения о защите данных из docs/security/claims.md (Спринт 2, задача Б3).

Каждый тест — строка в docs/security/claims.md (C36, C38, C42, C43). Тесты написаны по тексту
утверждения, а не по коду: если утверждение перестанет быть верным, тест должен упасть.

Конфигурационные файлы (docker-compose, nginx.conf, Dockerfile) разбираются регулярными выражениями
и маленьким разборщиком nginx — без новых зависимостей. Пути считаются от этого файла, поэтому тесты
работают и из backend/, и из корня репозитория.
"""
import base64
import hashlib
import json
import os
import re
import struct
import subprocess
import sys
import zlib
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.main import app
from tests.helpers import demo_client

ROOT = Path(__file__).resolve().parents[2]
BACKEND = ROOT / "backend"
FRONTEND = ROOT / "frontend"

client = demo_client()  # сессии всех героев: без сессии данные героя закрыты (C30)


def _read(path: Path) -> str:
    assert path.is_file(), f"нет файла {path.relative_to(ROOT)}"
    return path.read_text(encoding="utf-8")


# ---------------------------------------------------------------------------------------------
# Вспомогательное: docker-compose без pyyaml
# ---------------------------------------------------------------------------------------------
def _strip_yaml_comment(line: str) -> str:
    """Убирает комментарий `# ...` вне кавычек (в значениях ${VAR:?текст} решётки нет)."""
    quote = None
    for i, ch in enumerate(line):
        if quote:
            if ch == quote:
                quote = None
        elif ch in "\"'":
            quote = ch
        elif ch == "#" and (i == 0 or line[i - 1].isspace()):
            return line[:i].rstrip()
    return line.rstrip()


def _compose_services(text: str) -> dict[str, str]:
    """Блоки сервисов из раздела services: {имя: текст блока}."""
    lines = [_strip_yaml_comment(l) for l in text.splitlines()]
    services: dict[str, list[str]] = {}
    in_services = False
    current = None
    for line in lines:
        if not line.strip():
            continue
        indent = len(line) - len(line.lstrip())
        if indent == 0:
            in_services = line.strip() == "services:"
            current = None
            continue
        if not in_services:
            continue
        m = re.match(r"^ {2}([A-Za-z0-9_.-]+):\s*$", line)
        if m:
            current = m.group(1)
            services[current] = []
        elif current:
            services[current].append(line)
    return {name: "\n".join(body) for name, body in services.items()}


def _compose_value(block: str, key: str) -> str | None:
    """Значение ключа `KEY: value` в блоке (первое вхождение), без внешних кавычек."""
    m = re.search(rf"^\s*{re.escape(key)}:\s*(.*)$", block, re.M)
    if not m:
        return None
    value = m.group(1).strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
        value = value[1:-1]
    return value


def _compose_ports(block: str) -> list[str]:
    """Все записи портов сервиса: короткий синтаксис списком или в [..]."""
    ports: list[str] = []
    lines = block.splitlines()
    for i, line in enumerate(lines):
        m = re.match(r"^(\s*)ports:\s*(.*)$", line)
        if not m:
            continue
        indent, rest = len(m.group(1)), m.group(2).strip()
        if rest.startswith("["):
            ports += [p.strip().strip("\"'") for p in rest.strip("[]").split(",") if p.strip()]
            continue
        for nxt in lines[i + 1:]:
            if len(nxt) - len(nxt.lstrip()) <= indent:
                break
            item = re.match(r"^\s*-\s*(.+)$", nxt)
            if item:
                ports.append(item.group(1).strip().strip("\"'"))
            else:
                # длинный синтаксис (target/published/host_ip) этот разбор не понимает — не пропускаем молча
                ports.append(nxt.strip())
    return ports


def _strip_all_comments(text: str) -> str:
    return "\n".join(_strip_yaml_comment(l) for l in text.splitlines())


def _vars(value: str) -> list[tuple[str, str, str]]:
    """Подстановки ${NAME}, ${NAME:-default}, ${NAME:?error}: [(имя, оператор, хвост)]."""
    return re.findall(r"\$\{([A-Za-z_][A-Za-z0-9_]*)(?:(:?[-?])([^}]*))?\}", value)


# C36a. «В docker-compose.prod.yml у пароля PostgreSQL нет значения по умолчанию: без POSTGRES_PASSWORD
#        стенд не запускается (${VAR:?...})»
def test_c36a_prod_postgres_password_has_no_default():
    text = _read(ROOT / "docker-compose.prod.yml")
    services = _compose_services(text)
    assert "db" in services, "в docker-compose.prod.yml нет сервиса db"
    password = _compose_value(services["db"], "POSTGRES_PASSWORD")
    assert password is not None, "у сервиса db не задан POSTGRES_PASSWORD"
    assert re.fullmatch(r"\$\{POSTGRES_PASSWORD:\?[^}]*\}", password), (
        f"POSTGRES_PASSWORD должен быть вида ${{POSTGRES_PASSWORD:?...}} (без значения по умолчанию), а задан: {password}"
    )
    # Ни одна подстановка пароля в файле не подставляет значение по умолчанию
    for name, op, tail in _vars(_strip_all_comments(text)):
        if name == "POSTGRES_PASSWORD":
            assert op == ":?", f"в docker-compose.prod.yml пароль подставляется с запасным значением: ${{{name}{op}{tail}}}"


# C36a. «DATABASE_URL в docker-compose.prod.yml не содержит зашитого пароля»
def test_c36a_prod_database_url_has_no_hardcoded_password():
    services = _compose_services(_read(ROOT / "docker-compose.prod.yml"))
    urls = {name: _compose_value(block, "DATABASE_URL") for name, block in services.items()}
    urls = {name: url for name, url in urls.items() if url}
    assert urls, "в docker-compose.prod.yml нет DATABASE_URL"
    for name, url in urls.items():
        candidates = [url]
        # запасные значения ${...:-...} тоже могут содержать адрес с паролем
        candidates += [tail for _, op, tail in _vars(url) if op in ("-", ":-")]
        for candidate in candidates:
            tokens: list[str] = []

            def keep(m):
                tokens.append(m.group(0))
                return f"\0{len(tokens) - 1}\0"

            masked = re.sub(r"\$\{[^}]*\}", keep, candidate)
            m = re.match(r"^[A-Za-z][A-Za-z0-9+.-]*://([^@/]*)@", masked)
            if not m or ":" not in m.group(1):
                continue  # в адресе нет пары пользователь:пароль
            secret = m.group(1).split(":", 1)[1]
            ref = re.fullmatch(r"\0(\d+)\0", secret)
            assert ref, f"{name}: в DATABASE_URL зашит пароль: {candidate}"
            var = _vars(tokens[int(ref.group(1))])
            assert var and var[0][1] in ("", ":?", "?"), (
                f"{name}: пароль в DATABASE_URL подставляется со значением по умолчанию: {tokens[int(ref.group(1))]}"
            )


# C36b. «В docker-compose.yml порты базы (5432), бэкенда (8000) и Ollama (11434) опубликованы только на 127.0.0.1»
@pytest.mark.parametrize("service,port", [("db", "5432"), ("backend", "8000"), ("ollama", "11434")])
def test_c36b_dev_ports_bound_to_localhost(service, port):
    services = _compose_services(_read(ROOT / "docker-compose.yml"))
    assert service in services, f"в docker-compose.yml нет сервиса {service}"
    for entry in _compose_ports(services[service]):
        assert not re.match(r"(target|published|host_ip|protocol|mode|name|app_protocol):", entry), (
            f"{service}: непонятная запись порта (длинный синтаксис?): {entry} — обновите разбор в тесте"
        )
        assert entry.startswith("127.0.0.1:"), f"{service}: порт опубликован не только на 127.0.0.1: {entry}"
    # и на любом другом сервисе эти порты тоже не торчат наружу
    for name, block in services.items():
        for entry in _compose_ports(block):
            parts = entry.split("/")[0].split(":")
            if port in parts:
                assert entry.startswith("127.0.0.1:"), f"{name}: порт {port} опубликован не только на 127.0.0.1: {entry}"


# C36b. «Образ Ollama с закреплённой версией (не latest и не без тега)»
def test_c36b_ollama_image_is_pinned():
    images = []
    for compose in ("docker-compose.yml", "docker-compose.prod.yml"):
        for line in _read(ROOT / compose).splitlines():
            m = re.match(r"^\s*image:\s*[\"']?([^\s\"']+)", _strip_yaml_comment(line))
            if m and re.match(r"^(docker\.io/)?(ollama/)?ollama(:|@|$)", m.group(1)):
                images.append((compose, m.group(1)))
    assert any(c == "docker-compose.yml" for c, _ in images), "в docker-compose.yml нет образа Ollama"
    for compose, image in images:
        if "@sha256:" in image:
            continue  # закреплён по дайджесту
        name_tag = image.rsplit("/", 1)[-1]
        assert ":" in name_tag, f"{compose}: образ Ollama без тега (= latest): {image}"
        tag = name_tag.split(":", 1)[1]
        assert tag and tag != "latest", f"{compose}: образ Ollama не закреплён: {image}"
        assert "$" not in tag, f"{compose}: тег Ollama задаётся переменной, версия не закреплена: {image}"


# ---------------------------------------------------------------------------------------------
# C36c, C36d: приложение с другими настройками — в отдельном процессе
# ---------------------------------------------------------------------------------------------
# Настройки читаются при импорте app.main, поэтому prod и другой CORS_ORIGINS проверяем, импортируя
# приложение заново в подпроцессе: так нет риска «протечь» настройками в остальные тесты.
_PROBE = r"""
import json, sys
from fastapi.testclient import TestClient
from app.main import app
client = TestClient(app)
out = []
for method, path, headers in json.load(sys.stdin):
    r = client.request(method, path, headers=headers)
    out.append({"status": r.status_code, "headers": {k.lower(): v for k, v in r.headers.items()}})
print("PROBE-RESULT " + json.dumps(out))
"""


def _probe(env: dict[str, str], requests: list[tuple[str, str, dict]]) -> list[dict]:
    environ = {k: v for k, v in os.environ.items() if k.upper() not in ("ENV", "CORS_ORIGINS")}
    environ.update(PERSIST_STATE="0", CONTENT_DIR=str(ROOT / "content"))
    environ.update(env)
    proc = subprocess.run(
        [sys.executable, "-c", _PROBE], cwd=BACKEND, env=environ, input=json.dumps(requests),
        capture_output=True, text=True, timeout=180,
    )
    assert proc.returncode == 0, f"приложение не запустилось с {env}:\n{proc.stderr[-3000:]}"
    line = next(l for l in reversed(proc.stdout.splitlines()) if l.startswith("PROBE-RESULT "))
    return json.loads(line[len("PROBE-RESULT "):])


_DOC_PATHS = ["/docs", "/redoc", "/openapi.json"]


# C36c. «При ENV=prod Swagger и схема API не отдаются (/docs, /redoc, /openapi.json — 404)»
def test_c36c_prod_hides_swagger_and_schema():
    results = _probe({"ENV": "prod"}, [("GET", p, {}) for p in _DOC_PATHS] + [("GET", "/api/health", {})])
    for path, r in zip(_DOC_PATHS, results):
        assert r["status"] == 404, f"в prod {path} отдаётся: статус {r['status']}"
    assert results[-1]["status"] == 200, "в prod само API должно работать (/api/health)"


# C36c. «В dev /docs и /openapi.json доступны»
def test_c36c_dev_serves_swagger_and_schema():
    docs, schema = _probe({"ENV": "dev"}, [("GET", "/docs", {}), ("GET", "/openapi.json", {})])
    assert docs["status"] == 200, f"в dev /docs недоступен: {docs['status']}"
    assert schema["status"] == 200, f"в dev /openapi.json недоступен: {schema['status']}"


def _preflight(origin: str, method: str = "POST", headers: str = "content-type") -> tuple[str, str, dict]:
    return ("OPTIONS", "/api/shield/check", {
        "Origin": origin, "Access-Control-Request-Method": method, "Access-Control-Request-Headers": headers,
    })


def _csv(value: str | None) -> set[str]:
    return {v.strip().lower() for v in (value or "").split(",") if v.strip()}


EVIL = "https://evil.example"
LOCAL = "http://localhost:5173"
# Эти заголовки браузер и так отправляет без разрешения CORS (Fetch, CORS-safelisted request headers),
# их упоминание в ответе не расширяет доступ. Content-Type разрешён явно.
_SAFELISTED = {"accept", "accept-language", "content-language"}


@pytest.fixture(scope="module")
def cors_default():
    """Приложение без CORS_ORIGINS — значение по умолчанию."""
    return _probe({}, [
        _preflight(EVIL),
        _preflight(LOCAL),
        _preflight(LOCAL, method="DELETE"),
        _preflight(LOCAL, method="PUT"),
        _preflight(LOCAL, headers="authorization"),
        _preflight(LOCAL, headers="x-custom-header"),
        ("GET", "/api/health", {"Origin": EVIL}),
        ("GET", "/api/health", {"Origin": LOCAL}),
    ])


# C36d. «На preflight-запрос с чужого Origin ответ не содержит Access-Control-Allow-Origin с этим Origin»
def test_c36d_cors_rejects_foreign_origin(cors_default):
    preflight, simple = cors_default[0], cors_default[6]
    for r in (preflight, simple):
        allowed = r["headers"].get("access-control-allow-origin")
        assert allowed not in (EVIL, "*"), f"CORS разрешил чужой Origin: Access-Control-Allow-Origin: {allowed}"


# C36d. «По умолчанию разрешён http://localhost:5173: preflight с него содержит Access-Control-Allow-Origin»
def test_c36d_cors_allows_default_origin(cors_default):
    preflight, simple = cors_default[1], cors_default[7]
    assert preflight["status"] == 200, f"preflight с {LOCAL} отклонён: {preflight['status']}"
    assert preflight["headers"].get("access-control-allow-origin") == LOCAL
    assert simple["headers"].get("access-control-allow-origin") == LOCAL


# C36d. «Разрешены только методы GET и POST»
def test_c36d_cors_allows_only_get_and_post(cors_default):
    ok = cors_default[1]
    methods = _csv(ok["headers"].get("access-control-allow-methods"))
    assert methods == {"get", "post"}, f"CORS разрешает методы {methods}, а должен только GET и POST"
    for r, method in ((cors_default[2], "delete"), (cors_default[3], "put")):
        assert r["status"] != 200, f"preflight с методом {method.upper()} не отклонён"
        assert method not in _csv(r["headers"].get("access-control-allow-methods"))


# C36d. «Разрешён только заголовок Content-Type»
def test_c36d_cors_allows_only_content_type_header(cors_default):
    ok = cors_default[1]
    headers = _csv(ok["headers"].get("access-control-allow-headers"))
    assert "content-type" in headers, f"Content-Type не разрешён: {headers}"
    assert headers - _SAFELISTED == {"content-type"}, f"CORS разрешает лишние заголовки: {headers}"
    for r, header in ((cors_default[4], "authorization"), (cors_default[5], "x-custom-header")):
        assert r["status"] != 200, f"preflight с заголовком {header} не отклонён"
        assert header not in _csv(r["headers"].get("access-control-allow-headers"))


# C36d. «Разрешённые источники берутся из переменной CORS_ORIGINS (по умолчанию http://localhost:5173)»
def test_c36d_cors_origins_come_from_env():
    own, other, local = _probe({"CORS_ORIGINS": "https://bank.example, https://second.example"}, [
        _preflight("https://bank.example"), _preflight("https://second.example"), _preflight(LOCAL),
    ])
    assert own["headers"].get("access-control-allow-origin") == "https://bank.example"
    assert other["headers"].get("access-control-allow-origin") == "https://second.example"
    assert local["headers"].get("access-control-allow-origin") != LOCAL, (
        "при заданном CORS_ORIGINS значение по умолчанию не должно оставаться разрешённым"
    )


# ---------------------------------------------------------------------------------------------
# C36e: frontend/nginx.conf
# ---------------------------------------------------------------------------------------------
def _nginx_tokens(text: str):
    """Токены nginx: слова/строки в кавычках, `;`, `{`, `}`; комментарии отброшены."""
    i, n = 0, len(text)
    while i < n:
        ch = text[i]
        if ch.isspace():
            i += 1
        elif ch == "#":
            while i < n and text[i] != "\n":
                i += 1
        elif ch in ";{}":
            yield ch
            i += 1
        elif ch in "\"'":
            j = i + 1
            while j < n and text[j] != ch:
                j += 2 if text[j] == "\\" else 1
            yield text[i + 1:j]
            i = j + 1
        else:
            j = i
            while j < n and not text[j].isspace() and text[j] not in ";{}":
                j += 1
            yield text[i:j]
            i = j


def _nginx_parse(text: str) -> list:
    """Дерево: [(имя, [аргументы], дети | None)]."""
    tokens = list(_nginx_tokens(text))
    pos = 0

    def block() -> list:
        nonlocal pos
        items, words = [], []
        while pos < len(tokens):
            tok = tokens[pos]
            pos += 1
            if tok == ";":
                items.append((words[0], words[1:], None))
                words = []
            elif tok == "{":
                name, args = words[0], words[1:]
                words = []
                items.append((name, args, block()))
            elif tok == "}":
                return items
            else:
                words.append(tok)
        return items

    return block()


def _add_headers(children: list) -> dict[str, str]:
    return {args[0].lower(): args[1] for name, args, _ in children if name == "add_header" and len(args) >= 2}


def _locations(children: list, path: str = ""):
    """Все location (включая вложенные): (имя, дети)."""
    for name, args, sub in children:
        if sub is not None and name in ("location", "if", "limit_except"):
            label = f"{path}{name} {' '.join(args)}".strip()
            yield label, sub
            yield from _locations(sub, label + " > ")


@pytest.fixture(scope="module")
def nginx():
    tree = _nginx_parse(_read(FRONTEND / "nginx.conf"))

    def servers(items):
        for name, _, sub in items:
            if sub is None:
                continue
            if name == "server":
                yield sub
            else:
                yield from servers(sub)

    found = list(servers(tree))
    assert found, "в frontend/nginx.conf нет блока server"
    return tree, found


def _csp_directives(csp: str) -> dict[str, list[str]]:
    out = {}
    for part in csp.split(";"):
        words = part.split()
        if words:
            out[words[0].lower()] = words[1:]
    return out


def _all_csp(nginx) -> list[tuple[str, str]]:
    """Все CSP в конфиге: уровня server и в каждом location."""
    _, servers = nginx
    out = []
    for server in servers:
        h = _add_headers(server)
        if "content-security-policy" in h:
            out.append(("server", h["content-security-policy"]))
        for label, sub in _locations(server):
            h = _add_headers(sub)
            if "content-security-policy" in h:
                out.append((label, h["content-security-policy"]))
    return out


SECURITY_HEADERS = {"content-security-policy", "x-content-type-options", "referrer-policy"}


# C36e. «Content-Security-Policy задан; X-Content-Type-Options nosniff и Referrer-Policy заданы»
def test_c36e_nginx_sets_security_headers(nginx):
    _, servers = nginx
    for server in servers:
        h = _add_headers(server)
        missing = SECURITY_HEADERS - set(h)
        assert not missing, f"nginx.conf: на уровне server не заданы {missing}"
        assert h["content-security-policy"].strip(), "пустой Content-Security-Policy"
        assert h["x-content-type-options"].strip().lower() == "nosniff"
        assert h["referrer-policy"].strip(), "пустой Referrer-Policy"


# C36e. «В script-src нет 'unsafe-inline' и 'unsafe-eval'; есть frame-ancestors 'none' и object-src 'none'»
def test_c36e_csp_directives(nginx):
    policies = _all_csp(nginx)
    assert policies, "Content-Security-Policy не задан"
    for where, csp in policies:
        d = _csp_directives(csp)
        script = d.get("script-src", d.get("default-src"))
        assert script is not None, f"{where}: нет script-src (и default-src)"
        lowered = [s.lower() for s in script]
        assert "'unsafe-inline'" not in lowered, f"{where}: в script-src есть 'unsafe-inline'"
        assert "'unsafe-eval'" not in lowered, f"{where}: в script-src есть 'unsafe-eval'"
        assert d.get("frame-ancestors") == ["'none'"], f"{where}: нет frame-ancestors 'none': {d.get('frame-ancestors')}"
        assert d.get("object-src") == ["'none'"], f"{where}: нет object-src 'none': {d.get('object-src')}"


# C36e. «Ни в одной директиве CSP нет внешних доменов (http:// или https://)»
def test_c36e_csp_has_no_external_domains(nginx):
    for where, csp in _all_csp(nginx):
        assert not re.search(r"https?://", csp, re.I), f"{where}: в CSP есть внешний адрес: {csp}"
        for directive, sources in _csp_directives(csp).items():
            for src in sources:
                # допустимы только ключевые слова в кавычках и схемы data:/blob:; всё остальное — домен или «*»
                assert src.startswith("'") or src.lower() in ("data:", "blob:"), (
                    f"{where}: в {directive} внешний источник {src}"
                )


# C36e. «server_tokens off»
def test_c36e_nginx_server_tokens_off(nginx):
    tree, servers = nginx

    def values(items):
        for name, args, sub in items:
            if name == "server_tokens":
                yield args[0].lower() if args else ""
            if sub is not None and name in ("http", "server"):
                yield from values(sub)

    found = list(values(tree))
    assert found, "в nginx.conf не задан server_tokens"
    assert all(v == "off" for v in found), f"server_tokens не off: {found}"


# C36e. «Все заголовки безопасности повторены в каждом location, где есть собственный add_header
#        (add_header внутри location отменяет заголовки уровня server)»
def test_c36e_security_headers_repeated_in_locations(nginx):
    _, servers = nginx
    for server in servers:
        top = _add_headers(server)
        assert top, "на уровне server нет add_header"
        checked = 0
        for label, sub in _locations(server):
            own = _add_headers(sub)
            if not own:
                continue  # заголовки уровня server наследуются
            checked += 1
            for header, value in top.items():
                assert header in own, f"{label}: свой add_header отменил заголовок {header} уровня server"
                assert own[header] == value, f"{label}: {header} отличается от уровня server: {own[header]!r} vs {value!r}"
            assert SECURITY_HEADERS <= set(own), f"{label}: нет заголовков {SECURITY_HEADERS - set(own)}"


# C36e. «Хеш 'sha256-...' в script-src совпадает с SHA-256 (base64) каждого встроенного <script> без атрибутов
#        в frontend/index.html»
def test_c36e_csp_hash_matches_inline_scripts(nginx):
    html = _read(FRONTEND / "index.html")
    inline = re.findall(r"<script>(.*?)</script>", html, re.S | re.I)
    assert inline, "в index.html нет встроенных скриптов — проверять нечего (уберите хеш из CSP или тест)"
    hashes = ["'sha256-" + base64.b64encode(hashlib.sha256(s.encode("utf-8")).digest()).decode() + "'" for s in inline]
    for where, csp in _all_csp(nginx):
        script = _csp_directives(csp).get("script-src", [])
        for i, h in enumerate(hashes, 1):
            assert h in script, (
                f"{where}: хеш встроенного скрипта №{i} из index.html ({h}) не найден в script-src: {script}"
            )


# C36f. «backend/Dockerfile: процесс запускается не от root (есть USER, и это не root/0)»
def test_c36f_backend_dockerfile_runs_as_non_root():
    text = _read(BACKEND / "Dockerfile")
    lines = [l.strip() for l in re.sub(r"\\\n", " ", text).splitlines() if l.strip() and not l.strip().startswith("#")]
    last_from = max(i for i, l in enumerate(lines) if re.match(r"FROM\s", l, re.I))
    users = [l.split(None, 1)[1].strip() for l in lines[last_from:] if re.match(r"USER\s", l, re.I)]
    assert users, "в финальной стадии backend/Dockerfile нет директивы USER — процесс работает от root"
    user = users[-1].split(":")[0].strip("\"'")
    assert user.lower() not in ("root", "0", ""), f"USER в backend/Dockerfile — root: {users[-1]}"


# C36g. «Фронтенд ничего не грузит с внешних доменов: в index.html и src/**/*.css нет http(s)-ссылок
#        в @import, url(), <link>, <script src>»
_EXTERNAL = r"(?:https?:)?//"


def _external_refs(text: str, html: bool) -> list[str]:
    found = []
    # @import "..."; @import url(...)
    found += re.findall(rf"@import\s+(?:url\(\s*)?[\"']?\s*({_EXTERNAL}[^\"')\s;]*)", text, re.I)
    # url(...) — data:-адреса не внешние, даже если внутри SVG есть xmlns="http://..."
    found += re.findall(rf"url\(\s*[\"']?\s*({_EXTERNAL}[^\"')\s]*)", text, re.I)
    if html:
        for tag in re.findall(r"<(?:link|script)\b[^>]*>", text, re.I):
            found += re.findall(rf"\b(?:href|src)\s*=\s*[\"']?\s*({_EXTERNAL}[^\"'\s>]*)", tag, re.I)
    return found


def test_c36g_frontend_loads_nothing_from_external_domains():
    files = [FRONTEND / "index.html"] + sorted(
        p for p in (FRONTEND / "src").rglob("*.css") if "node_modules" not in p.parts
    )
    offenders = []
    for path in files:
        for ref in _external_refs(_read(path), html=path.suffix == ".html"):
            offenders.append(f"{path.relative_to(ROOT)}: {ref}")
    assert not offenders, "фронтенд грузит ресурсы с внешних доменов:\n" + "\n".join(offenders)


# ---------------------------------------------------------------------------------------------
# C38: лимиты входных данных
# ---------------------------------------------------------------------------------------------
def _png() -> bytes:
    """Настоящий PNG 1×1 (стандартная библиотека, без Pillow)."""
    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0)
    idat = zlib.compress(b"\x00\xff\xff\xff")
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", idat) + chunk(b"IEND", b"")


def _b64(raw: bytes) -> str:
    return base64.b64encode(raw).decode()


# C38. «Щит: text длиннее 4000 символов → 422»
def test_c38_shield_text_over_4000_rejected():
    r = client.post("/api/shield/check", json={"text": "а" * 4001})
    assert r.status_code == 422, f"текст 4001 символ не отклонён: {r.status_code}"
    r = client.post("/api/shield/check", json={"text": "а" * 4000})
    assert r.status_code == 200, f"текст ровно 4000 символов не должен отклоняться: {r.status_code}"


# C38. «Щит: картинка, которая не PNG/JPEG/WEBP по содержимому, → 422»
@pytest.mark.parametrize("image", [
    _b64(b"GIF89a\x01\x00\x01\x00\x80\x00\x00\xff\xff\xff\x00\x00\x00!\xf9\x04\x00\x00\x00\x00\x00,\x00\x00\x00\x00"
         b"\x01\x00\x01\x00\x00\x02\x02D\x01\x00;"),
    "data:image/gif;base64," + _b64(b"GIF89a" + b"\x00" * 32),
    "data:image/png;base64," + _b64(b"GIF89a" + b"\x00" * 32),  # подпись data:-URL врёт — смотрим на содержимое
    _b64("Подработка без опыта, просто текст, а не картинка".encode()),
    "data:image/jpeg;base64," + _b64(b"just some text pretending to be jpeg"),
    "это вообще не base64 !!!",
], ids=["gif", "gif-data-url", "gif-as-png-data-url", "text-b64", "text-as-jpeg-data-url", "not-base64"])
def test_c38_shield_non_image_rejected(image):
    r = client.post("/api/shield/check", json={"image_base64": image})
    assert r.status_code == 422, f"не-картинка принята: статус {r.status_code}, {r.text[:200]}"


# C38. «Корректный PNG не отклоняется как „не картинка“ (200 или 503 — OCR может быть не установлен, — но не 422)»
@pytest.mark.parametrize("image", [_b64(_png()), "data:image/png;base64," + _b64(_png())], ids=["b64", "data-url"])
def test_c38_shield_valid_png_accepted(image):
    r = client.post("/api/shield/check", json={"image_base64": image})
    assert r.status_code in (200, 503), f"корректный PNG отклонён: статус {r.status_code}, {r.text[:200]}"


def _chat(**overrides):
    body = {"persona_id": "artem", "message": "Как распознать мошенника?", "history": []}
    body.update(overrides)
    return client.post("/api/assistant/chat", json=body)


# C38. «Ассистент: нормальный запрос с persona_id "artem" → 200»
def test_c38_assistant_normal_request_ok():
    history = [{"role": "user", "text": "Привет"}, {"role": "assistant", "text": "Здравствуйте!"}]
    r = _chat(history=history)
    assert r.status_code == 200, f"нормальный запрос к ассистенту не прошёл: {r.status_code}, {r.text[:200]}"


# C38. «Ассистент: message длиннее 1000 → 422»
def test_c38_assistant_message_over_1000_rejected():
    assert _chat(message="а" * 1001).status_code == 422, "сообщение 1001 символ не отклонено"
    assert _chat(message="а" * 1000).status_code == 200, "сообщение ровно 1000 символов не должно отклоняться"


# C38. «Ассистент: history больше 20 элементов → 422»
def test_c38_assistant_history_over_20_rejected():
    item = {"role": "user", "text": "привет"}
    assert _chat(history=[item] * 21).status_code == 422, "история из 21 реплики не отклонена"
    assert _chat(history=[item] * 20).status_code == 200, "история из 20 реплик не должна отклоняться"


# C38. «Ассистент: реплика в history длиннее 2000 символов → 422»
def test_c38_assistant_history_item_over_2000_rejected():
    long = {"role": "user", "text": "а" * 2001}
    r = _chat(history=[{"role": "assistant", "text": "Здравствуйте!"}, long])
    assert r.status_code == 422, f"реплика 2001 символ в истории не отклонена: {r.status_code}"
    ok = _chat(history=[{"role": "user", "text": "а" * 2000}])
    assert ok.status_code == 200, f"реплика ровно 2000 символов не должна отклоняться: {ok.status_code}"


# C38. «Перевод: поле to длиннее 64 символов → 422»
def test_c38_transfer_to_over_64_rejected():
    client.post("/api/demo/katya/reset")
    r = client.post("/api/payments/transfer", json={"persona_id": "katya", "to": "К" * 65, "amount": 10})
    assert r.status_code == 422, f"получатель длиной 65 символов не отклонён: {r.status_code}"
    r = client.post("/api/payments/transfer", json={"persona_id": "katya", "to": "К" * 64, "amount": 10})
    assert r.status_code == 200, f"получатель ровно 64 символа не должен отклоняться: {r.status_code}, {r.text[:200]}"


# C38. «Перевод: persona_id длиннее 32 → 422»
def test_c38_transfer_persona_id_over_32_rejected():
    r = client.post("/api/payments/transfer", json={"persona_id": "a" * 33, "to": "Мама", "amount": 10})
    assert r.status_code == 422, f"persona_id длиной 33 символа не отклонён: {r.status_code}"


# ---------------------------------------------------------------------------------------------
# C42, C43: тексты для клиента
# ---------------------------------------------------------------------------------------------
def _text_files(*dirs: Path):
    for d in dirs:
        assert d.is_dir(), f"нет каталога {d.relative_to(ROOT)}"
        for path in sorted(d.rglob("*")):
            if "node_modules" in path.relative_to(ROOT).parts or not path.is_file():
                continue
            try:
                yield path, path.read_text(encoding="utf-8")
            except (UnicodeDecodeError, OSError):
                continue  # картинки, шрифты и прочие двоичные файлы


def _find(patterns: list[str], dirs: list[Path]) -> list[str]:
    hits = []
    for path, text in _text_files(*dirs):
        for pattern in patterns:
            for m in re.finditer(pattern, text, re.I):
                line = text.count("\n", 0, m.start()) + 1
                hits.append(f"{path.relative_to(ROOT)}:{line}: «{m.group(0)}»")
    return hits


# C42. «Банк не сообщает клиенту о передаче сведений в уполномоченный орган: в frontend/src, mobile/src и content/
#       нет слов „Росфинмониторинг“ и „115-ФЗ“»
def test_c42_no_rosfinmonitoring_in_client_texts():
    hits = _find([r"росфинмониторинг", r"115\s*[-‐‑–—]?\s*фз"],
                 [FRONTEND / "src", ROOT / "mobile" / "src", ROOT / "content"])
    assert not hits, "в клиентских текстах упомянута передача сведений в уполномоченный орган:\n" + "\n".join(hits)


# C43. «В frontend/src и mobile/src нет формулировок „под проверкой“ и „проверяет зачисление“ (раскрытие мер ПОД/ФТ)»
def test_c43_no_aml_disclosure_wording():
    hits = _find([r"под\s+проверкой", r"проверяет\s+зачислени[еяю]"],
                 [FRONTEND / "src", ROOT / "mobile" / "src"])
    assert not hits, "в клиентских текстах есть формулировки, раскрывающие меры ПОД/ФТ:\n" + "\n".join(hits)
