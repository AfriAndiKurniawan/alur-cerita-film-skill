---
name: alur-cerita-film
description: "Menganalisis film panjang (hingga 2+ jam) dari Google Drive atau file lokal, lalu menghasilkan paket produksi YouTube Alur Cerita Film Vigor Film v3.0 (Cinema Storytelling Edition ala Mr.Babao) dalam 2 FASE terkontrol: FASE 1 (Naskah semi-formal storytelling hangat & mengalir dengan sapaan 'bray' hemat di intro/outro, struktur 5 babak Cold Open + Intro + Title Card + Audio-Pivot + Refleksi Moral, Voice-Over id-id-podcaster-1 tempo normal 1.0x bebas napas & jeda padat — WAJIB berhenti untuk review & revisi user dulu), lalu FASE 2 setelah disetujui (Auto-Edit Clean Cinema 1080p 24fps tanpa zoompan/vignette/acak, 100% runtut kronologis durasi shot elastis, Multi-BGM dinamis per emosi dengan Audio-Pivot Bridge suara asli film, Title Card otomatis, subtitle dialog gaya Netflix tanpa kotak hitam, dual watermark Vigor Film, blur YouTube-safe, Ending Flashback Montage, paket klip CapCut, dan upload ke Google Drive)."
---

# Alur Cerita Film — Vigor Film v3.0 (Cinema Storytelling Edition ala Mr.Babao)

Skill ini memandu alur kerja profesional **2 FASE DENGAN GATE PERSETUJUAN WAJIB** untuk mengubah film panjang (2+ jam di Google Drive atau lokal) menjadi konten **YouTube Vigor Film** berstandar sinematik papan atas (mengadopsi disiplin editing, ritme, multi-BGM, dan storytelling *Mr.Babao*):

- **FASE 1 (Analisis Film → Naskah Semi-Formal Sinematik → Audio VO & Timeline Master → STOP UNTUK REVIEW USER!):**
  Jangan pernah langsung render video! Selesaikan analisis film, naskah 5 babak semi-formal hangat & mengalir (`id-id-podcaster-1`, tempo normal `1.0x`, bebas suara napas, jeda padat `260ms`, sapaan **`"bray"` hemat & ikonik** hanya di intro & closing `"Pesannya apa bray?"`), beserta pemetaan **Multi-BGM 5 mood** dan **8–14 titik Audio-Pivot Bridge**, lalu **berhenti dan serahkan ke user untuk dicek & direvisi** sampai user menyatakan *"Oke / Lanjut editing!"*.
- **FASE 2 (Clean Cinema 24fps Auto-Edit — HANYA SETELAH FASE 1 DISETUJUI!):**
  Render `VigorFilm_Final.mp4` (`1920×1080` **`24fps`** native cinema, durasi **≥ 18 menit**, ideal 19–22 menit) dengan:
  - **100% Clean Native Cinema Footage:** Nol `zoompan` palsu, nol vignette gelap, nol color grading berlebihan, nol fade-to-black di setiap pergantian bab.
  - **100% Kronologis Runtut (Nol Acak!) & Durasi Shot Elastis:** Mengikuti alur adegan asli film (*Scene-Flow Compression*, durasi fleksibel `1.2s–12.0s+` mengikuti ritme adegan, bukan dipaksa seragam 5 detik).
  - **Struktur 5 Babak Sinematik Otomatis:**
    1. **Silent-VO Cold Open (`8–10s`):** Cuplikan cepat `1.5–2.2s` + 100% suara/SFX asli film + `2.5s` layar hitam suspens.
    2. **Channel Intro Bumper (`15–24s`):** BGM `intro_upbeat` enerjik + `0.5s` fade-in visual.
    3. **Clean Title Card (`4.0s`):** Layar hitam + teks putih bold uppercase `JUDUL FILM TAHUN` (reveal halus → tahan → fade-out) → `0.4s` fade-in Scene 1.
    4. **Alur Cerita + Multi-BGM "Audio-Pivot Bridge":** BGM otomatis berganti sesuai emosi (`drama_piano`, `dark_suspense`, `action_epic`, dll.) dan otomatis **dimatikan ke hening total** selama klip dialog/SFX asli film (`2.5–8s`) sehingga suara asli film tampil jernih dengan subtitle gaya Netflix tanpa kotak hitam!
    5. **Refleksi Moral & Ending Flashback Montage:** `5.5s` layar hitam dramatis → `"Di sanalah film pun selesai. Pesannya apa bray?"` di atas montase flashback hangat + BGM `emotional_outro`.
  - **Dual Watermark `Vigor Film`** tipis bersih di pojok kiri-atas & kanan-bawah, blur YouTube-safe, `--crop-bottom` bila film sumber punya hardsub/iklan, paket klip CapCut (`clips_all.zip`), dan 3 thumbnail Full HD bersih.

