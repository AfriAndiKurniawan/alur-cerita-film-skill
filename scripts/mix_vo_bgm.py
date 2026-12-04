#!/usr/bin/env python3
"""
Auto-Mix Voice-Over + Multi-BGM & Audio-Pivot Engine v3.0 — Vigor Film (Ala Mr.Babao).

Mendukung 2 mode:
1. Mode Multi-BGM Dinamis (STANDAR v3.0):
   --vo voice_over_full.mp3 --timeline timeline_manifest.json --bgm-map bgm_map.json --out voice_over_with_bgm.mp3
   - Mengganti lagu BGM otomatis mengikuti mood tiap babak (intro_upbeat, drama_piano,
     dark_suspense, action_epic, emotional_outro).
   - Otomatis mematikan BGM (fade-out bersih ke 0%) saat Silent-VO Cold Open, Title Card,
     jeda hitam dramatis, dan setiap Audio-Pivot Bridge (klip dialog/SFX asli film) —
     sehingga saat dirender bersama suara asli film hasilnya 100% sinematik tanpa tabrakan!
2. Mode Single-BGM (kompatibel v2.0):
   --vo voice_over_full.mp3 --bgm track.mp3 --out voice_over_with_bgm.mp3
   (opsional tetap menerima --timeline untuk mematikan BGM di mute_bgm_windows).

Kalibrasi Mixing ala Mr.Babao:
- Base BGM default -15.5 dB, sidechain ducking halus (ratio 3.5, release 420ms),
  loudness final -15.5 LUFS (hangat, dinamis, tidak flat).
"""

from __future__ import annotations

import argparse
import json
import math
import shutil
import subprocess
import sys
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
        ],
        check=False,
    )
    try:
        return float((res.stdout or "").strip() or 0.0)
    except ValueError:
        return 0.0


def build_looped_bgm(bgm_path: Path, target_sec: float, out_wav: Path, crossfade_sec: float = 2.0) -> None:
    bgm_dur = get_duration(bgm_path)
    if bgm_dur <= 1.0:
        raise RuntimeError(f"Durasi BGM terlalu pendek ({bgm_dur}s): {bgm_path}")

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
                "-c:a",
                "pcm_s16le",
                str(out_wav),
            ]
        )
        return

    cf = min(crossfade_sec, max(0.5, bgm_dur * 0.15))
    step = max(1.0, bgm_dur - cf)
    repeats = max(2, math.ceil((target_sec - cf) / step))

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
            "-c:a",
            "pcm_s16le",
            str(out_wav),
        ]
    )


def resolve_mood_entry(bgm_map: dict[str, Any], mood: str, default_db: float) -> tuple[Path, float]:
    moods = bgm_map.get("moods") or {}
    entry = moods.get(mood)
    if entry is None:
        fallback_key = bgm_map.get("fallback_mood")
        if fallback_key and fallback_key in moods:
            entry = moods[fallback_key]
        elif moods:
            entry = next(iter(moods.values()))
        else:
            raise RuntimeError("bgm_map.json tidak memiliki daftar 'moods' yang valid.")

    if isinstance(entry, str):
        p = Path(entry).expanduser().resolve()
        vol = default_db
    else:
        p = Path(str(entry["file"])).expanduser().resolve()
        vol = float(entry.get("volume_db", default_db))

    if not p.exists():
        raise RuntimeError(f"File BGM untuk mood '{mood}' tidak ditemukan: {p}")
    return p, vol


