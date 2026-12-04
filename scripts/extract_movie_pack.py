#!/usr/bin/env python3
"""
Ekstraksi paket analisis film panjang v3.0 (dialog bertimestamp, storyboard visual,
deteksi puncak audio/SFX otomatis, dan drill-down storyboard rapat per adegan)
untuk skill Alur Cerita Film (Vigor Film v3.0).

Fitur:
- Membaca metadata video (durasi, resolusi, stream audio & subtitle) via ffprobe.
- Mengambil subtitle dari file eksternal (--sub), track subtitle tertanam,
  atau transkripsi audio otomatis (--transcribe via faster-whisper).
- Memecah transkrip ke chunk per N menit agar mudah dibaca utuh oleh agen AI.
- Auto-Deteksi Puncak SFX & Jeda Hening Dramatis (sfx_peaks.json + audio_peaks_report.md)
  untuk langsung menemukan kandidat terbaik Cold Open & Audio-Pivot Bridge.
- Mengekstrak frame kunci menjadi lembar storyboard grid (contact sheet) bertimestamp.
- Mode Drill-Down Rapat (--zoom-ranges START-END,... --zoom-step 2.0 --detect-cuts)
  untuk membedah adegan kunci tiap 1–2 detik + mendeteksi cut kamera asli secara presisi.
"""

from __future__ import annotations

import argparse
import array
import concurrent.futures
import json
import math
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any


TEXT_SUB_CODECS = {
    "subrip",
    "srt",
    "ass",
    "ssa",
    "webvtt",
    "mov_text",
    "text",
}


def run_cmd(cmd: list[str], check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        check=check,
    )


def format_ts(seconds: float) -> str:
    sec = max(0, int(round(seconds)))
    h = sec // 3600
    m = (sec % 3600) // 60
    s = sec % 60
    return f"{h:02d}:{m:02d}:{s:02d}"


def parse_ts(ts_str: str) -> float:
    ts_str = ts_str.strip().replace(",", ".")
    parts = ts_str.split(":")
    if len(parts) == 3:
        h, m, s = parts
        return int(h) * 3600 + int(m) * 60 + float(s)
    if len(parts) == 2:
        m, s = parts
        return int(m) * 60 + float(s)
    return float(ts_str)


def probe_video(video_path: Path) -> dict[str, Any]:
    cmd = [
        "ffprobe",
        "-v",
        "error",
        "-print_format",
        "json",
        "-show_format",
        "-show_streams",
        str(video_path),
    ]
    res = run_cmd(cmd)
    data = json.loads(res.stdout)
    fmt = data.get("format", {})
    streams = data.get("streams", [])

    duration = float(fmt.get("duration", 0.0) or 0.0)
    video_streams = []
    audio_streams = []
    subtitle_streams = []

    for st in streams:
        ctype = st.get("codec_type")
        tags = st.get("tags") or {}
        info = {
            "index": st.get("index"),
            "codec_name": st.get("codec_name", ""),
            "language": (tags.get("language") or tags.get("LANGUAGE") or "").lower(),
            "title": tags.get("title") or tags.get("TITLE") or "",
        }
        if ctype == "video":
            info["width"] = st.get("width")
            info["height"] = st.get("height")
            video_streams.append(info)
        elif ctype == "audio":
            info["channels"] = st.get("channels")
            audio_streams.append(info)
        elif ctype == "subtitle":
            info["is_text"] = info["codec_name"].lower() in TEXT_SUB_CODECS
            subtitle_streams.append(info)

    return {
        "file": str(video_path.resolve()),
        "duration_sec": round(duration, 2),
        "duration_hms": format_ts(duration),
        "size_mb": round(video_path.stat().st_size / (1024 * 1024), 2),
        "video_streams": video_streams,
        "audio_streams": audio_streams,
        "subtitle_streams": subtitle_streams,
    }


def pick_best_subtitle_stream(sub_streams: list[dict[str, Any]]) -> dict[str, Any] | None:
    text_subs = [s for s in sub_streams if s.get("is_text")]
    if not text_subs:
        return None

    def score(s: dict[str, Any]) -> tuple[int, int]:
        lang = s.get("language", "")
        title = s.get("title", "").lower()
        # Prioritas: Indonesia -> Inggris -> lainnya; hindari forced/signs jika ada full sub
        is_forced = 1 if ("forced" in title or "sign" in title) else 0
        if lang in ("ind", "id", "msa", "ms") or "indo" in title:
            return (0, is_forced)
        if lang in ("eng", "en") or "english" in title:
            return (1, is_forced)
        return (2, is_forced)

    text_subs.sort(key=score)
    return text_subs[0]


def convert_to_srt(src_path: Path, dst_srt: Path) -> bool:
    if src_path.suffix.lower() == ".srt":
        shutil.copyfile(src_path, dst_srt)
        return True
    res = run_cmd(
        ["ffmpeg", "-y", "-v", "error", "-i", str(src_path), str(dst_srt)],
        check=False,
    )
    return res.returncode == 0 and dst_srt.exists()