## Resource Bundled

- `references/channel-persona.md` — **WAJIB DIBACA**: Standar v3.0 **Bang Vigor (Vigor Film)** (bahasa semi-formal storytelling ala *Mr.Babao*, sapaan `"bray"` hemat & ikonik, struktur 5 babak, TTS style prompt hangat & dalam, aman monetisasi YouTube).
- `references/tone-guides.md` — Panduan gaya penceritaan & pemetaan **Multi-BGM 5 Mood** per genre film.
- `references/output-template.md` — Template baku `naskah_alur_cerita.md` dan skema JSON v3.0 (`vo_script.json`, `bgm_map.json`, `clips_plan.json`).
- `scripts/extract_movie_pack.py` — Ekstraksi metadata, subtitle/transkrip bertimestamp, lembar storyboard visual (`storyboards/sheet_XX.jpg`), **Auto-Deteksi Puncak SFX & Jeda Hening Dramatis (`sfx_peaks.json` + `audio_peaks_report.md`)**, serta **Drill-Down Storyboard Rapat + Deteksi Cut Kamera Asli (`--zoom-ranges --zoom-step 2.0 --detect-cuts`)**.
- `scripts/generate_vo.py` — Generator VO v3.0 (`gemini-3.8-flash-tts` / fallback `gemini-3.8-flash-lite-tts`, `id-id-podcaster-1`, `--speed 1.0`, bebas napas, jeda padat `260ms`, `--resume`) yang otomatis menyusun `voice_over_full.mp3` **zero-drift PCM**, `vo_manifest.csv`, dan **`timeline_manifest.json`** (slot Cold Open, Title Card, Audio-Pivot, Pre-Outro & span Multi-BGM).
- `scripts/analyze_bgm_library.py` — Deteksi otomatis mood/tempo/vokal dari folder `BGM_YouTube_Audio_Library` di Google Drive.
- `scripts/mix_vo_bgm.py` — Auto-Mix v3.0 **Multi-BGM Dinamis & Audio-Pivot Engine** (otomatis pindah lagu antar babak + mute bersih pada Cold Open, Title Card & semua klip suara asli film; kalibrasi `-15.5 dB` / `-15.5 LUFS` ala Mr.Babao).
- `scripts/render_recap_video.py` — Auto-Editor & Renderer v3.0 **Clean Cinema 24fps** (kronologis murni, durasi shot elastis, built-in `title_card` & `black_pause`, dual watermark, subtitle dialog gaya Netflix tanpa kotak hitam, blur YouTube-safe, `--crop-bottom`, `--cinema-bars`, `--resume`, `clips_all.zip`, `thumbnails/`).
- `scripts/cut_clips.py` — Alternatif pemotong klip mentah cepat tanpa render penuh.

---

## Prasyarat Lingkungan

1. **Google Drive CLI (`gdrive`)** — cek login dengan `gdrive auth status`.
2. **FFmpeg & FFprobe** — `command -v ffmpeg ffprobe` (`sudo apt-get install -y ffmpeg` bila belum ada).
3. **Python Pillow** — `python3 -c "import PIL"` (`pip install Pillow` bila belum ada).
4. **API Key Google AI Studio (`GEMINI_TTS_API_KEY`)** — jika belum ada, minta lewat `<credential-card kind="raw_secret" env-var="GEMINI_TTS_API_KEY" ...>`.
5. **Opsional `faster-whisper`** — jika film tidak punya subtitle tertanam maupun `.srt`.

