#!/usr/bin/env python3
"""
Generator audio Voice-Over (VO) otomatis menggunakan Google AI Studio
(Gemini 3.8 Flash TTS / Gemini 3.8 Flash-Lite TTS) untuk skill Alur Cerita Film.

Fitur:
- Menggunakan endpoint resmi Gemini API v1beta dengan speechMetadata.style dan tag jeda (<short pause>, <sigh>, dll).
- Membaca API key dari environment variable (prioritas: GEMINI_TTS_API_KEY -> GOOGLE_AI_STUDIO_API_KEY -> GEMINI_API_KEY).
- Memecah segmen panjang secara cerdas di batas kalimat agar stabil dan tidak terpotong.
- Retry otomatis dengan backoff saat rate limit (HTTP 429/503) + dukungan --resume.
- Post-processing FFmpeg: trim fade-out halus, ekspor MP3 per segmen, gabung jadi voice_over_full.mp3 dengan jeda antar segmen, dan buat vo_manifest.csv berisi durasi & timestamp presisi.
"""

from __future__ import annotations

import argparse
import base64
import csv
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any


TONE_STYLE_PRESETS: dict[str, str] = {
    "santai_dramatis": (
        "brisk engaging conversational Indonesian male podcaster, snappy flowing storytelling pace, "
        "clear confident delivery, minimal pauses, grounded and never theatrical"
    ),
    "misterius_tegang": (
        "focused grounded Indonesian male storyteller, crisp steady pacing, "
        "natural understated suspense, minimal pauses, never theatrical or exaggerated"
    ),
    "komedi_roasting": (
        "casual lively Indonesian male podcaster, snappy conversational pacing, "
        "subtle witty delivery, flowing and never exaggerated"
    ),
    "serius_analitis": (
        "clear composed Indonesian male podcast host, crisp measured pacing, "
        "thoughtful grounded tone, natural flowing delivery"
    ),
}

DEFAULT_MODEL = "gemini-3.8-flash-tts"
DEFAULT_VOICE = "id-id-podcaster-1"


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


def sanitize_filename(name: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9_\-]+", "_", name.strip())
    return cleaned.strip("_") or "segment"


def get_api_key() -> str:
    for env_name in ("GEMINI_TTS_API_KEY", "GOOGLE_AI_STUDIO_API_KEY", "GEMINI_API_KEY"):
        val = os.environ.get(env_name, "").strip()
        if val:
            return val
    return ""


def get_audio_duration(audio_path: Path) -> float:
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
        return float(res.stdout.strip() or 0.0)
    except ValueError:
        return 0.0


def split_text_chunks(text: str, max_chars: int = 1400) -> list[str]:
    text = re.sub(r"\s+", " ", text).strip()
    if not text:
        return []
    if len(text) <= max_chars:
        return [text]

    sentences = re.split(r"(?<=[.!?])\s+", text)
    chunks: list[str] = []
    buf = ""
    for sent in sentences:
        if not buf:
            buf = sent
        elif len(buf) + 1 + len(sent) <= max_chars:
            buf = f"{buf} {sent}"
        else:
            chunks.append(buf)
            buf = sent
    if buf:
        chunks.append(buf)

    # Jika masih ada satu kalimat super panjang, potong di koma/spasi
    final_chunks: list[str] = []
    for ch in chunks:
        if len(ch) <= max_chars:
            final_chunks.append(ch)
        else:
            words = ch.split(" ")
            cur = ""
            for w in words:
                if len(cur) + 1 + len(w) <= max_chars:
                    cur = f"{cur} {w}".strip()
                else:
                    if cur:
                        final_chunks.append(cur)
                    cur = w
            if cur:
                final_chunks.append(cur)
    return final_chunks


def build_voice_config(voice: str) -> dict[str, Any]:
    # Mendukung prebuilt voiceName (misal Charon, Kore, Puck) maupun stored custom voice ID (voice_...)
    if voice.startswith("voice_") or voice.startswith("voicekey_"):
        return {"voice": voice}
    return {"prebuiltVoiceConfig": {"voiceName": voice}}


