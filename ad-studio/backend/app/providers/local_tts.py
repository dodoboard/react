"""Bridge to a TTS app already running on this machine (e.g. D:\\voicestudio on http://127.0.0.1:8010).

The app's API is unknown in advance, so `discover()` reads its OpenAPI schema (FastAPI apps expose one) or probes
common routes (OpenAI-compatible /v1/audio/speech, /tts, /api/tts, ...). The chosen route is stored as a path +
JSON body template with {{text}} {{voice}} {{lang}} placeholders; responses may be raw audio or JSON carrying
base64 audio, a URL or a file path."""
from __future__ import annotations

import base64
import json
import re
from pathlib import Path
from typing import Any

import httpx

from ..config import config

TEXT_KEYS = ("text", "input", "gen_text", "tts_text", "prompt", "content", "sentence", "script")
VOICE_KEYS = ("voice", "voice_id", "speaker", "speaker_id", "speaker_name", "voice_name", "character", "ref_voice")
LANG_KEYS = ("language", "lang", "language_id", "lang_code", "locale")
ROUTE_HINT = re.compile(r"tts|speech|speak|synth|generat|audio|voice|say", re.I)
OPENAI = {"path": "/v1/audio/speech", "form": False,
          "body": {"model": "tts-1", "input": "{{text}}", "voice": "{{voice}}", "response_format": "wav"}}
PROBE = [OPENAI] + [{"path": p, "form": False, "body": {"text": "{{text}}", "voice": "{{voice}}", "language": "{{lang}}"}}
                    for p in ("/tts", "/api/tts", "/generate", "/api/generate", "/synthesize", "/api/synthesize",
                              "/api/studio/generate", "/studio/generate")]
VOICE_PATHS = ("/v1/voices", "/api/voices", "/voices", "/v1/audio/voices", "/api/studio/voices", "/speakers", "/api/speakers")
AUDIO_MAGIC = (b"RIFF", b"ID3", b"OggS", b"fLaC", b"\xff\xfb", b"\xff\xf3", b"\xff\xf2", b"\x1aE\xdf\xa3")
URL_KEYS = ("audio", "audio_base64", "audio_url", "url", "file", "path", "output", "filename", "data", "result", "wav")


class LocalTTSError(RuntimeError):
    pass


def _client(base: str, timeout: float) -> httpx.AsyncClient:
    return httpx.AsyncClient(base_url=base.rstrip("/"), timeout=timeout, trust_env=False)


def fill(tmpl: Any, text: str, voice: str, lang: str) -> Any:
    """Replace placeholders inside a parsed JSON template (never via string concat, so quotes stay valid)."""
    if isinstance(tmpl, str):
        if tmpl == "{{voice}}" and not voice:
            return None
        return tmpl.replace("{{text}}", text).replace("{{voice}}", voice).replace("{{lang}}", lang)
    if isinstance(tmpl, dict):
        out = {k: fill(v, text, voice, lang) for k, v in tmpl.items()}
        return {k: v for k, v in out.items() if v is not None}
    if isinstance(tmpl, list):
        return [fill(v, text, voice, lang) for v in tmpl]
    return tmpl


def _resolve(schema: dict, spec: dict) -> dict:
    for _ in range(5):
        ref = schema.get("$ref") if isinstance(schema, dict) else None
        if not ref:
            break
        node: Any = spec
        for part in ref.lstrip("#/").split("/"):
            node = node.get(part, {})
        schema = node
    if isinstance(schema, dict) and "allOf" in schema:
        merged: dict = {"properties": {}, "required": []}
        for s in schema["allOf"]:
            s = _resolve(s, spec)
            merged["properties"].update(s.get("properties", {}))
            merged["required"] += s.get("required", [])
        return merged
    return schema if isinstance(schema, dict) else {}


def template_from_schema(schema: dict) -> dict | None:
    props: dict = schema.get("properties") or {}
    text_key = next((k for k in TEXT_KEYS if k in props), None)
    if not text_key:
        return None
    body: dict = {text_key: "{{text}}"}
    if k := next((k for k in VOICE_KEYS if k in props), None):
        body[k] = "{{voice}}"
    if k := next((k for k in LANG_KEYS if k in props), None):
        body[k] = "{{lang}}"
    for k in schema.get("required", []):
        if k not in body and "default" in (props.get(k) or {}):
            body[k] = props[k]["default"]
    return body


def endpoints_from_openapi(spec: dict) -> list[dict]:
    found: list[dict] = []
    for path, ops in (spec.get("paths") or {}).items():
        op = (ops or {}).get("post")
        if not op or not ROUTE_HINT.search(path + " " + (op.get("summary") or "")):
            continue
        content = (op.get("requestBody") or {}).get("content") or {}
        for ctype, form in (("application/json", False), ("multipart/form-data", True),
                            ("application/x-www-form-urlencoded", True)):
            if ctype in content:
                body = template_from_schema(_resolve(content[ctype].get("schema") or {}, spec))
                if body:
                    found.append({"path": path, "form": form, "body": body})
                break
        else:  # query-parameter style: POST /tts?text=...
            params = {p["name"]: p for p in op.get("parameters") or [] if p.get("in") == "query"}
            body = template_from_schema({"properties": params, "required": []})
            if body:
                found.append({"path": path, "form": True, "query": True, "body": body})
    # prefer routes that look like the main synthesis call
    found.sort(key=lambda e: (not re.search(r"speech|tts|synth", e["path"], re.I), "stream" in e["path"], len(e["path"])))
    return found


