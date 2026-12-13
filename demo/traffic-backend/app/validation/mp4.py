"""Bağımlılıksız MP4 (ISO BMFF) üstveri okuyucu.

Dosya uzantısına veya Content-Type'a güvenmeden, kutu yapısından gerçek formatı,
süreyi, çözünürlüğü ve video kodeğini okur. Tüm dosyayı belleğe almaz (yalnızca `moov`).
"""
from __future__ import annotations

import math
import os
import struct
from dataclasses import dataclass

MP4_BRANDS = {
    b"isom", b"iso2", b"iso3", b"iso4", b"iso5", b"iso6", b"iso7", b"iso8", b"iso9",
    b"mp41", b"mp42", b"avc1", b"M4V ", b"dash", b"msdh", b"msix",
}  # fmt: skip
H264_CODECS = {b"avc1", b"avc3"}
MAX_MOOV_BYTES = 64 * 1024 * 1024
MAX_TOP_LEVEL_BOXES = 100_000


class Mp4Error(Exception):
    pass


class NotMp4Error(Mp4Error):
    """Dosya MP4 değil."""


class CorruptMp4Error(Mp4Error):
    """MP4 gibi başlıyor ama bozuk / kesik."""


@dataclass(frozen=True)
class VideoInfo:
    duration_seconds: float
    width: int  # görüntülenen (rotasyon uygulanmış) genişlik
    height: int
    codec: str  # "h264" veya dört harfli kod
    rotation: int  # 0 / 90 / 180 / 270


def _children(buf: bytes, start: int, end: int):
    pos = start
    while pos + 8 <= end:
        size, typ = struct.unpack_from(">I4s", buf, pos)
        hdr = 8
        if size == 1:
            if pos + 16 > end:
                raise CorruptMp4Error("kutu başlığı kesik")
            (size,) = struct.unpack_from(">Q", buf, pos + 8)
            hdr = 16
        elif size == 0:
            size = end - pos
        if size < hdr or pos + size > end:
            raise CorruptMp4Error("kutu boyutu geçersiz")
        yield typ, pos + hdr, pos + size
        pos += size


def _find(buf: bytes, start: int, end: int, *path: bytes):
    for name in path:
        found = None
        for typ, ps, be in _children(buf, start, end):
            if typ == name:
                found = (ps, be)
                break
        if found is None:
            return None
        start, end = found
    return start, end


def probe_mp4(path: str | os.PathLike) -> VideoInfo:
    size = os.path.getsize(path)
    moov: bytes | None = None
    brands: set[bytes] = set()
    try:
        with open(path, "rb") as f:
            pos = count = 0
            while pos + 8 <= size:
                count += 1
                if count > MAX_TOP_LEVEL_BOXES:
                    raise CorruptMp4Error("çok fazla kutu")
                f.seek(pos)
                head = f.read(16)
                bsize, typ = struct.unpack(">I4s", head[:8])
                hlen = 8
                if bsize == 1:
                    if len(head) < 16:
                        raise CorruptMp4Error("kutu başlığı kesik")
                    (bsize,) = struct.unpack(">Q", head[8:16])
                    hlen = 16
                elif bsize == 0:
                    bsize = size - pos
                if pos == 0 and typ != b"ftyp":
                    raise NotMp4Error("ftyp kutusu yok")  # boyut kontrolünden ÖNCE: MP4 olmayan dosya "bozuk" sayılmasın
                if bsize < hlen or pos + bsize > size:
                    raise CorruptMp4Error("kutu dosya sonunu aşıyor (dosya kesik olabilir)")
                if pos == 0:
                    f.seek(hlen)
                    body = f.read(min(bsize - hlen, 512))
                    if len(body) < 8:
                        raise CorruptMp4Error("ftyp kesik")
                    brands = {body[0:4]} | {body[i : i + 4] for i in range(8, len(body) - 3, 4)}
                    if not brands & MP4_BRANDS:
                        raise NotMp4Error("MP4 ailesinden olmayan format")
                elif typ == b"moov" and moov is None:
                    if bsize - hlen > MAX_MOOV_BYTES:
                        raise CorruptMp4Error("moov çok büyük")
                    f.seek(pos + hlen)
                    moov = f.read(bsize - hlen)
                # moov bulunduktan sonra da yürünür: kesik mdat (yarım yükleme) yakalanır.
                pos += bsize
        if not brands:
            raise NotMp4Error("dosya MP4 değil")
        if moov is None:
            raise CorruptMp4Error("moov kutusu yok")
        return _parse_moov(moov)
    except struct.error as exc:
        raise CorruptMp4Error("kutu yapısı okunamadı") from exc


def _parse_moov(buf: bytes) -> VideoInfo:
    end = len(buf)
    mvhd = _find(buf, 0, end, b"mvhd")
    if mvhd is None:
        raise CorruptMp4Error("mvhd yok")
    ps = mvhd[0]
    if buf[ps] == 1:
        timescale, duration = struct.unpack_from(">IQ", buf, ps + 20)
    else:
        timescale, duration = struct.unpack_from(">II", buf, ps + 12)
    if timescale == 0:
        raise CorruptMp4Error("timescale 0")
    if duration == 0:  # parçalı (fragmented) MP4: mvex/mehd
        mehd = _find(buf, 0, end, b"mvex", b"mehd")
        if mehd is not None:
            mp = mehd[0]
            duration = (
                struct.unpack_from(">Q", buf, mp + 4)[0]
                if buf[mp] == 1
                else struct.unpack_from(">I", buf, mp + 4)[0]
            )
    if duration == 0:
        raise CorruptMp4Error("süre okunamadı")
    seconds = duration / timescale

    for typ, ts, te in _children(buf, 0, end):
        if typ != b"trak":
            continue
        hdlr = _find(buf, ts, te, b"mdia", b"hdlr")
        if hdlr is None or buf[hdlr[0] + 8 : hdlr[0] + 12] != b"vide":
            continue
        tkhd = _find(buf, ts, te, b"tkhd")
        stsd = _find(buf, ts, te, b"mdia", b"minf", b"stbl", b"stsd")
        if tkhd is None or stsd is None:
            raise CorruptMp4Error("video izi eksik")
        tp = tkhd[0]
        m_off, wh_off = (tp + 52, tp + 88) if buf[tp] == 1 else (tp + 40, tp + 76)
        a, b = struct.unpack_from(">ii", buf, m_off)
        w16, h16 = struct.unpack_from(">II", buf, wh_off)
        width, height = w16 >> 16, h16 >> 16
        rotation = round(math.degrees(math.atan2(b, a))) % 360 if (a or b) else 0
        if rotation in (90, 270):
            width, height = height, width
        fourcc = buf[stsd[0] + 12 : stsd[0] + 16]
        codec = "h264" if fourcc in H264_CODECS else fourcc.decode("latin-1").strip()
        if width <= 0 or height <= 0:
            raise CorruptMp4Error("çözünürlük okunamadı")
        return VideoInfo(seconds, width, height, codec, rotation)
    raise CorruptMp4Error("video izi yok")
