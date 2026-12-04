---
name: alur-cerita-film
description: "Menganalisis film panjang (hingga 2+ jam) dari Google Drive atau file lokal, lalu menghasilkan paket produksi YouTube Alur Cerita Film Vigor Film dalam 2 FASE terkontrol: FASE 1 (Naskah bahasa lisan Bang Vigor sapaan 'bray', opening/closing singkat, Voice-Over id-id-podcaster-1 cepat 1.07x bebas napas & jeda padat — WAJIB berhenti untuk review & revisi user dulu), lalu FASE 2 setelah disetujui (Auto-Edit 1080p 30fps dengan klip maks 5 detik sinkron narasi, acak sebagai aksen ringan, keterangan teks nama karakter, sisipan suara dialog/SFX asli film biar tidak flat, auto-mix BGM, blur YouTube-safe, watermark VIGOR FILM, paket klip CapCut, dan upload ke Google Drive)."
---

# Alur Cerita Film — Vigor Film (2-Phase Pro YouTube Movie Recap Pipeline v2.0)

Skill ini memandu alur kerja profesional **2 FASE DENGAN GATE PERSETUJUAN WAJIB** untuk mengubah film panjang (2+ jam di Google Drive atau lokal) menjadi konten **YouTube Vigor Film** berkualitas tinggi:

- **FASE 1 (Analisis Film → Naskah Bang Vigor → Audio VO Bersih & Cepat → STOP UNTUK REVIEW USER!):**
  Jangan pernah langsung render video! Selesaikan analisis film, naskah + SEO pack, dan audio Voice-Over (`id-id-podcaster-1`, tempo `1.07x`, bebas suara napas, jeda rapat mengalir, sapaan **hanya `"bray"`**, opening & closing singkat), lalu **berhenti dan serahkan ke user untuk dicek & direvisi** sampai user menyatakan *"Oke / Lanjut editing!"*.
- **FASE 2 (Editing Video 1080p Pro — HANYA SETELAH FASE 1 DISETUJUI!):**
  Render `VigorFilm_Final.mp4` (`1920×1080` 30fps, durasi minimal 18 menit) dengan:
  - **Sinkronisasi visual presisi mengikuti narasi** (klip kronologis 3–5 detik, **maksimal 5.0 detik**; pengacakan `--shuffle-mode accent` hanya sebagai aksen tambahan ringan agar frame tidak ngasal melompat sebelum narasi selesai).
  - **Sisipan suara percakapan / SFX asli film** (`"keep_audio": true` + subtitle bersih & `"ambient_sfx_db"` di momen aksi/dialog ikonik) dengan *auto-ducking* agar video hidup dan tidak flat!
  - **Keterangan teks nama karakter (`character_label` + `character_role`)** saat tokoh utama/penting pertama kali muncul.
  - **Auto-mix BGM** (YouTube Audio Library), **blur YouTube-safe**, `--crop-bottom` bila film sumber punya hardsub/iklan, color grade sinematik, watermark **`VIGOR FILM`**, serta paket klip CapCut (`clips_all.zip`) & 3 thumbnail Full HD, lalu upload lengkap ke Google Drive.

## Resource Bundled

- `references/channel-persona.md` — **WAJIB DIBACA**: Ciri khas **Bang Vigor (Vigor Film)** v2.0 (sapaan **HANYA `"bray"`**, opening & closing singkat padat, 100% bahasa lisan anti-lebay, formula 3-in-1, tanpa napas/jeda lambat, aman monetisasi YouTube).
- `references/tone-guides.md` — Panduan 4 gaya penceritaan sesuai genre.
- `references/output-template.md` — Template baku naskah akhir, `vo_script.json`, dan skema `clips_plan.json` (termasuk field `character_label`, `character_role`, `keep_audio`, `audio_subtitle`, `ambient_sfx_db`, `blur`).
- `scripts/extract_movie_pack.py` — Ekstraksi metadata, subtitle/transkrip bertimestamp, dan lembar storyboard visual (`storyboards/sheet_XX.jpg`).
- `scripts/generate_vo.py` — Generator VO Google AI Studio (`gemini-3.8-flash-tts`, auto-fallback `gemini-3.8-flash-lite-tts`, suara `id-id-podcaster-1`) dengan **penghapus suara napas (`highpass + agate`)**, **pemadat jeda rapat (`>0.20s → 0.14s`, jeda segmen `260ms`)**, **tempo `--speed 1.07`**, dan `--resume`.
- `scripts/analyze_bgm_library.py` — Deteksi otomatis mood/tempo/vokal dari folder `BGM_YouTube_Audio_Library` tanpa perlu rename file, cache `bgm_catalog.json`.
- `scripts/mix_vo_bgm.py` — Auto-mix VO + BGM (looping crossfade mulus, sidechain auto-ducking, `-14 LUFS`).
- `scripts/render_recap_video.py` — Auto-editor & renderer 1080p 30fps v2 (`--shuffle-mode accent`, `--max-clip-sec 5.0`, lower-third nama karakter, mix audio dialog/SFX asli film + ducking otomatis, blur YouTube-safe, `--crop-bottom`, `--resume`, `--preset`, `clips_all.zip`, `thumbnails/`).
- `scripts/cut_clips.py` — Alternatif pemotong klip mentah cepat tanpa render penuh.