def extract_embedded_srt(video_path: Path, stream_index: int, dst_srt: Path) -> bool:
    res = run_cmd(
        [
            "ffmpeg",
            "-y",
            "-v",
            "error",
            "-i",
            str(video_path),
            "-map",
            f"0:{stream_index}",
            "-c:s",
            "srt",
            str(dst_srt),
        ],
        check=False,
    )
    return res.returncode == 0 and dst_srt.exists() and dst_srt.stat().st_size > 0


def transcribe_with_faster_whisper(
    video_path: Path,
    work_dir: Path,
    dst_srt: Path,
    model_size: str = "small",
    language: str | None = None,
) -> bool:
    try:
        from faster_whisper import WhisperModel  # type: ignore
    except ImportError:
        print(
            "[PERINGATAN] faster-whisper belum terpasang. Jalankan: pip install faster-whisper",
            file=sys.stderr,
        )
        return False

    wav_path = work_dir / "temp_audio_16k.wav"
    print("[INFO] Mengekstrak audio 16kHz mono untuk transkripsi...", flush=True)
    run_cmd(
        [
            "ffmpeg",
            "-y",
            "-v",
            "error",
            "-i",
            str(video_path),
            "-vn",
            "-ac",
            "1",
            "-ar",
            "16000",
            "-c:a",
            "pcm_s16le",
            str(wav_path),
        ]
    )

    print(f"[INFO] Memulai transkripsi faster-whisper (model={model_size})...", flush=True)
    model = WhisperModel(model_size, device="cpu", compute_type="int8")
    kwargs: dict[str, Any] = {"vad_filter": True, "beam_size": 3}
    if language:
        kwargs["language"] = language
    segments, info = model.transcribe(str(wav_path), **kwargs)
    print(
        f"[INFO] Bahasa terdeteksi: {info.language} (prob={info.language_probability:.2f})",
        flush=True,
    )

    def srt_ts(sec: float) -> str:
        ms = int(round(max(0.0, sec) * 1000))
        h = ms // 3600000
        m = (ms % 3600000) // 60000
        s = (ms % 60000) // 1000
        rem = ms % 1000
        return f"{h:02d}:{m:02d}:{s:02d},{rem:03d}"

    with dst_srt.open("w", encoding="utf-8") as f:
        for i, seg in enumerate(segments, start=1):
            text = seg.text.strip()
            if not text:
                continue
            f.write(f"{i}\n{srt_ts(seg.start)} --> {srt_ts(seg.end)}\n{text}\n\n")

    if wav_path.exists():
        wav_path.unlink()
    return dst_srt.exists() and dst_srt.stat().st_size > 0


def clean_sub_text(raw: str) -> str:
    # Hapus tag HTML/ASS seperti <i>, {\an8}, dll.
    text = re.sub(r"\{\\[^}]*\}", "", raw)
    text = re.sub(r"<[^>]+>", "", text)
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    joined = " ".join(lines)
    joined = re.sub(r"\s+", " ", joined).strip()
    return joined


def parse_srt(srt_path: Path) -> list[dict[str, Any]]:
    raw = srt_path.read_text(encoding="utf-8", errors="replace")
    raw = raw.lstrip("\ufeff").replace("\r\n", "\n")
    blocks = re.split(r"\n\s*\n", raw)
    entries: list[dict[str, Any]] = []
    ts_pattern = re.compile(
        r"(\d{1,2}:\d{2}:\d{2}[,.]\d{1,3})\s*-->\s*(\d{1,2}:\d{2}:\d{2}[,.]\d{1,3})"
    )

    last_text = ""
    for block in blocks:
        lines = [ln.strip() for ln in block.splitlines() if ln.strip()]
        if not lines:
            continue
        ts_idx = -1
        m = None
        for idx, ln in enumerate(lines[:3]):
            m = ts_pattern.search(ln)
            if m:
                ts_idx = idx
                break
        if m is None or ts_idx < 0:
            continue
        start_sec = parse_ts(m.group(1))
        end_sec = parse_ts(m.group(2))
        text = clean_sub_text("\n".join(lines[ts_idx + 1 :]))
        if not text:
            continue
        if text == last_text and entries and (start_sec - entries[-1]["end_sec"]) < 2.0:
            entries[-1]["end_sec"] = end_sec
            continue
        entries.append(
            {
                "start_sec": round(start_sec, 2),
                "end_sec": round(end_sec, 2),
                "start_hms": format_ts(start_sec),
                "text": text,
            }
        )
        last_text = text
    return entries