def call_gemini_tts(
    api_key: str,
    model: str,
    voice: str,
    text: str,
    style: str,
    max_retries: int = 6,
) -> tuple[bytes, str]:
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    part: dict[str, Any] = {"text": text}
    if style:
        part["speechMetadata"] = {"style": style}

    payload = {
        "contents": [{"parts": [part]}],
        "generationConfig": {
            "responseModalities": ["AUDIO"],
            "speechConfig": {"voiceConfig": build_voice_config(voice)},
        },
    }
    data_bytes = json.dumps(payload).encode("utf-8")

    last_err = ""
    for attempt in range(1, max_retries + 1):
        req = urllib.request.Request(
            url,
            data=data_bytes,
            headers={
                "Content-Type": "application/json",
                "x-goog-api-key": api_key,
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=150) as resp:
                body = json.loads(resp.read().decode("utf-8"))
            cands = body.get("candidates") or []
            if not cands:
                raise RuntimeError(f"Respon tanpa kandidat audio: {str(body)[:300]}")
            parts = cands[0].get("content", {}).get("parts") or []
            for p in parts:
                inline = p.get("inlineData") or p.get("inline_data")
                if inline and inline.get("data"):
                    raw_audio = base64.b64decode(inline["data"])
                    mime = inline.get("mimeType") or inline.get("mime_type") or "audio/wav"
                    return raw_audio, mime
            raise RuntimeError(f"Tidak ditemukan inlineData audio pada respon: {str(body)[:300]}")
        except urllib.error.HTTPError as e:
            err_body = e.read().decode("utf-8", errors="replace")[:800]
            last_err = f"HTTP {e.code}: {err_body}"
            # Jika kuota harian (RPD) Free Tier gemini-3.8-flash-tts habis, langsung fallback ke lite-tts
            if (
                e.code == 429
                and model == "gemini-3.8-flash-tts"
                and ("per day" in err_body.lower() or "free_tier_requests" in err_body.lower())
            ):
                print(
                    "[INFO] Kuota harian gemini-3.8-flash-tts habis — otomatis beralih ke "
                    "gemini-3.8-flash-lite-tts (suara tetap sama)...",
                    file=sys.stderr,
                    flush=True,
                )
                return call_gemini_tts(
                    api_key=api_key,
                    model="gemini-3.8-flash-lite-tts",
                    voice=voice,
                    text=text,
                    style=style,
                    max_retries=max_retries,
                )
            if e.code in (429, 500, 502, 503, 504) and attempt < max_retries:
                m_delay = re.search(r'"retryDelay"\s*:\s*"(\d+(?:\.\d+)?)s"', err_body)
                if m_delay:
                    wait_s = max(15, min(70, int(float(m_delay.group(1))) + 3))
                elif e.code == 429:
                    wait_s = min(65, 22 * attempt)
                else:
                    wait_s = min(60, 6 * (2 ** (attempt - 1)))
                print(
                    f"[INFO] Rate limit/server sibuk ({e.code}), coba lagi dalam {wait_s}s "
                    f"(percobaan {attempt}/{max_retries})...",
                    file=sys.stderr,
                    flush=True,
                )
                time.sleep(wait_s)
                continue
            raise RuntimeError(last_err) from e
        except Exception as e:
            last_err = str(e)
            if attempt < max_retries:
                wait_s = 5 * attempt
                time.sleep(wait_s)
                continue
            raise RuntimeError(last_err) from e

    raise RuntimeError(last_err or "Gagal menghubungi Gemini TTS API")


def write_raw_audio(raw_bytes: bytes, mime: str, target_wav: Path) -> None:
    if raw_bytes[:4] == b"RIFF" or "wav" in mime.lower():
        target_wav.write_bytes(raw_bytes)
        return
    # Fallback jika raw PCM L16 24kHz mono
    tmp_pcm = target_wav.with_suffix(".pcm")
    tmp_pcm.write_bytes(raw_bytes)
    run_cmd(
        [
            "ffmpeg",
            "-y",
            "-v",
            "error",
            "-f",
            "s16le",
            "-ar",
            "24000",
            "-ac",
            "1",
            "-i",
            str(tmp_pcm),
            str(target_wav),
        ]
    )
    tmp_pcm.unlink(missing_ok=True)


def compute_adaptive_pause_ms(seg: dict[str, Any], default_pause_ms: int, is_last: bool) -> int:
    if is_last:
        return 0
    # Jika segmen punya jeda khusus untuk sisipan dialog asli film (misal 2.5–4.0 detik)
    if seg.get("dialogue_break_sec") is not None:
        return max(0, int(round(float(seg["dialogue_break_sec"]) * 1000)))
    if "pause_after_ms" in seg and seg["pause_after_ms"] is not None:
        return max(0, int(seg["pause_after_ms"]))
    label = f"{seg.get('id', '')} {seg.get('title', '')}".lower()
    if "hook" in label:
        return 360
    if any(k in label for k in ("klimaks", "twist", "climax", "ending")):
        return 400
    return max(0, default_pause_ms)


def clean_and_encode_segment(
    wav_parts: list[Path],
    out_mp3: Path,
    trim_tail_ms: int = 35,
    pause_between_parts_ms: int = 140,
    tighten_silence: bool = True,
    remove_breaths: bool = True,
    speed: float = 1.0,
) -> None:
    cleaned_parts: list[Path] = []
    for idx, wp in enumerate(wav_parts):
        dur = get_audio_duration(wp)
        c_wav = wp.with_name(f"{wp.stem}_clean_{idx}.wav")
        # 1. Potong ujung sangat halus (~35ms) dari trailing static
        trim_sec = max(0.2, dur - (trim_tail_ms / 1000.0)) if dur > 0.5 else dur
        af_chain = [f"atrim=0:{trim_sec:.3f}"]

        # 2. Hilangkan suara tarikan napas & gemuruh rendah tanpa memotong konsonan bicara
        if remove_breaths:
            af_chain.append("highpass=f=85")
            af_chain.append("agate=threshold=-33dB:ratio=4:attack=6:release=55:knee=2.5")

        # 3. Padatkan jeda antar-kalimat agar mengalir cepat & natural ala channel recap YouTube
        if tighten_silence and dur > 1.0:
            af_chain.append(
                "silenceremove=start_periods=1:start_duration=0.03:start_silence=0.02:start_threshold=-34dB:"
                "stop_periods=-1:stop_duration=0.20:stop_silence=0.14:stop_threshold=-34dB"
            )
            af_chain.append(
                "areverse,silenceremove=start_periods=1:start_duration=0.03:start_silence=0.03:start_threshold=-34dB,areverse"
            )

        # 4. Sedikit percepat tempo VO (default 1.07x) dengan pitch suara tetap natural
        if abs(speed - 1.0) >= 0.01:
            clamped_spd = max(0.85, min(1.30, float(speed)))
            af_chain.append(f"atempo={clamped_spd:.3f}")

        run_cmd(
            [
                "ffmpeg",
                "-y",
                "-v",
                "error",
                "-i",
                str(wp),
                "-af",
                ",".join(af_chain),
                "-ar",
                "24000",
                "-ac",
                "1",
                str(c_wav),
            ]
        )
        # Tambah fade-out halus 25ms berdasarkan durasi aktual pasca-trim
        c_dur = get_audio_duration(c_wav)
        if c_dur > 0.2:
            faded_wav = wp.with_name(f"{wp.stem}_fade_{idx}.wav")
            fade_st = max(0.0, c_dur - 0.025)
            run_cmd(
                [
                    "ffmpeg",
                    "-y",
                    "-v",
                    "error",
                    "-i",
                    str(c_wav),
                    "-af",
                    f"afade=t=out:st={fade_st:.3f}:d=0.025",
                    "-ar",
                    "24000",
                    "-ac",
                    "1",
                    str(faded_wav),
                ]
            )
            c_wav.unlink(missing_ok=True)
            c_wav = faded_wav
        cleaned_parts.append(c_wav)

    if len(cleaned_parts) == 1:
        run_cmd(
            [
                "ffmpeg",
                "-y",
                "-v",
                "error",
                "-i",
                str(cleaned_parts[0]),
                "-c:a",
                "libmp3lame",
                "-b:a",
                "192k",
                str(out_mp3),
            ]
        )
    else:
        sil_wav = out_mp3.with_name(f"_sil_{out_mp3.stem}.wav")
        run_cmd(
            [
                "ffmpeg",
                "-y",
                "-v",
                "error",
                "-f",
                "lavfi",
                "-i",
                f"anullsrc=r=24000:cl=mono:d={pause_between_parts_ms / 1000.0:.3f}",
                str(sil_wav),
            ]
        )
        concat_txt = out_mp3.with_name(f"_concat_{out_mp3.stem}.txt")
        with concat_txt.open("w", encoding="utf-8") as f:
            for i, cp in enumerate(cleaned_parts):
                f.write(f"file '{cp}'\n")
                if i < len(cleaned_parts) - 1:
                    f.write(f"file '{sil_wav}'\n")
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
                "-c:a",
                "libmp3lame",
                "-b:a",
                "192k",
                str(out_mp3),
            ]
        )
        sil_wav.unlink(missing_ok=True)
        concat_txt.unlink(missing_ok=True)

    for cp in cleaned_parts:
        cp.unlink(missing_ok=True)