def build_multi_bgm_master(
    timeline: dict[str, Any],
    bgm_map: dict[str, Any],
    total_dur: float,
    out_wav: Path,
    default_bgm_db: float,
    tail_sec: float,
    fade_out_final: float,
) -> list[dict[str, Any]]:
    raw_spans = list(timeline.get("bgm_spans") or [])
    if not raw_spans:
        raise RuntimeError("timeline_manifest.json tidak memiliki 'bgm_spans'. Pastikan tiap segmen memiliki 'bgm_mood'.")

    tmp_dir = out_wav.parent / f"_tmp_multibgm_{out_wav.stem}"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    span_wavs: list[tuple[Path, float, dict[str, Any]]] = []

    try:
        n_spans = len(raw_spans)
        for idx, sp in enumerate(raw_spans):
            mood = str(sp.get("mood") or "").strip()
            st = max(0.0, float(sp.get("start_sec", 0.0)))
            en = float(sp.get("end_sec", st))
            is_last = idx == n_spans - 1

            # Perpanjang span terakhir hingga total_dur (termasuk tail musik penutup)
            if is_last:
                en = max(en, total_dur)

            # Cek apakah langsung menempel dengan span sebelum/sesudah (tanpa mute_window)
            touches_prev = idx > 0 and (st - float(raw_spans[idx - 1]["end_sec"])) < 0.75
            touches_next = (not is_last) and (float(raw_spans[idx + 1]["start_sec"]) - en) < 0.75

            if touches_prev:
                st = max(0.0, st - 0.55)
            if touches_next:
                en = min(total_dur, en + 0.55)

            dur = round(en - st, 3)
            if dur < 0.4:
                continue

            bgm_file, vol_db = resolve_mood_entry(bgm_map, mood, default_bgm_db)
            raw_loop = tmp_dir / f"loop_{idx:02d}.wav"
            build_looped_bgm(bgm_file, target_sec=dur, out_wav=raw_loop)

            # Fade-in cepat & punchy untuk intro_upbeat pasca Cold Open, lembut untuk drama/outro
            if "intro" in mood.lower() and not touches_prev:
                fi = min(0.30, dur * 0.25)
            elif touches_prev:
                fi = min(1.0, dur * 0.35)
            else:
                fi = min(0.85, dur * 0.30)

            if is_last:
                fo = min(fade_out_final, dur * 0.45)
            elif touches_next:
                fo = min(1.0, dur * 0.35)
            else:
                fo = min(0.65, dur * 0.30)

            fo_st = max(0.0, dur - fo)
            shaped_wav = tmp_dir / f"span_{idx:02d}.wav"
            run_cmd(
                [
                    "ffmpeg",
                    "-y",
                    "-v",
                    "error",
                    "-i",
                    str(raw_loop),
                    "-af",
                    (
                        f"aformat=sample_rates=48000:channel_layouts=stereo,"
                        f"volume={vol_db:.1f}dB,highpass=f=60,lowpass=f=14500,"
                        f"afade=t=in:st=0:d={fi:.2f},"
                        f"afade=t=out:st={fo_st:.3f}:d={fo:.2f}"
                    ),
                    "-c:a",
                    "pcm_s16le",
                    str(shaped_wav),
                ]
            )
            raw_loop.unlink(missing_ok=True)
            span_wavs.append(
                (
                    shaped_wav,
                    st,
                    {
                        "mood": mood,
                        "file": bgm_file.name,
                        "start_sec": round(st, 2),
                        "end_sec": round(en, 2),
                        "volume_db": vol_db,
                    },
                )
            )

        if not span_wavs:
            raise RuntimeError("Tidak ada span BGM valid yang dihasilkan.")

        # Gabung semua span ke bed stereo 48kHz sepanjang total_dur
        cmd = [
            "ffmpeg",
            "-y",
            "-v",
            "error",
            "-f",
            "lavfi",
            "-t",
            f"{total_dur:.3f}",
            "-i",
            "anullsrc=r=48000:cl=stereo",
        ]
        fc_parts: list[str] = ["[0:a]aformat=sample_rates=48000:channel_layouts=stereo[bed]"]
        mix_labels = ["[bed]"]

        for i, (sw, st, _) in enumerate(span_wavs, start=1):
            cmd.extend(["-i", str(sw)])
            delay_ms = int(round(st * 1000))
            if delay_ms > 0:
                fc_parts.append(f"[{i}:a]adelay={delay_ms}|{delay_ms}[s{i}]")
            else:
                fc_parts.append(f"[{i}:a]anull[s{i}]")
            mix_labels.append(f"[s{i}]")

        fc_parts.append(
            f"{''.join(mix_labels)}amix=inputs={len(mix_labels)}:duration=first:dropout_transition=0:normalize=0[bgm_master]"
        )
        cmd.extend(
            [
                "-filter_complex",
                ";".join(fc_parts),
                "-map",
                "[bgm_master]",
                "-t",
                f"{total_dur:.3f}",
                "-ar",
                "48000",
                "-ac",
                "2",
                "-c:a",
                "pcm_s16le",
                str(out_wav),
            ]
        )
        run_cmd(cmd)
        return [meta for _, _, meta in span_wavs]
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


