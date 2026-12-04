#!/usr/bin/env python3
"""
Auto-Analyzer Koleksi Musik Latar (BGM) tanpa perlu menamai genre/mood secara manual.

Cara kerja:
- Memindai folder audio BGM lokal (hasil unduh dari folder Drive BGM_YouTube_Audio_Library).
- Untuk setiap file MP3/WAV/M4A/OGG yang belum tercatat di bgm_catalog.json (atau berubah ukuran):
  1. Memotong cuplikan representatif 30 detik di bagian tengah lagu (64kbps mono MP3 via FFmpeg).
  2. Mengirimkan cuplikan audio tersebut ke Gemini Audio Understanding (gemini-3.8-flash)
     menggunakan GEMINI_TTS_API_KEY untuk "mendengarkan" langsung mood, energi, tempo, instrumen,
     dan kecocokan genre film + apakah aman sebagai instrumental (tidak bertabrakan dengan VO).
  3. Menyimpan hasil analisis ke bgm_catalog.json (cache) agar di proyek berikutnya tidak perlu
     menganalisis ulang lagu yang sama.
- Mendukung mode --pick-for "<genre/mood>" untuk otomatis memilih file BGM paling cocok.
"""

from __future__ import annotations

import argparse
import base64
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


AUDIO_EXTS = {".mp3", ".wav", ".m4a", ".ogg", ".flac", ".aac"}
DEFAULT_ANALYSIS_MODEL = "gemini-3.5-flash-lite"

MOOD_CATEGORIES = (
    "misteri_tegang",
    "drama_sedih",
    "santai_cerita",
    "aksi_seru",
    "komedi_ringan",
)


def run_cmd(cmd: list[str], check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        check=check,
    )


def get_api_key() -> str:
    for env_name in ("GEMINI_TTS_API_KEY", "GOOGLE_AI_STUDIO_API_KEY", "GEMINI_API_KEY"):
        val = os.environ.get(env_name, "").strip()
        if val:
            return val
    return ""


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
        return float(res.stdout.strip() or 0.0)
    except ValueError:
        return 0.0


def extract_sample_clip(audio_path: Path, out_sample: Path, clip_sec: float = 30.0) -> bool:
    dur = get_duration(audio_path)
    if dur <= 1.0:
        return False
    # Ambil 30 detik di bagian tengah lagu agar menangkap mood & instrumen utama (bukan intro sepi)
    if dur > clip_sec + 15.0:
        start_s = max(10.0, (dur - clip_sec) * 0.4)
    elif dur > clip_sec:
        start_s = max(0.0, (dur - clip_sec) / 2.0)
    else:
        start_s = 0.0

    res = run_cmd(
        [
            "ffmpeg",
            "-y",
            "-v",
            "error",
            "-ss",
            f"{start_s:.2f}",
            "-t",
            f"{min(clip_sec, dur):.2f}",
            "-i",
            str(audio_path),
            "-ac",
            "1",
            "-ar",
            "24000",
            "-c:a",
            "libmp3lame",
            "-b:a",
            "64k",
            str(out_sample),
        ],
        check=False,
    )
    return res.returncode == 0 and out_sample.exists() and out_sample.stat().st_size > 500


def parse_json_from_text(text: str) -> dict[str, Any]:
    cleaned = text.strip()
    m = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", cleaned, flags=re.S)
    if m:
        cleaned = m.group(1)
    else:
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start >= 0 and end > start:
            cleaned = cleaned[start : end + 1]
    return json.loads(cleaned)