---

## FASE 1 — ANALISIS FILM, NASKAH 5 BABAK & VOICE-OVER (WAJIB STOP & REVIEW USER!)

### Tahap 1 — Ambil Film & Subtitle dari Google Drive
1. Cek file film & folder asalnya di Drive (`gdrive readonly info` + `gdrive readonly ls`) untuk mencari `.srt`/`.ass`/`.vtt` pendamping.
2. Unduh ke folder kerja scratch (misal `<scratch>/vigor_<slug_film>/movie.mp4`). Jangan pernah mengubah/menghapus file asli user.

### Tahap 2 — Ekstraksi Dialog, Puncak SFX Audio & Storyboard Visual
```bash
python3 "<SKILL_DIR>/scripts/extract_movie_pack.py" \
  --video "<WORK_DIR>/movie.mp4" \
  --out "<WORK_DIR>/pack" \
  --interval 45 \
  --grid 4x4
```
Gunakan `--sub` jika ada subtitle eksternal, atau `--transcribe` jika tidak ada subtitle sama sekali. Skrip ini kini otomatis menghasilkan **`audio_peaks_report.md` & `sfx_peaks.json`** (kandidat terbaik Cold Open, puncak SFX/ledakan, dan jeda hening dramatis!).

### Tahap 3 — "Menonton" Film Secara Utuh (Dialog + Audio Peaks + Storyboard)
1. Baca seluruh `dialogue_chunks/`, baca **`audio_peaks_report.md`**, dan inspeksi semua `storyboards/sheet_XX.jpg` via `view_file`.
2. Catat khusus untuk standar v3.0:
   - **3–5 Shot Cold Open Terbaik** (gunakan kandidat di `audio_peaks_report.md`, `1.5–2.2s` + suara/SFX asli paling menegangkan).
   - **8–14 Momen Audio-Pivot Bridge** (kombinasikan `top_sfx_peaks` + `dramatic_silence_drops` + dialog kunci, durasi `2.5–8.0s`, beserta terjemahan Indonesia singkat untuk subtitle gaya Netflix — utamakan pada titik perpindahan suasana/BGM!).
   - **5–8 Shot Hangat/Emosional untuk Ending Flashback Montage** (momen penting dari awal–tengah film yang relevan dengan pesan moral akhir).
   - **Cek Hardsub / Banner Iklan** di bagian bawah film sumber (catat `--crop-bottom`, misal `0.14`).
   - **Audit Sensor YouTube-Safe** (darah/luka parah/vulgar → tandai `"blur"` di Fase 2).

### Tahap 4 — Susun Naskah 5 Babak Semi-Formal (`naskah_alur_cerita.md` & `vo_script.json`)
**WAJIB ikuti `references/channel-persona.md` v3.0:**
- **Gaya bahasa:** Semi-formal storytelling hangat, rapi, kaya rasa, dan mengalir ala *Mr.Babao* (nol `lo/gue`, nol `"bro"`).
- **Sapaan `"bray"` hemat & ikonik:** Hanya di Intro Bumper (`01_intro`) dan Closing Refleksi (`"Di sanalah film pun selesai. Pesannya apa bray?"` / pamit).
- **Struktur Timeline di `vo_script.json`:**
  - `cold_open_sec`: `8.5–10.5`
  - `01_intro`: 40–65 kata, `bgm_mood: "intro_upbeat"`, `title_card_after_sec: 4.0`
  - Badan cerita (`02_...` s.d. `14_...`): ~2.600–3.200 kata total agar durasi video final **≥ 18 menit** (ideal 19–22 menit); setiap segmen diberi `bgm_mood` sesuai emosi (`drama_piano`, `dark_suspense`, `action_epic`, dll.) dan `dialogue_break_sec: 3.0..8.0` pada titik-titik Audio-Pivot Bridge!
  - `99_outro`: `pause_before_sec: 5.5` (layar hitam refleksi), `bgm_mood: "emotional_outro"`, 85–130 kata.
- Validasi naskah dengan Python sebelum TTS: pastikan nol kata `"bro"` dan nol kata pemicu dolar kuning YouTube.

