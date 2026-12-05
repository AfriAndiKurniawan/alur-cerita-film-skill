#!/usr/bin/env python3
"""
Auto-Editor & Renderer Video Alur Cerita Film v3.0 — Vigor Film (Clean Cinema 24fps ala Mr.Babao).

Standar Visual & Editing v3.0:
- Native Cinema 1920x1080 @ 24fps, 100% bersih tanpa zoompan palsu, tanpa vignette gelap,
  tanpa color grading buatan, dan tanpa fade-to-black di setiap pergantian bab.
- 100% Kronologis Runtut (--shuffle-mode none default) dengan durasi shot elastis mengikuti adegan
  (Scene-Flow Compression, bukan potongan kaku 5 detik & tanpa acak klip).
- Mendukung elemen struktural sinematik bawaan di clips_plan.json:
  - type="clip"        : Klip film kronologis bersih (support keep_audio Audio-Pivot, ambient_sfx_db,
                         subtitle dialog gaya Netflix tanpa kotak hitam, blur YouTube-safe, opsional character_label).
  - type="title_card"  : Layar hitam + Title Card bold uppercase putih (reveal halus, hold, fade-out) ala Mr.Babao.
  - type="black_pause" : Layar hitam dramatis (Cold Open beat 2.5s / Pre-Outro reflection beat 5.5s).
- Dual Watermark bersih (pojok kiri-atas & kanan-bawah) konsisten di seluruh video termasuk Title Card & jeda hitam.
- Sinkronisasi presisi terhadap timeline_manifest.json (dari generate_vo.py v3.0) atau vo_manifest.csv.
- Atomic write (.part.mp4) + --resume + clips_all.zip + 3 thumbnail Full HD bersih.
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
import tempfile
import zipfile
from pathlib import Path
from typing import Any


REGULAR_FONT_CANDIDATES = (
    "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/truetype/freefont/FreeSans.ttf",
)

BOLD_FONT_CANDIDATES = (
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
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


def parse_ts(ts_str: str | float | int) -> float:
    if isinstance(ts_str, (int, float)):
        return float(ts_str)
    s = str(ts_str).strip().replace(",", ".")
    parts = s.split(":")
    if len(parts) == 3:
        h, m, sec = parts
        return int(h) * 3600 + int(m) * 60 + float(sec)
    if len(parts) == 2:
        m, sec = parts
        return int(m) * 60 + float(sec)
    return float(s)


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


def find_font(bold: bool = False) -> str | None:
    cands = BOLD_FONT_CANDIDATES if bold else REGULAR_FONT_CANDIDATES
    for p in cands:
        if os.path.exists(p):
            return p
    fallback = REGULAR_FONT_CANDIDATES if bold else BOLD_FONT_CANDIDATES
    for p in fallback:
        if os.path.exists(p):
            return p
    return None


def escape_drawtext(text: str) -> str:
    return (
        text.replace("\\", "\\\\")
        .replace(":", "\\:")
        .replace("'", "\\'")
        .replace("%", "\\%")
    )


def build_watermark_filters(
    watermark: str,
    watermark_style: str,
    font_path: str | None,
    width: int,
    height: int,
) -> list[str]:
    if not watermark or not font_path or watermark_style == "none":
        return []
    wm_esc = escape_drawtext(watermark)
    font_sz = max(20, int(round(height * 0.029)))
    mx = int(round(width * 0.024))
    my = int(round(height * 0.052))
    common = (
        f"fontfile={font_path}:text='{wm_esc}':"
        f"fontcolor=white@0.86:fontsize={font_sz}:"
        f"shadowcolor=black@0.65:shadowx=1:shadowy=1"
    )
    if watermark_style == "dual":
        return [
            f"drawtext={common}:x={mx}:y={my}",
            f"drawtext={common}:x=w-tw-{mx}:y=h-th-{my}",
        ]
    if watermark_style == "bottom-right":
        return [f"drawtext={common}:x=w-tw-{mx}:y=h-th-{my}"]
    return [f"drawtext={common}:x=w-tw-{mx}:y={my}"]


def extract_thumbnail(
    video_path: Path,
    timestamp: float,
    out_path: Path,
    crop_bottom: float = 0.0,
    width: int = 1920,
    height: int = 1080,
) -> bool:
    vf_parts: list[str] = []
    if 0.0 < crop_bottom < 0.45:
        keep_h = round(1.0 - crop_bottom, 4)
        vf_parts.append(f"crop=iw:trunc(ih*{keep_h}/2)*2:0:0")
    vf_parts.append(
        f"scale={width}:{height}:force_original_aspect_ratio=increase,crop={width}:{height}"
    )
    res = run_cmd(
        [
            "ffmpeg",
            "-y",
            "-v",
            "error",
            "-ss",
            f"{timestamp:.2f}",
            "-i",
            str(video_path),
            "-vf",
            ",".join(vf_parts),
            "-frames:v",
            "1",
            "-q:v",
            "2",
            str(out_path),
        ],
        check=False,
    )
    return res.returncode == 0 and out_path.exists()


def load_slot_durations(
    timeline_json: Path | None,
    manifest_csv: Path | None,
    pause_sec: float,
) -> dict[str, float]:
    # Prioritas 1: timeline_manifest.json dari generate_vo.py v3.0 (sinkronisasi milidetik)
    if timeline_json is not None and timeline_json.exists():
        tl = json.loads(timeline_json.read_text(encoding="utf-8"))
        slots = tl.get("slots") or {}
        return {
            str(sid): round(float(meta.get("duration_sec", 0.0)), 3)
            for sid, meta in slots.items()
            if float(meta.get("duration_sec", 0.0)) > 0.05
        }

    # Prioritas 2: vo_manifest.csv (kompatibilitas v2.0)
    if manifest_csv is None or not manifest_csv.exists():
        return {}
    durations: dict[str, float] = {}
    with manifest_csv.open("r", encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    for i, row in enumerate(rows):
        seg_id = (row.get("id") or "").strip()
        if not seg_id:
            continue
        slot_val = (row.get("slot_duration_sec") or "").strip()
        if slot_val:
            durations[seg_id] = round(float(slot_val), 3)
        else:
            dur = float(row.get("duration_sec") or 0.0)
            if i < len(rows) - 1:
                dur += pause_sec
            durations[seg_id] = round(dur, 3)
        br_val = (row.get("dialogue_break_sec") or "").strip()
        if br_val and float(br_val) > 0.05:
            durations[f"{seg_id}__break"] = round(float(br_val), 3)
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


def render_structural_clip(
    clip_type: str,
    title_text: str,
    target_dur: float,
    out_path: Path,
    width: int,
    height: int,
    fps: int,
    watermark: str,
    watermark_style: str,
    reg_font: str | None,
    bold_font: str | None,
    preset: str,
    resume: bool,
    include_audio_stream: bool,
) -> bool:
    """Render klip struktural layar hitam (black_pause) atau Title Card (title_card) ala Mr.Babao."""
    if resume and out_path.exists() and out_path.stat().st_size > 15000:
        if get_duration(out_path) > 0.3:
            return True

    vf_parts: list[str] = []
    if clip_type == "title_card" and title_text and bold_font:
        txt = escape_drawtext(title_text.strip().upper())
        # Auto-ukuran font bold besar bersih di tengah layar (ala WHALEFALL 2026)
        base_sz = int(round(height * 0.088))
        if len(title_text.strip()) > 18:
            base_sz = int(round(height * 0.068))
        elif len(title_text.strip()) > 26:
            base_sz = int(round(height * 0.054))

        # Animasi Mr.Babao: muncul cepat (0.22s), tahan solid, lalu fade-out 0.55s menyisakan 0.45s hitam bersih
        fi = 0.22
        tail_black = min(0.50, target_dur * 0.15)
        fo = min(0.55, max(0.25, target_dur * 0.18))
        fo_end = max(fi + 0.3, target_dur - tail_black)
        fo_start = max(fi + 0.1, fo_end - fo)
        alpha_expr = (
            f"if(lt(t,{fi:.2f}),t/{fi:.2f},"
            f"if(lt(t,{fo_start:.2f}),1,"
            f"if(lt(t,{fo_end:.2f}),({fo_end:.2f}-t)/{max(0.05, fo_end - fo_start):.2f},0)))"
        )
        vf_parts.append(
            f"drawtext=fontfile={bold_font}:text='{txt}':"
            f"fontcolor=white:fontsize={base_sz}:"
            f"x=(w-tw)/2:y=(h-th)/2:alpha='{alpha_expr}'"
        )

    vf_parts.extend(build_watermark_filters(watermark, watermark_style, reg_font, width, height))
    vf_str = ",".join(vf_parts) if vf_parts else "null"

    timescale = 24000 if fps == 24 else 30000
    tmp_path = out_path.with_name(f".{out_path.stem}.part.mp4")
    cmd = [
        "ffmpeg",
        "-y",
        "-v",
        "error",
        "-f",
        "lavfi",
        "-t",
        f"{target_dur:.3f}",
        "-i",
        f"color=c=black:s={width}x{height}:r={fps}",
    ]
    if include_audio_stream:
        cmd.extend(["-f", "lavfi", "-t", f"{target_dur:.3f}", "-i", "anullsrc=r=48000:cl=stereo"])

    cmd.extend(["-vf", vf_str, "-map", "0:v:0"])
    if include_audio_stream:
        cmd.extend(["-map", "1:a:0", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2"])
    else:
        cmd.append("-an")

    cmd.extend(
        [
            "-t",
            f"{target_dur:.3f}",
            "-c:v",
            "libx264",
            "-preset",
            preset,
            "-crf",
            "19",
            "-pix_fmt",
            "yuv420p",
            "-r",
            str(fps),
            "-video_track_timescale",
            str(timescale),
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
        print(f"[ERROR] Gagal render {clip_type} {out_path.name}: {res.stderr.strip()}", file=sys.stderr)
        return False
    tmp_path.replace(out_path)
    return True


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
    cinema_bars: int,
    fit_mode: str,
    watermark: str,
    watermark_style: str,
    reg_font: str | None,
    bold_font: str | None,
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
    if resume and out_path.exists() and out_path.stat().st_size > 25000:
        if get_duration(out_path) > 0.4:
            return True

    # Klip dialog/SFX asli (keep_audio) WAJIB 1.0x agar suara & gerak bibir 100% sinkron
    eff_actual = "steady" if (keep_audio and effect in ("slowmo", "cinematic_slow", "intro_slow", "speedup")) else effect
    if eff_actual == "intro_slow":
        speed_factor = 0.55
        src_needed = target_dur * speed_factor
    elif eff_actual == "cinematic_slow":
        speed_factor = 0.68
        src_needed = target_dur * speed_factor
    elif eff_actual == "slowmo":
        speed_factor = 0.75
        src_needed = target_dur * speed_factor
    elif eff_actual == "speedup":
        speed_factor = 1.15
        src_needed = target_dur * speed_factor
    else:
        speed_factor = 1.0
        src_needed = target_dur

    if start_sec + src_needed > video_duration - 0.1:
        start_sec = max(0.0, video_duration - src_needed - 0.1)
    src_needed = max(0.35, min(src_needed, video_duration - start_sec))

    n_frames = max(1, int(round(target_dur * fps)))
    blur_mode = (blur or "none").strip().lower()
    region_box = parse_blur_box(blur_mode)

    bars = max(0, min(120, int(cinema_bars)))
    active_h = height - (2 * bars)
    active_h = active_h - (active_h % 2)

    pre_blur_vf: list[str] = []
    if crop_bottom > 0.01:
        keep_ratio = max(0.70, min(0.98, 1.0 - crop_bottom))
        pre_blur_vf.append(f"crop=iw:trunc(ih*{keep_ratio:.4f}/2)*2:0:0")

    # Framing v3.1: default 'fit_native' (0% crop, 0% zoom — persis Mr.Babao 1920x1040 -> 1920x1080!)
    if fit_mode == "fit_native" and crop_bottom <= 0.01 and bars == 0:
        pre_blur_vf.append(
            f"scale={width}:{height}:force_original_aspect_ratio=decrease,"
            f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2:black"
        )
    else:
        pre_blur_vf.append(
            f"scale={width}:{active_h}:force_original_aspect_ratio=increase,crop={width}:{active_h}"
        )
        if bars > 0:
            pad_y = (height - active_h) // 2
            pre_blur_vf.append(f"pad={width}:{height}:0:{pad_y}:black")

    if flip:
        pre_blur_vf.append("hflip")

    # v3.1: Smooth motion-blended slow-mo (0.55x / 0.68x / 0.75x) sebagai perisai anti-Content ID bersih ala Mr.Babao
    if eff_actual in ("intro_slow", "cinematic_slow", "slowmo"):
        pre_blur_vf.append(f"setpts={1.0 / speed_factor:.4f}*PTS")
        pre_blur_vf.append(f"minterpolate=fps={fps}:mi_mode=blend")
    elif eff_actual == "speedup":
        pre_blur_vf.append(f"setpts={1.0 / speed_factor:.4f}*PTS")
        pre_blur_vf.append(f"fps={fps}")
    elif eff_actual == "zoom_in":
        pre_blur_vf.append(f"fps={fps}")
        step = 0.08 / max(1, n_frames)
        pre_blur_vf.append(
            f"zoompan=z='min(1.01+{step:.6f}*on,1.09)':d=1:"
            f"x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s={width}x{height}:fps={fps}"
        )
    elif eff_actual == "zoom_out":
        pre_blur_vf.append(f"fps={fps}")
        step = 0.08 / max(1, n_frames)
        pre_blur_vf.append(
            f"zoompan=z='max(1.09-{step:.6f}*on,1.01)':d=1:"
            f"x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s={width}x{height}:fps={fps}"
        )
    else:  # steady — 100% native cinema bersih
        pre_blur_vf.append(f"fps={fps}")

    if color_grade:
        pre_blur_vf.append("eq=contrast=1.03:saturation=1.04")

    if blur_mode == "full":
        pre_blur_vf.append("gblur=sigma=18")
    elif blur_mode in ("gore", "bw_blur", "blood"):
        pre_blur_vf.append("hue=s=0,gblur=sigma=10")

    post_blur_vf: list[str] = []
    post_blur_vf.extend(build_watermark_filters(watermark, watermark_style, reg_font, width, height))

    # Opsional label nama karakter minimalis elegan (jika diisi pada klip)
    if character_label and bold_font:
        lbl_esc = escape_drawtext(character_label.strip())
        role_esc = escape_drawtext(character_role.strip()) if character_role else ""
        t_start = 0.15
        t_end = max(t_start + 0.4, target_dur - 0.15)
        en_expr = f"between(t\\,{t_start:.2f}\\,{t_end:.2f})"
        name_sz = max(22, int(round(height * 0.030)))
        role_sz = max(16, int(round(height * 0.020)))
        bx = int(round(width * 0.030))
        by = int(round(height * 0.80))
        bar_w = max(4, int(round(width * 0.0035)))
        bar_h = int(round(height * (0.072 if role_esc else 0.042)))
        post_blur_vf.append(
            f"drawbox=x={bx}:y={by}:w={bar_w}:h={bar_h}:color=white@0.92:t=fill:enable='{en_expr}'"
        )
        tx = bx + bar_w + 14
        post_blur_vf.append(
            f"drawtext=fontfile={bold_font}:text='{lbl_esc}':"
            f"fontcolor=white:fontsize={name_sz}:x={tx}:y={by}:"
            f"shadowcolor=black@0.85:shadowx=2:shadowy=2:enable='{en_expr}'"
        )
        if role_esc and reg_font:
            ty_role = by + name_sz + int(round(height * 0.007))
            post_blur_vf.append(
                f"drawtext=fontfile={reg_font}:text='{role_esc}':"
                f"fontcolor=0xE5E7EB:fontsize={role_sz}:x={tx}:y={ty_role}:"
                f"shadowcolor=black@0.85:shadowx=1:shadowy=2:enable='{en_expr}'"
            )

    # Subtitle dialog asli film gaya Netflix (putih bersih + drop shadow halus, NOL kotak hitam!)
    sub_tmp_file: Path | None = None
    if audio_subtitle and reg_font:
        sub_sz = max(28, int(round(height * 0.048)))
        sub_bottom_margin = int(round(height * 0.068)) + bars
        sub_tmp = tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", suffix=".txt", prefix="vfsub_", delete=False
        )
        sub_tmp.write(audio_subtitle.strip())
        sub_tmp.close()
        sub_tmp_file = Path(sub_tmp.name)
        sub_path_esc = str(sub_tmp_file).replace("\\", "\\\\").replace(":", "\\:")
        post_blur_vf.append(
            f"drawtext=fontfile={reg_font}:textfile='{sub_path_esc}':"
            f"fontcolor=white:fontsize={sub_sz}:line_spacing=10:"
            f"x=(w-text_w)/2:y=h-text_h-{sub_bottom_margin}:"
            f"borderw=2:bordercolor=black@0.50:"
            f"shadowcolor=black@0.85:shadowx=2:shadowy=3"
        )

    post_blur_vf.append(f"trim=duration={target_dur:.3f},setpts=PTS-STARTPTS")
    if fade_in > 0.05:
        post_blur_vf.append(f"fade=t=in:st=0:d={fade_in:.2f}")
    if fade_out > 0.05 and target_dur > fade_out + 0.1:
        st_out = max(0.0, target_dur - fade_out)
        post_blur_vf.append(f"fade=t=out:st={st_out:.2f}:d={fade_out:.2f}")

    timescale = 24000 if fps == 24 else 30000
    tmp_path = out_path.with_name(f".{out_path.stem}.part.mp4")
    cmd = [
        "ffmpeg",
        "-y",
        "-v",
        "error",
        "-ss",
        f"{start_sec:.3f}",
        "-t",
        f"{src_needed + 0.45:.3f}",
        "-i",
        str(video_path),
    ]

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
            fade_out_st = max(0.0, target_dur - 0.08)
            # Kalibrasi v3.1 ala Mr.Babao (-18.5 LUFS): ledakan/teriakan film terasa hidup tanpa mengagetkan telinga!
            fc_parts.append(
                f"[0:a]aformat=sample_rates=48000:channel_layouts=stereo,"
                f"highpass=f=55,atrim=0:{target_dur:.3f},asetpts=PTS-STARTPTS,"
                f"afade=t=in:st=0:d=0.06,afade=t=out:st={fade_out_st:.3f}:d=0.08,"
                f"loudnorm=I=-18.5:TP=-1.5:LRA=9[aout]"
            )
            audio_map_args = ["-map", "[aout]", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2"]
        elif ambient_sfx_db is not None:
            fade_out_st = max(0.0, target_dur - 0.14)
            fc_parts.append(
                f"[0:a]aformat=sample_rates=48000:channel_layouts=stereo,"
                f"volume={ambient_sfx_db:.1f}dB,atrim=0:{target_dur:.3f},asetpts=PTS-STARTPTS,"
                f"afade=t=in:st=0:d=0.12,afade=t=out:st={fade_out_st:.3f}:d=0.14[aout]"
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
            "19",
            "-pix_fmt",
            "yuv420p",
            "-r",
            str(fps),
            "-video_track_timescale",
            str(timescale),
            "-map_metadata",
            "-1",
            "-movflags",
            "+faststart",
            str(tmp_path),
        ]
    )
    try:
        res = run_cmd(cmd, check=False)
    finally:
        if sub_tmp_file is not None:
            sub_tmp_file.unlink(missing_ok=True)

    if res.returncode != 0 or not tmp_path.exists() or tmp_path.stat().st_size == 0:
        tmp_path.unlink(missing_ok=True)
        print(f"[ERROR] Gagal render klip {out_path.name}: {res.stderr.strip()}", file=sys.stderr)
        return False
    tmp_path.replace(out_path)
    return out_path.exists() and out_path.stat().st_size > 0


def sync_clip_durations(
    clips: list[dict[str, Any]],
    slot_durations: dict[str, float],
    audio_total_sec: float | None,
    max_clip_sec: float = 14.0,
) -> list[dict[str, Any]]:
    """
    Sinkronisasi 100% kronologis & elastis (ala Mr.Babao):
    - Tidak ada pengacakan klip (0% shuffle) dan tidak ada padding klip palsu berulang.
    - Durasi shot bebas mengikuti adegan (0.8s .. max_clip_sec), disesuaikan proporsional per slot timeline.
    - Tidak ada fade-to-black otomatis antar bab (hard cut bersih; fade hanya jika ditulis eksplisit di JSON).
    """
    max_dur = max(4.0, float(max_clip_sec))
    prepared: list[dict[str, Any]] = []
    for idx, item in enumerate(clips):
        ctype = str(item.get("type") or "clip").strip().lower()
        if ctype in ("title_card", "black_pause"):
            start_s = 0.0
            raw_dur = max(0.3, round(float(item.get("duration") or 3.5), 3))
        else:
            start_s = parse_ts(item["start"])
            if "end" in item and item["end"] is not None:
                end_s = parse_ts(item["end"])
                raw_dur = max(0.7, min(max_dur, round(end_s - start_s, 3)))
            else:
                raw_dur = max(0.7, min(max_dur, round(float(item.get("duration") or 3.5), 3)))

        seg_id = (item.get("segment_id") or "").strip()
        if not seg_id:
            m = re.match(r"^(\d+_[a-zA-Z0-9]+)_\d+$", str(item.get("id", "")))
            seg_id = m.group(1) if m else str(item.get("segment") or "default")

        prepared.append(
            {
                **item,
                "_type": ctype,
                "_source_order": idx + 1,
                "_seg_id": seg_id,
                "_start_sec": start_s,
                "_target_dur": raw_dur,
                "_fade_in": float(item.get("fade_in") or 0.0),
                "_fade_out": float(item.get("fade_out") or 0.0),
            }
        )

    seg_order: list[str] = []
    seg_map: dict[str, list[dict[str, Any]]] = {}
    for c in prepared:
        sid = c["_seg_id"]
        if sid not in seg_map:
            seg_order.append(sid)
            seg_map[sid] = []
        seg_map[sid].append(c)

    matched_any_seg = False
    for sid in seg_order:
        if sid in slot_durations and slot_durations[sid] > 0.2:
            matched_any_seg = True
            target_seg_dur = slot_durations[sid]
            group = seg_map[sid]

            # Jika hanya 1 klip di slot (misal title_card, black_pause, atau single audio_pivot clip), pas-kan tepat ke slot!
            if len(group) == 1:
                group[0]["_target_dur"] = round(target_seg_dur, 3)
                continue

            # Pertahankan klip fixed (black_pause/title_card/pin) lalu sesuaikan elastis sisanya
            fixed_items = [c for c in group if c["_type"] in ("black_pause", "title_card") or bool(c.get("pin", False))]
            flex_items = [c for c in group if c not in fixed_items]
            if not flex_items:
                flex_items = group
                fixed_items = []

            fixed_sum = sum(c["_target_dur"] for c in fixed_items)
            rem_target = max(0.5, target_seg_dur - fixed_sum)
            cur_flex = sum(c["_target_dur"] for c in flex_items)
            if cur_flex > 0:
                ratio = rem_target / cur_flex
                for c in flex_items:
                    c["_target_dur"] = round(max(0.75, min(max_dur, c["_target_dur"] * ratio)), 3)
                # Serap sisa pembulatan kecil pada klip elastis terakhir
                diff = round(target_seg_dur - sum(c["_target_dur"] for c in group), 3)
                if abs(diff) > 0.02:
                    for c in reversed(flex_items):
                        new_d = round(c["_target_dur"] + diff, 3)
                        if 0.75 <= new_d <= max_dur + 4.0:
                            c["_target_dur"] = new_d
                            break

    ordered_clips: list[dict[str, Any]] = []
    for sid in seg_order:
        ordered_clips.extend(seg_map[sid])

    if not matched_any_seg and audio_total_sec and audio_total_sec > 1.0 and ordered_clips:
        cur_total = sum(c["_target_dur"] for c in ordered_clips)
        if cur_total > 0:
            ratio = audio_total_sec / cur_total
            for c in ordered_clips:
                c["_target_dur"] = round(max(0.8, min(max_dur, c["_target_dur"] * ratio)), 3)

    # Fade-out penutup halus di klip paling terakhir video saja (jika belum diset eksplisit)
    if ordered_clips and ordered_clips[-1]["_fade_out"] <= 0.0:
        ordered_clips[-1]["_fade_out"] = 0.65

    return ordered_clips


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Auto-edit & render video final Vigor Film v3.0 (Clean Cinema 24fps ala Mr.Babao)."
    )
    parser.add_argument("--video", required=True, help="Path file video film sumber.")
    parser.add_argument("--plan", required=True, help="Path file clips_plan.json.")
    parser.add_argument("--out", required=True, help="Folder output video final, klip, dan thumbnail.")
    parser.add_argument("--audio", default=None, help="Path audio final (voice_over_with_bgm.mp3).")
    parser.add_argument("--timeline", default=None, help="Path timeline_manifest.json dari generate_vo.py v3.0.")
    parser.add_argument("--vo-manifest", default=None, help="Fallback path vo_manifest.csv jika --timeline tidak dipakai.")
    parser.add_argument("--pause-ms", type=int, default=260, help="Fallback jeda antar segmen (ms). Default: 260.")
    parser.add_argument("--max-clip-sec", type=float, default=14.0, help="Batas durasi elastis per klip (detik). Default: 14.0.")
    parser.add_argument("--width", type=int, default=1920, help="Lebar output (px). Default: 1920.")
    parser.add_argument("--height", type=int, default=1080, help="Tinggi output (px). Default: 1080.")
    parser.add_argument("--fps", type=int, default=24, help="Framerate output native cinema. Default: 24.")
    parser.add_argument("--cinema-bars", type=int, default=None, help="Tinggi bar hitam tipis atas & bawah dalam px (opsional; 0 + fit_native mempertahankan rasio asli film tanpa crop).")
    parser.add_argument(
        "--fit-mode",
        choices=("fit_native", "fill"),
        default=None,
        help="Mode framing: fit_native = 0%% crop/zoom persis Mr.Babao (DEFAULT), fill = penuh 16:9 crop.",
    )
    parser.add_argument("--watermark", default=None, help='Teks watermark bersih (default "Vigor Film"; "" untuk nonaktif).')
    parser.add_argument(
        "--watermark-style",
        choices=("dual", "bottom-right", "top-right", "none"),
        default=None,
        help="Posisi watermark: dual = kiri-atas & kanan-bawah ala Mr.Babao (DEFAULT).",
    )
    parser.add_argument("--enable-grade", action="store_true", help="Aktifkan penyesuaian kontras/saturasi tipis (default: OFF / 100%% clean native).")
    parser.add_argument("--crop-bottom", type=float, default=0.0, help="Potong rasio tinggi bawah frame sumber jika ada hardsub/iklan (misal 0.14).")
    parser.add_argument("--final-name", default="VigorFilm_Final.mp4", help="Nama file video final.")
    parser.add_argument("--preset", default="superfast", help="Preset x264 FFmpeg. Default: superfast.")
    parser.add_argument("--resume", action="store_true", help="Lewati klip & thumbnail valid yang sudah ter-render.")
    parser.add_argument("--workers", type=int, default=2, help="Jumlah worker paralel FFmpeg. Default: 2.")
    args = parser.parse_args()

    for tool in ("ffmpeg", "ffprobe"):
        if shutil.which(tool) is None:
            print(f"[ERROR] '{tool}' tidak ditemukan di PATH.", file=sys.stderr)
            return 1

    video_path = Path(args.video).expanduser().resolve()
    plan_path = Path(args.plan).expanduser().resolve()
    out_dir = Path(args.out).expanduser().resolve()
    audio_path = Path(args.audio).expanduser().resolve() if args.audio else None
    timeline_in = Path(args.timeline).expanduser().resolve() if args.timeline else None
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
    slot_durations = load_slot_durations(timeline_in, manifest_in, pause_sec=args.pause_ms / 1000.0)
    reg_font = find_font(bold=False)
    bold_font = find_font(bold=True)

    watermark = args.watermark if args.watermark is not None else str(plan.get("watermark", "Vigor Film"))
    watermark_style = args.watermark_style or str(plan.get("watermark_style") or "dual")
    cinema_bars = args.cinema_bars if args.cinema_bars is not None else int(plan.get("cinema_bars") or 0)
    fit_mode = args.fit_mode or str(plan.get("fit_mode") or "fit_native")

    clips_dir = out_dir / "clips"
    thumbs_dir = out_dir / "thumbnails"
    clips_dir.mkdir(parents=True, exist_ok=True)
    thumbs_dir.mkdir(parents=True, exist_ok=True)

    # 1. Ekstrak kandidat thumbnail Full HD bersih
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

    # 2. Sinkronisasi 100% kronologis & elastis terhadap timeline_manifest.json / vo_manifest.csv
    raw_clips = plan.get("clips") or []
    synced_clips = sync_clip_durations(
        raw_clips,
        slot_durations,
        audio_duration,
        max_clip_sec=args.max_clip_sec,
    )

    has_any_movie_audio = any(
        bool(c.get("keep_audio", False)) or (c.get("ambient_sfx_db") is not None)
        for c in synced_clips
    )

    # 3. Render setiap klip paralel
    tasks: list[dict[str, Any]] = []
    for idx, c in enumerate(synced_clips):
        order_num = idx + 1
        clip_id = sanitize_filename(str(c.get("id") or f"clip_{order_num:03d}"))
        ctype = c["_type"]
        eff = str(c.get("effect") or "steady").strip().lower()
        if eff not in ("steady", "cinematic_slow", "intro_slow", "slowmo", "speedup", "zoom_in", "zoom_out"):
            eff = "steady"
        flip = bool(c.get("flip", False))
        raw_blur = c.get("blur")
        if raw_blur is True:
            blur_val = "full"
        elif raw_blur is False or raw_blur is None:
            blur_val = "none"
        else:
            blur_val = str(raw_blur).strip().lower() or "none"

        out_clip = clips_dir / f"{order_num:03d}_{clip_id}.mp4"
        tasks.append(
            {
                "order": order_num,
                "type": ctype,
                "text": str(c.get("text") or plan.get("movie_title") or ""),
                "clip_id": clip_id,
                "segment_id": c["_seg_id"],
                "segment": c.get("segment", c["_seg_id"]),
                "start_sec": c["_start_sec"],
                "target_dur": c["_target_dur"],
                "effect": eff,
                "flip": flip,
                "blur": blur_val,
                "character_label": str(c.get("character_label") or c.get("label") or "").strip(),
                "character_role": str(c.get("character_role") or "").strip(),
                "audio_subtitle": str(c.get("audio_subtitle") or "").strip(),
                "keep_audio": bool(c.get("keep_audio", False)),
                "ambient_sfx_db": float(c["ambient_sfx_db"]) if c.get("ambient_sfx_db") is not None else None,
                "fade_in": c["_fade_in"],
                "fade_out": c["_fade_out"],
                "description": c.get("description", ""),
                "vo_cue": c.get("vo_cue", ""),
                "out_path": out_clip,
            }
        )

    def _run_task(t: dict[str, Any]) -> bool:
        if t["type"] in ("title_card", "black_pause"):
            return render_structural_clip(
                clip_type=t["type"],
                title_text=t["text"],
                target_dur=t["target_dur"],
                out_path=t["out_path"],
                width=args.width,
                height=args.height,
                fps=args.fps,
                watermark=watermark,
                watermark_style=watermark_style,
                reg_font=reg_font,
                bold_font=bold_font,
                preset=args.preset,
                resume=args.resume,
                include_audio_stream=has_any_movie_audio,
            )
        return render_single_clip(
            video_path=video_path,
            video_duration=video_duration,
            start_sec=t["start_sec"],
            target_dur=t["target_dur"],
            out_path=t["out_path"],
            width=args.width,
            height=args.height,
            fps=args.fps,
            effect=t["effect"],
            flip=t["flip"],
            blur=t["blur"],
            color_grade=args.enable_grade,
            cinema_bars=cinema_bars,
            fit_mode=fit_mode,
            watermark=watermark,
            watermark_style=watermark_style,
            reg_font=reg_font,
            bold_font=bold_font,
            fade_in=t["fade_in"],
            fade_out=t["fade_out"],
            crop_bottom=args.crop_bottom,
            preset=args.preset,
            resume=args.resume,
            character_label=t["character_label"],
            character_role=t["character_role"],
            audio_subtitle=t["audio_subtitle"],
            keep_audio=t["keep_audio"],
            ambient_sfx_db=t["ambient_sfx_db"],
            include_audio_stream=has_any_movie_audio,
        )

    results_by_order: dict[int, tuple[dict[str, Any], bool]] = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, args.workers)) as pool:
        fut_map = {pool.submit(_run_task, t): t for t in tasks}
        for fut in concurrent.futures.as_completed(fut_map):
            t = fut_map[fut]
            results_by_order[t["order"]] = (t, fut.result())

    created_clips: list[Path] = []
    manifest_rows: list[dict[str, Any]] = []
    skipped: list[str] = []
    blurred_count = 0
    labeled_count = 0
    dialogue_clips_count = 0
    structural_count = 0

    for order in sorted(results_by_order.keys()):
        t, ok = results_by_order[order]
        if ok:
            created_clips.append(t["out_path"])
            if t["type"] in ("title_card", "black_pause"):
                structural_count += 1
            if t["blur"] != "none":
                blurred_count += 1
            if t["character_label"]:
                labeled_count += 1
            if t["keep_audio"]:
                dialogue_clips_count += 1
            actual_dur = round(get_duration(t["out_path"]), 2)
            manifest_rows.append(
                {
                    "order": order,
                    "type": t["type"],
                    "id": t["clip_id"],
                    "segment_id": t["segment_id"],
                    "filename": t["out_path"].name,
                    "start": format_ts(t["start_sec"]) if t["type"] == "clip" else "-",
                    "duration_sec": actual_dur,
                    "effect": t["effect"],
                    "keep_audio": t["keep_audio"],
                    "audio_subtitle": t["audio_subtitle"],
                    "blur": t["blur"],
                    "character_label": t["character_label"],
                    "description": t["description"],
                }
            )
        else:
            skipped.append(t["clip_id"])

    # 4. Simpan clips_manifest.csv
    manifest_path = out_dir / "clips_manifest.csv"
    with manifest_path.open("w", encoding="utf-8", newline="") as f:
        fieldnames = [
            "order",
            "type",
            "id",
            "segment_id",
            "filename",
            "start",
            "duration_sec",
            "effect",
            "keep_audio",
            "audio_subtitle",
            "blur",
            "character_label",
            "description",
        ]
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(manifest_rows)

    # 5. Paket klip CapCut (clips_all.zip)
    zip_name = None
    if created_clips:
        zip_path = out_dir / "clips_all.zip"
        with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_STORED) as zf:
            for cp in created_clips:
                zf.write(cp, arcname=f"clips/{cp.name}")
            zf.write(manifest_path, arcname="clips_manifest.csv")
        zip_name = zip_path.name

    # 6. Concat & Final Audio-Pivot Mix -> VigorFilm_Final.mp4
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
            # Mix audio VO+Multi-BGM dengan audio asli film (Cold Open & Audio-Pivot):
            # BGM sudah di-mute bersih oleh mix_vo_bgm.py v3.0, plus proteksi sidechain lembut!
            fc_mix = (
                "[0:a]aformat=sample_rates=48000:channel_layouts=stereo,asplit=2[mov_main][mov_sc];"
                "[1:a]aformat=sample_rates=48000:channel_layouts=stereo[vo_bgm];"
                "[vo_bgm][mov_sc]sidechaincompress=threshold=0.05:ratio=4.0:attack=35:release=240:makeup=1[vo_ducked];"
                "[vo_ducked][mov_main]amix=inputs=2:duration=shortest:dropout_transition=1:normalize=0,"
                "loudnorm=I=-15.5:TP=-1.5:LRA=9[aout]"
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
        "engine_version": "3.1-cinema-mrbabao",
        "final_video": final_video_name,
        "final_duration_hms": final_duration_hms,
        "resolution": f"{args.width}x{args.height}@{args.fps}fps",
        "fit_mode": fit_mode,
        "cinema_bars_px": cinema_bars,
        "watermark": watermark or None,
        "watermark_style": watermark_style,
        "color_grade": args.enable_grade,
        "chronological_flow": True,
        "max_clip_sec": args.max_clip_sec,
        "clips_rendered": len(created_clips),
        "structural_clips": structural_count,
        "dialogue_audio_pivot_clips": dialogue_clips_count,
        "blurred_clips": blurred_count,
        "character_label_clips": labeled_count,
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
