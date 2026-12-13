"""Ads from the business's own photos and clips: describe them once, let the script pick one per scene,
fit them to 9:16. No ComfyUI involved, so it works even when the image server is down."""
from __future__ import annotations

import asyncio
import base64
import io
from pathlib import Path

import httpx
from PIL import Image, ImageOps

from ..config import boot, config
from ..media import probe
from ..models import ProductMedia, session
from . import graphics

IMAGE_EXT = {".jpg", ".jpeg", ".png", ".webp", ".heic"}
VIDEO_EXT = {".mp4", ".mov", ".webm", ".m4v"}
TARGET = (1080, 1920)


def kind_of(name: str) -> str | None:
    ext = Path(name).suffix.lower()
    return "image" if ext in IMAGE_EXT else "video" if ext in VIDEO_EXT else None


def library(product_ids: list[int]) -> list[ProductMedia]:
    with session() as s:
        return [m for pid in product_ids for m in s.query(ProductMedia).filter(ProductMedia.product_id == pid)
                .order_by(ProductMedia.position, ProductMedia.id).all()]


async def _frame_png(m: ProductMedia) -> bytes:
    """Small JPEG of the photo (or the clip's middle frame) for the vision model."""
    p = Path(m.path)
    if m.kind == "video":
        from ..media import FFMPEG, _exec
        dur = float((await probe(p)).get("format", {}).get("duration", 1) or 1)
        code, out, _ = await _exec(FFMPEG, "-loglevel", "error", "-ss", f"{dur / 2:.2f}", "-i", str(p), "-frames:v", "1",
                                   "-vf", "scale=512:-2", "-f", "image2pipe", "-vcodec", "mjpeg", "-")
        return out
    img = ImageOps.exif_transpose(Image.open(p)).convert("RGB")
    img.thumbnail((512, 512))
    b = io.BytesIO()
    img.save(b, "JPEG", quality=80)
    return b.getvalue()


async def describe(m: ProductMedia) -> str:
    """One short sentence about what the shot shows (cached on the row)."""
    if m.desc:
        return m.desc
    fallback = m.note or Path(m.path).stem.replace("_", " ").replace("-", " ")
    if boot.dry_run:
        desc = fallback
    else:
        cfg = config.get()
        try:
            img = base64.b64encode(await _frame_png(m)).decode()
            async with httpx.AsyncClient(base_url=cfg.ollama_url, timeout=180) as c:
                r = await c.post("/api/chat", json={
                    "model": cfg.vision_model, "stream": False, "keep_alive": "5m",
                    "messages": [{"role": "user", "images": [img], "content":
                                  "Bu fotoğrafı bir reklam kurgucusu için tek kısa Türkçe cümleyle tarif et: ne görünüyor, "
                                  "çekim (yakın/geniş), ortam, ışık. Yorum ekleme." + (f" İpucu: {m.note}" if m.note else "")}]})
                r.raise_for_status()
                desc = r.json()["message"]["content"].strip().split("\n")[0][:200] or fallback
        except Exception:
            desc = fallback
    with session() as s:
        row = s.get(ProductMedia, m.id)
        row.desc = desc
        s.add(row)
        s.commit()
    m.desc = desc
    return desc


async def describe_all(items: list[ProductMedia]) -> list[str]:
    out = []
    for m in items:  # sequential: one vision model on the GPU at a time
        out.append(await describe(m))
    return out


def fit_vertical(m: ProductMedia, out_dir: Path, idx: int) -> Path:
    """Images → 1080x1920 still (cover if nearly vertical, blurred pad otherwise). Clips are used as-is
    (compose crops/scales them)."""
    src = Path(m.path)
    if m.kind == "video":
        return src
    img = ImageOps.exif_transpose(Image.open(src)).convert("RGB")
    out = out_dir / f"photo_{idx}.jpg"
    ratio = img.width / img.height
    if 0.5 <= ratio <= 0.66:  # already ~9:16 / 3:4 portrait → fill the frame
        ImageOps.fit(img, TARGET, Image.LANCZOS).save(out, quality=94)
    else:
        tmp = out_dir / f"photo_{idx}_src.jpg"
        img.save(tmp, quality=95)
        graphics.blur_pad(tmp, out, TARGET)
        tmp.unlink(missing_ok=True)
    return out


async def scene_media(refs: list[int], items: list[ProductMedia], out_dir: Path) -> list[Path]:
    if not items:
        raise ValueError("Fotoğraf modu için bu ürüne en az 1 fotoğraf/video yükleyin")
    res = []
    for i, r in enumerate(refs):
        m = items[r % len(items)]
        res.append(await asyncio.to_thread(fit_vertical, m, out_dir, i))
    return res
