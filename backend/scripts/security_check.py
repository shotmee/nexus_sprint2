"""Б9: `make security-check` — одна команда проверяет защиту данных «Старта» и пишет отчёт с номером коммита.

    make security-check                                        # из корня репозитория
    python backend/scripts/security_check.py                   # то же без make (Windows)
    python backend/scripts/security_check.py --no-report       # только вывод в консоль
    AUDIT_KEY=... python backend/scripts/security_check.py --journal /путь/audit.jsonl   # + журнал стенда

Что проверяется (подробно — docs/security/check_report.md, раздел «Как читать»):
1. **Тесты и реестр.** Весь набор pytest; на Linux и macOS — с запретом сети pytest-socket, как в CI (C20). Затем
   каждое утверждение docs/security/claims.md со статусом ✅: все тесты из колонки «Доказательство» найдены и прошли.
   Задачи плана S1–S20 сведены к утверждениям.
2. **Сам реестр.** ID не повторяются, статуса 🛠 («делаем потом») нет, ссылки на тесты и файлы ведут на существующие.
3. **Конфигурация стенда.** Секреты без значений по умолчанию, наружу открыт только nginx, контейнеры без привилегий,
   ротация журналов, заголовки nginx, LLM выключена по умолчанию, секреты не попали в git. Разбор текста — без Docker.
4. **Журнал действий (C32).** Запись → `python -m app.services.audit verify` → подделка, удаление, перестановка строки,
   чужой ключ, перезапуск. С `--journal` — ещё и настоящий журнал стенда.

Код возврата: 0 — всё прошло, 1 — есть непрошедшие проверки, 2 — ошибка запуска.
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import platform
import re
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from fnmatch import fnmatch
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BACKEND = ROOT / "backend"
CLAIMS = ROOT / "docs" / "security" / "claims.md"
REPORT = ROOT / "docs" / "security" / "check_report.md"
MSK = timezone(timedelta(hours=3))

# Задачи плана Спринта 2 (S1–S20) → утверждения реестра, которыми они закрыты
PLAN = [
    ("S1", "Щит не хранит текст сообщения", ["C02"]),
    ("S2", "Скриншоты «Безопасного выхода» не хранятся", ["C03"]),
    ("S3", "Поддельная LLM не меняет вердикт Щита", ["C10"]),
    ("S4", "Всё работает без LLM и при её отказе", ["C11", "C12"]),
    ("S5", "Юридические тексты — только из legal.json с источниками", ["C13"]),
    ("S6", "Весь набор тестов — с запретом сети, LLM выключена по умолчанию", ["C20", "C21"]),
    ("S7–S9", "Гигиена конфигурации, лимиты входа, тексты без раскрытия мер ПОД/ФТ", ["C36", "C38", "C39", "C42", "C43"]),
    ("S10–S11", "Маскирование ПДн перед LLM и в журнале, имена не уходят в LLM", ["C15", "C50", "C63"]),
    ("S12–S13", "Проверка ответа LLM", ["C14", "C51"]),
    ("S14–S16", "Доступ только к своим данным, строгий вход API", ["C30", "C52", "C53"]),
    ("S17", "Ограничение частоты запросов", ["C31"]),
    ("S18–S20", "Журнал действий с цепочкой HMAC", ["C32"]),
    ("сверх плана", "Закрытый стенд: вход, cookie, подбор пароля, CSRF, подмена Host, журнал входов",
     ["C54", "C55", "C56", "C57", "C58", "C59", "C60", "C64"]),
]
STATUS_MARKS = ("✅", "🛠", "🏦", "⚖️", "❌")
SECURITY_MODULES = re.compile(r"^test_(security\w*|auth)$")


# ---------------------------------------------------------------------------------------------------------------------
# Общее


@dataclass
class Check:
    section: str
    title: str
    ok: bool | None  # None — не проверялось (нет инструмента или не та платформа)
    detail: str = ""
    claims: str = ""


@dataclass
class Claim:
    id: str
    text: str
    status: str
    status_cell: str
    evidence: str
    test_refs: list[tuple[str | None, str]] = field(default_factory=list)  # (модуль или None, имя или шаблон)
    file_refs: list[str] = field(default_factory=list)


def run(cmd: list[str], cwd: Path = ROOT, env: dict | None = None) -> subprocess.CompletedProcess:
    env = dict(os.environ if env is None else env, PYTHONIOENCODING="utf-8")
    return subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace")


def git(*args: str) -> str | None:
    try:
        p = run(["git", "--no-optional-locks", *args])
    except OSError:
        return None
    return p.stdout.strip() if p.returncode == 0 else None


def short(text: str, n: int = 95) -> str:
    text = re.sub(r"\s+", " ", re.sub(r"[`*]", "", text)).strip()
    if len(text) <= n:
        return text
    cut = text[:n].rsplit(" ", 1)[0].rstrip(",;:—–- ")
    return cut + "…"


def mark(ok: bool | None) -> str:
    return "✅" if ok else "—" if ok is None else "❌"


# ---------------------------------------------------------------------------------------------------------------------
# 1. Реестр утверждений


FILE_EXT = re.compile(r"\.(py|md|ya?ml|json|conf|tsx?|jsx?|mjs|css|html|cbm|txt)$|(^|/)Dockerfile(\.\w+)?$")
SEARCH_DIRS = ["", "backend", "backend/app", "backend/tests", "frontend", "ml/reports", "ml/src", "docs", "docs/security",
               "docs/business", "docs/tech", "docs/pitch", "mobile"]


def parse_claims(text: str) -> list[Claim]:
    claims, header = [], None
    for line in text.splitlines():
        s = line.strip()
        if s.startswith("#"):
            header = None
            continue
        if not s.startswith("|"):
            continue
        cells = [c.strip() for c in s.strip("|").split("|")]
        if cells and cells[0] == "ID":
            header = cells
            continue
        if header != ["ID", "Утверждение", "Статус", "Доказательство"] or len(cells) < 4:
            continue
        if not re.fullmatch(r"C\d+а?", cells[0]):
            continue
        status = next((m for m in STATUS_MARKS if m in cells[2]), "?")
        claim = Claim(cells[0], cells[1], status, cells[2], cells[3])
        claim.test_refs, claim.file_refs = refs(cells[3])
        claims.append(claim)
    return claims


def refs(evidence: str) -> tuple[list[tuple[str | None, str]], list[str]]:
    """Тесты и файлы, на которые ссылается колонка «Доказательство»."""
    tests: list[tuple[str | None, str]] = []
    for m in re.finditer(r"(?:(?P<file>test_\w+)\.py::)?(?P<name>test_\w+\*?)(?!\w|\.py)", evidence):
        tests.append((m.group("file"), m.group("name")))
    # Файл с тестами без имени функции («tests/test_security_b6.py — S18…») — значит, все тесты файла
    for m in re.finditer(r"(?<![\w/])(?:backend/)?(?:tests/)?(?P<file>test_\w+)\.py(?!::)", evidence):
        tests.append((m.group("file"), "*"))
    files = []
    for span in re.findall(r"`([^`]+)`", evidence):
        for part in re.split(r",\s*", span):
            p = part.strip().split("::")[0]
            p = re.sub(r":[\d\-, ]+$", "", p)  # api/sos.py:25-27 → api/sos.py
            if not p or " " in p or p.startswith(("/", "-", "$")) or "<" in p or "=" in p:
                continue
            if FILE_EXT.search(p) or p.endswith("/"):
                files.append(p)
    return list(dict.fromkeys(tests)), list(dict.fromkeys(files))


_TRACKED: list[str] | None = None


def file_exists(ref: str) -> bool:
    """Ссылка из реестра: от корня, от типичных каталогов или (если без каталога) — файл с таким именем в git."""
    global _TRACKED
    for base in SEARCH_DIRS:
        candidate = (ROOT / base / ref) if base else ROOT / ref
        if any(ch in ref for ch in "*?["):
            if glob.glob(str(candidate)):
                return True
        elif candidate.exists():
            return True
    if "/" not in ref.rstrip("/"):
        if _TRACKED is None:
            _TRACKED = (git("ls-files") or "").splitlines()
        return any(Path(f).name == ref or fnmatch(Path(f).name, ref) for f in _TRACKED)
    return False


# ---------------------------------------------------------------------------------------------------------------------
# 2. Тесты


@dataclass
class TestCase:
    module: str
    name: str
    outcome: str  # passed | failed | skipped


def run_pytest() -> tuple[list[TestCase], bool, str, int]:
    """Весь набор тестов. Возвращает (тесты, был ли запрет сети pytest-socket, последняя строка pytest, код)."""
    network_block = sys.platform != "win32"  # на Windows asyncio использует TCP socketpair — его pytest-socket запрещает
    with tempfile.TemporaryDirectory() as tmp:
        xml_path = Path(tmp) / "junit.xml"
        cmd = [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "-o", "junit_family=xunit1",
               f"--junitxml={xml_path}"]
        if network_block:
            cmd += ["--disable-socket", "--allow-unix-socket"]
        env = dict(os.environ, PERSIST_STATE="0", LLM_PROVIDER="none", PYTHONDONTWRITEBYTECODE="1")
        env.setdefault("CONTENT_DIR", str(ROOT / "content"))
        proc = run(cmd, cwd=BACKEND, env=env)
        tail = next((ln for ln in reversed(proc.stdout.splitlines()) if ln.strip()), proc.stderr.strip()[-200:])
        if not xml_path.exists():
            return [], network_block, tail, proc.returncode
        cases = []
        for tc in ET.parse(xml_path).getroot().iter("testcase"):
            module = (tc.get("classname") or "").split(".")[-1]
            name = (tc.get("name") or "").split("[")[0]
            if tc.find("failure") is not None or tc.find("error") is not None:
                outcome = "failed"
            elif tc.find("skipped") is not None:
                outcome = "skipped"
            else:
                outcome = "passed"
            cases.append(TestCase(module, name, outcome))
    return cases, network_block, tail, proc.returncode


def matching(cases: list[TestCase], module: str | None, pattern: str) -> list[TestCase]:
    return [c for c in cases if (module is None or c.module == module)
            and (fnmatch(c.name, pattern) if "*" in pattern else c.name == pattern)]


@dataclass
class ClaimResult:
    claim: Claim
    passed: int = 0
    failed: int = 0
    skipped: int = 0
    missing: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool | None:
        """True — подтверждено, False — не подтверждено, None — проверить нечем (нет теста или все пропущены)."""
        if not self.claim.test_refs:
            return None
        if self.failed or self.missing:
            return False
        if self.passed == 0:
            return None if self.skipped else False
        return True


def check_claims(claims: list[Claim], cases: list[TestCase]) -> list[ClaimResult]:
    results = []
    for claim in claims:
        r = ClaimResult(claim)
        seen: set[int] = set()
        for module, pattern in claim.test_refs:
            found = matching(cases, module, pattern)
            if not found:
                r.missing.append(f"{module}.py::{pattern}" if module else pattern)
            for c in found:
                if id(c) in seen:
                    continue
                seen.add(id(c))
                setattr(r, c.outcome, getattr(r, c.outcome) + 1)
        results.append(r)
    return results


# ---------------------------------------------------------------------------------------------------------------------
# 3. Конфигурация


def compose_services(text: str) -> dict[str, list[str]]:
    """Сервисы docker-compose: имя → строки блока (без комментариев). Без pyyaml — достаточно отступов."""
    out: dict[str, list[str]] = {}
    current, in_services = None, False
    for raw in text.splitlines():
        line = "" if raw.lstrip().startswith("#") else re.sub(r"\s+#.*$", "", raw).rstrip()
        if not line.strip():
            continue
        indent = len(line) - len(line.lstrip())
        if indent == 0:
            in_services, current = line.startswith("services:"), None
            continue
        if in_services and indent == 2 and line.strip().endswith(":"):
            current = line.strip()[:-1]
            out[current] = []
        elif in_services and current:
            out[current].append(line)
    return out


def published_ports(block: list[str]) -> list[str]:
    ports, inside, depth = [], False, 0
    for line in block:
        indent = len(line) - len(line.lstrip())
        if line.strip() == "ports:":
            inside, depth = True, indent
            continue
        if inside and indent > depth and line.strip().startswith("-"):
            ports.append(line.strip()[1:].strip().strip("\"'"))
        elif inside and indent <= depth:
            inside = False
    return ports


def check_config() -> list[Check]:
    sec = "Конфигурация"
    checks: list[Check] = []
    prod_text = (ROOT / "docker-compose.prod.yml").read_text(encoding="utf-8")
    dev_text = (ROOT / "docker-compose.yml").read_text(encoding="utf-8")
    prod, dev = compose_services(prod_text), compose_services(dev_text)

    need = ["POSTGRES_PASSWORD", "SITE_USERS", "AUTH_SECRET", "AUDIT_KEY"]
    missing = [v for v in need if not re.search(rf"\$\{{{v}:\?", prod_text)]
    checks.append(Check(sec, "Стенд не стартует без секретов: пароль базы, логины, ключ подписи cookie, ключ журнала",
                        not missing, "нет `:?` у " + ", ".join(missing) if missing else "все четыре — `${VAR:?…}`",
                        "C36, C58"))

    backend = "\n".join(prod.get("backend", []))
    want = {"ENV: prod": r"^\s*ENV:\s*prod\s*$", 'SITE_AUTH: "true"': r'^\s*SITE_AUTH:\s*"true"\s*$',
            'CORS_ORIGINS: ""': r'^\s*CORS_ORIGINS:\s*""\s*$'}
    bad = [k for k, rx in want.items() if not re.search(rx, backend, re.M)]
    checks.append(Check(sec, "Бэкенд стенда: режим prod (Swagger выключен), вход обязателен, CORS пуст", not bad,
                        "нет: " + ", ".join(bad) if bad else ", ".join(want), "C36, C54"))

    exposed = {name: published_ports(block) for name, block in prod.items()}
    leaks = [n for n, p in exposed.items() if p and n != "frontend"]
    checks.append(Check(sec, "Наружу открыт только nginx: у базы и бэкенда нет опубликованных портов",
                        not leaks and bool(exposed.get("frontend")),
                        "порты есть у: " + ", ".join(leaks) if leaks else "порты только у frontend: "
                        + ", ".join(exposed.get("frontend", [])), "C36"))

    weak = []
    for name in ("backend", "frontend"):
        block = "\n".join(prod.get(name, []))
        if not re.search(r"cap_drop:\s*\[\s*ALL\s*\]", block) or "no-new-privileges:true" not in block:
            weak.append(name)
    checks.append(Check(sec, "Контейнеры бэкенда и фронтенда без Linux-capabilities и без повышения привилегий",
                        not weak, "не так у: " + ", ".join(weak) if weak else "`cap_drop: [ALL]`, `no-new-privileges`",
                        "C36"))

    anchor_ok = bool(re.search(r'max-size:\s*"10m"', prod_text) and re.search(r'max-file:\s*"3"', prod_text))
    no_logging = [n for n, b in prod.items() if not any(re.search(r"logging:\s*\*logging", ln) for ln in b)]
    checks.append(Check(sec, "Журналы контейнеров не хранятся бессрочно: 3 файла по 10 МБ на каждый сервис",
                        anchor_ok and not no_logging,
                        ("без ротации: " + ", ".join(no_logging)) if no_logging else
                        f"`x-logging` у всех сервисов ({len(prod)})" if anchor_ok else "в `x-logging` нет 10m × 3", "C62"))

    wide = [f"{n}: {p}" for n, b in dev.items() for p in published_ports(b) if not p.startswith("127.0.0.1:")]
    checks.append(Check(sec, "Локальная разработка: служебные порты только на 127.0.0.1", not wide,
                        "наружу: " + "; ".join(wide) if wide else
                        f"портов: {sum(len(published_ports(b)) for b in dev.values())}, все на 127.0.0.1", "C36"))

    config_py = (BACKEND / "app" / "config.py").read_text(encoding="utf-8")
    env_example = (ROOT / ".env.example").read_text(encoding="utf-8")
    llm_ok = bool(re.search(r'llm_provider:\s*str\s*=\s*"none"', config_py)) and \
        bool(re.search(r"^LLM_PROVIDER=none\s*$", env_example, re.M)) and \
        bool(re.search(r"LLM_PROVIDER:\s*\$\{LLM_PROVIDER:-none\}", prod_text))
    checks.append(Check(sec, "LLM по умолчанию выключена: `config.py`, `.env.example`, стенд", llm_ok,
                        "`LLM_PROVIDER=none` везде" if llm_ok else "где-то значение по умолчанию не `none`", "C21"))

    dockerfile = (BACKEND / "Dockerfile").read_text(encoding="utf-8")
    users = re.findall(r"^USER\s+(\S+)", dockerfile, re.M)
    checks.append(Check(sec, "Процесс бэкенда в контейнере — не root", bool(users) and users[-1] not in ("root", "0"),
                        f"`USER {users[-1]}`" if users else "в Dockerfile нет USER", "C36"))

    nginx = (ROOT / "frontend" / "nginx.conf").read_text(encoding="utf-8")
    csp = re.findall(r'add_header Content-Security-Policy "([^"]+)"', nginx)
    csp_bad = [c for c in csp if "unsafe-inline" in c or "unsafe-eval" in c or "frame-ancestors 'none'" not in c
               or re.search(r"https?://", c)]
    nosniff = nginx.count('X-Content-Type-Options "nosniff"')
    ok = bool(csp) and not csp_bad and nosniff >= len(csp) and "server_tokens off" in nginx
    checks.append(Check(sec, "nginx: CSP без `unsafe-inline` и внешних доменов, запрет фреймов, `nosniff`, версия скрыта",
                        ok, f"CSP: {len(csp)}, все строгие" if ok else
                        f"CSP: {len(csp)}, нестрогих: {len(csp_bad)}, nosniff: {nosniff}", "C36, C39"))

    gitignore = (ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()
    tracked = git("ls-files")
    if tracked is None:
        checks.append(Check(sec, "Секреты не в git: `.env` и файлы с логинами стенда", None, "git недоступен", "C37"))
    else:
        leaked = [f for f in tracked.splitlines()
                  if Path(f).name == ".env" or fnmatch(Path(f).name, "stand_logins_*.txt")]
        ignored = ".env" in gitignore and "stand_logins_*.txt" in gitignore
        checks.append(Check(sec, "Секреты не в git: `.env` и файлы с логинами стенда в `.gitignore` и не в индексе",
                            ignored and not leaked, "в индексе: " + ", ".join(leaked) if leaked else
                            "в `.gitignore`, в индексе нет" if ignored else "нет правила в `.gitignore`", "C37"))
    return checks


# ---------------------------------------------------------------------------------------------------------------------
# 4. Журнал действий


def check_journal(real_journal: Path | None) -> list[Check]:
    sec = "Журнал"
    sys.path.insert(0, str(BACKEND))
    from app.services import audit  # noqa: E402 — только стандартная библиотека, приложение не поднимается

    checks: list[Check] = []
    key, other = "security-check-" + "k" * 40, "security-check-" + "z" * 40
    env = dict(os.environ, AUDIT_KEY=key, PYTHONDONTWRITEBYTECODE="1")

    def cli(path: Path, env_: dict = env) -> tuple[int, str]:
        p = run([sys.executable, "-m", "app.services.audit", "verify", str(path)], cwd=BACKEND, env=env_)
        return p.returncode, (p.stdout or p.stderr).strip()

    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "audit.jsonl"
        log = audit.AuditLog(path, key)
        written = [
            log.record("intercept_shown", persona="artem", level="high"),
            log.record("intercept_cancelled", persona="artem", level="high", action="cancel"),
            log.record("safe_exit_action", persona="artem", action="return_funds"),
            # Лишнее не пишется: имя вместо ID героя, свободный текст вместо кода действия, событие не из списка
            log.record("shield_checked", persona="Артём Иванов", level="high", action="переведи 27 000 на 4276…"),
            log.record("chat_message", persona="artem"),
        ]
        lines = [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]
        rc, out = cli(path)
        checks.append(Check(sec, "Записи журнала проходят проверку командой стенда `python -m app.services.audit verify`",
                            rc == 0 and out.startswith("OK") and len(lines) == 4, f"код {rc}: «{out}»", "C32"))

        raw = path.read_text(encoding="utf-8")
        clean = written[4] is None and lines[3]["persona"] is None and lines[3]["action"] is None \
            and "Артём" not in raw and "27 000" not in raw and all(set(r) == {*audit.FIELDS, "mac"} for r in lines)
        checks.append(Check(sec, "В журнал не попадают имя, текст, сумма и события не из закрытого списка", clean,
                            "поля: " + ", ".join(audit.FIELDS) + ", mac", "C32"))

        original = raw.splitlines()

        def variant(name: str, rows: list[str], use_env: dict = env) -> tuple[int, str]:
            p = Path(tmp) / f"{name}.jsonl"
            p.write_text("\n".join(rows) + "\n", encoding="utf-8")
            return cli(p, use_env)

        edited = json.loads(original[1])
        edited["level"] = "low"
        attacks = {
            "правка строки 2 (уровень риска high → low)": variant("edit", [original[0], json.dumps(edited, ensure_ascii=False), *original[2:]]),
            "удаление строки 2": variant("drop", [original[0], *original[2:]]),
            "перестановка строк 2 и 3": variant("swap", [original[0], original[2], original[1], original[3]]),
            "проверка чужим ключом": variant("key", original, dict(env, AUDIT_KEY=other)),
        }
        caught = {k: v for k, v in attacks.items() if v[0] == 1}
        checks.append(Check(sec, "Подделка обнаруживается: правка, удаление, перестановка строки, чужой ключ",
                            len(caught) == len(attacks),
                            "; ".join(f"{k} — «{v[1]}»" if k in caught else f"{k} — НЕ ОБНАРУЖЕНО"
                                      for k, v in attacks.items()), "C32"))

        restarted = audit.AuditLog(path, key)
        restarted.record("demo_reset", persona="artem")
        rc, out = cli(path)
        checks.append(Check(sec, "После перезапуска цепочка продолжается и проверяется целиком", rc == 0 and "5 записей" in out,
                            f"«{out}»", "C32"))

    if real_journal is not None:
        if not os.environ.get("AUDIT_KEY"):
            checks.append(Check(sec, f"Журнал стенда `{real_journal}`", False, "не задан AUDIT_KEY", "C32"))
        else:
            rc, out = cli(real_journal, dict(os.environ, PYTHONDONTWRITEBYTECODE="1"))
            checks.append(Check(sec, f"Журнал стенда `{real_journal}`", rc == 0, f"«{out}»", "C32"))
    return checks


# ---------------------------------------------------------------------------------------------------------------------
# Отчёт


def build_report(meta: dict, cases: list[TestCase], network_block: bool, pytest_tail: str, pytest_rc: int,
                 claims: list[Claim], results: list[ClaimResult], registry: list[Check], config: list[Check],
                 journal: list[Check]) -> tuple[str, bool]:
    by_id = {r.claim.id: r for r in results}
    total = {o: sum(c.outcome == o for c in cases) for o in ("passed", "failed", "skipped")}
    sec_cases = [c for c in cases if SECURITY_MODULES.match(c.module)]
    sec_total = {o: sum(c.outcome == o for c in sec_cases) for o in ("passed", "failed", "skipped")}
    tested = [r for r in results if r.claim.status == "✅" and r.claim.test_refs]
    untested = [r for r in results if r.claim.status == "✅" and not r.claim.test_refs]
    statuses = {m: sum(c.status == m for c in claims) for m in STATUS_MARKS}

    tests_ok = pytest_rc == 0 and total["failed"] == 0 and bool(cases)
    claims_ok = all(r.ok is not False for r in tested)
    sections = [
        ("Тесты: весь набор pytest" + (", запрет сети" if network_block else ""), tests_ok,
         f"прошли: {total['passed']}, упали: {total['failed']}, пропущены: {total['skipped']}"),
        ("Утверждения реестра со статусом ✅ и тестом", claims_ok,
         f"{sum(bool(r.ok) for r in tested)} из {len(tested)} подтверждены тестами"
         + (f"; тесты пропущены на этой платформе: {', '.join(r.claim.id for r in tested if r.ok is None)}"
            if any(r.ok is None for r in tested) else "")),
        ("Реестр утверждений сам по себе", all(c.ok for c in registry), f"прошли {sum(bool(c.ok) for c in registry)} из {len(registry)}"),
        ("Конфигурация стенда", all(c.ok is not False for c in config), f"прошли {sum(bool(c.ok) for c in config)} из {len(config)}"),
        ("Журнал действий", all(c.ok for c in journal), f"прошли {sum(bool(c.ok) for c in journal)} из {len(journal)}"),
    ]
    all_ok = all(ok for _, ok, _ in sections)

    L: list[str] = []
    L += ["# Отчёт `make security-check`", ""]
    L += ["Задача Б9 плана Спринта 2. Файл создаёт скрипт [`backend/scripts/security_check.py`](../../backend/scripts/security_check.py), "
          "руками не правится. Пересобрать: `make security-check` из корня репозитория "
          "(без make: `python backend/scripts/security_check.py`). Сценарий показа на 45–60 секунд — [`demo.md`](demo.md).", ""]
    L += [f"**Итог: {'всё прошло' if all_ok else 'есть непрошедшие проверки'}** {'✅' if all_ok else '❌'}", ""]
    L += ["| | |", "|---|---|",
          f"| Коммит | `{meta['commit']}`{meta['dirty']} |",
          f"| Ветка | `{meta['branch']}` |",
          f"| Когда | {meta['when']} |",
          f"| Где | {meta['where']} |",
          f"| Запрет сети в тестах | {'pytest-socket: `--disable-socket --allow-unix-socket`, как в CI (C20)' if network_block else 'только блокировка внешних адресов в `tests/conftest.py` (S6); полный запрет pytest-socket проверяется в CI на Linux — на Windows asyncio сам открывает TCP-сокеты на 127.0.0.1'} |",
          ""]
    L += ["## 1. Итог по разделам", "", "| Раздел | Итог | Что получилось |", "|---|---|---|"]
    L += [f"| {t} | {mark(ok)} | {d} |" for t, ok, d in sections]
    L += ["", f"Тестов всего: {len(cases)}, из них в файлах безопасности (`test_security*.py`, `test_auth.py`): {len(sec_cases)} — "
          f"прошли: {sec_total['passed']}, упали: {sec_total['failed']}, пропущены: {sec_total['skipped']}. "
          f"Строка pytest: `{pytest_tail}`.", ""]

    L += ["## 2. Задачи плана S1–S20", "",
          "Номера S — из плана Спринта 2, номера C — из [`claims.md`](claims.md). Задача прошла, если прошли тесты всех её утверждений.", "",
          "| Задачи | Что проверяется | Утверждения | Тестов прошло | Итог |", "|---|---|---|---|---|"]
    for sid, title, ids in PLAN:
        rs = [by_id[i] for i in ids if i in by_id]
        absent = [i for i in ids if i not in by_id]
        passed = sum(r.passed for r in rs)
        failed = sum(r.failed for r in rs)
        no_test = [r.claim.id for r in rs if r.ok is None and not r.claim.test_refs]
        skipped_here = [r.claim.id for r in rs if r.ok is None and r.claim.test_refs]
        ok = not absent and all(r.ok is not False for r in rs) and passed > 0 and failed == 0
        note = (f" (без автотеста: {', '.join(no_test)})" if no_test else "") +                (f" (тест пропущен на этой платформе, идёт в CI: {', '.join(skipped_here)})" if skipped_here else "") +                (f" (нет в реестре: {', '.join(absent)})" if absent else "")
        L.append(f"| {sid} | {title} | {', '.join(ids)}{note} | {passed} | {mark(ok)} |")
    L.append("")

    L += ["## 3. Утверждения реестра", "",
          f"Утверждений в реестре: {len(claims)}. По первому знаку статуса: ✅ — {statuses['✅']}, 🏦 в контуре банка — {statuses['🏦']}, "
          f"🛠 «делаем потом» — {statuses['🛠']}. Решение юриста (⚖️) нужно ещё у {sum('⚖️' in c.status_cell for c in claims)}: "
          f"{', '.join(c.id for c in claims if '⚖️' in c.status_cell)}.", "",
          "### 3.1. Подтверждены тестами", "",
          "| ID | Утверждение | Тестов | Итог |", "|---|---|---|---|"]
    for r in tested:
        extra = (f"; упало {r.failed}" if r.failed else "") + (f"; пропущено {r.skipped}" if r.skipped else "") + \
                (f"; нет тестов по ссылке: {', '.join(f'`{m}`' for m in r.missing)}" if r.missing else "")
        if r.ok is None:
            extra += " — пропущен на этой платформе, проверяется в CI"
        L.append(f"| {r.claim.id} | {short(r.claim.text)} | {r.passed}{extra} | {mark(r.ok)} |")
    L += ["", "### 3.2. Со статусом ✅, но без автотеста", "",
          "Эти утверждения проверяются иначе — так и написано в реестре. Команда их не подтверждает и не опровергает.", "",
          "| ID | Утверждение | Чем проверено по реестру |", "|---|---|---|"]
    for r in untested:
        how = r.claim.status_cell.replace("✅", "").strip(" ;,")
        L.append(f"| {r.claim.id} | {short(r.claim.text, 80)} | {short(how, 70) + '; ' if how else ''}{short(r.claim.evidence, 70)} |")
    L += ["", "### 3.3. Проверки самого реестра", "", "| Проверка | Итог | Подробно |", "|---|---|---|"]
    L += [f"| {c.title} | {mark(c.ok)} | {c.detail} |" for c in registry]
    L.append("")

    for num, title, items in (("4", "Конфигурация стенда", config), ("5", "Журнал действий (C32)", journal)):
        L += [f"## {num}. {title}", "", "| Проверка | Утверждения | Итог | Подробно |", "|---|---|---|---|"]
        L += [f"| {c.title} | {c.claims} | {mark(c.ok)} | {c.detail} |" for c in items]
        L.append("")
    L += ["Журнал проверяется на временном файле: команда пишет записи тем же кодом, что и бэкенд, и проверяет их той же "
          "командой, что на стенде. Настоящий журнал стенда — `AUDIT_KEY=… make security-check ARGS=\"--journal /var/lib/start-audit/audit.jsonl\"` "
          "на сервере.", ""]

    L += ["## 6. Чего эта команда не проверяет", "",
          "| Что | Где проверяется |", "|---|---|",
          "| Уязвимости зависимостей (`pip-audit`, `npm audit`), секреты в истории (`gitleaks`), образы (Trivy) и SBOM | CI, задачи «Уязвимости в зависимостях», «Секреты в истории», «Образы» ([`ci.yml`](../../.github/workflows/ci.yml); C37, C37а) |",
          "| Сборка фронтенда и CSP в браузере | CI, задача «Фронтенд»; CSP в браузере проверяли руками (C36) |",
          "| Стенд на сервере: HTTPS, вход, заголовки, журнал | Чек-лист «Проверка после запуска» в [`deploy.md`](../deploy.md); журнал стенда — ключ `--journal` |",
          "| Утверждения 🏦 и ⚖️ | Контур банка и юристы: точки интеграции — [`claims.md`](claims.md), модель угроз — [`threat_model.md`](threat_model.md) |",
          "| Утверждения из раздела 3.2 | Как написано в реестре: скриптом, по содержимому, проверкой в конфиге |",
          ""]
    L += ["## Как читать", "",
          "- ✅ — проверка прошла, ❌ — не прошла, «—» — не проверялось (нет инструмента или не та платформа).",
          "- Утверждение подтверждено, если каждая ссылка на тест в колонке «Доказательство» реестра нашла хотя бы один тест, "
          "и все найденные тесты прошли. Шаблон `test_c30_*` — все тесты с таким началом имени; файл без имени теста — все тесты файла.",
          "- Тесты безопасности написаны отдельной сессией по тексту утверждения, без чтения кода (правило команды). "
          "Этот скрипт тестов не пишет: он запускает их и сверяет с реестром.", ""]
    return "\n".join(L), all_ok


def registry_checks(claims: list[Claim], results: list[ClaimResult]) -> list[Check]:
    sec = "Реестр"
    ids = [c.id for c in claims]
    dup = sorted({i for i in ids if ids.count(i) > 1})
    later = [c.id for c in claims if c.status == "🛠"]
    unknown = [c.id for c in claims if c.status == "?"]
    missing_tests = [f"{r.claim.id}: {', '.join(r.missing)}" for r in results if r.missing]
    missing_files = [f"{c.id}: `{f}`" for c in claims for f in c.file_refs if not file_exists(f)]
    return [
        Check(sec, "ID утверждений не повторяются", not dup, "повторы: " + ", ".join(dup) if dup else f"ID: {len(ids)}"),
        Check(sec, "Нет статуса 🛠 «делаем потом»", not later, ", ".join(later) if later else "ни одного"),
        Check(sec, "У каждого утверждения понятный статус", not unknown, ", ".join(unknown) if unknown else "✅ 🏦 ⚖️"),
        Check(sec, "Ссылки на тесты ведут на существующие тесты", not missing_tests,
              "; ".join(missing_tests) if missing_tests else
              f"ссылок: {sum(len(c.test_refs) for c in claims)}, все нашлись"),
        Check(sec, "Ссылки на файлы ведут на существующие файлы", not missing_files,
              "; ".join(missing_files) if missing_files else f"ссылок: {sum(len(c.file_refs) for c in claims)}, все нашлись"),
    ]


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass
    parser = argparse.ArgumentParser(description="Б9: проверка защиты данных и отчёт")
    parser.add_argument("--report", type=Path, default=REPORT, help="куда писать отчёт (по умолчанию docs/security/check_report.md)")
    parser.add_argument("--no-report", action="store_true", help="не писать файл отчёта")
    parser.add_argument("--journal", type=Path, help="проверить ещё и настоящий журнал действий (нужен AUDIT_KEY)")
    args = parser.parse_args(argv)

    if not CLAIMS.exists():
        print(f"Нет реестра {CLAIMS}", file=sys.stderr)
        return 2
    report_rel = None
    try:
        report_rel = args.report.resolve().relative_to(ROOT).as_posix()
    except ValueError:
        pass
    changed = [ln[3:] for ln in (git("status", "--porcelain") or "").splitlines() if ln[3:] != report_rel]
    meta = {
        "commit": git("rev-parse", "--short=12", "HEAD") or "неизвестен",
        "dirty": f" + незакоммиченные изменения в {len(changed)} файлах" if changed else "",
        "branch": (lambda b: b if b and b != "HEAD" else (git("name-rev", "--name-only", "--exclude=tags/*", "HEAD") or "—"))(
            git("rev-parse", "--abbrev-ref", "HEAD")),
        "when": datetime.now(MSK).strftime("%d.%m.%Y %H:%M") + " МСК",
        "where": f"{platform.system()} {platform.release()}, Python {platform.python_version()}",
    }

    print("1/4 Тесты: весь набор pytest…", flush=True)
    cases, network_block, tail, rc = run_pytest()
    print(f"    {tail}")
    claims = parse_claims(CLAIMS.read_text(encoding="utf-8"))
    results = check_claims(claims, cases)
    print("2/4 Реестр утверждений…", flush=True)
    registry = registry_checks(claims, results)
    print("3/4 Конфигурация…", flush=True)
    config = check_config()
    print("4/4 Журнал действий…", flush=True)
    journal = check_journal(args.journal)

    text, ok = build_report(meta, cases, network_block, tail, rc, claims, results, registry, config, journal)
    for c in [*registry, *config, *journal]:
        print(f"  {mark(c.ok)} {c.title}" + ("" if c.ok else f" — {c.detail}"))
    for r in results:
        if r.claim.test_refs and r.ok is False:
            print(f"  ❌ {r.claim.id}: прошло {r.passed}, упало {r.failed}, нет тестов: {', '.join(r.missing) or '—'}")
    if not args.no_report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(text + "\n", encoding="utf-8", newline="\n")
        print(f"Отчёт: {report_rel or args.report}")
    print("Итог: " + ("всё прошло ✅" if ok else "есть непрошедшие проверки ❌"))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
