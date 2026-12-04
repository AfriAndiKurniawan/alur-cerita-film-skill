#!/usr/bin/env python3
"""
Auto-mix audio Voice-Over (VO) dengan musik latar (BGM) dari YouTube Audio Library
menggunakan FFmpeg dengan:
- Looping BGM mulus (crossfade) mengikuti durasi penuh Voice-Over.
- Sidechain Auto-Ducking: volume musik otomatis mengecil lembut saat narator bicara,
  dan naik perlahan saat jeda agar terasa sinematik.
- Fade-in awal & fade-out penutup yang halus + normalisasi loudness standar YouTube (-14 LUFS).
"""

from __future__ import annotations

import argparse
import json
import math
import shutil
import subprocess
import sys
from pathlib import Path


def run_cmd(cmd: list[str], check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        check=check,
    )


def get_duration(audio_path: Path) -> float:
    res = run_cmd(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(audio_path),
        ]
    )
    return float(res.stdout.strip() or 0.0)


def build_looped_bgm(bgm_path: Path, target_sec: float, out_wav: Path, crossfade_sec: float = 2.0) -> None:
    bgm_dur = get_duration(bgm_path)
    if bgm_dur <= 1.0:
        raise RuntimeError(f"Durasi BGM terlalu pendek ({bgm_dur}s): {bgm_path}")

    # Jika satu lagu sudah cukup panjang, cukup trim & ubah ke 48kHz stereo
    if bgm_dur >= target_sec:
        run_cmd(
            [
                "ffmpeg",
                "-y",
                "-v",
                "error",
                "-i",
                str(bgm_path),
                "-t",
                f"{target_sec:.3f}",
                "-ar",
                "48000",
                "-ac",
                "2",
                str(out_wav),
            ]
        )
        return

    # Hitung berapa kali loop dibutuhkan dengan overlap crossfade
    cf = min(crossfade_sec, max(0.5, bgm_dur * 0.15))
    step = max(1.0, bgm_dur - cf)
    repeats = math.ceil((target_sec - cf) / step)
    repeats = max(2, repeats)

    # Buat input berulang & rangkai filter acrossfade agar sambungan mulus tanpa klik
    inputs: list[str] = []
    for _ in range(repeats):
        inputs.extend(["-i", str(bgm_path)])

    filter_parts: list[str] = []
    for i in range(repeats):
        filter_parts.append(f"[{i}:a]aformat=sample_rates=48000:channel_layouts=stereo[b{i}]")

    prev = "b0"
    for i in range(1, repeats):
        nxt = f"xf{i}"
        filter_parts.append(f"[{prev}][b{i}]acrossfade=d={cf:.2f}:c1=tri:c2=tri[{nxt}]")
        prev = nxt

    filter_parts.append(f"[{prev}]atrim=0:{target_sec:.3f},asetpts=PTS-STARTPTS[bgm_loop]")

    run_cmd(
        [
            "ffmpeg",
            "-y",
            "-v",
            "error",
            *inputs,
            "-filter_complex",
            ";".join(filter_parts),
            "-map",
            "[bgm_loop]",
            "-ar",
            "48000",
            "-ac",
            "2",
            str(out_wav),
        ]
    )


