"""Запись страницы через CDP screencast: PNG/JPEG-кадры с метками времени + журнал событий для монтажа."""
import base64, json, time
from pathlib import Path

class Recorder:
    def __init__(self, ctx, page, out, quality=92, max_w=1920, max_h=1080):
        self.out = Path(out); (self.out / "frames").mkdir(parents=True, exist_ok=True)
        self.page = page
        self.cdp = ctx.new_cdp_session(page)
        self.frames = []   # (t, file)
        self.events = []   # (t, name, data)
        self.t0 = None
        self.cdp.on("Page.screencastFrame", self._on)
        self.quality, self.max_w, self.max_h = quality, max_w, max_h

    def _on(self, f):
        ts = f["metadata"]["timestamp"]
        if self.t0 is None:
            self.t0 = ts
        n = len(self.frames)
        name = f"frames/{n:06d}.jpg"
        (self.out / name).write_bytes(base64.b64decode(f["data"]))
        self.frames.append((ts - self.t0, name))
        try:
            self.cdp.send("Page.screencastFrameAck", {"sessionId": f["sessionId"]})
        except Exception:
            pass

    def start(self):
        self.wall0 = time.time()
        self.cdp.send("Page.startScreencast", {"format": "jpeg", "quality": self.quality,
                                                "maxWidth": self.max_w, "maxHeight": self.max_h, "everyNthFrame": 1})

    def now(self):
        # время относительно первого кадра (метки кадров — эпоха в секундах)
        return time.time() - (self.t0 if self.t0 else self.wall0)

    def mark(self, name, sel=None, **data):
        if sel is not None:
            try:
                bb = self.page.locator(sel).last.bounding_box()
                data["bbox"] = bb
            except Exception:
                pass
        self.events.append((round(self.now(), 3), name, data))
        print(f"{self.now():7.2f}  {name} {data if data else ''}", flush=True)

    def stop(self):
        try:
            self.cdp.send("Page.stopScreencast")
        except Exception:
            pass
        self.page.wait_for_timeout(300)
        meta = {"frames": self.frames, "events": self.events,
                "viewport": self.page.viewport_size}
        (self.out / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=0), encoding="utf-8")
        print("frames:", len(self.frames), "duration:", self.frames[-1][0] if self.frames else 0)
