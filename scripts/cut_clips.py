#!/usr/bin/env python3
"""
Auto-potong klip video pendek per adegan dari clips_plan.json + ekstrak kandidat
thumbnail + buat manifest CSV dan arsip ZIP siap upload ke Google Drive.
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path
from typing import Any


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


def get_duration(video_path: Path) -> float:
    res = run_cmd(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(video_path),
        ]
    )
    return float(res.stdout.strip() or 0.0)


def extract_thumbnail(video_path: Path, timestamp: float, out_path: Path) -> bool:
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
        "-q:v",
        "2",
        str(out_path),
    ]
    res = run_cmd(cmd, check=False)
    return res.returncode == 0 and out_path.exists()


def cut_clip(
    video_path: Path,
    start_sec: float,
    duration_sec: float,
    out_path: Path,
    mute: bool = True,
    safe_edit: bool = False,
    max_width: int | None = None,
) -> bool:
    # Seek akurat: fast seek sedikit sebelum start, lalu trim presisi
    pre_seek = max(0.0, start_sec - 2.0)
    fine_seek = start_sec - pre_seek

    vf_filters: list[str] = []
    if safe_edit:
        # Zoom halus 1.04x + crop ke rasio asli (dimensi genap) + sedikit penyesuaian kontras/saturasi
        vf_filters.append("scale=iw*1.04:ih*1.04,crop=trunc(iw/1.04/2)*2:trunc(ih/1.04/2)*2")
        vf_filters.append("eq=contrast=1.03:saturation=1.05")
    if max_width and max_width > 0:
        vf_filters.append(f"scale='trunc(min({max_width},iw)/2)*2':-2")
    vf_filters.append("scale=trunc(iw/2)*2:trunc(ih/2)*2")

    cmd = [
        "ffmpeg",
        "-y",
        "-v",
        "error",
        "-ss",
        f"{pre_seek:.3f}",
        "-i",
        str(video_path),
        "-ss",
        f"{fine_seek:.3f}",
        "-t",
        f"{duration_sec:.3f}",
        "-vf",
        ",".join(vf_filters),
        "-c:v",
        "libx264",
        "-preset",
        "fast",
        "-crf",
        "21",
        "-pix_fmt",
        "yuv420p",
        "-map_metadata",
        "-1",
        "-movflags",
        "+faststart",
    ]

    if mute:
        cmd.append("-an")
    else:
        cmd.extend(["-c:a", "aac", "-b:a", "128k"])

    cmd.append(str(out_path))
    res = run_cmd(cmd, check=False)
    if res.returncode != 0:
        out_path.unlink(missing_ok=True)
        print(f"[ERROR] Gagal memotong {out_path.name}: {res.stderr.strip()}", file=sys.stderr)
        return False
    return out_path.exists() and out_path.stat().st_size > 0


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Auto-cut klip pendek dari clips_plan.json untuk konten YouTube Alur Cerita Film."
    )
    parser.add_argument("--video", required=True, help="Path file video film sumber.")
    parser.add_argument("--plan", required=True, help="Path file clips_plan.json.")
    parser.add_argument("--out", required=True, help="Folder output untuk menyimpan klip & thumbnail.")
    parser.add_argument(
        "--mute",
        action="store_true",
        default=True,
        help="Hapus audio asli film pada klip output (default: aktif).",
    )
    parser.add_argument(
        "--keep-audio",
        action="store_true",
        help="Pertahankan audio asli film pada klip output.",
    )
    parser.add_argument(
        "--safe-edit",
        action="store_true",
        help="Terapkan transformasi visual ringan (zoom/crop 1.04x + warna halus + hapus metadata).",
    )
    parser.add_argument(
        "--max-width",
        type=int,
        default=1280,
        help="Lebar maksimum video klip (px), 0 untuk resolusi asli. Default: 1280 (720p).",
    )
    parser.add_argument(
        "--concat",
        action="store_true",
        help="Gabungkan semua klip menjadi satu video preview rough-cut (rough_cut_preview.mp4).",
    )
    parser.add_argument(
        "--no-zip",
        action="store_true",
        help="Jangan buat arsip clips_all.zip.",
    )
    args = parser.parse_args()

    for tool in ("ffmpeg", "ffprobe"):
        if shutil.which(tool) is None:
            print(f"[ERROR] '{tool}' tidak ditemukan di PATH.", file=sys.stderr)
            return 1

    video_path = Path(args.video).expanduser().resolve()
    plan_path = Path(args.plan).expanduser().resolve()
    out_dir = Path(args.out).expanduser().resolve()

    if not video_path.exists():
        print(f"[ERROR] File video tidak ditemukan: {video_path}", file=sys.stderr)
        return 1
    if not plan_path.exists():
        print(f"[ERROR] File clips_plan.json tidak ditemukan: {plan_path}", file=sys.stderr)
        return 1

    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    video_duration = get_duration(video_path)
    mute = not args.keep_audio

    clips_dir = out_dir / "clips"
    thumbs_dir = out_dir / "thumbnails"
    clips_dir.mkdir(parents=True, exist_ok=True)
    thumbs_dir.mkdir(parents=True, exist_ok=True)

    # 1. Ekstrak kandidat thumbnail
    thumbs_created: list[str] = []
    for idx, tf in enumerate(plan.get("thumbnail_frames", []), start=1):
        ts = parse_ts(tf.get("timestamp", "00:00:00"))
        if ts > video_duration:
            ts = max(0.0, video_duration - 1.0)
        fname = tf.get("filename") or f"thumb_{idx:02d}.jpg"
        out_thumb = thumbs_dir / Path(fname).name
        if extract_thumbnail(video_path, ts, out_thumb):
            thumbs_created.append(out_thumb.name)

    # 2. Potong setiap klip
    manifest_rows: list[dict[str, Any]] = []
    created_clips: list[Path] = []
    skipped: list[dict[str, Any]] = []

    for idx, item in enumerate(plan.get("clips", []), start=1):
        clip_id = sanitize_filename(str(item.get("id") or f"clip_{idx:03d}"))
        start_sec = max(0.0, parse_ts(item["start"]))
        end_sec = min(video_duration, parse_ts(item["end"]))
        dur = round(end_sec - start_sec, 3)

        if dur <= 0.3:
            skipped.append({"id": clip_id, "reason": f"durasi tidak valid ({dur}s)"})
            continue

        out_clip = clips_dir / f"{clip_id}.mp4"
        ok = cut_clip(
            video_path=video_path,
            start_sec=start_sec,
            duration_sec=dur,
            out_path=out_clip,
            mute=mute,
            safe_edit=args.safe_edit,
            max_width=args.max_width if args.max_width > 0 else None,
        )
        if ok:
            created_clips.append(out_clip)
            manifest_rows.append(
                {
                    "order": idx,
                    "id": clip_id,
                    "segment": item.get("segment", ""),
                    "filename": out_clip.name,
                    "start": format_ts(start_sec),
                    "end": format_ts(end_sec),
                    "duration_sec": round(dur, 2),
                    "description": item.get("description", ""),
                    "vo_cue": item.get("vo_cue", ""),
                }
            )
        else:
            skipped.append({"id": clip_id, "reason": "ffmpeg gagal"})

    # 3. Tulis manifest CSV
    manifest_path = out_dir / "clips_manifest.csv"
    with manifest_path.open("w", encoding="utf-8", newline="") as f:
        fieldnames = [
            "order",
            "id",
            "segment",
            "filename",
            "start",
            "end",
            "duration_sec",
            "description",
            "vo_cue",
        ]
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(manifest_rows)

    # 4. Opsional rough-cut concat preview
    concat_file = None
    if args.concat and created_clips:
        list_txt = out_dir / "_concat_list.txt"
        with list_txt.open("w", encoding="utf-8") as f:
            for cp in created_clips:
                safe_p = str(cp).replace("'", "'\\''")
                f.write(f"file '{safe_p}'\n")
        preview_path = out_dir / "rough_cut_preview.mp4"
        res = run_cmd(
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
                str(list_txt),
                "-c",
                "copy",
                str(preview_path),
            ],
            check=False,
        )
        list_txt.unlink(missing_ok=True)
        if res.returncode == 0 and preview_path.exists():
            concat_file = preview_path.name

    # 5. Buat arsip ZIP (tanpa kompresi ulang MP4 agar cepat & siap 1-klik unduh dari Drive)
    zip_name = None
    if not args.no_zip and created_clips:
        zip_path = out_dir / "clips_all.zip"
        with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_STORED) as zf:
            for cp in created_clips:
                zf.write(cp, arcname=f"clips/{cp.name}")
            zf.write(manifest_path, arcname="clips_manifest.csv")
        zip_name = zip_path.name

    result = {
        "video_duration_hms": format_ts(video_duration),
        "clips_created": len(created_clips),
        "clips_skipped": skipped,
        "thumbnails_created": thumbs_created,
        "manifest_csv": manifest_path.name,
        "rough_cut_preview": concat_file,
        "zip_archive": zip_name,
        "mute": mute,
        "safe_edit": args.safe_edit,
    }
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
