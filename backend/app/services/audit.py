"""Журнал действий с защитой от подделки (Б6, C32).

Что пишем: событие риска и защиты — показан экран остановки, перевод отменён или проведён после подтверждения,
открыт «Безопасный выход» и выбрано действие, проверено сообщение в Щите, сброс демо. Только номер, время, тип
события, ID героя, уровень риска и код действия из закрытого списка. Текста сообщений, имён, сумм, получателей
и любых значений от клиента в журнале нет (S19): поле, которого нет в списке, просто не записывается.

Как защищено: каждая строка — JSON с полями seq, ts, event, …, prev, mac. mac = HMAC-SHA256(AUDIT_KEY, строка без mac),
а prev — mac предыдущей строки. Поэтому правка, удаление, вставка или перестановка любой строки ломают цепочку
с этого места, и без ключа подпись не подобрать (S18). После перезапуска цепочка продолжается с последней строки (S20).

Проверка: python -m app.services.audit verify [путь]   → «OK: N записей» или первая испорченная строка, код 1.
Ключ — AUDIT_KEY из окружения (как AUTH_SECRET: python -m app.security.users secret). В банке журнал в этом формате
передаётся в SIEM (C33), ключ хранится в его хранилище секретов.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import logging
import os
import secrets
import sys
import threading
from datetime import datetime, timezone
from pathlib import Path

log = logging.getLogger("start.audit")

GENESIS = "0" * 64

# Какие события попадают в журнал. Уроки и прочая продуктовая аналитика — только в метриках
EVENTS = {
    "intercept_shown",
    "intercept_cancelled",
    "intercept_continued",
    "safe_exit_opened",
    "safe_exit_action",
    "shield_checked",
    "demo_reset",
    "persona_reset",
}
LEVELS = {"low", "medium", "high"}
# Коды действий: «Безопасный выход» (api/sos.py) и выбор на экране остановки (api/metrics.py) — всё остальное не пишется
ACTIONS = {
    "return_funds", "pause_outgoing", "block_contact", "evidence", "notify_parent",
    "report_bank", "report_police", "block_card", "logout_all",
    "cancel", "call_bank", "offered_job",
}
# Порядок полей фиксирован: от него зависит подпись
FIELDS = ("seq", "ts", "event", "persona", "level", "action", "prev")


def _canonical(record: dict) -> bytes:
    return json.dumps({k: record.get(k) for k in FIELDS}, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


def _mac(key: bytes, record: dict) -> str:
    return hmac.new(key, _canonical(record), hashlib.sha256).hexdigest()


class AuditLog:
    def __init__(self, path: str | os.PathLike | None, key: str | bytes):
        self.path = Path(path) if path else None
        self.key = key.encode("utf-8") if isinstance(key, str) else key
        self._lock = threading.Lock()
        self._memory: list[dict] = []  # без файла (тесты, локальный запуск без AUDIT_PATH) — цепочка в памяти
        self.seq, self.prev = 0, GENESIS
        self._resume()

    def _resume(self) -> None:
        """Продолжить цепочку после перезапуска: seq и prev — из последней строки файла (S20)."""
        if not self.path or not self.path.exists():
            return
        last = None
        with self.path.open(encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    last = line
        if last:
            rec = json.loads(last)
            self.seq, self.prev = int(rec["seq"]), rec["mac"]

    def record(self, event: str, persona: str | None = None, level: str | None = None,
               action: str | None = None) -> dict | None:
        if event not in EVENTS:
            return None
        rec = {
            "event": event,
            "persona": persona if isinstance(persona, str) and persona.isascii() and len(persona) <= 32 else None,
            "level": level if level in LEVELS else None,
            "action": action if action in ACTIONS else None,
        }
        with self._lock:
            rec["seq"] = self.seq + 1
            rec["ts"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
            rec["prev"] = self.prev
            rec["mac"] = _mac(self.key, rec)
            line = json.dumps({k: rec[k] for k in (*FIELDS, "mac")}, ensure_ascii=False)
            if self.path:
                try:
                    self.path.parent.mkdir(parents=True, exist_ok=True)
                    with self.path.open("a", encoding="utf-8") as f:
                        f.write(line + "\n")
                except OSError as e:  # журнал не должен ронять демо; сбой видно в логе
                    log.error("Журнал действий: не удалось записать в %s: %s", self.path, e)
                    return None
            else:
                self._memory.append(json.loads(line))
            self.seq, self.prev = rec["seq"], rec["mac"]
        return rec

    def lines(self) -> list[dict]:
        if self.path and self.path.exists():
            with self.path.open(encoding="utf-8") as f:
                return [json.loads(x) for x in f if x.strip()]
        return list(self._memory)


def verify(records: list[dict], key: str | bytes) -> tuple[bool, int, str]:
    """Проверка цепочки. Возвращает (ок, число проверенных записей, описание первой ошибки)."""
    key = key.encode("utf-8") if isinstance(key, str) else key
    prev, seq = GENESIS, 0
    for i, rec in enumerate(records, 1):
        if set(rec) != {*FIELDS, "mac"}:
            return False, i - 1, f"строка {i}: лишние или недостающие поля"
        if rec["seq"] != seq + 1:
            return False, i - 1, f"строка {i}: номер {rec['seq']} вместо {seq + 1} — строку удалили или переставили"
        if rec["prev"] != prev:
            return False, i - 1, f"строка {i}: не ссылается на подпись предыдущей строки"
        if not hmac.compare_digest(rec["mac"], _mac(key, rec)):
            return False, i - 1, f"строка {i}: подпись не совпадает — строку изменили"
        prev, seq = rec["mac"], rec["seq"]
    return True, len(records), ""


def _key_from_env() -> str:
    key = os.environ.get("AUDIT_KEY", "")
    if not key:
        key = secrets.token_urlsafe(48)
        log.warning("AUDIT_KEY не задан: журнал подписан случайным ключом и после перезапуска не проверяется. "
                    "Для стенда задайте AUDIT_KEY в .env (docs/deploy.md)")
    return key


_journal: AuditLog | None = None


def journal() -> AuditLog:
    global _journal
    if _journal is None:
        _journal = AuditLog(os.environ.get("AUDIT_PATH") or None, _key_from_env())
    return _journal


def record(event: str, persona: str | None = None, level: str | None = None, action: str | None = None) -> None:
    journal().record(event, persona=persona, level=level, action=action)


def main(argv: list[str]) -> int:
    if len(argv) < 1 or argv[0] != "verify":
        print("python -m app.services.audit verify [путь к журналу]", file=sys.stderr)
        return 2
    path = Path(argv[1] if len(argv) > 1 else os.environ.get("AUDIT_PATH", ""))
    key = os.environ.get("AUDIT_KEY", "")
    if not key or not path.is_file():
        print("Нужны AUDIT_KEY в окружении и путь к журналу (AUDIT_PATH или аргумент)", file=sys.stderr)
        return 2
    with path.open(encoding="utf-8") as f:
        try:
            records = [json.loads(x) for x in f if x.strip()]
        except json.JSONDecodeError as e:
            print(f"Журнал повреждён: не JSON ({e})")
            return 1
    ok, n, err = verify(records, key)
    print(f"OK: {n} записей, цепочка цела" if ok else f"ОШИБКА: {err}. До неё проверено {n} записей")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
