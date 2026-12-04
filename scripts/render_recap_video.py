#!/usr/bin/env python3
"""
Auto-Editor & Renderer Video Alur Cerita Film — Vigor Film (1080p Full HD, 30fps).

Fitur:
- Memotong klip dinamis 3–4 detik per scene dan menyinkronkan durasi total tiap segmen
  secara otomatis terhadap durasi aktual Voice-Over di vo_manifest.csv.
- Variasi efek visual otomatis/per-klip:
  - zoom_in  : Ken Burns smooth zoom-in (1.02x -> 1.12x)
  - zoom_out : Ken Burns smooth zoom-out (1.12x -> 1.02x)
  - slowmo   : Slow-motion halus 0.75x (cocok untuk aksi, klimaks, plot twist)
  - speedup  : Speed-up ringan 1.15x (cocok untuk adegan transisi)
  - steady   : Framing bersih dengan crop aman 1.05x
  - auto     : Rotasi otomatis bervariasi agar tidak monoton
- Selective horizontal flip (mirror) per klip ("flip": true) khusus adegan tanpa teks.
- Color grading sinematik tipis + vignette halus + watermark "VIGOR FILM" di pojok layar.
- Transisi hard cut cepat antar klip dalam segmen + fade halus (0.35s) saat pindah babak.
- Menghasilkan video jadi utuh (VigorFilm_Final.mp4) sekaligus menyimpan klip terpisah
  (clips/ + clips_all.zip), thumbnails/, dan clips_manifest.csv untuk fleksibilitas editing.
"""

from __future__ import annotations

import argparse
import concurrent.futures
import csv
import json
import os
import random
import re
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path
from typing import Any


AUTO_EFFECT_CYCLE = ("zoom_in", "steady", "zoom_out", "speedup", "zoom_in", "steady")
FONT_CANDIDATES = (
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf",
)


def run_cmd(cmd: list[str], check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        check=check,
    )


def parse_ts(ts_str: str) -> float:
    ts_str = str(ts_str).strip().replace(",", ".")
    parts = ts_str.split(":")
    if len(parts) == 3:
        h, m, s = parts
        return int(h) * 3600 + int(m) * 60 + float(s)
    if len(parts) == 2:
        m, s = parts
        return int(m) * 60 + float(s)
    return float(ts_str)


def format_ts(seconds: float) -> str:
    sec = max(0, int(round(seconds)))
    h = sec // 3600
    m = (sec % 3600) // 60
    s = sec % 60
    return f"{h:02d}:{m:02d}:{s:02d}"


def sanitize_filename(name: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9_\-]+", "_", name.strip())
    return cleaned.strip("_") or "clip"


def get_duration(media_path: Path) -> float:
    res = run_cmd(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(media_path),
        ],
        check=False,
    )
    try:
        return float((res.stdout or "").strip())
    except ValueError:
        return 0.0


def find_font() -> str | None:
    for p in FONT_CANDIDATES:
        if os.path.exists(p):
            return p
    return None


def escape_drawtext(text: str) -> str:
    return text.replace("\\", "\\\\").replace(":", "\\:").replace("'", "\\'")


def extract_thumbnail(
    video_path: Path,
    timestamp: float,
    out_path: Path,
    crop_bottom: float = 0.0,
    width: int = 1920,
    height: int = 1080,
) -> bool:
    cmd = [
        "ffmpeg",
        "-y",
        "-v",
        "error",
        "-ss",
        f"{timestamp:.2f}",
        "-i",
        str(video_path),
    ]
    vf_parts: list[str] = []
    if 0.0 < crop_bottom < 0.45:
        keep_h = round(1.0 - crop_bottom, 4)
        vf_parts.append(f"crop=iw:trunc(ih*{keep_h}/2)*2:0:0")
    vf_parts.append(
        f"scale={width}:{height}:force_original_aspect_ratio=increase,crop={width}:{height}"
    )
    cmd.extend(["-vf", ",".join(vf_parts), "-frames:v", "1", "-q:v", "2", str(out_path)])
    res = run_cmd(cmd, check=False)
    return res.returncode == 0 and out_path.exists()