def concat_full_vo(segment_items: list[tuple[Path, int]], out_full_mp3: Path) -> None:
    if not segment_items:
        return
    if len(segment_items) == 1:
        shutil.copyfile(segment_items[0][0], out_full_mp3)
        return

    tmp_dir = out_full_mp3.parent / "_tmp_concat"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    sil_cache: dict[int, Path] = {}

    concat_txt = tmp_dir / "list.txt"
    with concat_txt.open("w", encoding="utf-8") as f:
        for i, (seg_path, pause_ms) in enumerate(segment_items):
            safe_p = str(seg_path).replace("'", "'\\''")
            f.write(f"file '{safe_p}'\n")
            if i < len(segment_items) - 1 and pause_ms > 0:
                if pause_ms not in sil_cache:
                    sil_file = tmp_dir / f"sil_{pause_ms}ms.mp3"
                    run_cmd(
                        [
                            "ffmpeg",
                            "-y",
                            "-v",
                            "error",
                            "-f",
                            "lavfi",
                            "-i",
                            f"anullsrc=r=24000:cl=mono:d={pause_ms / 1000.0:.3f}",
                            "-c:a",
                            "libmp3lame",
                            "-b:a",
                            "192k",
                            str(sil_file),
                        ]
                    )
                    sil_cache[pause_ms] = sil_file
                f.write(f"file '{sil_cache[pause_ms]}'\n")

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
            "-af",
            "loudnorm=I=-16:TP=-1.5:LRA=11",
            "-c:a",
            "libmp3lame",
            "-b:a",
            "192k",
            str(out_full_mp3),
        ]
    )
    shutil.rmtree(tmp_dir, ignore_errors=True)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Buat audio Voice-Over YouTube dari vo_script.json menggunakan Google AI Studio (Gemini 3.8 TTS)."
    )
    parser.add_argument("--script", required=True, help="Path file vo_script.json.")
    parser.add_argument("--out", required=True, help="Folder output audio VO.")
    parser.add_argument(
        "--model",
        default=None,
        help=f"Override model TTS (misal gemini-3.8-flash-tts atau gemini-3.8-flash-lite-tts). Default: {DEFAULT_MODEL}.",
    )
    parser.add_argument(
        "--voice",
        default=None,
        help=f"Override suara (misal id-id-podcaster-1, id-id-assistant-1, Fenrir, Charon, atau custom voice_... ID). Default: {DEFAULT_VOICE}.",
    )
    parser.add_argument(
        "--pause-ms",
        type=int,
        default=260,
        help="Jeda singkat antar segmen normal dalam ms agar mengalir cepat. Default: 260.",
    )
    parser.add_argument(
        "--speed",
        type=float,
        default=1.0,
        help="Faktor kecepatan tempo VO (1.0 = normal natural, pitch tetap terjaga via atempo). Default: 1.0.",
    )
    parser.add_argument(
        "--keep-breaths",
        action="store_true",
        help="Nonaktifkan filter penghapus suara tarikan napas (default: suara napas otomatis dihapus).",
    )
    parser.add_argument(
        "--no-tighten-silence",
        action="store_true",
        help="Nonaktifkan pemadatan otomatis jeda hening (>0.20s) di dalam segmen VO.",
    )
    parser.add_argument(
        "--delay",
        type=float,
        default=2.0,
        help="Jeda detik antar request API agar ramah kuota/rate-limit. Default: 2.0.",
    )
    parser.add_argument(
        "--resume",
        action="store_true",
        help="Lewati segmen yang file MP3-nya sudah ada di folder output.",
    )
    args = parser.parse_args()

    for tool in ("ffmpeg", "ffprobe"):
        if shutil.which(tool) is None:
            print(f"[ERROR] '{tool}' tidak ditemukan di PATH.", file=sys.stderr)
            return 1

    api_key = get_api_key()
    if not api_key:
        print(
            "[ERROR] API key Google AI Studio tidak ditemukan. Set GEMINI_TTS_API_KEY.",
            file=sys.stderr,
        )
        return 1

    script_path = Path(args.script).expanduser().resolve()
    if not script_path.exists():
        print(f"[ERROR] File script tidak ditemukan: {script_path}", file=sys.stderr)
        return 1

    data = json.loads(script_path.read_text(encoding="utf-8"))
    model = args.model or data.get("model") or DEFAULT_MODEL
    voice = args.voice or data.get("voice") or DEFAULT_VOICE
    tone = data.get("tone") or "santai_dramatis"
    default_style = data.get("style") or TONE_STYLE_PRESETS.get(
        tone, TONE_STYLE_PRESETS["santai_dramatis"]
    )
    raw_segments = [s for s in (data.get("segments") or []) if str(s.get("text") or "").strip()]

    out_dir = Path(args.out).expanduser().resolve()
    seg_dir = out_dir / "vo_segments"
    tmp_dir = out_dir / "_tmp_wav"
    seg_dir.mkdir(parents=True, exist_ok=True)
    tmp_dir.mkdir(parents=True, exist_ok=True)

    created_items: list[tuple[Path, int]] = []
    manifest_rows: list[dict[str, Any]] = []
    cursor_sec = 0.0

    for idx, seg in enumerate(raw_segments, start=1):
        is_last = idx == len(raw_segments)
        seg_id = sanitize_filename(str(seg.get("id") or f"{idx:02d}_seg"))
        title = str(seg.get("title") or seg_id)
        text = str(seg.get("text") or "").strip()
        style = str(seg.get("style") or default_style).strip()
        seg_voice = str(seg.get("voice") or voice).strip()
        pause_ms = compute_adaptive_pause_ms(seg, args.pause_ms, is_last=is_last)

        out_mp3 = seg_dir / f"{seg_id}.mp3"
        if args.resume and out_mp3.exists() and out_mp3.stat().st_size > 1000:
            print(f"[SKIP] {out_mp3.name} sudah ada (--resume).", file=sys.stderr, flush=True)
        else:
            chunks = split_text_chunks(text, max_chars=2800)
            wav_parts: list[Path] = []
            for c_idx, chunk in enumerate(chunks, start=1):
                print(
                    f"[TTS] {seg_id} (bagian {c_idx}/{len(chunks)}) -> model={model}, voice={seg_voice}...",
                    file=sys.stderr,
                    flush=True,
                )
                raw_audio, mime = call_gemini_tts(
                    api_key=api_key,
                    model=model,
                    voice=seg_voice,
                    text=chunk,
                    style=style,
                )
                part_wav = tmp_dir / f"{seg_id}_p{c_idx:02d}.wav"
                write_raw_audio(raw_audio, mime, part_wav)
                wav_parts.append(part_wav)
                if args.delay > 0:
                    time.sleep(args.delay)

            clean_and_encode_segment(
                wav_parts,
                out_mp3,
                tighten_silence=not args.no_tighten_silence,
                remove_breaths=not args.keep_breaths,
                speed=args.speed,
            )
            for wp in wav_parts:
                wp.unlink(missing_ok=True)

        dur = round(get_audio_duration(out_mp3), 2)
        pause_sec = round(pause_ms / 1000.0, 2)
        slot_dur = round(dur + pause_sec, 2)
        start_in_full = round(cursor_sec, 2)
        end_in_full = round(cursor_sec + dur, 2)
        cursor_sec = round(cursor_sec + slot_dur, 2)

        created_items.append((out_mp3, pause_ms))
        manifest_rows.append(
            {
                "order": idx,
                "id": seg_id,
                "title": title,
                "filename": out_mp3.name,
                "voice": seg_voice,
                "duration_sec": dur,
                "pause_after_sec": pause_sec,
                "slot_duration_sec": slot_dur,
                "start_in_full_hms": format_ts(start_in_full),
                "end_in_full_hms": format_ts(end_in_full),
                "word_count": len(text.split()),
            }
        )

    shutil.rmtree(tmp_dir, ignore_errors=True)

    full_mp3 = out_dir / "voice_over_full.mp3"
    if created_items:
        concat_full_vo(created_items, full_mp3)

    manifest_path = out_dir / "vo_manifest.csv"
    with manifest_path.open("w", encoding="utf-8", newline="") as f:
        fieldnames = [
            "order",
            "id",
            "title",
            "filename",
            "voice",
            "duration_sec",
            "pause_after_sec",
            "slot_duration_sec",
            "start_in_full_hms",
            "end_in_full_hms",
            "word_count",
        ]
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(manifest_rows)

    result = {
        "model": model,
        "voice": voice,
        "tone": tone,
        "tighten_silence": not args.no_tighten_silence,
        "segments_generated": len(created_items),
        "full_vo_file": full_mp3.name if full_mp3.exists() else None,
        "full_vo_duration_hms": format_ts(get_audio_duration(full_mp3)) if full_mp3.exists() else "00:00:00",
        "manifest_csv": manifest_path.name,
    }
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