---

## Prasyarat Lingkungan

1. **Google Drive CLI (`gdrive`)** — cek login dengan `gdrive auth status`.
2. **FFmpeg & FFprobe** — `command -v ffmpeg ffprobe` (`sudo apt-get install -y ffmpeg` bila belum ada).
3. **Python Pillow** — `python3 -c "import PIL"` (`pip install Pillow` bila belum ada).
4. **API Key Google AI Studio (`GEMINI_TTS_API_KEY`)** — jika belum ada, minta lewat `<credential-card kind="raw_secret" env-var="GEMINI_TTS_API_KEY" ...>`.
5. **Opsional `faster-whisper`** — jika film tidak punya subtitle tertanam maupun `.srt`.

---

## FASE 1 — ANALISIS FILM, NASKAH & VOICE-OVER (WAJIB STOP & REVIEW USER!)

### Tahap 1 — Ambil Film & Subtitle dari Google Drive
1. Cek file film & folder asalnya di Drive (`gdrive readonly info` + `gdrive readonly ls`) untuk mencari `.srt`/`.ass`/`.vtt` pendamping.
2. Unduh ke folder kerja scratch (misal `<scratch>/vigor_<slug_film>/movie.mp4`). Jangan pernah mengubah/menghapus file asli user.

### Tahap 2 — Ekstraksi Dialog & Storyboard Visual
Jalankan `scripts/extract_movie_pack.py`:
```bash
python3 "<SKILL_DIR>/scripts/extract_movie_pack.py" \
  --video "<WORK_DIR>/movie.mp4" \
  --out "<WORK_DIR>/pack" \
  --interval 45 \
  --grid 4x4
```
Gunakan `--sub` jika ada subtitle eksternal, atau `--transcribe` jika tidak ada subtitle sama sekali.

### Tahap 3 — "Menonton" Film Secara Utuh (Dialog + Storyboard)
1. Baca seluruh `dialogue_chunks/` (atau audio chunks jika tanpa subtitle) dan inspeksi semua `storyboards/sheet_XX.jpg` via `view_file`.
2. Catat khusus untuk kualitas v2.0:
   - **Daftar Karakter Penting + Timestamp Kemunculan Pertama** (untuk `character_label` & `character_role` di Fase 2).
   - **6–10 Momen Dialog / SFX Asli Film Paling Ikonik** (durasi 2–4 detik — teriakan, konflik panas, ledakan, dialog terkenal — beserta teks terjemahannya untuk `"keep_audio": true` & `"audio_subtitle"` di Fase 2!).
   - **Cek Hardsub / Banner Iklan** di bagian bawah video sumber (jika ada, catat rasio `--crop-bottom`, misal `0.14`).
   - **Audit Sensor YouTube-Safe** (darah/luka parah/vulgar/tenggelam → tandai `"blur"` di Fase 2).

