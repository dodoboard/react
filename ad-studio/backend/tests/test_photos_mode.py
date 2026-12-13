import asyncio
import io
import subprocess
import time

from fastapi.testclient import TestClient
from PIL import Image, ImageDraw

from app.config import paths
from app.main import app
from app.media import probe


def jpg(size, color, label):
    img = Image.new("RGB", size, color)
    ImageDraw.Draw(img).text((20, 20), label, fill="white")
    b = io.BytesIO()
    img.save(b, "JPEG")
    return b.getvalue()


def test_photo_mode_ad_without_comfyui(tmp_path, monkeypatch):
    from app.providers import comfy

    async def boom(*a, **k):
        raise AssertionError("ComfyUI must not be called in photo mode")

    monkeypatch.setattr(comfy, "run", boom)
    clip = tmp_path / "pour.mp4"
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "testsrc=s=1280x720:d=3:r=25",
                    str(clip)], check=True)
    with TestClient(app) as c:
        b = c.post("/api/brands", json={"name": "Köşe Kafe", "stage": "sample_sent"}).json()
        p = c.post("/api/products", json={"name": "Köşe Kafe", "brand_id": b["id"], "features": "Ev yapımı tatlılar"}).json()
        assert c.post("/api/campaigns", json={"product_id": p["id"], "media_source": "photos"}).status_code == 422
        files = [("files", (f"photo_{i}.jpg", jpg(size, col, f"#{i}"), "image/jpeg"))
                 for i, (size, col) in enumerate([((1200, 1600), (120, 70, 40)), ((1600, 900), (30, 80, 60)),
                                                  ((1080, 1920), (90, 40, 90)), ((1000, 1000), (40, 40, 120)),
                                                  ((1920, 1080), (140, 110, 50)), ((900, 1600), (60, 60, 60))])]
        files.append(("files", ("latte_art.mp4", clip.read_bytes(), "video/mp4")))
        up = c.post(f"/api/products/{p['id']}/media", files=files).json()
        assert len(up) == 7 and up[-1]["kind"] == "video" and up[0]["url"]
        assert c.post(f"/api/products/{p['id']}/media", files=[("files", ("x.txt", b"no", "text/plain"))]).status_code == 400
        assert c.patch(f"/api/products/media/{up[0]['id']}", json={"note": "vitrin"}).json()["note"] == "vitrin"

        camp = c.post("/api/campaigns", json={"product_id": p["id"], "media_source": "photos", "variants": 1, "scenes": 5,
                                              "auto_render": True}).json()
        t = time.time()
        while time.time() - t < 240:
            v = c.get(f"/api/campaigns/{camp['id']}").json()["videos"][0]
            if v["status"] in ("done", "failed"):
                break
            time.sleep(0.5)
        assert v["status"] == "done", v["error"]
        refs = [s["media_ref"] for s in v["script"]["scenes"]]
        assert len(set(refs)) == 5 and all(0 <= r < 7 for r in refs)
        d = paths.video_dir(v["id"])
        frame = Image.open(next(d.glob("photo_*.jpg")))
        assert frame.size == (1080, 1920)
        meta = asyncio.run(probe(d / f"adforge_{v['id']}.mp4"))
        vs = next(s for s in meta["streams"] if s["codec_type"] == "video")
        assert (vs["width"], vs["height"]) == (1080, 1920)
        s = c.get("/api/analytics/summary").json()
        assert s["funnel"]["sample_sent"] >= 1


def test_assign_media_avoids_repeats():
    from app.pipeline.script import AdScript, Scene, assign_media
    s = AdScript(hook="h", scenes=[Scene(voiceover="v", visual_prompt="p", media_ref=r) for r in (0, 0, 9, 2)], cta="c",
                 caption="", hashtags=[], title="")
    assign_media(s, 3)
    refs = [x.media_ref for x in s.scenes]
    assert all(0 <= r < 3 for r in refs) and all(a != b for a, b in zip(refs, refs[1:]))