### Tahap 5 — Generate Voice-Over & Draft Multi-BGM → CHECKPOINT PERSETUJUAN!
1. Jalankan `generate_vo.py` v3.0:
   ```bash
   python3 "<SKILL_DIR>/scripts/generate_vo.py" \
     --script "<WORK_DIR>/output/vo_script.json" \
     --out "<WORK_DIR>/output/vo" \
     --model gemini-3.8-flash-tts \
     --voice id-id-podcaster-1 \
     --speed 1.0 \
     --pause-ms 260 \
     --delay 3.0 \
     --resume
   ```
2. **Dengarkan sendiri sampel audio** (`01_intro.mp3`, 1 segmen badan cerita, dan `99_outro.mp3`) via `view_file` untuk memastikan bebas napas, jeda pas, intonasi hangat mengalir, dan durasi total `>= 00:18:00`.
3. **Susun `bgm_map.json` (5 Mood dari folder Drive `BGM_YouTube_Audio_Library`)** dan buat draft `voice_over_with_bgm.mp3` lewat `mix_vo_bgm.py` v3.0 agar Bang Vigor bisa langsung merasakan perpindahan musik antar babaknya:
   ```bash
   python3 "<SKILL_DIR>/scripts/mix_vo_bgm.py" \
     --vo "<WORK_DIR>/output/vo/voice_over_full.mp3" \
     --timeline "<WORK_DIR>/output/vo/timeline_manifest.json" \
     --bgm-map "<WORK_DIR>/output/bgm_map.json" \
     --out "<WORK_DIR>/output/vo/voice_over_with_bgm.mp3"
   ```
4. **Upload draft Fase 1 ke Google Drive** (`naskah_alur_cerita.md`, `voice_over_full.mp3`, `voice_over_with_bgm.mp3`, `vo_segments/`, `vo_manifest.csv`, `timeline_manifest.json`) + tampilkan artefak naskah.
5. **🛑 WAJIB BERHENTI DI SINI!** Tanyakan ke Bang Vigor apakah naskah, gaya bahasa, pemetaan Multi-BGM, dan audio VO sudah pas. Revisi dulu (`--resume` pada segmen yang berubah saja) sampai Bang Vigor menyetujui *"Lanjut editing!"*.

---

## FASE 2 — CLEAN CINEMA 24FPS AUTO-EDIT (HANYA SETELAH FASE 1 DISETUJUI!)

### Tahap 6 — Drill-Down Adegan Rapat & Rancang `clips_plan.json` v3.0 (Presisi Detik!)
1. **WAJIB Drill-Down Storyboard Rapat (`2 detik`) + Deteksi Cut Kamera** pada adegan kunci (Cold Open, Audio-Pivot Bridges, Klimaks, Ending Flashback) sebelum menetapkan timestamp `start`/`end`:
   ```bash
   python3 "<SKILL_DIR>/scripts/extract_movie_pack.py" \
     --video "<WORK_DIR>/movie.mp4" \
     --out "<WORK_DIR>/pack" \
     --zoom-ranges "00:12:30-00:13:30,00:45:00-00:46:30,01:25:00-01:26:30" \
     --zoom-step 2.0 \
     --detect-cuts
   ```
   Inspeksi `storyboards/zoom_*.jpg` dan `scene_cuts.json` agar setiap titik potong pas pada batas cut kamera asli (bukan memotong di tengah gerakan!).