def build_single_bgm_with_mutes(
    bgm_path: Path,
    total_dur: float,
    out_wav: Path,
    bgm_volume_db: float,
    fade_in_sec: float,
    fade_out_sec: float,
    mute_windows: list[dict[str, Any]],
) -> None:
    tmp_loop = out_wav.with_name(f"_tmp_rawloop_{out_wav.stem}.wav")
    build_looped_bgm(bgm_path, target_sec=total_dur, out_wav=tmp_loop)
    fade_out_start = max(0.0, total_dur - fade_out_sec)

    af_parts = [
        "aformat=sample_rates=48000:channel_layouts=stereo",
        f"volume={bgm_volume_db:.1f}dB",
        "highpass=f=60",
        "lowpass=f=14500",
        f"afade=t=in:st=0:d={fade_in_sec:.2f}",
        f"afade=t=out:st={fade_out_start:.3f}:d={fade_out_sec:.2f}",
    ]
    # Jika ada mute_bgm_windows dari timeline_manifest.json, turunkan volume BGM mulus ke 0 di rentang tsb
    for mw in mute_windows:
        ms = float(mw.get("start_sec", 0.0))
        me = float(mw.get("end_sec", ms))
        if me - ms >= 0.4:
            ramp = 0.45
            # Ekspresi volume mulus: turun ramp detik sebelum ms, 0 di [ms..me], naik ramp detik sesudah me
            expr = (
                f"if(between(t,{ms:.3f},{me:.3f}),0,"
                f"if(between(t,{max(0.0, ms-ramp):.3f},{ms:.3f}),({ms:.3f}-t)/{ramp:.2f},"
                f"if(between(t,{me:.3f},{me+ramp:.3f}),(t-{me:.3f})/{ramp:.2f},1)))"
            )
            af_parts.append(f"volume='{expr}':eval=frame")

    try:
        run_cmd(
            [
                "ffmpeg",
                "-y",
                "-v",
                "error",
                "-i",
                str(tmp_loop),
                "-af",
                ",".join(af_parts),
                "-ar",
                "48000",
                "-ac",
                "2",
                "-c:a",
                "pcm_s16le",
                str(out_wav),
            ]
        )
    finally:
        tmp_loop.unlink(missing_ok=True)