def _voices_from(data: Any) -> list[dict]:
    if isinstance(data, dict):
        for k in ("voices", "speakers", "data", "items", "results"):
            if isinstance(data.get(k), list):
                return _voices_from(data[k])
        if all(isinstance(v, (str, dict)) for v in data.values()) and data:
            return [{"id": k, "name": v if isinstance(v, str) else v.get("name", k)} for k, v in data.items()]
        return []
    out = []
    for v in data if isinstance(data, list) else []:
        if isinstance(v, str):
            out.append({"id": v, "name": v})
        elif isinstance(v, dict):
            vid = v.get("voice_id") or v.get("id") or v.get("name") or v.get("speaker")
            if vid:
                out.append({"id": str(vid), "name": str(v.get("name") or vid)})
    return out


async def list_voices(base: str | None = None) -> list[dict]:
    base = base or config.get().local_tts_url
    async with _client(base, 5) as c:
        for p in VOICE_PATHS:
            try:
                r = await c.get(p)
                if r.status_code == 200 and (v := _voices_from(r.json())):
                    return v
            except Exception:
                continue
    return []


async def _extract_audio(r: httpx.Response, c: httpx.AsyncClient, base: str) -> bytes:
    ctype = r.headers.get("content-type", "")
    if ctype.startswith("audio/") or r.content[:4] in AUDIO_MAGIC or r.content[:3] in AUDIO_MAGIC or \
            (ctype.startswith("application/octet-stream") and r.content):
        return r.content
    try:
        data = r.json()
    except Exception as e:
        raise LocalTTSError(f"Yanıt ses değil ({ctype or 'bilinmiyor'}): {r.text[:160]}") from e

    def walk(d: Any):
        if isinstance(d, dict):
            for k in URL_KEYS:
                if isinstance(d.get(k), str):
                    yield d[k]
            for v in d.values():
                if isinstance(v, (dict, list)):
                    yield from walk(v)
        elif isinstance(d, list):
            for v in d:
                yield from walk(v)
        elif isinstance(d, str):
            yield d

    for s in walk(data):
        if s.startswith("data:audio"):
            return base64.b64decode(s.split(",", 1)[1])
        if s.startswith(("http://", "https://", "/")) and not Path(s).exists():
            g = await c.get(s if s.startswith("http") else s)
            if g.status_code == 200 and g.content:
                return g.content
        if Path(s).suffix.lower() in (".wav", ".mp3", ".flac", ".ogg", ".m4a") and Path(s).exists():
            return Path(s).read_bytes()
        if len(s) > 200 and re.fullmatch(r"[A-Za-z0-9+/=\s]+", s[:400]):
            raw = base64.b64decode(s)
            if raw[:4] in AUDIO_MAGIC or raw[:3] in AUDIO_MAGIC:
                return raw
    raise LocalTTSError(f"Yanıtta ses bulunamadı: {json.dumps(data, ensure_ascii=False)[:200]}")


async def synth_bytes(text: str, voice: str, lang: str, endpoint: dict | None = None, base: str | None = None,
                      timeout: float = 300) -> bytes:
    cfg = config.get()
    base = base or cfg.local_tts_url
    if endpoint is None:
        tmpl = json.loads(cfg.local_tts_body or "{}")
        endpoint = {"path": cfg.local_tts_path, "form": cfg.local_tts_form, "query": bool(tmpl.pop("__query", False)),
                    "body": tmpl or {"text": "{{text}}", "voice": "{{voice}}", "language": "{{lang}}"}}
    ep = endpoint
    if not ep.get("path"):
        raise LocalTTSError("Ses uygulaması uç noktası ayarlı değil: Ayarlar → Seslendirme → Algıla")
    body = fill(ep["body"], text, voice, lang)
    async with _client(base, timeout) as c:
        if ep.get("query"):
            r = await c.post(ep["path"], params=body)
        elif ep.get("form"):
            r = await c.post(ep["path"], data={k: v if isinstance(v, str) else json.dumps(v) for k, v in body.items()})
        else:
            r = await c.post(ep["path"], json=body)
        if r.status_code >= 400:
            raise LocalTTSError(f"{ep['path']} → HTTP {r.status_code}: {r.text[:200]}")
        return await _extract_audio(r, c, base)


async def discover(base: str | None = None) -> dict:
    base = (base or config.get().local_tts_url).rstrip("/")
    res: dict = {"url": base, "reachable": False, "source": None, "endpoints": [], "suggested": None, "voices": []}
    async with _client(base, 5) as c:
        try:
            await c.get("/")
            res["reachable"] = True
        except Exception as e:
            res["error"] = f"{base} erişilemiyor: {e.__class__.__name__}"
            return res
        for p in ("/openapi.json", "/api/openapi.json", "/docs/openapi.json"):
            try:
                r = await c.get(p)
                if r.status_code == 200 and "paths" in (spec := r.json()):
                    res["endpoints"], res["source"] = endpoints_from_openapi(spec), "openapi"
                    break
            except Exception:
                continue
    res["voices"] = await list_voices(base)
    voice = res["voices"][0]["id"] if res["voices"] else ""
    candidates = res["endpoints"] or PROBE
    for ep in candidates[:8]:
        try:
            audio = await synth_bytes("Merhaba.", voice, "tr", ep, base, timeout=120)
            if len(audio) > 1000:
                res["suggested"] = ep
                res["source"] = res["source"] or "probe"
                break
        except Exception as e:
            res.setdefault("tried", []).append(f"{ep['path']}: {str(e)[:120]}")
    return res