2. **Slot `__cold_open__`:** 3–5 klip cepat (`1.5–2.2s`, `"keep_audio": true`, `1.0×` normal) + 1 klip `"type": "black_pause"` (`2.5s`).
3. **Slot `01_intro`:** 4–5 klip spektakuler Babak 2/3 dengan `"effect": "intro_slow"` (`0.55×` smooth motion-blended slow-mo ala Mr.Babao!) + `"fade_in": 0.5` di klip pertama.
4. **Slot `__title_card__`:** 1 klip `"type": "title_card"`, `"text": "JUDUL FILM TAHUN"`.
5. **Slot Badan Cerita (`02_...` dst.):**
   - Klip pertama pasca Title Card diberi `"fade_in": 0.4`.
   - Seluruh klip disusun **100% runtut kronologis mengikuti adegan film** (*Scene-Flow Compression*: gunakan `"effect": "cinematic_slow"` (`0.68×` smooth slow-mo anti-Content ID bersih ala Mr.Babao) pada klip narasi dramatis non-dialog, dan `"effect": "steady"` (`1.0×`) pada aksi cepat — **NOL acak klip, NOL flip, NOL `zoompan` palsu**!).
   - Setiap slot `<seg_id>__break` diisi 1–2 klip `"keep_audio": true` (otomatis terkunci `1.0×` dan terkalibrasi `-18.5 LUFS` agar tidak mengagetkan telinga!) + `"audio_subtitle"` terjemahan Indonesia singkat (gaya Netflix bersih tanpa kotak hitam) bila film sumber tanpa hardsub.
6. **Slot `99_outro__pre` & `99_outro`:**
   - `99_outro__pre`: `"type": "black_pause"` (`5.5s`).
   - `99_outro`: **Ending Flashback Montage** (6–10 klip kronologis momen hangat/emosional dari awal–akhir film, `"effect": "intro_slow"` / `"cinematic_slow"`).
7. **Sensor YouTube-Safe (`blur`) & 3 `thumbnail_frames` Full HD bersih.**

### Tahap 7 — Render Video Final Clean Cinema 1080p 24fps (`VigorFilm_Final.mp4`)
```bash
python3 "<SKILL_DIR>/scripts/render_recap_video.py" \
  --video "<WORK_DIR>/movie.mp4" \
  --plan "<WORK_DIR>/output/clips_plan.json" \
  --audio "<WORK_DIR>/output/vo/voice_over_with_bgm.mp3" \
  --timeline "<WORK_DIR>/output/vo/timeline_manifest.json" \
  --out "<WORK_DIR>/output/render" \
  --width 1920 --height 1080 --fps 24 \
  --fit-mode fit_native \
  --watermark "Vigor Film" \
  --watermark-style dual \
  --crop-bottom 0.0 \
  --preset superfast \
  --resume \
  --workers 2
```
*(Default `--fit-mode fit_native` mempertahankan rasio asli film tanpa crop/zoom persis seperti Mr.Babao; gunakan `--crop-bottom 0.14` hanya jika film sumber punya banner iklan/hardsub yang harus dipotong.)*

**QA Visual & Audio Wajib Sebelum Upload:**
- Inspeksi frame Cold Open, Title Card, 1 frame badan cerita, 1 frame subtitle dialog `keep_audio`, dan 3 thumbnail via `view_file` untuk memastikan dual watermark rapi, subtitle bersih tanpa kotak hitam, dan visual 100% bebas artefak.
- Dengarkan cuplikan audio hasil mux di Cold Open → Intro → Title Card → Scene 1 dan di minimal 1 titik Audio-Pivot Bridge via `view_file` untuk memastikan perpindahan Multi-BGM & suara asli film mulus tanpa kliping!

### Tahap 8 — Upload Paket Lengkap ke Google Drive
Upload ke folder `VigorFilm_<Judul_Film>` di Google Drive:
- **`VigorFilm_Final.mp4`** (1080p 24fps Clean Cinema)
- `naskah_alur_cerita.md` (dengan Chapters presisi)
- `voice_over_with_bgm.mp3`, `voice_over_full.mp3`, `vo_manifest.csv`, `timeline_manifest.json`, `bgm_map.json`, dan `vo_segments/`
- `clips_all.zip`, `clips_plan.json`, `clips_manifest.csv`, `render_summary.json`
- `thumbnails/thumb_01..03.jpg`
- Bookmark tautan folder Google Drive sebagai URL artifact `UserFacing: true`.

---

## Catatan Kualitas & Etika

- **Anti-Halusinasi Plot:** Jangan mengarang adegan/tokoh yang tidak ada di film.
- **Privasi & Keamanan Drive:** Jangan pernah menghapus file asli user atau mengubah izin ke publik (`--type anyone`) tanpa perintah eksplisit.
- **Fair Use:** Sertakan catatan disclaimer Fair Use di deskripsi YouTube.