def write_dialogue_outputs(
    entries: list[dict[str, Any]],
    out_dir: Path,
    duration_sec: float,
    chunk_minutes: int = 15,
) -> dict[str, Any]:
    timeline_path = out_dir / "dialogue_timeline.txt"
    with timeline_path.open("w", encoding="utf-8") as f:
        for e in entries:
            f.write(f"[{e['start_hms']}] {e['text']}\n")

    chunks_dir = out_dir / "dialogue_chunks"
    chunks_dir.mkdir(parents=True, exist_ok=True)
    chunk_sec = max(60, chunk_minutes * 60)
    total_chunks = max(1, math.ceil(max(duration_sec, 1.0) / chunk_sec))

    chunk_files: list[str] = []
    for idx in range(total_chunks):
        c_start = idx * chunk_sec
        c_end = (idx + 1) * chunk_sec
        c_entries = [e for e in entries if c_start <= e["start_sec"] < c_end]
        if not c_entries and idx > 0 and c_start > duration_sec:
            continue
        start_m = int(c_start // 60)
        end_m = int(min(c_end, duration_sec) // 60)
        c_path = chunks_dir / f"chunk_{idx + 1:02d}_{start_m:03d}m-{end_m:03d}m.txt"
        with c_path.open("w", encoding="utf-8") as f:
            f.write(
                f"# Chunk {idx + 1:02d} ({format_ts(c_start)} - {format_ts(min(c_end, duration_sec))})\n\n"
            )
            if not c_entries:
                f.write("(Tidak ada dialog pada rentang ini — cek storyboard visual)\n")
            else:
                for e in c_entries:
                    f.write(f"[{e['start_hms']}] {e['text']}\n")
        chunk_files.append(str(c_path.name))

    return {
        "entries_count": len(entries),
        "timeline_file": str(timeline_path.name),
        "chunk_files": chunk_files,
    }


def extract_single_frame(
    video_path: Path, timestamp: float, dst_path: Path, width: int = 480
) -> tuple[float, Path | None]:
    cmd = [
        "ffmpeg",
        "-y",
        "-v",
        "error",
        "-ss",
        f"{timestamp:.2f}",
        "-i",
        str(video_path),
        "-frames:v",
        "1",
        "-vf",
        f"scale={width}:-2",
        "-q:v",
        "4",
        str(dst_path),
    ]
    res = run_cmd(cmd, check=False)
    if res.returncode == 0 and dst_path.exists() and dst_path.stat().st_size > 0:
        return (timestamp, dst_path)
    return (timestamp, None)


def build_storyboards(
    frames: list[tuple[float, Path]],
    storyboards_dir: Path,
    cols: int,
    rows: int,
    prefix: str = "sheet",
) -> list[str]:
    storyboards_dir.mkdir(parents=True, exist_ok=True)
    if not frames:
        return []

    try:
        from PIL import Image, ImageDraw, ImageFont  # type: ignore
    except ImportError:
        print(
            "[PERINGATAN] Pillow (PIL) tidak terpasang; frame disimpan individual tanpa grid.",
            file=sys.stderr,
        )
        saved = []
        for ts, fpath in frames:
            out_img = storyboards_dir / f"{prefix}_{format_ts(ts).replace(':', '-')}.jpg"
            shutil.copyfile(fpath, out_img)
            saved.append(out_img.name)
        return saved

    # Pilih font TrueType sistem jika tersedia agar timestamp besar & tajam
    font = None
    for candidate in [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf",
    ]:
        if os.path.exists(candidate):
            try:
                font = ImageFont.truetype(candidate, 20)
                break
            except Exception:
                pass
    if font is None:
        font = ImageFont.load_default()

    with Image.open(frames[0][1]) as sample:
        cell_w, cell_h = sample.size

    per_sheet = cols * rows
    pad = 6
    sheet_names: list[str] = []

    for s_idx in range(0, len(frames), per_sheet):
        batch = frames[s_idx : s_idx + per_sheet]
        actual_rows = math.ceil(len(batch) / cols)
        sheet_w = cols * cell_w + (cols + 1) * pad
        sheet_h = actual_rows * cell_h + (actual_rows + 1) * pad
        canvas = Image.new("RGB", (sheet_w, sheet_h), (18, 18, 22))
        draw = ImageDraw.Draw(canvas)

        for i, (ts, fpath) in enumerate(batch):
            r = i // cols
            c = i % cols
            x = pad + c * (cell_w + pad)
            y = pad + r * (cell_h + pad)
            with Image.open(fpath) as img:
                if img.size != (cell_w, cell_h):
                    img = img.resize((cell_w, cell_h))
                canvas.paste(img, (x, y))

            label = format_ts(ts)
            bbox = draw.textbbox((0, 0), label, font=font)
            tw = bbox[2] - bbox[0]
            th = bbox[3] - bbox[1]
            bx0, by0 = x + 6, y + 6
            bx1, by1 = bx0 + tw + 12, by0 + th + 10
            draw.rectangle([bx0, by0, bx1, by1], fill=(0, 0, 0))
            draw.text((bx0 + 6, by0 + 4), label, fill=(255, 240, 120), font=font)

        sheet_num = (s_idx // per_sheet) + 1
        out_path = storyboards_dir / f"{prefix}_{sheet_num:02d}.jpg"
        canvas.save(out_path, format="JPEG", quality=86)
        sheet_names.append(out_path.name)

    return sheet_names


def format_ts_precise(seconds: float, show_decimal: bool = False) -> str:
    if not show_decimal:
        return format_ts(seconds)
    s_tot = max(0.0, float(seconds))
    h = int(s_tot // 3600)
    m = int((s_tot % 3600) // 60)
    rem = s_tot % 60.0
    return f"{h:02d}:{m:02d}:{rem:04.1f}"


def find_nearby_dialogue(
    entries: list[dict[str, Any]], center_sec: float, window_sec: float = 4.5
) -> str:
    if not entries:
        return ""
    matched: list[str] = []
    for e in entries:
        st = float(e.get("start_sec", 0.0))
        en = float(e.get("end_sec", st))
        if en >= center_sec - window_sec and st <= center_sec + window_sec:
            txt = str(e.get("text") or "").strip().replace("\n", " ")
            if txt:
                matched.append(txt)
        if st > center_sec + window_sec:
            break
    joined = " | ".join(matched[:3])
    return joined[:180]


def analyze_audio_peaks(
    video_path: Path,
    out_dir: Path,
    duration: float,
    srt_entries: list[dict[str, Any]],
) -> dict[str, Any]:
    """
    Memindai track audio film secara streaming (8kHz mono PCM, hemat RAM & cepat ~3-6 detik untuk film 2+ jam)
    untuk mendeteksi:
    - top_sfx_peaks          : Puncak ledakan/teriakan/klimaks paling keras (kandidat Audio-Pivot).
    - cold_open_candidates   : Puncak intensitas terbaik dari Babak 2/3 (hindari 10% ending spoiler).
    - dramatic_silence_drops : Momen keras diikuti hening tajam (transisi dramatis ala Mr.Babao).
    """
    sr = 8000
    step_sec = 0.5
    samples_per_step = int(sr * step_sec)
    bytes_per_step = samples_per_step * 2  # int16

    proc = subprocess.Popen(
        [
            "ffmpeg",
            "-v",
            "error",
            "-i",
            str(video_path),
            "-vn",
            "-ac",
            "1",
            "-ar",
            str(sr),
            "-f",
            "s16le",
            "-",
        ],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )

    rms_db: list[float] = []
    assert proc.stdout is not None
    try:
        while True:
            buf = proc.stdout.read(bytes_per_step)
            if not buf or len(buf) < 4:
                break
            usable = len(buf) - (len(buf) % 2)
            arr = array.array("h")
            arr.frombytes(buf[:usable])
            n = len(arr)
            ms = sum(x * x for x in arr) / (n * 32768.0 * 32768.0)
            rms_db.append(round(10.0 * math.log10(ms + 1e-12), 2))
    finally:
        proc.stdout.close()
        proc.wait()

    if len(rms_db) < 10:
        return {"status": "no_audio_or_too_short"}

    sorted_db = sorted(rms_db)
    n_bins = len(sorted_db)
    p50 = sorted_db[int(n_bins * 0.50)]
    p85 = sorted_db[int(n_bins * 0.85)]
    p95 = sorted_db[int(n_bins * 0.95)]

    # 1. Puncak SFX/Aksi (non-maximum suppression radius 25s)
    min_gap_bins = int(25.0 / step_sec)
    candidates = [
        (db, idx)
        for idx, db in enumerate(rms_db)
        if db >= max(p95 - 1.5, p50 + 7.0) and (idx * step_sec) >= 15.0
    ]
    candidates.sort(key=lambda x: x[0], reverse=True)

    picked_indices: list[int] = []
    for db, idx in candidates:
        if all(abs(idx - p) >= min_gap_bins for p in picked_indices):
            picked_indices.append(idx)
        if len(picked_indices) >= 30:
            break

    top_peaks: list[dict[str, Any]] = []
    for idx in sorted(picked_indices):
        ts = round(idx * step_sec, 1)
        # Cari bentang puncak sekitar +/- 3 detik
        st = max(0.0, round(ts - 2.0, 1))
        en = min(duration, round(ts + 3.0, 1))
        top_peaks.append(
            {
                "timestamp_hms": format_ts(ts),
                "start_sec": st,
                "end_sec": en,
                "peak_db": rms_db[idx],
                "above_median_db": round(rms_db[idx] - p50, 1),
                "nearby_dialogue": find_nearby_dialogue(srt_entries, ts),
            }
        )

    # 2. Kandidat Cold Open (puncak intensitas tertinggi dari 12%..86% durasi film — bebas spoiler ending)
    co_lo = duration * 0.12
    co_hi = duration * 0.86
    cold_open_cands = sorted(
        [p for p in top_peaks if co_lo <= p["start_sec"] <= co_hi],
        key=lambda x: x["peak_db"],
        reverse=True,
    )[:8]

    # 3. Dramatic Silence Drops (keras >= p85 selama 1.5s lalu anjlok >= 10 dB dalam 1.5s berikutnya)
    drop_cands: list[tuple[float, int]] = []
    for idx in range(3, len(rms_db) - 3):
        before = sum(rms_db[idx - 3 : idx]) / 3.0
        after = sum(rms_db[idx : idx + 3]) / 3.0
        drop = before - after
        if before >= max(p85, p50 + 4.5) and drop >= 10.0 and (idx * step_sec) >= 20.0:
            drop_cands.append((drop, idx))
    drop_cands.sort(key=lambda x: x[0], reverse=True)

    picked_drops: list[int] = []
    for drop, idx in drop_cands:
        if all(abs(idx - p) >= min_gap_bins for p in picked_drops):
            picked_drops.append(idx)
        if len(picked_drops) >= 18:
            break

    silence_drops: list[dict[str, Any]] = []
    for idx in sorted(picked_drops):
        ts = round(idx * step_sec, 1)
        before = round(sum(rms_db[idx - 3 : idx]) / 3.0, 1)
        after = round(sum(rms_db[idx : idx + 3]) / 3.0, 1)
        silence_drops.append(
            {
                "timestamp_hms": format_ts(ts),
                "pivot_sec": ts,
                "before_db": before,
                "after_db": after,
                "drop_db": round(before - after, 1),
                "nearby_dialogue": find_nearby_dialogue(srt_entries, ts),
            }
        )

    result = {
        "stats_db": {"median_p50": p50, "p85": p85, "p95": p95, "max": sorted_db[-1]},
        "cold_open_candidates": cold_open_cands,
        "top_sfx_peaks": top_peaks,
        "dramatic_silence_drops": silence_drops,
    }
    (out_dir / "sfx_peaks.json").write_text(
        json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    # Tulis laporan ringkas Markdown yang super cepat dibaca saat Tahap 3
    md_lines = [
        "# Laporan Puncak Audio, SFX & Jeda Dramatis Film (Vigor Film v3.0)",
        "",
        f"- **Statistik Loudness Film:** Median `{p50} dB` | P85 `{p85} dB` | P95 `{p95} dB` | Max `{sorted_db[-1]} dB`",
        "",
        "## 1. Kandidat Terbaik Silent-VO Cold Open (12%–86% Durasi, Anti-Spoiler Ending)",
        "| Timestamp | Rentang | Peak dB | Konteks Dialog Sekitar |",
        "| :--- | :--- | :---: | :--- |",
    ]
    for p in cold_open_cands:
        md_lines.append(
            f"| `{p['timestamp_hms']}` | `{format_ts(p['start_sec'])}–{format_ts(p['end_sec'])}` | `{p['peak_db']} dB` (+{p['above_median_db']}) | {p['nearby_dialogue'] or '*(aksi/SFX murni)*'} |"
        )
    md_lines.extend(
        [
            "",
            "## 2. Puncak SFX & Klimaks Kronologis (Kandidat Audio-Pivot Bridge)",
            "| Timestamp | Peak dB | Konteks Dialog Sekitar |",
            "| :--- | :---: | :--- |",
        ]
    )
    for p in top_peaks:
        md_lines.append(
            f"| `{p['timestamp_hms']}` | `{p['peak_db']} dB` | {p['nearby_dialogue'] or '*(aksi/SFX murni)*'} |"
        )
    md_lines.extend(
        [
            "",
            "## 3. Dramatic Silence Drops (Ledakan/Tegang → Hening Tajam ala Mr.Babao)",
            "| Timestamp | Drop dB | Konteks Dialog Sekitar |",
            "| :--- | :---: | :--- |",
        ]
    )
    for d in silence_drops:
        md_lines.append(
            f"| `{d['timestamp_hms']}` | `-{d['drop_db']} dB` ({d['before_db']}→{d['after_db']}) | {d['nearby_dialogue'] or '*(jeda hening dramatis)*'} |"
        )
    (out_dir / "audio_peaks_report.md").write_text("\n".join(md_lines) + "\n", encoding="utf-8")

    return {
        "sfx_peaks_json": "sfx_peaks.json",
        "audio_peaks_report": "audio_peaks_report.md",
        "cold_open_candidates_count": len(cold_open_cands),
        "top_sfx_peaks_count": len(top_peaks),
        "dramatic_silence_drops_count": len(silence_drops),
    }


def detect_cuts_in_range(
    video_path: Path,
    start_sec: float,
    end_sec: float,
    threshold: float = 0.25,
) -> list[dict[str, Any]]:
    dur = max(0.5, end_sec - start_sec)
    res = run_cmd(
        [
            "ffmpeg",
            "-v",
            "info",
            "-ss",
            f"{start_sec:.2f}",
            "-t",
            f"{dur:.2f}",
            "-i",
            str(video_path),
            "-vf",
            f"select='gt(scene,{threshold:.2f})',showinfo",
            "-an",
            "-f",
            "null",
            "-",
        ],
        check=False,
    )
    pts = [round(start_sec + float(x), 2) for x in re.findall(r"pts_time:([\d.]+)", res.stderr or "")]
    cuts: list[dict[str, Any]] = []
    prev = round(start_sec, 2)
    for p in pts:
        if p - prev >= 0.35:
            cuts.append(
                {
                    "shot_start_hms": format_ts_precise(prev, show_decimal=True),
                    "shot_end_hms": format_ts_precise(p, show_decimal=True),
                    "start_sec": prev,
                    "end_sec": p,
                    "duration_sec": round(p - prev, 2),
                }
            )
            prev = p
    if end_sec - prev >= 0.35:
        cuts.append(
            {
                "shot_start_hms": format_ts_precise(prev, show_decimal=True),
                "shot_end_hms": format_ts_precise(end_sec, show_decimal=True),
                "start_sec": prev,
                "end_sec": round(end_sec, 2),
                "duration_sec": round(end_sec - prev, 2),
            }
        )
    return cuts


def build_storyboards_precise(
    frames: list[tuple[float, Path]],
    storyboards_dir: Path,
    cols: int,
    rows: int,
    prefix: str,
    show_decimal: bool = False,
) -> list[str]:
    if not show_decimal:
        return build_storyboards(frames, storyboards_dir, cols=cols, rows=rows, prefix=prefix)
    # Sama seperti build_storyboards tapi label timestamp menampilkan 1 angka desimal (HH:MM:SS.s)
    storyboards_dir.mkdir(parents=True, exist_ok=True)
    if not frames:
        return []
    try:
        from PIL import Image, ImageDraw, ImageFont
    except ImportError:
        return build_storyboards(frames, storyboards_dir, cols=cols, rows=rows, prefix=prefix)

    font = None
    for candidate in [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf",
    ]:
        if os.path.exists(candidate):
            try:
                font = ImageFont.truetype(candidate, 18)
                break
            except Exception:
                pass
    if font is None:
        font = ImageFont.load_default()

    with Image.open(frames[0][1]) as sample:
        cell_w, cell_h = sample.size

    per_sheet = cols * rows
    pad = 6
    sheet_names: list[str] = []
    for s_idx in range(0, len(frames), per_sheet):
        batch = frames[s_idx : s_idx + per_sheet]
        actual_rows = math.ceil(len(batch) / cols)
        sheet_w = cols * cell_w + (cols + 1) * pad
        sheet_h = actual_rows * cell_h + (actual_rows + 1) * pad
        canvas = Image.new("RGB", (sheet_w, sheet_h), (18, 18, 22))
        draw = ImageDraw.Draw(canvas)
        for i, (ts, fpath) in enumerate(batch):
            r, c = i // cols, i % cols
            x = pad + c * (cell_w + pad)
            y = pad + r * (cell_h + pad)
            with Image.open(fpath) as img:
                if img.size != (cell_w, cell_h):
                    img = img.resize((cell_w, cell_h))
                canvas.paste(img, (x, y))
            label = format_ts_precise(ts, show_decimal=True)
            bbox = draw.textbbox((0, 0), label, font=font)
            tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
            bx0, by0 = x + 6, y + 6
            draw.rectangle([bx0, by0, bx0 + tw + 12, by0 + th + 10], fill=(0, 0, 0))
            draw.text((bx0 + 6, by0 + 4), label, fill=(255, 240, 120), font=font)
        sheet_num = (s_idx // per_sheet) + 1
        out_path = storyboards_dir / f"{prefix}_{sheet_num:02d}.jpg"
        canvas.save(out_path, format="JPEG", quality=86)
        sheet_names.append(out_path.name)
    return sheet_names


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Ekstrak dialog bertimestamp, storyboard visual, puncak audio/SFX, dan drill-down adegan (Vigor Film v3.0)."
    )
    parser.add_argument("--video", required=True, help="Path file video film.")
    parser.add_argument("--out", required=True, help="Folder output paket analisis.")
    parser.add_argument("--sub", default=None, help="Path file subtitle eksternal (.srt/.ass/.vtt).")
    parser.add_argument(
        "--transcribe",
        action="store_true",
        help="Gunakan faster-whisper jika subtitle tidak ditemukan.",
    )
    parser.add_argument(
        "--whisper-model",
        default="small",
        help="Ukuran model faster-whisper (tiny/base/small/medium). Default: small.",
    )
    parser.add_argument(
        "--whisper-lang",
        default=None,
        help="Kode bahasa audio opsional untuk whisper (misal id, en, ja, ko).",
    )
    parser.add_argument(
        "--interval",
        type=float,
        default=45.0,
        help="Interval pengambilan frame storyboard dalam detik (bisa serapat 0.5s di mode focus). Default: 45.",
    )
    parser.add_argument(
        "--grid",
        default="4x4",
        help="Ukuran grid contact sheet (COLSxROWS). Default: 4x4.",
    )
    parser.add_argument(
        "--frame-width",
        type=int,
        default=480,
        help="Lebar tiap thumbnail frame di storyboard (px). Default: 480.",
    )
    parser.add_argument(
        "--chunk-minutes",
        type=int,
        default=15,
        help="Durasi tiap chunk transkrip dalam menit. Default: 15.",
    )
    parser.add_argument(
        "--focus",
        default=None,
        help="Rentang fokus tunggal START-END (contoh: 01:40:00-01:42:00) untuk storyboard rapat.",
    )
    parser.add_argument(
        "--zoom-ranges",
        default=None,
        help="Multi-rentang drill-down rapat dipisah koma (contoh: 00:12:30-00:13:30,01:05:10-01:06:10).",
    )
    parser.add_argument(
        "--zoom-step",
        type=float,
        default=2.0,
        help="Interval detik antar frame untuk --zoom-ranges (default: 2.0s, bisa 0.5–5.0s).",
    )
    parser.add_argument(
        "--detect-cuts",
        action="store_true",
        help="Deteksi batas cut kamera asli di dalam --focus atau --zoom-ranges lalu simpan ke scene_cuts.json.",
    )
    parser.add_argument(
        "--skip-audio-peaks",
        action="store_true",
        help="Lewati pemindaian otomatis puncak SFX/audio (sfx_peaks.json).",
    )
    parser.add_argument(
        "--only-frames",
        action="store_true",
        help="Hanya ekstrak storyboard/frame tanpa memproses ulang subtitle & audio peaks.",
    )
    args = parser.parse_args()

    for tool in ("ffmpeg", "ffprobe"):
        if shutil.which(tool) is None:
            print(f"[ERROR] '{tool}' tidak ditemukan di PATH. Install dengan: sudo apt-get install -y ffmpeg", file=sys.stderr)
            return 1

    video_path = Path(args.video).expanduser().resolve()
    if not video_path.exists():
        print(f"[ERROR] File video tidak ditemukan: {video_path}", file=sys.stderr)
        return 1

    out_dir = Path(args.out).expanduser().resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    meta = probe_video(video_path)
    (out_dir / "metadata.json").write_text(
        json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    duration = meta["duration_sec"]
    summary: dict[str, Any] = {
        "metadata": meta,
        "subtitle_source": None,
        "dialogue": None,
        "audio_peaks": None,
        "storyboards": [],
    }

    srt_entries: list[dict[str, Any]] = []
    # 1. Ekstraksi Subtitle / Transkrip
    if not args.only_frames and not args.zoom_ranges:
        srt_path = out_dir / "subtitles.srt"
        sub_ok = False
        if args.sub:
            src_sub = Path(args.sub).expanduser().resolve()
            if src_sub.exists() and convert_to_srt(src_sub, srt_path):
                summary["subtitle_source"] = f"external:{src_sub.name}"
                sub_ok = True
        if not sub_ok:
            best_stream = pick_best_subtitle_stream(meta["subtitle_streams"])
            if best_stream is not None:
                if extract_embedded_srt(video_path, best_stream["index"], srt_path):
                    summary["subtitle_source"] = (
                        f"embedded:stream_{best_stream['index']}({best_stream['language'] or 'unknown'})"
                    )
                    sub_ok = True
        if not sub_ok and args.transcribe:
            if transcribe_with_faster_whisper(
                video_path,
                out_dir,
                srt_path,
                model_size=args.whisper_model,
                language=args.whisper_lang,
            ):
                summary["subtitle_source"] = f"faster-whisper:{args.whisper_model}"
                sub_ok = True

        if sub_ok:
            srt_entries = parse_srt(srt_path)
            summary["dialogue"] = write_dialogue_outputs(
                srt_entries, out_dir, duration, chunk_minutes=args.chunk_minutes
            )
        else:
            summary["subtitle_source"] = "none"
            summary["warning"] = (
                "Tidak ditemukan subtitle eksternal maupun subtitle teks tertanam. "
                "Berikan --sub <file.srt> atau jalankan ulang dengan --transcribe."
            )

        # 1B. Auto-Deteksi Puncak SFX & Dramatic Silence Drops (v3.0)
        if not args.skip_audio_peaks and meta.get("audio_streams"):
            summary["audio_peaks"] = analyze_audio_peaks(video_path, out_dir, duration, srt_entries)

    # 2. Ekstraksi Frame & Storyboard (Mode Multi-Zoom Drill-Down atau Full/Focus)
    try:
        cols_s, rows_s = args.grid.lower().split("x")
        cols, rows = max(1, int(cols_s)), max(1, int(rows_s))
    except ValueError:
        cols, rows = 4, 4

    storyboards_dir = out_dir / "storyboards"

    if args.zoom_ranges:
        step = max(0.5, float(args.zoom_step))
        show_dec = step < 1.0 or (step % 1.0) != 0.0
        zoom_results: list[dict[str, Any]] = []
        all_cuts: dict[str, list[dict[str, Any]]] = {}

        for r_idx, raw_r in enumerate([x.strip() for x in args.zoom_ranges.split(",") if x.strip()], start=1):
            parts = raw_r.split("-")
            if len(parts) != 2:
                print(f"[PERINGATAN] Format rentang tidak valid dilewati: {raw_r}", file=sys.stderr)
                continue
            st_s = max(0.0, parse_ts(parts[0]))
            en_s = min(duration, parse_ts(parts[1]))
            if en_s <= st_s:
                continue

            ts_list: list[float] = []
            cur = st_s
            while cur <= en_s + 0.01:
                ts_list.append(round(cur, 2))
                cur += step

            tmp_z = out_dir / f"_tmp_zoom_{r_idx:02d}"
            tmp_z.mkdir(parents=True, exist_ok=True)
            ext_z: list[tuple[float, Path]] = []
            with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
                futs = [
                    pool.submit(
                        extract_single_frame,
                        video_path,
                        ts,
                        tmp_z / f"f_{i:05d}.jpg",
                        args.frame_width,
                    )
                    for i, ts in enumerate(ts_list)
                ]
                for fut in concurrent.futures.as_completed(futs):
                    ts, fp = fut.result()
                    if fp is not None:
                        ext_z.append((ts, fp))
            ext_z.sort(key=lambda item: item[0])
            tag = f"zoom_{r_idx:02d}_{format_ts(st_s).replace(':', '')}"
            z_sheets = build_storyboards_precise(
                ext_z, storyboards_dir, cols=cols, rows=rows, prefix=tag, show_decimal=show_dec
            )
            shutil.rmtree(tmp_z, ignore_errors=True)

            entry_info: dict[str, Any] = {
                "range": f"{format_ts(st_s)}-{format_ts(en_s)}",
                "step_sec": step,
                "frames": len(ext_z),
                "sheets": z_sheets,
            }
            if args.detect_cuts:
                cuts = detect_cuts_in_range(video_path, st_s, en_s)
                all_cuts[tag] = cuts
                entry_info["cuts_detected"] = len(cuts)
            zoom_results.append(entry_info)

        if args.detect_cuts and all_cuts:
            (out_dir / "scene_cuts.json").write_text(
                json.dumps(all_cuts, indent=2, ensure_ascii=False), encoding="utf-8"
            )
        summary["storyboards"] = {"mode": "zoom_ranges", "ranges": zoom_results}
        print(json.dumps(summary, indent=2, ensure_ascii=False))
        return 0

    start_sec = 2.0 if duration > 10 else 0.0
    end_sec = max(start_sec, duration - 2.0) if duration > 10 else duration
    prefix = "sheet"

    if args.focus:
        parts = args.focus.split("-")
        if len(parts) != 2:
            print("[ERROR] Format --focus harus START-END, misal 01:40:00-01:55:00", file=sys.stderr)
            return 1
        start_sec = max(0.0, parse_ts(parts[0]))
        end_sec = min(duration, parse_ts(parts[1]))
        prefix = f"focus_{format_ts(start_sec).replace(':', '')}"

    interval = max(0.5, float(args.interval))
    show_dec = interval < 1.0 or (interval % 1.0) != 0.0
    timestamps: list[float] = []
    t = start_sec
    while t <= end_sec + 0.01:
        timestamps.append(round(t, 2))
        t += interval
    if not timestamps:
        timestamps = [0.0]

    tmp_frames_dir = out_dir / "_tmp_frames"
    tmp_frames_dir.mkdir(parents=True, exist_ok=True)
    extracted: list[tuple[float, Path]] = []

    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        futs = [
            pool.submit(
                extract_single_frame,
                video_path,
                ts,
                tmp_frames_dir / f"frame_{idx:05d}.jpg",
                args.frame_width,
            )
            for idx, ts in enumerate(timestamps)
        ]
        for fut in concurrent.futures.as_completed(futs):
            ts, fpath = fut.result()
            if fpath is not None:
                extracted.append((ts, fpath))

    extracted.sort(key=lambda item: item[0])
    sheets = build_storyboards_precise(
        extracted, storyboards_dir, cols=cols, rows=rows, prefix=prefix, show_decimal=show_dec
    )
    shutil.rmtree(tmp_frames_dir, ignore_errors=True)

    cuts_out = None
    if args.focus and args.detect_cuts:
        cuts = detect_cuts_in_range(video_path, start_sec, end_sec)
        (out_dir / "scene_cuts.json").write_text(
            json.dumps({prefix: cuts}, indent=2, ensure_ascii=False), encoding="utf-8"
        )
        cuts_out = len(cuts)

    summary["storyboards"] = {
        "frames_extracted": len(extracted),
        "interval_sec": interval,
        "grid": f"{cols}x{rows}",
        "sheets": sheets,
        "cuts_detected": cuts_out,
    }

    (out_dir / "pack_summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
