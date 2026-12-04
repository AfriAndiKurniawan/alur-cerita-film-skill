#!/usr/bin/env python3
"""
Generator audio Voice-Over (VO) v3.0 — Vigor Film (Cinema Storytelling Edition ala Mr.Babao).

Fitur v3.0:
- Endpoint resmi Gemini API v1beta (gemini-3.8-flash-tts, auto-fallback gemini-3.8-flash-lite-tts)
  dengan suara permanen id-id-podcaster-1.
- Preset style v3.0 hangat, dalam, tenang & mengalir (semi-formal storytelling ala Mr.Babao).
- Bebas suara tarikan napas (highpass=f=85 + agate=-33dB), pemadatan jeda rapat (>0.20s -> 0.14s),
  jeda segmen normal 260ms, tempo normal natural --speed 1.0, dan --resume.
- Timeline-Aware Master VO Assembly:
  Otomatis membangun slot hening presisi untuk:
  - cold_open_sec         : Silent-VO Cold Open (00:00..Xs, audio/SFX asli film)
  - title_card_after_sec  : Jeda layar hitam Title Card setelah 01_intro (misal 4.0s)
  - dialogue_break_sec    : Jeda Audio-Pivot Bridge (2.5–10s suara dialog/SFX asli film + ganti mood BGM)
  - pause_before_sec      : Jeda hitam dramatis sebelum segmen (misal 5.5s sebelum outro)
- Menghasilkan voice_over_full.mp3, vo_segments/*.mp3, vo_manifest.csv, dan timeline_manifest.json
  (dibaca otomatis oleh mix_vo_bgm.py v3.0 dan render_recap_video.py v3.0 untuk sinkronisasi milidetik).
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
    "cinema_storytelling": (
        "calm warm deep intimate Indonesian male storyteller, smooth cinematic narrative pacing, "
        "grounded emotional nuance, clear natural articulation, minimal pauses, never theatrical or rushed"
    ),
    "intro_bumper": (
        "warm energetic engaging Indonesian male storyteller, crisp confident intro delivery, "
        "smooth natural flow, minimal pauses, never shouting or theatrical"
    ),
    "tension_suspense": (
        "calm focused deep Indonesian male storyteller, controlled understated suspense, "
        "smooth steady cinematic pacing, minimal pauses, never exaggerated"
    ),
    "outro_reflection": (
        "warm gentle reflective Indonesian male storyteller, sincere calm emotional delivery, "
        "smooth natural flow, grounded and heartfelt"
    ),
    # Alias kompatibilitas v2.0
    "santai_dramatis": (
        "calm warm deep intimate Indonesian male storyteller, smooth cinematic narrative pacing, "
        "grounded emotional nuance, clear natural articulation, minimal pauses, never theatrical or rushed"
    ),
    "misterius_tegang": (
        "calm focused deep Indonesian male storyteller, controlled understated suspense, "
        "smooth steady cinematic pacing, minimal pauses, never exaggerated"
    ),
    "komedi_roasting": (
        "warm engaging Indonesian male storyteller, crisp natural conversational pacing, "
        "subtle witty delivery, flowing and never exaggerated"
    ),
    "serius_analitis": (
        "calm composed deep Indonesian male storyteller, crisp measured cinematic pacing, "
        "thoughtful grounded tone, smooth natural delivery"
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
        return float((res.stdout or "").strip() or 0.0)
    except ValueError:
        return 0.0


def split_text_chunks(text: str, max_chars: int = 2800) -> list[str]:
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
                time.sleep(5 * attempt)
                continue
            raise RuntimeError(last_err) from e

    raise RuntimeError(last_err or "Gagal menghubungi Gemini TTS API")


def write_raw_audio(raw_bytes: bytes, mime: str, target_wav: Path) -> None:
    if raw_bytes[:4] == b"RIFF" or "wav" in mime.lower():
        target_wav.write_bytes(raw_bytes)
        return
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


def infer_segment_style(seg: dict[str, Any], default_style: str) -> str:
    if str(seg.get("style") or "").strip():
        return str(seg["style"]).strip()
    label = f"{seg.get('id', '')} {seg.get('title', '')} {seg.get('bgm_mood', '')}".lower()
    if any(k in label for k in ("intro", "hook", "bumper")):
        return TONE_STYLE_PRESETS["intro_bumper"]
    if any(k in label for k in ("outro", "closing", "penutup", "refleksi")):
        return TONE_STYLE_PRESETS["outro_reflection"]
    if any(k in label for k in ("suspense", "tegang", "klimaks", "climax", "krisis", "bahaya")):
        return TONE_STYLE_PRESETS["tension_suspense"]
    return default_style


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
        trim_sec = max(0.2, dur - (trim_tail_ms / 1000.0)) if dur > 0.5 else dur
        af_chain = [f"atrim=0:{trim_sec:.3f}"]

        if remove_breaths:
            af_chain.append("highpass=f=85")
            af_chain.append("agate=threshold=-33dB:ratio=4:attack=6:release=55:knee=2.5")

        if tighten_silence and dur > 1.0:
            af_chain.append(
                "silenceremove=start_periods=1:start_duration=0.03:start_silence=0.02:start_threshold=-34dB:"
                "stop_periods=-1:stop_duration=0.20:stop_silence=0.14:stop_threshold=-34dB"
            )
            af_chain.append(
                "areverse,silenceremove=start_periods=1:start_duration=0.03:start_silence=0.03:start_threshold=-34dB,areverse"
            )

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


def assemble_master_vo(timeline_pieces: list[dict[str, Any]], out_full_mp3: Path) -> None:
    """
    Gabungkan seluruh potongan VO & slot hening (Cold Open, Title Card, Audio-Pivot, Pre-Outro)
    lewat PCM WAV 48kHz agar nol drift MP3 padding, lalu loudnorm -16 LUFS ke voice_over_full.mp3.
    """
    if not timeline_pieces:
        return

    tmp_dir = out_full_mp3.parent / "_tmp_master_vo"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    wav_list: list[Path] = []
    sil_cache: dict[int, Path] = {}

    for idx, piece in enumerate(timeline_pieces):
        kind = piece["kind"]
        if kind == "silence":
            dur_ms = int(round(float(piece["duration_sec"]) * 1000))
            if dur_ms <= 0:
                continue
            if dur_ms not in sil_cache:
                sf = tmp_dir / f"sil_{dur_ms}ms.wav"
                run_cmd(
                    [
                        "ffmpeg",
                        "-y",
                        "-v",
                        "error",
                        "-f",
                        "lavfi",
                        "-i",
                        f"anullsrc=r=48000:cl=mono:d={dur_ms / 1000.0:.3f}",
                        "-c:a",
                        "pcm_s16le",
                        str(sf),
                    ]
                )
                sil_cache[dur_ms] = sf
            wav_list.append(sil_cache[dur_ms])
        else:
            src_mp3 = Path(piece["path"])
            dst_wav = tmp_dir / f"seg_{idx:03d}.wav"
            run_cmd(
                [
                    "ffmpeg",
                    "-y",
                    "-v",
                    "error",
                    "-i",
                    str(src_mp3),
                    "-ar",
                    "48000",
                    "-ac",
                    "1",
                    "-c:a",
                    "pcm_s16le",
                    str(dst_wav),
                ]
            )
            wav_list.append(dst_wav)

    concat_txt = tmp_dir / "master_list.txt"
    with concat_txt.open("w", encoding="utf-8") as f:
        for wp in wav_list:
            safe_p = str(wp).replace("'", "'\\''")
            f.write(f"file '{safe_p}'\n")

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
            "loudnorm=I=-16:TP=-1.5:LRA=9",
            "-c:a",
            "libmp3lame",
            "-b:a",
            "192k",
            "-ar",
            "48000",
            "-ac",
            "1",
            str(out_full_mp3),
        ]
    )
    shutil.rmtree(tmp_dir, ignore_errors=True)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Buat audio Voice-Over v3.0 (timeline-aware Cold Open, Title Card, Audio-Pivot, Multi-BGM) via Gemini 3.8 TTS."
    )
    parser.add_argument("--script", required=True, help="Path file vo_script.json.")
    parser.add_argument("--out", required=True, help="Folder output audio VO.")
    parser.add_argument("--model", default=None, help=f"Override model TTS. Default: {DEFAULT_MODEL}.")
    parser.add_argument("--voice", default=None, help=f"Override suara. Default: {DEFAULT_VOICE}.")
    parser.add_argument(
        "--pause-ms",
        type=int,
        default=260,
        help="Jeda singkat antar segmen normal dalam ms. Default: 260.",
    )
    parser.add_argument(
        "--speed",
        type=float,
        default=1.0,
        help="Faktor kecepatan tempo VO (1.0 = normal natural). Default: 1.0.",
    )
    parser.add_argument(
        "--keep-breaths",
        action="store_true",
        help="Nonaktifkan filter penghapus suara tarikan napas.",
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
        help="Jeda detik antar request API. Default: 2.0.",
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

    script_path = Path(args.script).expanduser().resolve()
    if not script_path.exists():
        print(f"[ERROR] File script tidak ditemukan: {script_path}", file=sys.stderr)
        return 1

    data = json.loads(script_path.read_text(encoding="utf-8"))
    model = args.model or data.get("model") or DEFAULT_MODEL
    voice = args.voice or data.get("voice") or DEFAULT_VOICE
    tone = data.get("tone") or "cinema_storytelling"
    default_style = data.get("style") or TONE_STYLE_PRESETS.get(
        tone, TONE_STYLE_PRESETS["cinema_storytelling"]
    )
    raw_segments = [s for s in (data.get("segments") or []) if str(s.get("text") or "").strip()]

    out_dir = Path(args.out).expanduser().resolve()
    seg_dir = out_dir / "vo_segments"
    tmp_dir = out_dir / "_tmp_wav"
    seg_dir.mkdir(parents=True, exist_ok=True)
    tmp_dir.mkdir(parents=True, exist_ok=True)

    # Hanya wajib punya API key jika ada segmen yang belum ter-render (bisa re-assemble via --resume tanpa kuota!)
    needs_tts = False
    for idx, seg in enumerate(raw_segments, start=1):
        seg_id = sanitize_filename(str(seg.get("id") or f"{idx:02d}_seg"))
        out_mp3 = seg_dir / f"{seg_id}.mp3"
        if not (args.resume and out_mp3.exists() and out_mp3.stat().st_size > 1000):
            needs_tts = True
            break

    api_key = get_api_key()
    if needs_tts and not api_key:
        print(
            "[ERROR] API key Google AI Studio tidak ditemukan. Set GEMINI_TTS_API_KEY.",
            file=sys.stderr,
        )
        return 1

    timeline_pieces: list[dict[str, Any]] = []
    slots: dict[str, dict[str, Any]] = {}
    mute_bgm_windows: list[dict[str, Any]] = []
    bgm_spans: list[dict[str, Any]] = []
    manifest_rows: list[dict[str, Any]] = []
    cursor_sec = 0.0

    # 1. Silent-VO Cold Open di t=0.0 (opsional, standar v3.0: 8–10 detik)
    cold_open_sec = round(max(0.0, float(data.get("cold_open_sec") or 0.0)), 3)
    if cold_open_sec > 0.05:
        timeline_pieces.append({"kind": "silence", "duration_sec": cold_open_sec})
        slots["__cold_open__"] = {
            "start_sec": 0.0,
            "end_sec": cold_open_sec,
            "duration_sec": cold_open_sec,
            "kind": "cold_open",
        }
        mute_bgm_windows.append(
            {"start_sec": 0.0, "end_sec": cold_open_sec, "reason": "cold_open"}
        )
        cursor_sec = cold_open_sec

    # 2. Generate / Resume setiap segmen VO dan susun timeline presisi
    for idx, seg in enumerate(raw_segments, start=1):
        is_last = idx == len(raw_segments)
        seg_id = sanitize_filename(str(seg.get("id") or f"{idx:02d}_seg"))
        title = str(seg.get("title") or seg_id)
        text = str(seg.get("text") or "").strip()
        style = infer_segment_style(seg, default_style)
        seg_voice = str(seg.get("voice") or voice).strip()
        bgm_mood = str(seg.get("bgm_mood") or "").strip()

        # Opsional jeda hitam dramatis SEBELUM segmen (misal pause_before_sec: 5.5 sebelum outro)
        pause_before_sec = round(max(0.0, float(seg.get("pause_before_sec") or 0.0)), 3)
        if pause_before_sec > 0.05:
            pre_st = round(cursor_sec, 3)
            pre_en = round(cursor_sec + pause_before_sec, 3)
            timeline_pieces.append({"kind": "silence", "duration_sec": pause_before_sec})
            slots[f"{seg_id}__pre"] = {
                "start_sec": pre_st,
                "end_sec": pre_en,
                "duration_sec": pause_before_sec,
                "kind": "black_pause",
            }
            if not bool(seg.get("keep_bgm_before", False)):
                mute_bgm_windows.append(
                    {"start_sec": pre_st, "end_sec": pre_en, "reason": f"pause_before:{seg_id}"}
                )
            cursor_sec = pre_en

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

        dur = round(get_audio_duration(out_mp3), 3)
        vo_st = round(cursor_sec, 3)
        vo_en = round(cursor_sec + dur, 3)
        timeline_pieces.append({"kind": "vo", "path": str(out_mp3), "duration_sec": dur})
        cursor_sec = vo_en

        # Hitung jenis jeda SETELAH segmen:
        # Prioritas: title_card_after_sec -> dialogue_break_sec -> pause_after_ms / normal default
        tc_after_sec = round(max(0.0, float(seg.get("title_card_after_sec") or 0.0)), 3)
        dlg_break_sec = round(max(0.0, float(seg.get("dialogue_break_sec") or 0.0)), 3)
        normal_pause_sec = 0.0
        if not is_last and tc_after_sec <= 0.05 and dlg_break_sec <= 0.05:
            if seg.get("pause_after_ms") is not None:
                normal_pause_sec = round(max(0.0, float(seg["pause_after_ms"]) / 1000.0), 3)
            else:
                normal_pause_sec = round(max(0.0, args.pause_ms / 1000.0), 3)

        slot_end = round(vo_en + normal_pause_sec, 3)
        slot_dur = round(slot_end - vo_st, 3)
        slots[seg_id] = {
            "start_sec": vo_st,
            "end_sec": slot_end,
            "vo_start_sec": vo_st,
            "vo_end_sec": vo_en,
            "duration_sec": slot_dur,
            "kind": "vo",
            "bgm_mood": bgm_mood,
        }

        # Catat span BGM — gabungkan otomatis dengan span sebelumnya jika mood sama & tidak terputus mute_window
        if bgm_mood:
            if (
                bgm_spans
                and bgm_spans[-1]["mood"] == bgm_mood
                and abs(bgm_spans[-1]["end_sec"] - vo_st) <= 0.65
            ):
                bgm_spans[-1]["end_sec"] = slot_end
            else:
                bgm_spans.append({"mood": bgm_mood, "start_sec": vo_st, "end_sec": slot_end})

        if normal_pause_sec > 0.01:
            timeline_pieces.append({"kind": "silence", "duration_sec": normal_pause_sec})
            cursor_sec = slot_end

        if tc_after_sec > 0.05:
            tc_st = round(cursor_sec, 3)
            tc_en = round(cursor_sec + tc_after_sec, 3)
            timeline_pieces.append({"kind": "silence", "duration_sec": tc_after_sec})
            slots["__title_card__"] = {
                "start_sec": tc_st,
                "end_sec": tc_en,
                "duration_sec": tc_after_sec,
                "kind": "title_card",
                "text": str(data.get("title_card_text") or data.get("movie_title") or "").strip(),
            }
            mute_bgm_windows.append({"start_sec": tc_st, "end_sec": tc_en, "reason": "title_card"})
            cursor_sec = tc_en

        if dlg_break_sec > 0.05:
            br_st = round(cursor_sec, 3)
            br_en = round(cursor_sec + dlg_break_sec, 3)
            timeline_pieces.append({"kind": "silence", "duration_sec": dlg_break_sec})
            slots[f"{seg_id}__break"] = {
                "start_sec": br_st,
                "end_sec": br_en,
                "duration_sec": dlg_break_sec,
                "kind": "audio_pivot",
            }
            mute_bgm_windows.append(
                {"start_sec": br_st, "end_sec": br_en, "reason": f"audio_pivot:{seg_id}"}
            )
            cursor_sec = br_en

        manifest_rows.append(
            {
                "order": idx,
                "id": seg_id,
                "title": title,
                "filename": out_mp3.name,
                "voice": seg_voice,
                "bgm_mood": bgm_mood,
                "duration_sec": round(dur, 2),
                "pause_after_sec": round(normal_pause_sec, 2),
                "slot_duration_sec": round(slot_dur, 2),
                "dialogue_break_sec": round(dlg_break_sec, 2),
                "start_in_full_hms": format_ts(vo_st),
                "end_in_full_hms": format_ts(vo_en),
                "word_count": len(text.split()),
            }
        )

    shutil.rmtree(tmp_dir, ignore_errors=True)

    full_mp3 = out_dir / "voice_over_full.mp3"
    if timeline_pieces:
        assemble_master_vo(timeline_pieces, full_mp3)

    actual_total_sec = round(get_audio_duration(full_mp3), 3) if full_mp3.exists() else round(cursor_sec, 3)

    manifest_path = out_dir / "vo_manifest.csv"
    with manifest_path.open("w", encoding="utf-8", newline="") as f:
        fieldnames = [
            "order",
            "id",
            "title",
            "filename",
            "voice",
            "bgm_mood",
            "duration_sec",
            "pause_after_sec",
            "slot_duration_sec",
            "dialogue_break_sec",
            "start_in_full_hms",
            "end_in_full_hms",
            "word_count",
        ]
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(manifest_rows)

    timeline_obj = {
        "movie_title": str(data.get("movie_title") or ""),
        "title_card_text": str(data.get("title_card_text") or data.get("movie_title") or ""),
        "cold_open_sec": cold_open_sec,
        "planned_total_sec": round(cursor_sec, 3),
        "actual_total_sec": actual_total_sec,
        "slots": slots,
        "bgm_spans": bgm_spans,
        "mute_bgm_windows": mute_bgm_windows,
    }
    timeline_path = out_dir / "timeline_manifest.json"
    timeline_path.write_text(json.dumps(timeline_obj, indent=2, ensure_ascii=False), encoding="utf-8")

    result = {
        "model": model,
        "voice": voice,
        "tone": tone,
        "speed": args.speed,
        "tighten_silence": not args.no_tighten_silence,
        "remove_breaths": not args.keep_breaths,
        "segments_generated": len(manifest_rows),
        "cold_open_sec": cold_open_sec,
        "bgm_spans_count": len(bgm_spans),
        "mute_bgm_windows_count": len(mute_bgm_windows),
        "full_vo_file": full_mp3.name if full_mp3.exists() else None,
        "full_vo_duration_hms": format_ts(actual_total_sec),
        "manifest_csv": manifest_path.name,
        "timeline_manifest": timeline_path.name,
    }
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