def mix_vo_with_bgm_master(
    vo_path: Path,
    bgm_master_wav: Path,
    out_mp3: Path,
    duck_ratio: float = 3.5,
    tail_sec: float = 2.5,
    lufs_target: float = -15.5,
) -> None:
    filter_complex = (
        f"[0:a]aformat=sample_rates=48000:channel_layouts=stereo,apad=pad_dur={tail_sec:.2f},asplit=2[vo_main][vo_sc];"
        f"[1:a]aformat=sample_rates=48000:channel_layouts=stereo[bgm_base];"
        f"[bgm_base][vo_sc]sidechaincompress="
        f"threshold=0.025:ratio={duck_ratio:.1f}:attack=70:release=420:makeup=1[bgm_ducked];"
        f"[vo_main][bgm_ducked]amix=inputs=2:duration=first:dropout_transition=2:normalize=0,"
        f"loudnorm=I={lufs_target:.1f}:TP=-1.5:LRA=9[out_mix]"
    )
    run_cmd(
        [
            "ffmpeg",
            "-y",
            "-v",
            "error",
            "-i",
            str(vo_path),
            "-i",
            str(bgm_master_wav),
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


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Campur Voice-Over dengan Multi-BGM Dinamis (v3.0 ala Mr.Babao) atau Single-BGM + Auto-Ducking."
    )
    parser.add_argument("--vo", required=True, help="Path file audio Voice-Over (voice_over_full.mp3).")
    parser.add_argument("--out", required=True, help="Path file output MP3 (voice_over_with_bgm.mp3).")
    parser.add_argument("--bgm", default=None, help="Mode Single-BGM: path 1 file musik latar.")
    parser.add_argument("--timeline", default=None, help="Path timeline_manifest.json dari generate_vo.py v3.0.")
    parser.add_argument("--bgm-map", default=None, help="Mode Multi-BGM: path bgm_map.json (peta mood -> file BGM).")
    parser.add_argument(
        "--bgm-db",
        type=float,
        default=-15.5,
        help="Volume dasar BGM dalam dB sebelum ducking (default: -15.5 ala Mr.Babao).",
    )
    parser.add_argument(
        "--duck-ratio",
        type=float,
        default=3.5,
        help="Intensitas sidechain ducking saat narator bicara (default: 3.5).",
    )
    parser.add_argument("--fade-in", type=float, default=1.2, help="Fade-in BGM awal (single mode). Default: 1.2.")
    parser.add_argument("--fade-out", type=float, default=2.8, help="Fade-out BGM penutup (detik). Default: 2.8.")
    parser.add_argument("--tail", type=float, default=2.5, help="Ekstra musik penutup setelah VO selesai (detik). Default: 2.5.")
    parser.add_argument("--lufs", type=float, default=-15.5, help="Target loudness LUFS (default: -15.5).")
    args = parser.parse_args()

    for tool in ("ffmpeg", "ffprobe"):
        if shutil.which(tool) is None:
            print(f"[ERROR] '{tool}' tidak ditemukan di PATH.", file=sys.stderr)
            return 1

    vo_path = Path(args.vo).expanduser().resolve()
    out_path = Path(args.out).expanduser().resolve()
    out_path.parent.mkdir(parents=True, exist_ok=True)

    if not vo_path.exists():
        print(f"[ERROR] File VO tidak ditemukan: {vo_path}", file=sys.stderr)
        return 1

    vo_dur = get_duration(vo_path)
    if vo_dur <= 0.5:
        print(f"[ERROR] Durasi VO tidak valid ({vo_dur}s): {vo_path}", file=sys.stderr)
        return 1

    total_dur = round(vo_dur + max(0.5, args.tail), 3)
    tmp_bgm_master = out_path.with_name(f"_tmp_bgmmaster_{out_path.stem}.wav")

    timeline: dict[str, Any] | None = None
    if args.timeline:
        tl_path = Path(args.timeline).expanduser().resolve()
        if not tl_path.exists():
            print(f"[ERROR] timeline_manifest.json tidak ditemukan: {tl_path}", file=sys.stderr)
            return 1
        timeline = json.loads(tl_path.read_text(encoding="utf-8"))

    mode = "single"
    spans_used: list[dict[str, Any]] = []
    bgm_label = ""

    try:
        if args.bgm_map:
            if timeline is None:
                print("[ERROR] --bgm-map membutuhkan --timeline <timeline_manifest.json>.", file=sys.stderr)
                return 1
            bm_path = Path(args.bgm_map).expanduser().resolve()
            if not bm_path.exists():
                print(f"[ERROR] bgm_map.json tidak ditemukan: {bm_path}", file=sys.stderr)
                return 1
            bgm_map = json.loads(bm_path.read_text(encoding="utf-8"))
            default_db = float(bgm_map.get("default_bgm_db", args.bgm_db))
            spans_used = build_multi_bgm_master(
                timeline=timeline,
                bgm_map=bgm_map,
                total_dur=total_dur,
                out_wav=tmp_bgm_master,
                default_bgm_db=default_db,
                tail_sec=args.tail,
                fade_out_final=args.fade_out,
            )
            mode = "multi_bgm"
            bgm_label = bm_path.name
        elif args.bgm:
            bgm_path = Path(args.bgm).expanduser().resolve()
            if not bgm_path.exists():
                print(f"[ERROR] File BGM tidak ditemukan: {bgm_path}", file=sys.stderr)
                return 1
            mute_wins = list((timeline or {}).get("mute_bgm_windows") or [])
            build_single_bgm_with_mutes(
                bgm_path=bgm_path,
                total_dur=total_dur,
                out_wav=tmp_bgm_master,
                bgm_volume_db=args.bgm_db,
                fade_in_sec=args.fade_in,
                fade_out_sec=args.fade_out,
                mute_windows=mute_wins,
            )
            bgm_label = bgm_path.name
        else:
            print("[ERROR] Wajib mengisi --bgm-map + --timeline (Multi-BGM) atau --bgm (Single-BGM).", file=sys.stderr)
            return 1

        mix_vo_with_bgm_master(
            vo_path=vo_path,
            bgm_master_wav=tmp_bgm_master,
            out_mp3=out_path,
            duck_ratio=args.duck_ratio,
            tail_sec=args.tail,
            lufs_target=args.lufs,
        )
    finally:
        tmp_bgm_master.unlink(missing_ok=True)

    info = {
        "mode": mode,
        "vo_file": vo_path.name,
        "bgm_source": bgm_label,
        "output_file": out_path.name,
        "vo_duration_sec": round(vo_dur, 2),
        "final_duration_sec": round(get_duration(out_path), 2),
        "bgm_spans_used": spans_used,
        "duck_ratio": args.duck_ratio,
        "loudness_target": f"{args.lufs:.1f} LUFS",
    }
    print(json.dumps(info, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
