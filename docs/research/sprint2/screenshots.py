"""Скриншоты для 5-секундного теста (docs/research/usability_sprint2.md).

Снимает на ширине телефона (390 px) шаг сценария Артёма — после перевода 27 000 ₽ незнакомцу и нажатия
«Отменить перевод»:
  intercept.png               — экран перехвата (одинаковый в обоих вариантах);
  after_cancel_A.png          — «было» (?intercept=v1): окно закрылось, только уведомление;
  after_cancel_B.png          — «стало»: экран «Перевод отменён»;
  after_cancel_B_return.png   — «стало» → «Вернуть деньги через банк» → «Безопасный выход», деньги заморожены.

Запуск (бэкенд на :8000, фронтенд на :5173, например `docker compose up`):
    pip install playwright && python -m playwright install chromium
    python docs/research/sprint2/screenshots.py
"""
import json
import re
import sys
import urllib.request
from pathlib import Path

from playwright.sync_api import Page, sync_playwright

API = "http://127.0.0.1:8000"
WEB = "http://localhost:5173"
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).parent / "img"


def post(path: str, body: dict | None = None) -> dict:
    req = urllib.request.Request(API + path, data=json.dumps(body or {}).encode(), method="POST",
                                 headers={"Content-Type": "application/json"})
    return json.load(urllib.request.urlopen(req))


def to_cancel(page: Page, legacy: bool, shot_intercept: bool = False) -> None:
    """Сброс Артёма, 30 000 ₽ от незнакомца, перевод 27 000 ₽ по номеру → перехват → «Отменить перевод»."""
    post("/api/personas/artem/reset")
    post("/api/payments/topup", {"persona_id": "artem", "sender": "Неизвестный", "amount": 30000})
    page.goto(f"{WEB}/u/artem" + ("?intercept=v1" if legacy else ""))
    page.wait_for_load_state("networkidle")
    page.keyboard.press("Escape")
    page.get_by_role("button", name=re.compile(r"Перевести\s*Своим")).first.click()
    page.get_by_role("button", name=re.compile("По номеру")).click()
    page.get_by_placeholder("+7 900 000-00-00").fill("+79990001234")
    page.get_by_role("button", name=re.compile(r"27\s?000")).first.click()
    page.get_by_role("button", name=re.compile(r"^Перевести\s+27")).click()
    page.get_by_role("button", name="Отменить перевод").wait_for()
    if shot_intercept:
        page.wait_for_timeout(900)  # дождаться конца анимации окна
        page.screenshot(path=OUT / "intercept.png")
    page.get_by_role("button", name="Отменить перевод").click()
    page.get_by_text("Перевод отменён").first.wait_for()
    page.wait_for_timeout(500)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch()

        def page() -> Page:
            return browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                                       locale="ru-RU").new_page()

        a = page()
        to_cancel(a, legacy=True)
        a.screenshot(path=OUT / "after_cancel_A.png")

        b = page()
        to_cancel(b, legacy=False, shot_intercept=True)
        b.screenshot(path=OUT / "after_cancel_B.png")
        b.get_by_role("button", name=re.compile("Вернуть деньги через банк")).click()
        b.get_by_role("button", name=re.compile("Вернуть через банк")).first.click()
        b.get_by_text(re.compile("Заморожено")).first.wait_for()
        b.wait_for_timeout(500)
        b.screenshot(path=OUT / "after_cancel_B_return.png")

        browser.close()
    print(f"Готово: {OUT}")


if __name__ == "__main__":
    main()
