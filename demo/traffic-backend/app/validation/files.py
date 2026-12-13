"""Yüklenen dosyaların kaydı ve doğrulanması. Uzantıya / Content-Type'a güvenilmez."""
from __future__ import annotations

import hashlib
from pathlib import Path

from PIL import Image, ImageOps, UnidentifiedImageError

from app.config import Settings
from app.errors import ApiError
from app.validation.mp4 import CorruptMp4Error, NotMp4Error, VideoInfo, probe_mp4

# Boyut kontrolünü kendimiz başlıktan yaparız; Pillow'un kendi sınırı devre dışı.
Image.MAX_IMAGE_PIXELS = None

CHUNK = 1024 * 1024


async def save_upload(upload, dest: Path, max_bytes: int) -> tuple[int, str]:
    """Yüklemeyi parça parça diske yazar; sınır aşılırsa 413. (boyut, sha256) döner."""
    size = 0
    digest = hashlib.sha256()
    try:
        with open(dest, "wb") as out:
            while True:
                chunk = await upload.read(CHUNK)
                if not chunk:
                    break
                size += len(chunk)
                if size > max_bytes:
                    raise ApiError(
                        413,
                        "FILE_TOO_LARGE",
                        f"Dosya {max_bytes // (1024 * 1024)} MB sınırını aşıyor.",
                        details={"max_bytes": max_bytes},
                    )
                digest.update(chunk)
                out.write(chunk)
    finally:
        await upload.close()
    if size == 0:
        raise ApiError(415, "CORRUPT_FILE", "Dosya boş.")
    return size, digest.hexdigest()


def validate_photo(src: Path, dst: Path, settings: Settings) -> tuple[int, int]:
    """JPEG/PNG doğrular, EXIF yönünü uygular, EXIF'siz JPEG olarak `dst`e yazar.

    (genişlik, yükseklik) döner — EXIF yönü uygulanmış, yani kullanıcının gördüğü boyut.
    """
    try:
        with Image.open(src) as img:
            if img.format not in ("JPEG", "PNG"):
                raise ApiError(
                    415, "UNSUPPORTED_MEDIA_TYPE", "Yalnızca JPEG ve PNG fotoğraflar kabul edilir."
                )
            w, h = img.size
            if w * h > settings.max_photo_pixels:
                raise ApiError(
                    422,
                    "IMAGE_RESOLUTION_TOO_LARGE",
                    f"Fotoğraf en fazla {settings.max_photo_pixels // 1_000_000} MP olabilir.",
                    details={"width": w, "height": h},
                )
            img.load()
            upright = ImageOps.exif_transpose(img)
            if upright.mode in ("RGBA", "LA", "P"):
                rgba = upright.convert("RGBA")
                bg = Image.new("RGB", rgba.size, (255, 255, 255))
                bg.paste(rgba, mask=rgba.split()[3])
                upright = bg
            else:
                upright = upright.convert("RGB")
            upright.save(dst, "JPEG", quality=95)  # EXIF kopyalanmaz
            return upright.size
    except ApiError:
        raise
    except UnidentifiedImageError:
        raise ApiError(415, "UNSUPPORTED_MEDIA_TYPE", "Dosya geçerli bir JPEG/PNG değil.")
    except (OSError, SyntaxError, ValueError):
        raise ApiError(415, "CORRUPT_FILE", "Fotoğraf dosyası bozuk veya okunamıyor.")


def validate_video(path: Path, settings: Settings) -> VideoInfo:
    try:
        info = probe_mp4(path)
    except NotMp4Error:
        raise ApiError(415, "UNSUPPORTED_MEDIA_TYPE", "Yalnızca MP4 (H.264) videolar kabul edilir.")
    except CorruptMp4Error:
        raise ApiError(415, "CORRUPT_FILE", "Video dosyası bozuk veya eksik.")
    if info.codec != "h264":
        raise ApiError(
            415,
            "UNSUPPORTED_CODEC",
            "Video kodeği H.264 olmalı.",
            details={"codec": info.codec},
        )
    if not (settings.video_min_seconds - 0.05 <= info.duration_seconds <= settings.video_max_seconds + 0.05):
        raise ApiError(
            422,
            "VIDEO_DURATION_OUT_OF_RANGE",
            f"Video süresi {settings.video_min_seconds:g}-{settings.video_max_seconds:g} saniye olmalı.",
            details={"duration_seconds": round(info.duration_seconds, 2)},
        )
    long_edge, short_edge = max(info.width, info.height), min(info.width, info.height)
    if long_edge > settings.video_max_long_edge or short_edge > settings.video_max_short_edge:
        raise ApiError(
            422,
            "VIDEO_RESOLUTION_TOO_LARGE",
            f"Çözünürlük en fazla {settings.video_max_long_edge}x{settings.video_max_short_edge} olabilir.",
            details={"width": info.width, "height": info.height},
        )
    return info
