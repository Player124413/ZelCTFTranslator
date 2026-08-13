"""Best-effort extraction of images and audio from Clickteam EXE/CCN/MFA."""

from __future__ import annotations

import struct
import zlib
from pathlib import Path

PNG_SIG = b"\x89PNG\r\n\x1a\n"
JPEG_SIG = b"\xff\xd8\xff"
RIFF = b"RIFF"
OGG = b"OggS"
BMP = b"BM"


def _scan_pngs(data: bytes, out: Path) -> list[Path]:
    paths = []
    i = 0
    n = 0
    while True:
        i = data.find(PNG_SIG, i)
        if i < 0:
            break
        # find IEND
        end = data.find(b"IEND", i)
        if end < 0:
            break
        chunk = data[i : end + 8]
        if len(chunk) < 24:
            i += 8
            continue
        p = out / f"spr_{n:04d}.png"
        p.write_bytes(chunk)
        paths.append(p)
        n += 1
        i = end + 8
    return paths


def _scan_jpegs(data: bytes, out: Path, start_n: int) -> list[Path]:
    paths = []
    i = 0
    n = start_n
    while True:
        i = data.find(JPEG_SIG, i)
        if i < 0:
            break
        end = data.find(b"\xff\xd9", i + 2)
        if end < 0:
            break
        chunk = data[i : end + 2]
        if 400 < len(chunk) < 8_000_000:
            p = out / f"spr_{n:04d}.jpg"
            p.write_bytes(chunk)
            paths.append(p)
            n += 1
        i = end + 2
    return paths


def _scan_wav(data: bytes, out: Path) -> list[Path]:
    paths = []
    i = 0
    n = 0
    while True:
        i = data.find(RIFF, i)
        if i < 0:
            break
        if i + 12 > len(data) or data[i + 8 : i + 12] != b"WAVE":
            i += 4
            continue
        size = struct.unpack_from("<I", data, i + 4)[0] + 8
        if 64 < size < 40_000_000 and i + size <= len(data):
            p = out / f"snd_{n:04d}.wav"
            p.write_bytes(data[i : i + size])
            paths.append(p)
            n += 1
            i += size
        else:
            i += 4
    return paths


def _scan_ogg(data: bytes, out: Path, start_n: int) -> list[Path]:
    paths = []
    i = 0
    n = start_n
    while True:
        i = data.find(OGG, i)
        if i < 0:
            break
        # take until next OggS far away or 2MB cap
        nxt = data.find(OGG, i + 4)
        end = nxt if nxt > 0 and nxt - i < 8_000_000 else min(i + 2_000_000, len(data))
        chunk = data[i:end]
        if len(chunk) > 200:
            p = out / f"snd_{n:04d}.ogg"
            p.write_bytes(chunk)
            paths.append(p)
            n += 1
        i = end if nxt < 0 else nxt
    return paths


def extract_assets(src: Path, dest: Path) -> dict:
    dest.mkdir(parents=True, exist_ok=True)
    img_dir = dest / "images"
    snd_dir = dest / "sounds"
    img_dir.mkdir(exist_ok=True)
    snd_dir.mkdir(exist_ok=True)

    warnings = []
    data = src.read_bytes()
    size = len(data)

    # Detect container
    kind = "unknown"
    if data[:2] == b"MZ":
        kind = "exe"
    elif data[:4] in (b"PAME", b"PAMU", b"CCN "):
        kind = "ccn"
    elif src.suffix.lower() == ".mfa":
        kind = "mfa"
        warnings.append("MFA — исходник Fusion. Извлекаются встроенные бинарные ассеты.")
    elif src.suffix.lower() in (".ccn", ".dat", ".gam"):
        kind = "ccn"

    images = _scan_pngs(data, img_dir)
    if len(images) < 2:
        images += _scan_jpegs(data, img_dir, len(images))
    sounds = _scan_wav(data, snd_dir)
    sounds += _scan_ogg(data, snd_dir, len(sounds))

    # Sample zlib-looking headers (packed CCN). Full-byte scan is too slow on big EXEs.
    inflated = 0
    step = 16
    pos = 0
    while pos < size - 8 and inflated < 24:
        if data[pos] == 0x78 and data[pos + 1] in (0x01, 0x9C, 0xDA):
            try:
                dec = zlib.decompress(data[pos : pos + min(4_000_000, size - pos)])
                if len(dec) > 10_000:
                    images.extend(_scan_pngs(dec, img_dir))
                    inflated += 1
                    pos += 256
                    continue
            except Exception:
                pass
        pos += step

    if not images:
        warnings.append(
            "Спрайты в открытом PNG/JPEG не найдены. "
            "Сгенерирован валидный GMS2-проект с runtime Fusion — "
            "откройте игру в CTFAK/Nebula и прогоните плагин для полной графики, "
            "либо положите PNG в папку sprites после конвертации."
        )

    # Dedup tiny junk
    clean_images = []
    for p in images:
        if p.stat().st_size >= 80:
            clean_images.append(p)

    stats = {
        "source_bytes": size,
        "kind": kind,
        "images": len(clean_images),
        "sounds": len(sounds),
        "inflated_blocks": inflated,
    }

    # Default room size guess
    width, height = 800, 608
    return {
        "images": clean_images,
        "sounds": sounds,
        "warnings": warnings,
        "stats": stats,
        "width": width,
        "height": height,
        "kind": kind,
    }
