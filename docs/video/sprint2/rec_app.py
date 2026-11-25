import sys, re, time
from playwright.sync_api import sync_playwright
from rec_lib import Recorder
S = sys.argv[1]; WHICH = sys.argv[2]; OUT = sys.argv[3]
B = "https://nexus-start.ru"

def new(p):
    b = p.chromium.launch(channel="msedge")
    ctx = b.new_context(storage_state=f"{S}/state.json", viewport={"width": 390, "height": 844},
                        device_scale_factor=2, is_mobile=True, has_touch=True)
    return b, ctx, ctx.new_page()

with sync_playwright() as p:
    b, ctx, pg = new(p)
    if WHICH == "scenario":
        pg.goto(f"{B}/login.html")
        pg.request.post(f"{B}/api/session", data={"persona_id": "artem"}); pg.request.post(f"{B}/api/personas/artem/reset")
    pg.goto(f"{B}/app/"); pg.wait_for_timeout(1200)
    def later():
        l = pg.get_by_text("Позже", exact=True)
        if l.count() and l.last.is_visible():
            l.last.click(); rec.mark("tour_later"); pg.wait_for_timeout(1200)
    rec = Recorder(ctx, pg, OUT, max_w=780, max_h=1688); rec.start()
    pg.wait_for_timeout(4200); rec.mark("login_screen"); pg.wait_for_timeout(2200)
    pg.get_by_text("Продолжить").first.click(); rec.mark("heroes"); pg.wait_for_timeout(2500)
    if WHICH == "scenario":
        pg.mouse.wheel(0, 260); pg.wait_for_timeout(1200); pg.mouse.wheel(0, -260); pg.wait_for_timeout(800)
        pg.get_by_text("Играть за Артёма").first.click(); rec.mark("home"); pg.wait_for_timeout(3000)
        later()
        pg.get_by_text("Проиграть сценарий", exact=False).first.click(); rec.mark("play")
        CH = [("/window", "Я знаю отправителя"), ("/window", "Открыть перевод"), ("/transfer", re.compile("Перевести 27")), ("/intercept", "Отменить перевод"),
              ("/window", "Открыть «Безопасный выход»"), ("/sos", "Вернуть через банк"), ("/sos", "Заблокировать контакт"),
              ("/sos", "Подготовить сообщение взрослому")]
        HOLD = {"/window": 2600, "/transfer": 2200, "/intercept": 6000, "/sos": 2600}
        last = ""; done = set(); t0 = time.time()
        while time.time() - t0 < 120:
            pg.wait_for_timeout(500)
            url = pg.url.split("/app")[-1].split("?")[0] or "/"
            if url != last:
                last = url; done = set(); rec.mark("route", route=url)
            if pg.get_by_text("Прочитали? Нажмите «Дальше»").count():
                pg.wait_for_timeout(1600); pg.get_by_text("Дальше", exact=True).first.click(); rec.mark("next"); continue
            acted = False
            for r, c in CH:
                if r != url or (r, str(c)) in done: continue
                loc = pg.get_by_text(c)
                if loc.count() and loc.last.is_visible():
                    pg.wait_for_timeout(HOLD.get(url, 2000)); done.add((r, str(c)))
                    loc.last.click(); rec.mark("click", label=str(c)); acted = True
                    if url == "/sos": pg.mouse.wheel(0, 180)
                    break
            if not acted and url == "/sos" and len(done) >= 3:
                pg.wait_for_timeout(2500); rec.mark("sos_done"); break
    else:  # shield
        pg.get_by_text("Играть за Катю").first.click(); rec.mark("home"); pg.wait_for_timeout(2800)
        later()
        pg.get_by_text("Предлагают «лёгкую подработку»?").first.click(); rec.mark("shield"); pg.wait_for_timeout(2200)
        pg.locator("textarea").first.click()
        pg.keyboard.type("Привет! Есть подработка: на карту придёт перевод, перешлёшь дальше, 10% оставишь себе. Только никому не говори", delay=28)
        rec.mark("typed"); pg.wait_for_timeout(900)
        pg.get_by_text("Проверить", exact=True).last.click(); rec.mark("verdict"); pg.wait_for_timeout(4000)
        for _ in range(6):
            pg.mouse.wheel(0, 120); pg.wait_for_timeout(450)
        rec.mark("scrolled"); pg.wait_for_timeout(2500)
    rec.stop(); b.close()