def load_vo_segment_durations(manifest_csv: Path | None, pause_sec: float) -> dict[str, float]:
    if manifest_csv is None or not manifest_csv.exists():
        return {}
    durations: dict[str, float] = {}
    with manifest_csv.open("r", encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    for i, row in enumerate(rows):
        seg_id = (row.get("id") or "").strip()
        if not seg_id:
            continue
        # Prioritaskan slot_duration_sec (sudah termasuk jeda adaptif per segmen dari generate_vo.py)
        slot_val = (row.get("slot_duration_sec") or "").strip()
        if slot_val:
            durations[seg_id] = round(float(slot_val), 3)
            continue
        dur = float(row.get("duration_sec") or 0.0)
        if i < len(rows) - 1:
            dur += pause_sec
        durations[seg_id] = round(dur, 3)
    return durations


def parse_blur_box(blur_mode: str) -> tuple[float, float, float, float] | None:
    b = blur_mode.strip().lower()
    if b == "center":
        return (0.225, 0.225, 0.55, 0.55)
    if b.startswith("box:"):
        try:
            parts = [float(p.strip()) for p in b[4:].split(",")]
            if len(parts) == 4:
                x, y, w, h = parts
                x = max(0.0, min(0.95, x))
                y = max(0.0, min(0.95, y))
                w = max(0.05, min(1.0 - x, w))
                h = max(0.05, min(1.0 - y, h))
                return (x, y, w, h)
        except ValueError:
            return None
    return None


def render_single_clip(
    video_path: Path,
    video_duration: float,
    start_sec: float,
    target_dur: float,
    out_path: Path,
    width: int,
    height: int,
    fps: int,
    effect: str,
    flip: bool,
    blur: str,
    color_grade: bool,
    watermark: str,
    font_path: str | None,
    fade_in: float = 0.0,
    fade_out: float = 0.0,
    crop_bottom: float = 0.0,
    preset: str = "superfast",
    resume: bool = False,
    character_label: str = "",
    character_role: str = "",
    audio_subtitle: str = "",
    keep_audio: bool = False,
    ambient_sfx_db: float | None = None,
    include_audio_stream: bool = False,
) -> bool:
    if resume and out_path.exists() and out_path.stat().st_size > 30000:
        if get_duration(out_path) > 0.5:
            return True

    # Hitung berapa detik footage sumber yang dibutuhkan sesuai efek kecepatan
    if effect == "slowmo" and not keep_audio:
        speed_factor = 0.75  # 0.75x speed -> butuh 0.75 * target_dur sumber
        src_needed = target_dur * speed_factor
    elif effect == "speedup" and not keep_audio:
        speed_factor = 1.15  # 1.15x speed -> butuh 1.15 * target_dur sumber
        src_needed = target_dur * speed_factor
    else:
        speed_factor = 1.0
        src_needed = target_dur

    # Pastikan tidak melewati akhir film
    if start_sec + src_needed > video_duration - 0.1:
        start_sec = max(0.0, video_duration - src_needed - 0.1)
    src_needed = max(0.4, min(src_needed, video_duration - start_sec))

    n_frames = max(1, int(round(target_dur * fps)))
    blur_mode = (blur or "none").strip().lower()
    region_box = parse_blur_box(blur_mode)

    pre_blur_vf: list[str] = []
    # 0. Opsional potong bagian bawah frame untuk menghilangkan hardsub / iklan teks bawaan
    if crop_bottom > 0.01:
        keep_ratio = max(0.70, min(0.98, 1.0 - crop_bottom))
        pre_blur_vf.append(f"crop=iw:trunc(ih*{keep_ratio:.4f}/2)*2:0:0")
    # 1. Normalisasi penuh 16:9 tanpa black bars + 30fps konsisten
    pre_blur_vf.append(f"scale={width}:{height}:force_original_aspect_ratio=increase,crop={width}:{height}")

    if flip:
        pre_blur_vf.append("hflip")

    # 2. Terapkan efek gerak / kecepatan (klip dialog asli pakai speed 1.0x agar suara sinkron bibir)
    eff_actual = "steady" if (keep_audio and effect in ("slowmo", "speedup")) else effect
    if eff_actual == "slowmo":
        pre_blur_vf.append(f"setpts={1.0 / speed_factor:.4f}*PTS")
        pre_blur_vf.append(f"fps={fps}")
        pre_blur_vf.append(f"scale=iw*1.04:ih*1.04,crop={width}:{height}")
    elif eff_actual == "speedup":
        pre_blur_vf.append(f"setpts={1.0 / speed_factor:.4f}*PTS")
        pre_blur_vf.append(f"fps={fps}")
        pre_blur_vf.append(f"scale=iw*1.04:ih*1.04,crop={width}:{height}")
    elif eff_actual == "zoom_in":
        pre_blur_vf.append(f"fps={fps}")
        step = 0.10 / max(1, n_frames)
        pre_blur_vf.append(
            f"zoompan=z='min(1.02+{step:.6f}*on,1.12)':d=1:"
            f"x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s={width}x{height}:fps={fps}"
        )
    elif eff_actual == "zoom_out":
        pre_blur_vf.append(f"fps={fps}")
        step = 0.10 / max(1, n_frames)
        pre_blur_vf.append(
            f"zoompan=z='max(1.12-{step:.6f}*on,1.02)':d=1:"
            f"x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s={width}x{height}:fps={fps}"
        )
    else:  # steady
        pre_blur_vf.append(f"fps={fps}")
        pre_blur_vf.append(f"scale=iw*1.05:ih*1.05,crop={width}:{height}")

    # 3. Color grading sinematik halus + vignette tipis
    if color_grade:
        pre_blur_vf.append("eq=contrast=1.05:saturation=1.08:brightness=-0.01")
        pre_blur_vf.append("vignette=PI/6")

    # 4. Sensor YouTube-Safe (blur penuh atau gore hitam-putih + blur; region blur lewat filter_complex)
    if blur_mode == "full":
        pre_blur_vf.append("gblur=sigma=18")
    elif blur_mode in ("gore", "bw_blur", "blood"):
        pre_blur_vf.append("hue=s=0,gblur=sigma=10")

    # 5. Tahap pasca-blur: Watermark + Label Nama Karakter + Subtitle Dialog Asli + trim + fade
    post_blur_vf: list[str] = []
    if watermark and font_path:
        wm_esc = escape_drawtext(watermark)
        font_sz = max(18, int(round(height * 0.025)))
        margin_x = int(round(width * 0.02))
        margin_y = int(round(height * 0.03))
        post_blur_vf.append(
            f"drawtext=fontfile={font_path}:text='{wm_esc}':"
            f"fontcolor=white@0.42:fontsize={font_sz}:"
            f"x=w-tw-{margin_x}:y={margin_y}:"
            f"shadowcolor=black@0.45:shadowx=2:shadowy=2"
        )

    # Label nama karakter (lower-third modern di pojok kiri bawah saat pengenalan tokoh)
    if character_label and font_path:
        lbl_esc = escape_drawtext(character_label.strip())
        role_esc = escape_drawtext(character_role.strip()) if character_role else ""
        t_start = 0.18
        t_end = max(t_start + 0.4, target_dur - 0.18)
        en_expr = f"between(t\\,{t_start:.2f}\\,{t_end:.2f})"
        name_sz = max(24, int(round(height * 0.034)))
        role_sz = max(17, int(round(height * 0.022)))
        est_chars = max(len(character_label.strip()), int(len(character_role.strip()) * 0.72))
        box_w = min(int(width * 0.62), max(int(width * 0.20), int(est_chars * name_sz * 0.68) + 64))
        box_h = int(round(height * (0.105 if role_esc else 0.068)))
        bx = int(round(width * 0.032))
        by = int(round(height * 0.81))
        bar_w = max(6, int(round(width * 0.005)))
        post_blur_vf.append(
            f"drawbox=x={bx}:y={by}:w={box_w}:h={box_h}:color=black@0.68:t=fill:enable='{en_expr}'"
        )
        post_blur_vf.append(
            f"drawbox=x={bx}:y={by}:w={bar_w}:h={box_h}:color=0xF5B700@0.95:t=fill:enable='{en_expr}'"
        )
        tx = bx + bar_w + 18
        ty_name = by + int(round(height * 0.014))
        post_blur_vf.append(
            f"drawtext=fontfile={font_path}:text='{lbl_esc}':"
            f"fontcolor=white:fontsize={name_sz}:x={tx}:y={ty_name}:"
            f"shadowcolor=black@0.6:shadowx=2:shadowy=2:enable='{en_expr}'"
        )
        if role_esc:
            ty_role = ty_name + name_sz + int(round(height * 0.008))
            post_blur_vf.append(
                f"drawtext=fontfile={font_path}:text='{role_esc}':"
                f"fontcolor=0xFCD34D:fontsize={role_sz}:x={tx}:y={ty_role}:"
                f"shadowcolor=black@0.6:shadowx=1:shadowy=1:enable='{en_expr}'"
            )

    # Subtitle bersih di bagian bawah khusus untuk klip dialog asli film (keep_audio=True)
    if audio_subtitle and font_path:
        sub_esc = escape_drawtext(audio_subtitle.strip())
        sub_sz = max(24, int(round(height * 0.034)))
        sub_y = int(round(height * 0.875))
        post_blur_vf.append(
            f"drawtext=fontfile={font_path}:text='{sub_esc}':"
            f"fontcolor=white:fontsize={sub_sz}:x=(w-tw)/2:y={sub_y}:"
            f"box=1:boxcolor=black@0.65:boxborderw=10:"
            f"shadowcolor=black@0.8:shadowx=2:shadowy=2"
        )

    post_blur_vf.append(f"trim=duration={target_dur:.3f},setpts=PTS-STARTPTS")
    if fade_in > 0.05:
        post_blur_vf.append(f"fade=t=in:st=0:d={fade_in:.2f}")
    if fade_out > 0.05 and target_dur > fade_out + 0.1:
        st_out = max(0.0, target_dur - fade_out)
        post_blur_vf.append(f"fade=t=out:st={st_out:.2f}:d={fade_out:.2f}")

    tmp_path = out_path.with_name(f".{out_path.stem}.part.mp4")
    cmd = [
        "ffmpeg",
        "-y",
        "-v",
        "error",
        "-ss",
        f"{start_sec:.3f}",
        "-t",
        f"{src_needed + 0.35:.3f}",
        "-i",
        str(video_path),
    ]

    # Tambah input anullsrc jika kita perlu track audio seragam tapi klip ini senyap
    need_silent_audio = include_audio_stream and not keep_audio and (ambient_sfx_db is None)
    if need_silent_audio:
        cmd.extend(["-f", "lavfi", "-t", f"{target_dur:.3f}", "-i", "anullsrc=r=48000:cl=stereo"])

    fc_parts: list[str] = []
    if region_box is not None:
        rx, ry, rw, rh = region_box
        cw = max(16, int(round(width * rw / 2)) * 2)
        ch = max(16, int(round(height * rh / 2)) * 2)
        cx = max(0, min(width - cw, int(round(width * rx / 2)) * 2))
        cy = max(0, min(height - ch, int(round(height * ry / 2)) * 2))
        fc_parts.append(
            f"[0:v]{','.join(pre_blur_vf)},split[bg][fg];"
            f"[fg]crop={cw}:{ch}:{cx}:{cy},boxblur=22:3[bl];"
            f"[bg][bl]overlay={cx}:{cy},{','.join(post_blur_vf)}[vout]"
        )
    else:
        fc_parts.append(f"[0:v]{','.join(pre_blur_vf + post_blur_vf)}[vout]")

    audio_map_args: list[str] = []
    if include_audio_stream:
        if keep_audio:
            fade_out_st = max(0.0, target_dur - 0.14)
            fc_parts.append(
                f"[0:a]aformat=sample_rates=48000:channel_layouts=stereo,"
                f"highpass=f=70,atrim=0:{target_dur:.3f},asetpts=PTS-STARTPTS,"
                f"afade=t=in:st=0:d=0.10,afade=t=out:st={fade_out_st:.3f}:d=0.14,"
                f"loudnorm=I=-15:TP=-1.5:LRA=11[aout]"
            )
            audio_map_args = ["-map", "[aout]", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2"]
        elif ambient_sfx_db is not None:
            fade_out_st = max(0.0, target_dur - 0.18)
            fc_parts.append(
                f"[0:a]aformat=sample_rates=48000:channel_layouts=stereo,"
                f"volume={ambient_sfx_db:.1f}dB,atrim=0:{target_dur:.3f},asetpts=PTS-STARTPTS,"
                f"afade=t=in:st=0:d=0.15,afade=t=out:st={fade_out_st:.3f}:d=0.18[aout]"
            )
            audio_map_args = ["-map", "[aout]", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2"]
        else:
            audio_map_args = ["-map", "1:a:0", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2"]
    else:
        audio_map_args = ["-an"]

    cmd.extend(["-filter_complex", ";".join(fc_parts), "-map", "[vout]"])
    cmd.extend(audio_map_args)
    cmd.extend(
        [
            "-t",
            f"{target_dur:.3f}",
            "-c:v",
            "libx264",
            "-preset",
            preset,
            "-crf",
            "20",
            "-pix_fmt",
            "yuv420p",
            "-r",
            str(fps),
            "-video_track_timescale",
            "30000",
            "-map_metadata",
            "-1",
            "-movflags",
            "+faststart",
            str(tmp_path),
        ]
    )
    res = run_cmd(cmd, check=False)
    if res.returncode != 0 or not tmp_path.exists() or tmp_path.stat().st_size == 0:
        tmp_path.unlink(missing_ok=True)
        print(f"[ERROR] Gagal render klip {out_path.name}: {res.stderr.strip()}", file=sys.stderr)
        return False
    tmp_path.replace(out_path)
    return out_path.exists() and out_path.stat().st_size > 0


def smart_shuffle_segment(
    group: list[dict[str, Any]],
    rng: random.Random,
    window: int = 5,
    allow_callback: bool = True,
) -> list[dict[str, Any]]:
    """
    Acak ringan urutan klip DI DALAM segmen yang sama (misal A,B,C,D,E,F -> A,D,B,F,C,E)
    agar visual lebih dinamis & tidak linier, sambil tetap menjaga:
    - Klip pembuka segmen (index 0) dan klip dengan "pin": true tidak berpindah posisi.
    - Pengacakan dalam jendela lokal (window 4-6 klip) sehingga visual tetap nyambung dengan narasi.
    - Tidak ada 3 klip berturut-turut yang urut linier (i, i+1, i+2).
    - Opsional sisipkan 1 reaction/callback beat (contoh: A, F, H, B, H) di segmen >= 5 klip.
    """
    n = len(group)
    if n < 4:
        return list(group)

    pinned_indices = {0}
    for i, item in enumerate(group):
        if bool(item.get("pin", False)):
            pinned_indices.add(i)

    result = list(group)
    # Kumpulkan indeks yang boleh diacak, lalu acak per jendela lokal
    mutable_idx = [i for i in range(n) if i not in pinned_indices]
    win = max(3, window)

    for start in range(0, len(mutable_idx), win):
        slot_indices = mutable_idx[start : start + win]
        if len(slot_indices) < 2:
            continue
        items = [result[i] for i in slot_indices]
        best = list(items)
        for _ in range(12):
            cand = list(items)
            rng.shuffle(cand)
            # Hindari urutan identik dengan asli & hindari 3 urutan linier berturut-turut
            orders = [c["_source_order"] for c in cand]
            orig_orders = [c["_source_order"] for c in items]
            has_triple_linear = any(
                orders[k] + 1 == orders[k + 1] and orders[k + 1] + 1 == orders[k + 2]
                for k in range(len(orders) - 2)
            )
            if orders != orig_orders and not has_triple_linear:
                best = cand
                break
            if orders != orig_orders:
                best = cand
        for pos, item in zip(slot_indices, best):
            result[pos] = item

    # Opsional sisipkan 1 visual callback/reaction beat (misal A, F, H, B, H) pada segmen >= 5 klip
    if allow_callback and len(result) >= 5:
        # Pilih 1 klip dari paruh awal/tengah yang bukan pinned dan bukan klip terakhir
        pool_idx = list(range(1, len(result) - 2))
        if pool_idx:
            src_idx = rng.choice(pool_idx)
            cb_src = dict(result[src_idx])
            cb_src["_is_callback"] = True
            cb_src["id"] = f"{cb_src.get('id', 'clip')}_cb"
            # Beri efek berbeda & durasi sedikit lebih punchy pada callback beat
            cb_src["_target_dur"] = round(max(2.2, min(3.2, cb_src["_target_dur"] * 0.8)), 3)
            cb_src["effect"] = "zoom_in" if str(cb_src.get("effect", "")).lower() != "zoom_in" else "slowmo"
            # Sisipkan minimal 2 posisi setelah posisi aslinya (tidak pernah bersebelahan langsung)
            insert_pos = min(len(result), max(src_idx + 2, len(result) - 1))
            result.insert(insert_pos, cb_src)

    return result


def accent_shuffle_segment(
    group: list[dict[str, Any]],
    rng: random.Random,
    allow_callback: bool = True,
) -> list[dict[str, Any]]:
    """
    Mode acak aksen tambahan (DEFAULT v2):
    - Seluruh klip cerita utama TETAP 100% KRONOLOGIS & SINKRON PERSIS dengan narasi (tidak pernah lompat lintas adegan!).
    - Pengacakan hanya sebagai aksen visual tambahan ringan: pada segmen panjang (>= 7 klip),
      sisipkan maksimal 1 reaction/callback beat pendek (2.2–2.8s) dari klip aman non-dialog
      di paruh yang sama agar dinamis tanpa merusak alur cerita.
    """
    result = list(group)
    if not allow_callback or len(result) < 7:
        return result

    pool_idx = [
        i
        for i in range(1, len(result) - 3)
        if not bool(result[i].get("keep_audio", False))
        and not bool(result[i].get("character_label", ""))
        and not bool(result[i].get("pin", False))
    ]
    if not pool_idx:
        return result

    src_idx = rng.choice(pool_idx)
    cb_src = dict(result[src_idx])
    cb_src["_is_callback"] = True
    cb_src["id"] = f"{cb_src.get('id', 'clip')}_accent"
    cb_src["character_label"] = ""
    cb_src["character_role"] = ""
    cb_src["keep_audio"] = False
    cb_src["audio_subtitle"] = ""
    cb_src["_target_dur"] = round(max(2.0, min(2.8, cb_src["_target_dur"] * 0.72)), 3)
    cb_src["effect"] = "zoom_in" if str(cb_src.get("effect", "")).lower() != "zoom_in" else "slowmo"
    insert_pos = min(len(result) - 1, src_idx + 3)
    result.insert(insert_pos, cb_src)
    return result


def sync_clip_durations(
    clips: list[dict[str, Any]],
    seg_durations: dict[str, float],
    audio_total_sec: float | None,
    shuffle_mode: str = "accent",
    shuffle_window: int = 5,
    allow_callback: bool = True,
    max_clip_sec: float = 5.0,
    seed: int = 42,
) -> list[dict[str, Any]]:
    """Sinkronkan durasi tiap klip terhadap VO dengan batas tegas maksimal 5.0 detik/klip & urutan sesuai alur narasi."""
    max_dur = max(2.5, min(6.0, float(max_clip_sec)))
    prepared: list[dict[str, Any]] = []
    for idx, item in enumerate(clips):
        start_s = parse_ts(item["start"])
        end_s = parse_ts(item["end"])
        raw_dur = max(1.6, min(max_dur, round(end_s - start_s, 3)))
        seg_id = (item.get("segment_id") or "").strip()
        if not seg_id:
            m = re.match(r"^(\d+_[a-zA-Z0-9]+)_\d+$", str(item.get("id", "")))
            seg_id = m.group(1) if m else str(item.get("segment") or "default")
        prepared.append(
            {
                **item,
                "_source_order": idx + 1,
                "_is_callback": False,
                "_seg_id": seg_id,
                "_start_sec": start_s,
                "_target_dur": raw_dur,
            }
        )

    # Kelompokkan klip per segmen sesuai urutan kemunculan
    seg_order: list[str] = []
    seg_map: dict[str, list[dict[str, Any]]] = {}
    for c in prepared:
        sid = c["_seg_id"]
        if sid not in seg_map:
            seg_order.append(sid)
            seg_map[sid] = []
        seg_map[sid].append(c)

    # Mode pengacakan: default 'accent' menjaga 100% urutan kronologis narasi
    rng = random.Random(seed if seed != 0 else None)
    if shuffle_mode == "accent":
        for sid in seg_order:
            seg_map[sid] = accent_shuffle_segment(
                seg_map[sid],
                rng=rng,
                allow_callback=allow_callback,
            )
    elif shuffle_mode == "smart":
        for sid in seg_order:
            seg_map[sid] = smart_shuffle_segment(
                seg_map[sid],
                rng=rng,
                window=shuffle_window,
                allow_callback=allow_callback,
            )

    # Jika ada vo_manifest.csv, pastikan tiap segmen cukup klip agar TIDAK ADA klip > max_dur (5.0s)
    matched_any_seg = False
    for sid in seg_order:
        if sid in seg_durations and seg_durations[sid] > 0.5:
            matched_any_seg = True
            target_seg_dur = seg_durations[sid]
            group = seg_map[sid]

            # Jika total kapasitas (len * max_dur) kurang dari durasi VO segmen, sisipkan klip aksen pendek
            pad_idx = 0
            while len(group) * max_dur < target_seg_dur - 0.15 and pad_idx < 20:
                src = group[pad_idx % len(group)]
                extra = dict(src)
                extra["_is_callback"] = True
                extra["id"] = f"{src.get('id', 'clip')}_pad{pad_idx + 1}"
                extra["character_label"] = ""
                extra["character_role"] = ""
                extra["keep_audio"] = False
                extra["audio_subtitle"] = ""
                extra["_start_sec"] = src["_start_sec"] + 1.2
                extra["_target_dur"] = 3.2
                extra["effect"] = "zoom_in" if str(src.get("effect", "")).lower() != "zoom_in" else "zoom_out"
                # Sisipkan tepat setelah klip sumber agar visual tetap di adegan yang sama
                ins_at = min(len(group), (pad_idx % len(group)) + 1)
                group.insert(ins_at, extra)
                pad_idx += 1

            # Klip keep_audio (dialog asli film) dipertahankan durasinya sebisa mungkin
            fixed_dur = sum(c["_target_dur"] for c in group if bool(c.get("keep_audio", False)))
            flex_group = [c for c in group if not bool(c.get("keep_audio", False))]
            rem_target = max(1.0, target_seg_dur - fixed_dur)
            cur_flex = sum(c["_target_dur"] for c in flex_group)
            if flex_group and cur_flex > 0:
                ratio = rem_target / cur_flex
                for c in flex_group:
                    c["_target_dur"] = round(max(1.8, min(max_dur, c["_target_dur"] * ratio)), 3)
                # Distribusikan sisa selisih kecil ke klip fleksibel tanpa melampaui max_dur
                diff = round(target_seg_dur - sum(c["_target_dur"] for c in group), 3)
                for c in reversed(flex_group):
                    if abs(diff) <= 0.04:
                        break
                    room = (max_dur - c["_target_dur"]) if diff > 0 else (c["_target_dur"] - 1.6)
                    if room > 0.02:
                        delta = min(room, abs(diff)) * (1 if diff > 0 else -1)
                        c["_target_dur"] = round(c["_target_dur"] + delta, 3)
                        diff = round(diff - delta, 3)

    # Susun ulang daftar datar setelah sinkronisasi per segmen
    ordered_clips: list[dict[str, Any]] = []
    for sid in seg_order:
        ordered_clips.extend(seg_map[sid])

    # Fallback: jika vo_manifest.csv tidak cocok per segmen tapi ada audio final, skalakan global
    if not matched_any_seg and audio_total_sec and audio_total_sec > 1.0 and ordered_clips:
        cur_total = sum(c["_target_dur"] for c in ordered_clips)
        if cur_total > 0:
            ratio = audio_total_sec / cur_total
            for c in ordered_clips:
                c["_target_dur"] = round(max(1.8, min(max_dur, c["_target_dur"] * ratio)), 3)

    # Tandai batas segmen untuk transisi fade antar babak
    for s_idx, sid in enumerate(seg_order):
        group = seg_map[sid]
        group[0]["_fade_in"] = 0.25 if s_idx > 0 else 0.35
        group[-1]["_fade_out"] = 0.25 if s_idx < len(seg_order) - 1 else 0.6

    return ordered_clips


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Auto-edit & render video final Vigor Film v2 (1080p 30fps, maks 5s/klip sinkron narasi, label nama karakter, sisipan dialog asli film, blur YouTube-safe, watermark)."
    )
    parser.add_argument("--video", required=True, help="Path file video film sumber.")
    parser.add_argument("--plan", required=True, help="Path file clips_plan.json.")
    parser.add_argument("--out", required=True, help="Folder output untuk menyimpan video final, klip, dan thumbnail.")
    parser.add_argument("--audio", default=None, help="Path audio final (voice_over_with_bgm.mp3 atau voice_over_full.mp3).")
    parser.add_argument("--vo-manifest", default=None, help="Path vo_manifest.csv untuk sinkronisasi otomatis per segmen.")
    parser.add_argument("--pause-ms", type=int, default=260, help="Jeda antar segmen VO dalam ms (fallback jika slot_duration_sec tidak ada). Default: 260.")
    parser.add_argument("--max-clip-sec", type=float, default=5.0, help="Durasi maksimal per klip dalam detik. Default: 5.0.")
    parser.add_argument("--width", type=int, default=1920, help="Lebar output (px). Default: 1920.")
    parser.add_argument("--height", type=int, default=1080, help="Tinggi output (px). Default: 1080.")
    parser.add_argument("--fps", type=int, default=30, help="Framerate output. Default: 30.")
    parser.add_argument("--watermark", default="VIGOR FILM", help='Teks watermark tipis di pojok kanan atas ("" untuk nonaktif). Default: "VIGOR FILM".')
    parser.add_argument("--no-grade", action="store_true", help="Nonaktifkan color grading sinematik & vignette.")
    parser.add_argument(
        "--shuffle-mode",
        choices=("accent", "none", "smart"),
        default="accent",
        help="Mode urutan klip: accent = kronologis sinkron narasi + aksen tambahan ringan (DEFAULT), none = 100%% kronologis murni, smart = acak jendela lokal.",
    )
    parser.add_argument(
        "--shuffle-window",
        type=int,
        default=5,
        help="Ukuran jendela lokal (hanya berlaku untuk --shuffle-mode smart). Default: 5.",
    )
    parser.add_argument(
        "--no-callback",
        action="store_true",
        help="Nonaktifkan sisipan reaction/callback accent beat pada segmen panjang.",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=42,
        help="Seed pengacakan agar hasil reproducible (0 untuk acak penuh setiap run). Default: 42.",
    )
    parser.add_argument(
        "--crop-bottom",
        type=float,
        default=0.0,
        help="Potong rasio tinggi bagian bawah frame (misal 0.14) untuk menghapus hardsub / teks iklan bawaan sebelum scale 16:9.",
    )
    parser.add_argument("--final-name", default="VigorFilm_Final.mp4", help="Nama file video final. Default: VigorFilm_Final.mp4.")
    parser.add_argument("--preset", default="superfast", help="Preset x264 FFmpeg (ultrafast/superfast/veryfast). Default: superfast.")
    parser.add_argument("--resume", action="store_true", help="Lewati klip dan thumbnail yang sudah valid ter-render sebelumnya.")
    parser.add_argument("--workers", type=int, default=2, help="Jumlah worker paralel FFmpeg (default: 2 agar stabil di 1080p).")
    args = parser.parse_args()

    for tool in ("ffmpeg", "ffprobe"):
        if shutil.which(tool) is None:
            print(f"[ERROR] '{tool}' tidak ditemukan di PATH.", file=sys.stderr)
            return 1

    video_path = Path(args.video).expanduser().resolve()
    plan_path = Path(args.plan).expanduser().resolve()
    out_dir = Path(args.out).expanduser().resolve()
    audio_path = Path(args.audio).expanduser().resolve() if args.audio else None
    manifest_in = Path(args.vo_manifest).expanduser().resolve() if args.vo_manifest else None

    if not video_path.exists():
        print(f"[ERROR] Video tidak ditemukan: {video_path}", file=sys.stderr)
        return 1
    if not plan_path.exists():
        print(f"[ERROR] clips_plan.json tidak ditemukan: {plan_path}", file=sys.stderr)
        return 1
    if audio_path and not audio_path.exists():
        print(f"[ERROR] Audio tidak ditemukan: {audio_path}", file=sys.stderr)
        return 1

    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    video_duration = get_duration(video_path)
    audio_duration = get_duration(audio_path) if audio_path else None
    seg_durations = load_vo_segment_durations(manifest_in, pause_sec=args.pause_ms / 1000.0)
    font_path = find_font()

    clips_dir = out_dir / "clips"
    thumbs_dir = out_dir / "thumbnails"
    clips_dir.mkdir(parents=True, exist_ok=True)
    thumbs_dir.mkdir(parents=True, exist_ok=True)

    # 1. Ekstrak kandidat thumbnail beresolusi penuh
    thumbs_created: list[str] = []
    for idx, tf in enumerate(plan.get("thumbnail_frames", []), start=1):
        ts = min(max(0.0, parse_ts(tf.get("timestamp", "00:00:00"))), max(0.0, video_duration - 0.5))
        fname = tf.get("filename") or f"thumb_{idx:02d}.jpg"
        out_thumb = thumbs_dir / Path(fname).name
        if args.resume and out_thumb.exists() and out_thumb.stat().st_size > 10000:
            thumbs_created.append(out_thumb.name)
            continue
        if extract_thumbnail(
            video_path,
            ts,
            out_thumb,
            crop_bottom=args.crop_bottom,
            width=args.width,
            height=args.height,
        ):
            thumbs_created.append(out_thumb.name)

    # 2. Siapkan & sinkronkan rencana durasi tiap klip terhadap VO (maks 5.0s, kronologis presisi)
    raw_clips = plan.get("clips") or []
    synced_clips = sync_clip_durations(
        raw_clips,
        seg_durations,
        audio_duration,
        shuffle_mode=args.shuffle_mode,
        shuffle_window=args.shuffle_window,
        allow_callback=not args.no_callback,
        max_clip_sec=args.max_clip_sec,
        seed=args.seed,
    )

    # Cek apakah ada klip yang memakai suara asli film (dialog punch-in atau ambient SFX)
    has_any_movie_audio = any(
        bool(c.get("keep_audio", False)) or (c.get("ambient_sfx_db") is not None)
        for c in synced_clips
    )

    # 3. Render setiap klip dengan efek (paralel 2 worker agar cepat & aman memori)
    tasks: list[dict[str, Any]] = []
    for idx, c in enumerate(synced_clips):
        order_num = idx + 1
        clip_id = sanitize_filename(str(c.get("id") or f"clip_{order_num:03d}"))
        eff = str(c.get("effect") or "auto").strip().lower()
        if eff == "auto" or eff not in ("zoom_in", "zoom_out", "slowmo", "speedup", "steady"):
            eff = AUTO_EFFECT_CYCLE[idx % len(AUTO_EFFECT_CYCLE)]
        flip = bool(c.get("flip", False))
        raw_blur = c.get("blur")
        if raw_blur is True:
            blur_val = "full"
        elif raw_blur is False or raw_blur is None:
            blur_val = "none"
        else:
            blur_val = str(raw_blur).strip().lower() or "none"
        char_label = str(c.get("character_label") or c.get("label") or "").strip()
        char_role = str(c.get("character_role") or "").strip()
        aud_sub = str(c.get("audio_subtitle") or "").strip()
        keep_aud = bool(c.get("keep_audio", False))
        amb_db = float(c["ambient_sfx_db"]) if c.get("ambient_sfx_db") is not None else None
        out_clip = clips_dir / f"{order_num:03d}_{clip_id}.mp4"
        tasks.append(
            {
                "order": order_num,
                "source_order": c.get("_source_order", order_num),
                "is_callback": bool(c.get("_is_callback", False)),
                "clip_id": clip_id,
                "segment_id": c["_seg_id"],
                "segment": c.get("segment", c["_seg_id"]),
                "start_sec": c["_start_sec"],
                "target_dur": c["_target_dur"],
                "effect": eff,
                "flip": flip,
                "blur": blur_val,
                "character_label": char_label,
                "character_role": char_role,
                "audio_subtitle": aud_sub,
                "keep_audio": keep_aud,
                "ambient_sfx_db": amb_db,
                "fade_in": c.get("_fade_in", 0.0),
                "fade_out": c.get("_fade_out", 0.0),
                "description": c.get("description", ""),
                "vo_cue": c.get("vo_cue", ""),
                "out_path": out_clip,
            }
        )

    results_by_order: dict[int, tuple[dict[str, Any], bool]] = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, args.workers)) as pool:
        fut_map = {
            pool.submit(
                render_single_clip,
                video_path,
                video_duration,
                t["start_sec"],
                t["target_dur"],
                t["out_path"],
                args.width,
                args.height,
                args.fps,
                t["effect"],
                t["flip"],
                t["blur"],
                not args.no_grade,
                args.watermark,
                font_path,
                t["fade_in"],
                t["fade_out"],
                args.crop_bottom,
                args.preset,
                args.resume,
                t["character_label"],
                t["character_role"],
                t["audio_subtitle"],
                t["keep_audio"],
                t["ambient_sfx_db"],
                has_any_movie_audio,
            ): t
            for t in tasks
        }
        for fut in concurrent.futures.as_completed(fut_map):
            t = fut_map[fut]
            ok = fut.result()
            results_by_order[t["order"]] = (t, ok)

    created_clips: list[Path] = []
    manifest_rows: list[dict[str, Any]] = []
    skipped: list[str] = []
    blurred_count = 0
    callback_count = 0
    labeled_count = 0
    dialogue_clips_count = 0

    for order in sorted(results_by_order.keys()):
        t, ok = results_by_order[order]
        if ok:
            created_clips.append(t["out_path"])
            if t["blur"] != "none":
                blurred_count += 1
            if t["is_callback"]:
                callback_count += 1
            if t["character_label"]:
                labeled_count += 1
            if t["keep_audio"]:
                dialogue_clips_count += 1
            actual_dur = round(get_duration(t["out_path"]), 2)
            manifest_rows.append(
                {
                    "order": order,
                    "source_order": t["source_order"],
                    "is_callback": t["is_callback"],
                    "id": t["clip_id"],
                    "segment_id": t["segment_id"],
                    "segment": t["segment"],
                    "filename": t["out_path"].name,
                    "start": format_ts(t["start_sec"]),
                    "duration_sec": actual_dur,
                    "effect": t["effect"],
                    "flip": t["flip"],
                    "blur": t["blur"],
                    "character_label": t["character_label"],
                    "keep_audio": t["keep_audio"],
                    "description": t["description"],
                    "vo_cue": t["vo_cue"],
                }
            )
        else:
            skipped.append(t["clip_id"])

    # 4. Simpan clips_manifest.csv
    manifest_path = out_dir / "clips_manifest.csv"
    with manifest_path.open("w", encoding="utf-8", newline="") as f:
        fieldnames = [
            "order",
            "source_order",
            "is_callback",
            "id",
            "segment_id",
            "segment",
            "filename",
            "start",
            "duration_sec",
            "effect",
            "flip",
            "blur",
            "character_label",
            "keep_audio",
            "description",
            "vo_cue",
        ]
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(manifest_rows)

    # 5. Buat arsip clips_all.zip (agar mudah diunduh 1 klik untuk poles di CapCut)
    zip_name = None
    if created_clips:
        zip_path = out_dir / "clips_all.zip"
        with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_STORED) as zf:
            for cp in created_clips:
                zf.write(cp, arcname=f"clips/{cp.name}")
            zf.write(manifest_path, arcname="clips_manifest.csv")
        zip_name = zip_path.name

    # 6. Gabung semua klip + mux audio final -> VigorFilm_Final.mp4
    final_video_name = None
    final_duration_hms = "00:00:00"
    if created_clips:
        concat_txt = out_dir / "_concat_final.txt"
        with concat_txt.open("w", encoding="utf-8") as f:
            for cp in created_clips:
                safe_p = str(cp).replace("'", "'\\''")
                f.write(f"file '{safe_p}'\n")

        tmp_video_only = out_dir / "_tmp_video_concat.mp4"
        run_cmd(
            [
                "ffmpeg",
                "-y",
                "-v",
                "error",
                "-f",
                "concat",
                "-safe",
                "0",
                "-i",
                str(concat_txt),
                "-c",
                "copy",
                str(tmp_video_only),
            ]
        )
        concat_txt.unlink(missing_ok=True)

        final_path = out_dir / args.final_name
        if audio_path and has_any_movie_audio:
            # Mix audio VO+BGM dengan sisipan suara asli film (dialog/SFX): VO+BGM otomatis duck saat dialog asli masuk!
            fc_mix = (
                "[0:a]aformat=sample_rates=48000:channel_layouts=stereo,asplit=2[mov_main][mov_sc];"
                "[1:a]aformat=sample_rates=48000:channel_layouts=stereo[vo_bgm];"
                "[vo_bgm][mov_sc]sidechaincompress=threshold=0.03:ratio=5.0:attack=40:release=260:makeup=1[vo_ducked];"
                "[vo_ducked][mov_main]amix=inputs=2:duration=shortest:dropout_transition=1:normalize=0,"
                "loudnorm=I=-14:TP=-1.5:LRA=11[aout]"
            )
            run_cmd(
                [
                    "ffmpeg",
                    "-y",
                    "-v",
                    "error",
                    "-i",
                    str(tmp_video_only),
                    "-i",
                    str(audio_path),
                    "-filter_complex",
                    fc_mix,
                    "-map",
                    "0:v:0",
                    "-map",
                    "[aout]",
                    "-c:v",
                    "copy",
                    "-c:a",
                    "aac",
                    "-b:a",
                    "192k",
                    "-shortest",
                    "-movflags",
                    "+faststart",
                    "-map_metadata",
                    "-1",
                    str(final_path),
                ]
            )
            tmp_video_only.unlink(missing_ok=True)
        elif audio_path:
            # Gabungkan video visual + audio final (voice_over_with_bgm.mp3)
            run_cmd(
                [
                    "ffmpeg",
                    "-y",
                    "-v",
                    "error",
                    "-i",
                    str(tmp_video_only),
                    "-i",
                    str(audio_path),
                    "-map",
                    "0:v:0",
                    "-map",
                    "1:a:0",
                    "-c:v",
                    "copy",
                    "-c:a",
                    "aac",
                    "-b:a",
                    "192k",
                    "-shortest",
                    "-movflags",
                    "+faststart",
                    "-map_metadata",
                    "-1",
                    str(final_path),
                ]
            )
            tmp_video_only.unlink(missing_ok=True)
        else:
            shutil.move(str(tmp_video_only), str(final_path))

        if final_path.exists():
            final_video_name = final_path.name
            final_duration_hms = format_ts(get_duration(final_path))

    summary = {
        "final_video": final_video_name,
        "final_duration_hms": final_duration_hms,
        "resolution": f"{args.width}x{args.height}@{args.fps}fps",
        "watermark": args.watermark or None,
        "color_grade": not args.no_grade,
        "shuffle_mode": args.shuffle_mode,
        "max_clip_sec": args.max_clip_sec,
        "clips_rendered": len(created_clips),
        "callback_clips": callback_count,
        "blurred_clips": blurred_count,
        "character_label_clips": labeled_count,
        "dialogue_audio_clips": dialogue_clips_count,
        "clips_skipped": skipped,
        "thumbnails_created": thumbs_created,
        "manifest_csv": manifest_path.name,
        "zip_archive": zip_name,
        "audio_used": audio_path.name if audio_path else None,
    }
    (out_dir / "render_summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