### Tahap 4 — Susun Naskah Bang Vigor (`naskah_alur_cerita.md` & `vo_script.json`)
**WAJIB ikuti `references/channel-persona.md` v2.0:**
- **Sapaan 100% `"bray"`** — DILARANG ADA KATA `"bro"`! Validasi dengan skrip Python sebelum TTS!
- **Opening (`01_hook`) SINGKAT:** 12–20 detik (**35–55 kata**) — langsung *hook* + transisi singkat Bang Vigor.
- **Closing (`outro`) SINGKAT:** 15–22 detik (**40–60 kata**) — opini 1 kalimat + pertanyaan komentar + pamit cepat.
- **Total Panjang Naskah (untuk film panjang):** **2.800–3.400 kata** (14–16 segmen) agar setelah dipercepat `1.07x` & dipadatkan jedanya, durasi final tetap **≥ 18 menit** (ideal 18–22 menit)!
- **Sisipan Jeda Dialog Asli (Opsional Terencana):** Pada 5–8 transisi antar-segmen yang akan disisipi potongan suara percakapan asli film (2.5–4.0 detik), tandai `"dialogue_break_sec": 3.0` di `vo_script.json` (atau rencanakan klip `keep_audio` pada titik yang bersih dari narasi VO).
- Nol kata buku kaku (`ialah`, `melainkan`, `alih-alih`, `tersebut`, dll.), nol kata pemicu dolar kuning YouTube, dan nol `<short pause>` berlebihan!
- Sertakan 5 ide judul CTR tinggi, 3 konsep thumbnail, dan deskripsi SEO + Chapters.

### Tahap 5 — Generate Audio Voice-Over v2 (`generate_vo.py`) & CHECKPOINT PERSETUJUAN!
Jalankan `generate_vo.py` dengan pengaturan v2.0 (bebas napas, jeda padat 260ms, tempo cepat natural `1.07x`):
```bash
python3 "<SKILL_DIR>/scripts/generate_vo.py" \
  --script "<WORK_DIR>/output/vo_script.json" \
  --out "<WORK_DIR>/output/vo" \
  --model gemini-3.8-flash-tts \
  --voice id-id-podcaster-1 \
  --speed 1.07 \
  --pause-ms 260 \
  --delay 3.0 \
  --resume
```
1. **Dengarkan sendiri sampel audio** (`01_hook.mp3`, 1 segmen tengah, dan `outro.mp3`) lewat `view_file` untuk memastikan:
   - Tidak ada suara tarikan napas mengganggu.
   - Jeda singkat & mengalir cepat, tempo pas.
   - Tidak ada kata `"bro"`, opening & closing benar-benar ringkas.
   - Durasi total `full_vo_duration_hms >= 00:18:00`.
2. **Pilih & rekomendasikan 1–2 BGM** dari folder `BGM_YouTube_Audio_Library` (gunakan cache `bgm_catalog.json` atau `analyze_bgm_library.py`) dan buat draft `voice_over_with_bgm.mp3` bila membantu user mengecek rasa audio.
3. **Upload draft Fase 1 ke Google Drive** (`naskah_alur_cerita.md`, `voice_over_full.mp3`, `vo_segments/`, `vo_manifest.csv`) + tampilkan artefak naskah.
4. **🛑 WAJIB BERHENTI DI SINI!** Tanyakan ke Bang Vigor:
   - Apakah naskah, sapaan `"bray"`, opening/closing, kecepatan VO, dan jedanya sudah pas?
   - Jika ada yang ingin direvisi (perbaikan kalimat di segmen tertentu, atur `--speed`, ganti BGM), revisi dulu (`--resume` pada segmen yang diubah saja) sampai Bang Vigor bilang **"Oke, lanjut ke editing video!"**.

---

## FASE 2 — EDITING & RENDER VIDEO 1080p PRO (HANYA SETELAH FASE 1 DISETUJUI!)

### Tahap 6 — Rancang `clips_plan.json` Presisi & Sinkron Narasi
1. **Sinkronisasi Ketat Per Kalimat / Beat Narasi (`vo_cue`):**
   - Cocokkan setiap potongan klip secara berurutan kronologis dengan apa yang sedang diucapkan Bang Vigor di segmen tersebut! **Narasi belum selesai membahas kejadian A, visual TIDAK boleh lompat ke kejadian B.**
   - Durasi tiap klip: **3.0 – 5.0 detik (maksimal 5.0 detik!)**. Hitung jumlah klip tiap segmen dari `slot_duration_sec` di `vo_manifest.csv` (`jumlah_klip ≈ ceil(slot_duration_sec / 4.0)` agar setiap klip nyaman di rentang 3.5–4.8 detik, tidak pernah melampaui 5.0 detik).
