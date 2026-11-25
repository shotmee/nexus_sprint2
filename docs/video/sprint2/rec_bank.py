import sys
from playwright.sync_api import sync_playwright
from rec_lib import Recorder
S=sys.argv[1]; OUT=sys.argv[2]; B="https://nexus-start.ru"
with sync_playwright() as p:
    b=p.chromium.launch(channel="msedge")
    ctx=b.new_context(storage_state=f"{S}/state.json", viewport={"width":1600,"height":900}, device_scale_factor=1.2)
    ctx.add_init_script("try{localStorage.setItem('start-tour-seen:artem','1')}catch(e){}")
    pg=ctx.new_page()
    pg.goto(f"{B}/"); pg.request.post(f"{B}/api/session", data={"persona_id":"artem"})
    pg.goto(f"{B}/u/artem"); pg.wait_for_timeout(3000)
    card=pg.locator("text=Что видит банк").first
    rec=Recorder(ctx,pg,OUT,max_w=1920,max_h=1080); rec.start(); pg.wait_for_timeout(1000)
    for _ in range(10):
        pg.mouse.wheel(0,60); pg.wait_for_timeout(60)
    pg.wait_for_timeout(800)
    rec.mark("card", sel="text=Что видит банк >> nth=0")
    pg.screenshot(path=f"{OUT}/card.png")
    pg.wait_for_timeout(2500)
    # «Подробнее» рядом с карточкой «Что видит банк»
    more=pg.locator("text=Подробнее")
    print("podrobnee", more.count())
    clicked=False
    for i in range(more.count()):
        el=more.nth(i)
        if el.is_visible():
            bb=el.bounding_box()
            cb=card.bounding_box()
            if bb and cb and abs(bb["x"]-cb["x"])<450 and bb["y"]>cb["y"]:
                el.click(); clicked=True; break
    rec.mark("details", clicked=clicked); pg.wait_for_timeout(1500)
    pg.screenshot(path=f"{OUT}/details.png")
    pg.wait_for_timeout(4500)
    rec.stop(); b.close()
