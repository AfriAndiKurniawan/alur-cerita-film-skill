#!/usr/bin/env python3
"""
Ekstraksi paket analisis film panjang (dialog bertimestamp + storyboard visual)
untuk skill Alur Cerita Film.

Fitur:
- Membaca metadata video (durasi, resolusi, stream audio & subtitle) via ffprobe.
- Mengambil subtitle dari file eksternal (--sub), track subtitle tertanam,
  atau transkripsi audio otomatis (--transcribe via faster-whisper).
- Memecah transkrip ke chunk per N menit agar mudah dibaca utuh oleh agen AI.
- Mengekstrak frame kunci dengan fast input seeking (sangat cepat untuk film 2+ jam)
  dan menyusunnya menjadi lembar storyboard grid (contact sheet) dengan label timestamp.
"""

from __future__ import annotations

import argparse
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


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Ekstrak dialog bertimestamp dan storyboard visual dari file film."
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
        default=50.0,
        help="Interval pengambilan frame storyboard dalam detik. Default: 50.",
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
        help="Rentang fokus START-END (contoh: 01:40:00-01:55:00) untuk storyboard rapat.",
    )
    parser.add_argument(
        "--only-frames",
        action="store_true",
        help="Hanya ekstrak storyboard/frame tanpa memproses ulang subtitle.",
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
        "storyboards": [],
    }

    # 1. Ekstraksi Subtitle / Transkrip
    if not args.only_frames:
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
            entries = parse_srt(srt_path)
            summary["dialogue"] = write_dialogue_outputs(
                entries, out_dir, duration, chunk_minutes=args.chunk_minutes
            )
        else:
            summary["subtitle_source"] = "none"
            summary["warning"] = (
                "Tidak ditemukan subtitle eksternal maupun subtitle teks tertanam. "
                "Berikan --sub <file.srt> atau jalankan ulang dengan --transcribe."
            )

    # 2. Ekstraksi Frame & Storyboard
    try:
        cols_s, rows_s = args.grid.lower().split("x")
        cols, rows = max(1, int(cols_s)), max(1, int(rows_s))
    except ValueError:
        cols, rows = 4, 4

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

    interval = max(1.0, float(args.interval))
    timestamps: list[float] = []
    t = start_sec
    while t <= end_sec:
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
    storyboards_dir = out_dir / "storyboards"
    sheets = build_storyboards(extracted, storyboards_dir, cols=cols, rows=rows, prefix=prefix)
    shutil.rmtree(tmp_frames_dir, ignore_errors=True)

    summary["storyboards"] = {
        "frames_extracted": len(extracted),
        "interval_sec": interval,
        "grid": f"{cols}x{rows}",
        "sheets": sheets,
    }

    (out_dir / "pack_summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
