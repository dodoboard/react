import asyncio

from app.api import doctor
from app.config import config
from app.providers import tts


def _status(checks, cid):
    return next(c for c in checks if c.id == cid).status


def test_commercial_checks(monkeypatch):
    cfg = config.get()
    monkeypatch.setattr(cfg, "tts_provider", "elevenlabs")
    monkeypatch.setattr(cfg, "elevenlabs_api_key", "dummy")

    async def free():
        return {"used": 0, "limit": 10000, "tier": "free"}

    async def paid():
        return {"used": 0, "limit": 100000, "tier": "creator"}

    monkeypatch.setattr(tts, "elevenlabs_quota", free)
    monkeypatch.setattr(cfg, "image_workflow", "flux_t2i")
    checks = asyncio.run(doctor.check_commercial())
    assert _status(checks, "com_photos") == "ok"
    assert _status(checks, "com_tts") == "fail"
    assert _status(checks, "com_ai") == "warn"

    monkeypatch.setattr(tts, "elevenlabs_quota", paid)
    monkeypatch.setattr(cfg, "image_workflow", "sdxl_t2i")
    monkeypatch.setattr(cfg, "kontext_workflow", "none")
    checks = asyncio.run(doctor.check_commercial())
    assert _status(checks, "com_tts") == "ok"
    assert _status(checks, "com_ai") == "ok", next(c for c in checks if c.id == "com_ai").detail


def test_free_profile_cost(monkeypatch):
    cfg = config.get()
    monkeypatch.setattr(cfg, "tts_provider", "chatterbox")
    monkeypatch.setattr(cfg, "image_workflow", "sdxl_t2i")
    monkeypatch.setattr(cfg, "kontext_workflow", "none")
    checks = asyncio.run(doctor.check_commercial())
    assert _status(checks, "com_tts") == "ok"
    assert next(c for c in checks if c.id == "com_cost").detail.startswith("0 TL")
    assert _status(checks, "com_ai") == "ok"
