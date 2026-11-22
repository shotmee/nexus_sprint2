"""Окно для входа на стенд: человек сам вводит логин и пароль, скрипт сохраняет cookie в state.json."""
import sys, time
from playwright.sync_api import sync_playwright
STATE = sys.argv[1]
with sync_playwright() as p:
    b = p.chromium.launch(headless=False)
    ctx = b.new_context(viewport={"width": 1200, "height": 800})
    page = ctx.new_page()
    page.goto("https://nexus-start.ru/login.html?next=/")
    t0 = time.time()
    while time.time() - t0 < 600:
        page.wait_for_timeout(1000)
        if "login.html" not in page.url:
            page.wait_for_timeout(2000)
            ctx.storage_state(path=STATE)
            print("logged in:", page.url.split("?")[0])
            break
    else:
        print("timeout: вход не выполнен")
    b.close()
