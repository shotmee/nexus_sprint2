import os, sys, time
from pathlib import Path
from playwright.sync_api import sync_playwright
from rec_lib import Recorder
S = sys.argv[1]; OUT = sys.argv[2]
BASE = "https://nexus-start.ru"
W, H, DPR = 1600, 900, 1.2

with sync_playwright() as p:
    b = p.chromium.launch(channel="msedge")
    ctx = b.new_context(storage_state=f"{S}/state.json", viewport={"width": W, "height": H}, device_scale_factor=DPR)
    pg = ctx.new_page()
    # готовим героя заранее: сессия и сброс счёта
    pg.goto(f"{BASE}/"); pg.wait_for_timeout(1500)
    r = pg.request.post(f"{BASE}/api/session", data={"persona_id": "artem"}); print("session", r.status)
    r = pg.request.post(f"{BASE}/api/personas/artem/reset"); print("reset", r.status)
    pg.goto(f"{BASE}/"); pg.wait_for_timeout(2500)

    rec = Recorder(ctx, pg, OUT, max_w=int(W*DPR), max_h=int(H*DPR))
    rec.start(); pg.wait_for_timeout(1500)
    rec.mark("landing")
    pg.wait_for_timeout(3500)
    rec.mark("comic_start")
    for i in range(6):
        pg.mouse.wheel(0, 900); pg.wait_for_timeout(2600); rec.mark("page", n=i + 1)
    rec.mark("comic_end"); pg.wait_for_timeout(1500)

    pg.goto(f"{BASE}/u/artem"); pg.wait_for_timeout(2500)
    rec.mark("cabinet")
    pg.wait_for_timeout(2500)
    if pg.get_by_role("button", name="Показать", exact=True).count():
        rec.mark("tour_prompt", sel="text=Привет! Я Снежа"); pg.wait_for_timeout(1500)
        pg.get_by_role("button", name="Показать", exact=True).click(); rec.mark("tour")
        for i in range(12):
            pg.wait_for_timeout(700)
            box = {}
            for k, sel in (('pop', '[aria-label="Как устроен кабинет"] .animate-fade'), ('hl', '[aria-label="Как устроен кабинет"] > div.pointer-events-none')):
                try: box[k] = pg.locator(sel).first.bounding_box()
                except Exception: pass
            rec.mark('tour_box', **box)
            pg.wait_for_timeout(1500)
            nb = pg.get_by_role("button", name="Дальше", exact=True)
            if nb.count(): nb.last.click(); rec.mark("tour_step", n=i + 2); continue
            gb = pg.get_by_role("button", name="Готово", exact=True)
            if gb.count(): gb.last.click(); rec.mark("tour_done")
            break
    pg.wait_for_timeout(1500)
    pg.get_by_text("Проиграть сценарий").first.click()
    rec.mark("play")
    start = time.time(); seen = set(); clicks = 0
    CHOICE = {"Необычное зачисление": "Я знаю отправителя"}
    HOLD = {"Перевод остановлен": 7000, "Перевод отменён": 6000, "Безопасный выход": 4500}
    while time.time() - start < 180:
        pg.wait_for_timeout(500)
        dlg = pg.locator("[role=dialog]")
        if dlg.count():
            d = dlg.last
            viewer = d.get_attribute("data-viewer")
            if viewer in ("story", "quest"):
                rec.mark("skip_" + viewer); pg.wait_for_timeout(800); pg.keyboard.press("Escape"); continue
            text = d.inner_text()
            title = text.strip().split("\n")[0][:60]
            sig = title + "|" + str(len(text)//40)
            if sig not in seen:
                seen.add(sig)
                rec.mark("dialog", sel="[role=dialog] >> nth=-1", title=title)
                pg.screenshot(path=f"{OUT}/dbg_{len(seen):02d}.png")
            hold = 3000
            for k, v in HOLD.items():
                if k in text: hold = max(hold, v)
            pg.wait_for_timeout(hold)
            if not d.is_visible(): continue
            up = d.locator("input[type=file][multiple]")
            if up.count() and "evidence" not in [e[1] for e in rec.events]:
                up.first.set_input_files(os.environ["EVIDENCE"])
                rec.mark("evidence"); pg.wait_for_timeout(2000); continue
            choice = None
            for k, v in CHOICE.items():
                if k in title: choice = v
            if choice and d.get_by_text(choice).count():
                rec.mark("click", label=choice); clicks += 1
                d.get_by_text(choice).first.click(); continue
            btn = d.locator("button.btn-primary:visible")
            if btn.count():
                label = btn.first.inner_text().strip()
                if "Квест" in label: rec.mark("quest_stop"); pg.keyboard.press("Escape"); break
                rec.mark("click", label=label[:50]); clicks += 1
                try: btn.first.click(timeout=3000)
                except Exception as e: rec.mark("click_fail", err=str(e)[:80]); pg.keyboard.press("Escape")
            else:
                rec.mark("esc", title=title); pg.keyboard.press("Escape")
            continue
        panel = pg.locator("text=Прочитали — нажмите «Дальше»")
        if panel.count():
            pg.wait_for_timeout(1800)
            nxt = pg.get_by_role("button", name="Дальше")
            if nxt.count():
                nxt.first.click(); rec.mark("next")
            continue
        if pg.get_by_role("button", name="Сценарий пройден").count() and clicks > 3:
            pg.wait_for_timeout(1500); rec.mark("done"); break
    pg.wait_for_timeout(1500)
    pg.keyboard.press("Escape"); pg.wait_for_timeout(1000)
    rec.mark("bank_panel", sel="text=Что видит банк")
    pg.wait_for_timeout(2500)
    rec.stop()
    b.close()