2. **Label Teks Nama Karakter (`character_label` & `character_role`):**
   - Pada klip kemunculan pertama setiap tokoh utama/penting (minimal 4–8 tokoh per film), isi:
     ```json
     "character_label": "DICK BEST",
     "character_role": "Pilot Pengebom Tukik AS"
     ```
3. **Sisipan Suara Percakapan / SFX Asli Film (Anti-Flat!):**
   - Pasang **6–10 klip dialog/momen ikonik** dengan `"keep_audio": true` (dan `"audio_subtitle": "Terjemahan singkat Bahasa Indonesia"` jika film berbahasa asing) tepat pada jeda/slot dialog yang direncanakan!
   - Pada klip aksi besar / ledakan / kejar-kejaran, tambahkan `"ambient_sfx_db": -22.0` agar suara atmosfer film tipis tetap terasa di bawah VO + BGM.
4. **Sensor YouTube-Safe (`blur`) & `thumbnail_frames`:**
   - Tandai `"blur": "gore"` / `"center"` / `"full"` / `"box:x,y,w,h"` pada semua frame sensitif.
   - Pilih 3 `thumbnail_frames` dramatis bebas spoiler fatal & bebas teks/hardsub.

### Tahap 7 — Auto-Mix BGM & Render Video Utuh 1080p 30fps (`VigorFilm_Final.mp4`)
1. Pastikan `voice_over_with_bgm.mp3` sudah dimix dengan `scripts/mix_vo_bgm.py` (`--bgm-db -17.5`).
2. Render video final dengan mode v2.0 (`--shuffle-mode accent`, `--max-clip-sec 5.0`, `--resume`):
   ```bash
   python3 "<SKILL_DIR>/scripts/render_recap_video.py" \
     --video "<WORK_DIR>/movie.mp4" \
     --plan "<WORK_DIR>/output/clips_plan.json" \
     --audio "<WORK_DIR>/output/vo/voice_over_with_bgm.mp3" \
     --vo-manifest "<WORK_DIR>/output/vo/vo_manifest.csv" \
     --out "<WORK_DIR>/output/render" \
     --width 1920 --height 1080 --fps 30 \
     --shuffle-mode accent \
     --max-clip-sec 5.0 \
     --crop-bottom 0.0 \
     --watermark "VIGOR FILM" \
     --preset superfast \
     --resume \
     --workers 2
   ```
   *(Ganti `--crop-bottom 0.14` jika film sumber memiliki hardsub/banner iklan di bagian bawah.)*
3. **QA Visual & Audio Wajib Sebelum Upload:**
   - Inspeksi 3 frame hasil `VigorFilm_Final.mp4` (termasuk 1 frame dengan `character_label` dan 1 frame dialog `audio_subtitle`) + 3 thumbnail via `view_file`.
   - Dengarkan cuplikan audio hasil mux (termasuk 1 transisi masuk ke klip dialog asli film) via `view_file` untuk memastikan ducking halus dan audio hidup!

### Tahap 8 — Upload Paket Lengkap ke Google Drive
Upload ke folder `VigorFilm_<Judul_Film>` di Google Drive:
- **`VigorFilm_Final.mp4`** (video jadi utuh 1080p Full HD)
- `naskah_alur_cerita.md` (dengan Chapters presisi)
- `voice_over_with_bgm.mp3`, `voice_over_full.mp3`, `vo_manifest.csv`, dan `vo_segments/`
- `clips_all.zip`, `clips_plan.json`, `clips_manifest.csv`, `render_summary.json`
- `thumbnails/thumb_01..03.jpg`
- Bookmark tautan folder Google Drive sebagai URL artifact `UserFacing: true`.

---

## Catatan Kualitas & Etika

- **Anti-Halusinasi Plot:** Jangan mengarang adegan/tokoh yang tidak ada di film.
- **Privasi & Keamanan Drive:** Jangan pernah menghapus file asli user atau mengubah izin ke publik (`--type anyone`) tanpa perintah eksplisit.
- **Fair Use:** Sertakan catatan disclaimer Fair Use di deskripsi YouTube.