def analyze_audio_with_gemini(
    api_key: str,
    sample_mp3: Path,
    model: str = DEFAULT_ANALYSIS_MODEL,
) -> dict[str, Any]:
    b64 = base64.b64encode(sample_mp3.read_bytes()).decode("ascii")
    prompt = (
        "Dengarkan cuplikan musik latar (BGM) ini untuk konten YouTube Alur Cerita Film.\n"
        "Jawab HANYA dalam format JSON valid (tanpa teks tambahan) dengan skema:\n"
        "{\n"
        '  "primary_mood": "salah satu dari: misteri_tegang | drama_sedih | santai_cerita | aksi_seru | komedi_ringan",\n'
        '  "secondary_moods": ["daftar mood tambahan yang cocok"],\n'
        '  "energy": "low | medium | high",\n'
        '  "tempo": "slow | medium | fast",\n'
        '  "has_vocals": true/false,\n'
        '  "instruments": ["instrumen utama yang terdengar"],\n'
        '  "suitable_film_genres": ["genre film yang cocok, misal thriller, horor, drama, action, sci-fi, komedi"],\n'
        '  "summary_id": "deskripsi singkat 1 kalimat Bahasa Indonesia tentang nuansa musik ini"\n'
        "}"
    )

    payload = {
        "contents": [
            {
                "parts": [
                    {"inlineData": {"mimeType": "audio/mp3", "data": b64}},
                    {"text": prompt},
                ]
            }
        ],
        "generationConfig": {
            "temperature": 0.2,
            "responseMimeType": "application/json",
        },
    }
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"

    for attempt in range(1, 4):
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json", "x-goog-api-key": api_key},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                body = json.loads(resp.read().decode("utf-8"))
            cands = body.get("candidates") or []
            parts = cands[0].get("content", {}).get("parts", []) if cands else []
            text = "".join(p.get("text", "") for p in parts).strip()
            if not text:
                raise RuntimeError("Respon teks kosong dari model")
            parsed = parse_json_from_text(text)
            if parsed.get("primary_mood") not in MOOD_CATEGORIES:
                parsed["primary_mood"] = "santai_cerita"
            return parsed
        except urllib.error.HTTPError as e:
            err_body = e.read().decode("utf-8", errors="replace")[:350]
            if e.code in (429, 500, 502, 503, 504) and attempt < 3:
                time.sleep(4 * attempt)
                continue
            raise RuntimeError(f"HTTP {e.code}: {err_body}") from e
        except Exception as e:
            if attempt < 3:
                time.sleep(2 * attempt)
                continue
            print(f"[PERINGATAN] Gagal analisis {sample_mp3.name}: {e}; pakai default.", file=sys.stderr)
            return {
                "primary_mood": "santai_cerita",
                "secondary_moods": [],
                "energy": "medium",
                "tempo": "medium",
                "has_vocals": False,
                "instruments": [],
                "suitable_film_genres": [],
                "summary_id": "Fallback otomatis karena respon model tidak lengkap.",
            }

    raise RuntimeError("Gagal menganalisis audio BGM")