def mix_vo_and_bgm(
    vo_path: Path,
    bgm_path: Path,
    out_mp3: Path,
    bgm_volume_db: float = -17.0,
    duck_ratio: float = 4.5,
    fade_in_sec: float = 1.5,
    fade_out_sec: float = 3.0,
    tail_sec: float = 2.5,
) -> dict[str, object]:
    vo_dur = get_duration(vo_path)
    if vo_dur <= 0.5:
        raise RuntimeError(f"Durasi Voice-Over tidak valid ({vo_dur}s): {vo_path}")

    total_dur = vo_dur + max(0.5, tail_sec)
    tmp_bgm = out_mp3.with_name(f"_tmp_loop_{out_mp3.stem}.wav")
    build_looped_bgm(bgm_path, target_sec=total_dur, out_wav=tmp_bgm)

    fade_out_start = max(0.0, total_dur - fade_out_sec)

    # Filtergraph profesional:
    # 1. VO -> 48kHz stereo, dibagi 2 jalur (main mix & sidechain detector)
    # 2. BGM -> turunkan base volume (misal -17dB), lalu kompres lembut lewat sidechaincompress saat VO aktif
    # 3. Tambah fade-in awal & fade-out akhir pada BGM, gabung dengan VO, lalu loudnorm -14 LUFS (YouTube)
    filter_complex = (
        f"[0:a]aformat=sample_rates=48000:channel_layouts=stereo,apad=pad_dur={tail_sec:.2f},asplit=2[vo_main][vo_sc];"
        f"[1:a]aformat=sample_rates=48000:channel_layouts=stereo,"
        f"volume={bgm_volume_db:.1f}dB,"
        f"highpass=f=60,lowpass=f=14000,"
        f"afade=t=in:st=0:d={fade_in_sec:.2f},"
        f"afade=t=out:st={fade_out_start:.2f}:d={fade_out_sec:.2f}[bgm_base];"
        f"[bgm_base][vo_sc]sidechaincompress="
        f"threshold=0.025:ratio={duck_ratio:.1f}:attack=80:release=450:makeup=1[bgm_ducked];"
        f"[vo_main][bgm_ducked]amix=inputs=2:duration=first:dropout_transition=2:normalize=0,"
        f"loudnorm=I=-14:TP=-1.5:LRA=11[out_mix]"
    )

    try:
        run_cmd(
            [
                "ffmpeg",
                "-y",
                "-v",
                "error",
                "-i",
                str(vo_path),
                "-i",
                str(tmp_bgm),
                "-filter_complex",
                filter_complex,
                "-map",
                "[out_mix]",
                "-c:a",
                "libmp3lame",
                "-b:a",
                "192k",
                "-ar",
                "48000",
                "-ac",
                "2",
                str(out_mp3),
            ]
        )
    finally:
        tmp_bgm.unlink(missing_ok=True)

    final_dur = round(get_duration(out_mp3), 2)
    return {
        "vo_file": str(vo_path.name),
        "bgm_file": str(bgm_path.name),
        "output_file": str(out_mp3.name),
        "vo_duration_sec": round(vo_dur, 2),
        "final_duration_sec": final_dur,
        "bgm_volume_db": bgm_volume_db,
        "duck_ratio": duck_ratio,
        "loudness_target": "-14 LUFS (YouTube)",
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Campur Voice-Over dengan musik latar (BGM) YouTube Audio Library + Auto-Ducking."
    )
    parser.add_argument("--vo", required=True, help="Path file audio Voice-Over (.mp3/.wav).")
    parser.add_argument("--bgm", required=True, help="Path file musik latar BGM (.mp3/.wav).")
    parser.add_argument("--out", required=True, help="Path file output MP3 (misal voice_over_with_bgm.mp3).")
    parser.add_argument(
        "--bgm-db",
        type=float,
        default=-17.0,
        help="Volume dasar BGM dalam dB sebelum ducking (default: -17.0; makin kecil makin pelan).",
    )
    parser.add_argument(
        "--duck-ratio",
        type=float,
        default=4.5,
        help="Intensitas sidechain ducking saat narator bicara (default: 4.5).",
    )
    parser.add_argument(
        "--fade-in",
        type=float,
        default=1.5,
        help="Durasi fade-in BGM di awal (detik). Default: 1.5.",
    )
    parser.add_argument(
        "--fade-out",
        type=float,
        default=3.0,
        help="Durasi fade-out BGM di akhir (detik). Default: 3.0.",
    )
    parser.add_argument(
        "--tail",
        type=float,
        default=2.5,
        help="Ekstra musik penutup setelah VO selesai (detik). Default: 2.5.",
    )
    args = parser.parse_args()

    for tool in ("ffmpeg", "ffprobe"):
        if shutil.which(tool) is None:
            print(f"[ERROR] '{tool}' tidak ditemukan di PATH.", file=sys.stderr)
            return 1

    vo_path = Path(args.vo).expanduser().resolve()
    bgm_path = Path(args.bgm).expanduser().resolve()
    out_path = Path(args.out).expanduser().resolve()
    out_path.parent.mkdir(parents=True, exist_ok=True)

    if not vo_path.exists():
        print(f"[ERROR] File VO tidak ditemukan: {vo_path}", file=sys.stderr)
        return 1
    if not bgm_path.exists():
        print(f"[ERROR] File BGM tidak ditemukan: {bgm_path}", file=sys.stderr)
        return 1

    info = mix_vo_and_bgm(
        vo_path=vo_path,
        bgm_path=bgm_path,
        out_mp3=out_path,
        bgm_volume_db=args.bgm_db,
        duck_ratio=args.duck_ratio,
        fade_in_sec=args.fade_in,
        fade_out_sec=args.fade_out,
        tail_sec=args.tail,
    )
    print(json.dumps(info, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
