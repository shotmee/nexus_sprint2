"""Рендер монтажа: comp/index.html → кадры (CDP screenshot) → ffmpeg H.264."""
import base64, subprocess, sys, threading, http.server, functools, time
from playwright.sync_api import sync_playwright
import imageio_ffmpeg
V = sys.argv[1]; MODE = sys.argv[2]; OUT = sys.argv[3]
FPS = 30
H = functools.partial(http.server.SimpleHTTPRequestHandler, directory=V)
class Q(H.func):
    def log_message(self, *a): pass
srv = http.server.ThreadingHTTPServer(("127.0.0.1", 8766), functools.partial(Q, directory=V))
threading.Thread(target=srv.serve_forever, daemon=True).start()
with sync_playwright() as p:
    b = p.chromium.launch(channel="msedge")
    pg = b.new_page(viewport={"width": 1920, "height": 1080})
    pg.goto("http://127.0.0.1:8766/comp/index.html")
    pg.evaluate("window.ready"); pg.evaluate("document.fonts.ready.then(()=>1)")
    total = pg.evaluate("window.TOTAL"); print("TOTAL", round(total, 2), flush=True)
    cdp = pg.context.new_cdp_session(pg)
    shot = lambda q: base64.b64decode(cdp.send("Page.captureScreenshot", {"format": "jpeg", "quality": q})["data"])
    if MODE == "stills":
        for t in [float(x) for x in sys.argv[4].split(",")]:
            pg.evaluate(f"window.render({t})"); pg.evaluate("window.render(%f)" % t)
            open(f"{OUT}/still_{t:06.2f}.jpg", "wb").write(shot(85))
    else:
        n = int(total * FPS)
        ff = subprocess.Popen([imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-loglevel", "error", "-f", "image2pipe", "-framerate", str(FPS),
                               "-c:v", "mjpeg", "-i", "-", "-c:v", "libx264", "-preset", "slow", "-crf", "20", "-pix_fmt", "yuv420p",
                               "-movflags", "+faststart", OUT], stdin=subprocess.PIPE)
        t0 = time.time()
        for i in range(n):
            pg.evaluate("window.render(%f)" % (i / FPS))
            ff.stdin.write(shot(94))
            if i % 300 == 0: print(f"{i}/{n}  {time.time()-t0:.0f}s", flush=True)
        ff.stdin.close(); ff.wait()
        print("done", OUT, f"{time.time()-t0:.0f}s")
    b.close()
srv.shutdown()
