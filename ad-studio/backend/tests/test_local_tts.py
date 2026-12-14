"""Bridge to a TTS app already running on the machine (e.g. D:/voicestudio :8010), against two fake apps."""
import asyncio
import base64
import io
import math
import socket
import struct
import threading
import time
import wave

import uvicorn
from fastapi import FastAPI
from fastapi.responses import Response
from pydantic import BaseModel

from app.config import config
from app.providers import local_tts, tts


def _wav(sec: float = 1.0) -> bytes:
    b = io.BytesIO()
    with wave.open(b, "wb") as w:
        w.setnchannels(1), w.setsampwidth(2), w.setframerate(22050)
        w.writeframes(b"".join(struct.pack("<h", int(8000 * math.sin(i / 20))) for i in range(int(22050 * sec))))
    return b.getvalue()


def _serve(app: FastAPI) -> str:
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    srv = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="error"))
    threading.Thread(target=srv.run, daemon=True).start()
    for _ in range(100):
        if srv.started:
            break
        time.sleep(0.05)
    return f"http://127.0.0.1:{port}"


class Gen(BaseModel):
    text: str
    voice: str = "anlatici"
    language: str = "tr"
    speed: float = 1.0


studio = FastAPI()
seen: list[dict] = []


@studio.get("/api/voices")
def voices():
    return {"voices": [{"id": "anlatici", "name": "Anlatıcı"}, {"id": "genc", "name": "Genç kadın"}]}


@studio.post("/api/studio/generate")
def generate(g: Gen):
    seen.append(g.model_dump())
    return {"ok": True, "result": {"audio": base64.b64encode(_wav(0.4 + 0.05 * len(g.text.split()))).decode()}}


openai_like = FastAPI(openapi_url=None)


@openai_like.post("/v1/audio/speech")
def speech(body: dict):
    return Response(_wav(), media_type="audio/wav")


def test_discover_openapi_app_and_synthesize(tmp_path, monkeypatch):
    base = _serve(studio)
    d = asyncio.run(local_tts.discover(base))
    assert d["reachable"] and d["source"] == "openapi"
    assert d["suggested"]["path"] == "/api/studio/generate"
    assert d["suggested"]["body"] == {"text": "{{text}}", "voice": "{{voice}}", "language": "{{lang}}"}
    assert [v["id"] for v in d["voices"]] == ["anlatici", "genc"]

    cfg = config.get()
    for k, v in {"tts_provider": "local_http", "local_tts_url": base, "local_tts_path": d["suggested"]["path"],
                 "local_tts_body": __import__("json").dumps(d["suggested"]["body"]), "local_tts_voice": "genc",
                 "local_tts_max_chars": 80}.items():
        monkeypatch.setattr(cfg, k, v)
    text = ("Sabahın ilk kahvesi bizden. Taze çekilmiş çekirdekler, sıcak bir köşe. "
            "Bugün gelene ikinci kahve yarı fiyatına. Kadıköy'de sizi bekliyoruz!")
    out = tmp_path / "v.mp3"
    seen.clear()
    r = asyncio.run(tts.synthesize(text, out, "tr", None, False))
    assert out.exists() and r.duration > 1.0 and r.words
    assert len(seen) >= 2 and all(s["voice"] == "genc" and len(s["text"]) <= 80 for s in seen)  # chunked


def test_discover_openai_compatible_by_probe():
    base = _serve(openai_like)
    d = asyncio.run(local_tts.discover(base))
    assert d["reachable"] and d["source"] == "probe"
    assert d["suggested"]["path"] == "/v1/audio/speech"


def test_unreachable():
    d = asyncio.run(local_tts.discover("http://127.0.0.1:9"))
    assert not d["reachable"] and "erişilemiyor" in d["error"]