def pick_best_track(tracks: list[dict[str, Any]], query: str) -> dict[str, Any] | None:
    if not tracks:
        return None
    q = query.lower().strip()
    tokens = set(re.findall(r"[a-z0-9_]+", q))

    # Peta kata kunci genre/suasana Indonesia & Inggris ke primary_mood
    mood_hints: dict[str, set[str]] = {
        "misteri_tegang": {"misteri", "tegang", "thriller", "horor", "horror", "dark", "suspense", "twist", "crime", "psikologis", "psychological"},
        "drama_sedih": {"drama", "sedih", "emosional", "sad", "haru", "biopik", "keluarga", "romantis", "romance", "melankolis"},
        "santai_cerita": {"santai", "cerita", "petualangan", "adventure", "slice", "umum", "calm", "lofi", "dokumenter", "analitis"},
        "aksi_seru": {"aksi", "action", "seru", "scifi", "sci", "survival", "epik", "epic", "perang", "superhero", "kejar"},
        "komedi_ringan": {"komedi", "comedy", "lucu", "roasting", "kocak", "ringan", "fun", "absurd", "parodi"},
    }

    target_moods: set[str] = set()
    for mood, kws in mood_hints.items():
        if mood in q or (tokens & kws):
            target_moods.add(mood)

    def score_track(t: dict[str, Any]) -> tuple[int, int, float]:
        score = 0
        # Prioritaskan instrumental (tanpa vokal) agar tidak bertabrakan dengan suara Bang Vigor
        no_vocal_bonus = 0 if t.get("has_vocals") else 10
        pm = str(t.get("primary_mood") or "").lower()
        sec_moods = {str(x).lower() for x in (t.get("secondary_moods") or [])}
        genres = {str(x).lower() for x in (t.get("suitable_film_genres") or [])}

        if pm in target_moods:
            score += 20
        if sec_moods & target_moods:
            score += 10
        for g in genres:
            if g in q or any(tok in g for tok in tokens):
                score += 6
        if any(tok in str(t.get("summary_id", "")).lower() for tok in tokens):
            score += 3
        return (score + no_vocal_bonus, no_vocal_bonus, float(t.get("duration_sec") or 0.0))

    ranked = sorted(tracks, key=score_track, reverse=True)
    return ranked[0]


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Deteksi otomatis genre, mood, dan kecocokan koleksi musik BGM tanpa perlu rename file."
    )
    parser.add_argument("--dir", required=True, help="Folder lokal berisi file audio BGM.")
    parser.add_argument(
        "--catalog",
        default=None,
        help="Path file bgm_catalog.json (default: <dir>/bgm_catalog.json).",
    )
    parser.add_argument(
        "--model",
        default=DEFAULT_ANALYSIS_MODEL,
        help=f"Model Gemini multimodal audio. Default: {DEFAULT_ANALYSIS_MODEL}.",
    )
    parser.add_argument(
        "--pick-for",
        default=None,
        help='Pilih otomatis 1 lagu terbaik untuk genre/mood film tertentu (contoh: "thriller misteri gelap").',
    )
    parser.add_argument(
        "--delay",
        type=float,
        default=1.5,
        help="Jeda detik antar request analisis lagu baru. Default: 1.5.",
    )
    args = parser.parse_args()

    for tool in ("ffmpeg", "ffprobe"):
        if shutil.which(tool) is None:
            print(f"[ERROR] '{tool}' tidak ditemukan di PATH.", file=sys.stderr)
            return 1

    bgm_dir = Path(args.dir).expanduser().resolve()
    if not bgm_dir.exists():
        print(f"[ERROR] Folder BGM tidak ditemukan: {bgm_dir}", file=sys.stderr)
        return 1

    catalog_path = Path(args.catalog).expanduser().resolve() if args.catalog else (bgm_dir / "bgm_catalog.json")
    existing: dict[str, dict[str, Any]] = {}
    if catalog_path.exists():
        try:
            old_data = json.loads(catalog_path.read_text(encoding="utf-8"))
            for t in old_data.get("tracks", []):
                existing[t["filename"]] = t
        except Exception:
            pass

    audio_files = sorted(
        p for p in bgm_dir.iterdir() if p.is_file() and p.suffix.lower() in AUDIO_EXTS and not p.name.startswith("_tmp_")
    )
    if not audio_files:
        print(json.dumps({"tracks_total": 0, "tracks_analyzed_now": 0, "selected": None}, indent=2))
        return 0

    api_key = get_api_key()
    tmp_dir = bgm_dir / "_tmp_bgm_samples"
    tmp_dir.mkdir(parents=True, exist_ok=True)

    updated_tracks: list[dict[str, Any]] = []
    analyzed_now = 0

    try:
        for af in audio_files:
            size_bytes = af.stat().st_size
            cached = existing.get(af.name)
            if cached and cached.get("size_bytes") == size_bytes and cached.get("primary_mood"):
                updated_tracks.append(cached)
                continue

            if not api_key:
                print(
                    f"[PERINGATAN] API key tidak tersedia untuk analisis {af.name}; pakai metadata dasar.",
                    file=sys.stderr,
                )
                updated_tracks.append(
                    {
                        "filename": af.name,
                        "size_bytes": size_bytes,
                        "duration_sec": round(get_duration(af), 2),
                        "primary_mood": "santai_cerita",
                        "secondary_moods": [],
                        "energy": "medium",
                        "tempo": "medium",
                        "has_vocals": False,
                        "instruments": [],
                        "suitable_film_genres": [],
                        "summary_id": "Belum dianalisis (API key kosong).",
                    }
                )
                continue

            sample_mp3 = tmp_dir / f"{af.stem}_30s.mp3"
            print(f"[ANALISIS BGM] Mendengarkan {af.name}...", file=sys.stderr, flush=True)
            if not extract_sample_clip(af, sample_mp3):
                continue

            ai_info = analyze_audio_with_gemini(api_key, sample_mp3, model=args.model)
            sample_mp3.unlink(missing_ok=True)
            analyzed_now += 1

            entry = {
                "filename": af.name,
                "size_bytes": size_bytes,
                "duration_sec": round(get_duration(af), 2),
                **ai_info,
            }
            updated_tracks.append(entry)
            if args.delay > 0:
                time.sleep(args.delay)
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)

    catalog_data = {
        "model": args.model,
        "tracks_count": len(updated_tracks),
        "tracks": updated_tracks,
    }
    catalog_path.write_text(json.dumps(catalog_data, indent=2, ensure_ascii=False), encoding="utf-8")

    selected = pick_best_track(updated_tracks, args.pick_for) if args.pick_for else None
    out = {
        "catalog_file": str(catalog_path),
        "tracks_total": len(updated_tracks),
        "tracks_analyzed_now": analyzed_now,
        "selected": selected,
        "tracks": updated_tracks,
    }
    print(json.dumps(out, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
