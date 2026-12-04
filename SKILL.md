---
name: alur-cerita-film
description: "Menganalisis film panjang (hingga 2+ jam) dari Google Drive atau file lokal, lalu menghasilkan paket produksi YouTube Alur Cerita Film Vigor Film lengkap: naskah narasi bahasa lisan Bang Vigor, audio Voice-Over otomatis Google AI Studio (id-id-podcaster-1) + auto-mix BGM, ide judul/thumbnail/SEO, auto-edit & render video utuh 1080p 30fps (klip 3-4 detik, zoom, slowmo, speedup, flip selektif, color grade, watermark VIGOR FILM, transisi babak), sekaligus paket klip terpisah untuk CapCut, lalu upload semua hasilnya ke Google Drive."
---

# Alur Cerita Film — Vigor Film (End-to-End YouTube Movie Recap Pipeline)

Skill ini memandu alur kerja lengkap untuk mengubah file film berdurasi panjang (termasuk film 2+ jam di Google Drive atau lokal) menjadi paket produksi konten **YouTube Vigor Film** siap upload:

1. **Naskah Narasi Siap Voice-Over (VO)** bergaya **Bang Vigor — Vigor Film** lengkap dari Cold Open Hook → Babak 1 → Babak 2 → Babak 3/Ending → Penutup (`references/channel-persona.md`), menggunakan 100% bahasa lisan Indonesia natural dan **timestamp klip 3–4 detik** di setiap segmen.
2. **Audio Voice-Over Otomatis (Google AI Studio — Gemini 3.8 TTS, suara default `id-id-podcaster-1`)** per segmen (`01_hook.mp3`, dst.) + 1 file utuh (`voice_over_full.mp3`), plus **auto-mix musik latar (BGM)** dari folder Google Drive `BGM_YouTube_Audio_Library` dengan *auto-ducking* (`voice_over_with_bgm.mp3`).
3. **Paket Packaging YouTube**: 5 ide judul menarik, 3 konsep thumbnail (+ gambar frame asli dari film), dan deskripsi SEO.
4. **Auto-Edit & Render Video Utuh 1080p 30fps (`VigorFilm_Final.mp4`)** — klip cepat 3–4 detik sinkron otomatis dengan durasi VO per segmen, variasi efek (`zoom_in`, `zoom_out`, `slowmo`, `speedup`, `steady`), *selective mirror/flip*, *color grading* sinematik + vignette, transisi fade antar babak, watermark tipis `"VIGOR FILM"`, **sekaligus tetap menyertakan klip terpisah (`clips_all.zip`) & audio VO mentah** untuk kemudahan poles di CapCut, lalu di-upload ke Google Drive.

## Resource Bundled

- `references/channel-persona.md` — **WAJIB DIBACA**: Ciri khas pembawaan **Vigor Film (Bang Vigor)** (suara asli Indonesia `id-id-podcaster-1`, 100% bahasa lisan anti-lebay, formula 3-in-1 teman nongkrong + roasting ringan + pengamat film tajam, Cold Open Hook, sapaan bro/bray, julukan tokoh, celetukan 1 kalimat, dan mode tenang-serius saat klimaks).
- `references/tone-guides.md` — Panduan 4 gaya penceritaan sesuai genre (Santai & Dramatis, Misterius & Menegangkan, Komedi & Roasting Ringan, Serius & Analitis).
- `references/output-template.md` — Template baku untuk naskah akhir, tabel timestamp, `vo_script.json`, dan skema `clips_plan.json` (termasuk field `segment_id`, `effect`, `flip`).
- `scripts/extract_movie_pack.py` — Ekstraksi metadata, subtitle/transkrip bertimestamp, dan lembar storyboard visual (contact sheet) dari video panjang.
- `scripts/generate_vo.py` — Generator audio Voice-Over otomatis lewat Google AI Studio (`gemini-3.8-flash-tts`, default suara `id-id-podcaster-1`) dengan pemecah kalimat panjang, auto-jeda adaptif, pangkas dead-air, retry rate-limit, normalisasi loudness, dan `vo_manifest.csv`.
- `scripts/analyze_bgm_library.py` — Deteksi otomatis mood, tempo, energi, dan vokal dari koleksi musik BGM tanpa perlu rename file, simpan cache `bgm_catalog.json`, dan pilih lagu paling cocok untuk genre film.
- `scripts/mix_vo_bgm.py` — Auto-mix Voice-Over + musik latar BGM (YouTube Audio Library) dengan looping crossfade mulus, sidechain auto-ducking, dan normalisasi `-14 LUFS` standar YouTube.
- `scripts/render_recap_video.py` — Auto-editor & renderer video final 1080p 30fps (`VigorFilm_Final.mp4`) + ekstrak klip terpisah (`clips_all.zip`), `thumbnails/`, dan `clips_manifest.csv`.
- `scripts/cut_clips.py` — Alternatif pemotong klip cepat tanpa efek/render penuh (jika user hanya ingin potongan mentah cepat).

---

## Prasyarat Lingkungan

Sebelum memproses video, pastikan dependensi berikut tersedia:

1. **Google Drive CLI (`gdrive`)** — jika film berasal dari Google Drive, periksa login dengan `gdrive auth status` (ikuti skill `gdrive`).
2. **FFmpeg & FFprobe** — cek dengan `command -v ffmpeg ffprobe`. Jika belum ada:
   ```bash
   sudo apt-get update && sudo apt-get install -y ffmpeg
   ```
3. **Python Pillow** (untuk mencetak label timestamp tajam & menyusun grid storyboard) — cek dengan `python3 -c "import PIL"`. Jika belum ada:
   ```bash
   pip install Pillow
   ```
4. **API Key Google AI Studio (`GEMINI_TTS_API_KEY`)** — untuk menghasilkan audio Voice-Over otomatis lewat Gemini 3.8 TTS. Jika belum ada di environment, minta user menyimpannya lewat `<credential-card kind="raw_secret" env-var="GEMINI_TTS_API_KEY" ...>` (jangan pernah meminta atau mencetak API key di chat).
5. **Opsional Speech-to-Text (`faster-whisper`)** — hanya diperlukan jika film **tidak punya subtitle** tertanam maupun file `.srt` terpisah:
   ```bash
   pip install faster-whisper
   ```

---

## Alur Kerja (6 Tahap)

### Tahap 1 — Ambil Film & Subtitle dari Google Drive

1. Identifikasi sumber film:
   - Jika user memberi link Google Drive (`https://drive.google.com/file/d/<FILE_ID>/...` atau folder), ekstrak `FILE_ID` atau cari lewat `gdrive readonly search`.
   - **Selalu cek folder asal film di Drive** (`gdrive readonly info <FILE_ID>` untuk mendapat `parents`, lalu `gdrive readonly ls <PARENT_ID> --max 50`) guna melihat apakah ada file subtitle `.srt`, `.ass`, atau `.vtt` pendamping. Subtitle eksternal mempercepat analisis secara drastis dan meningkatkan akurasi nama tokoh & dialog.
2. Buat folder kerja sementara di directory scratch percakapan (misal `<scratch>/alur_cerita/<slug_film>/`), lalu unduh film (dan subtitle jika ada):
   ```bash
   gdrive readonly download <VIDEO_FILE_ID> --out "<WORK_DIR>/movie.mkv"
   # Jika ada subtitle terpisah:
   gdrive readonly download <SUB_FILE_ID> --out "<WORK_DIR>/sub.srt"
   ```
   > **Aturan Keamanan Drive:** Jangan pernah menghapus, memindahkan, atau mengubah izin publik file asli milik user.

---

### Tahap 2 — Ekstraksi Dialog & Storyboard Visual

Jalankan `scripts/extract_movie_pack.py` untuk memecah film 2 jam menjadi data yang bisa dianalisis secara menyeluruh tanpa melampaui batas ukuran file:

```bash
python3 "<SKILL_DIR>/scripts/extract_movie_pack.py" \
  --video "<WORK_DIR>/movie.mp4" \
  --out "<WORK_DIR>/pack" \
  --interval 50 \
  --grid 4x4
```

Flag penting:
- `--sub "<WORK_DIR>/sub.srt"` — gunakan jika ada file subtitle terpisah dari Drive.
- `--transcribe` — aktifkan transkripsi otomatis via `faster-whisper` jika tidak ada subtitle tertanam maupun eksternal (gunakan `--whisper-model small` atau `base` untuk film 2 jam di CPU; beri tahu user bahwa transkripsi film 2 jam di CPU memakan waktu beberapa menit, atau tawarkan opsi upload `.srt` agar jauh lebih cepat).
- `--focus "01:42:00-01:55:00"` — ekstrak frame lebih rapat (setiap 5–10 detik) khusus pada adegan krusial seperti klimaks atau plot twist.

Output di `<WORK_DIR>/pack/`:
- `metadata.json` — durasi, resolusi, daftar stream audio & subtitle.
- `dialogue_timeline.txt` — seluruh dialog bertimestamp `[HH:MM:SS]` yang sudah dibersihkan.
- `dialogue_chunks/` — pecahan dialog per ~15–20 menit agar mudah dibaca tuntas tanpa terpotong.
- `storyboards/sheet_01.jpg`, `sheet_02.jpg`, ... — grid 4x4 frame adegan dengan badge timestamp `HH:MM:SS` di setiap kotak.

---

### Tahap 3 — "Menonton" Film (Analisis Utuh Dialog + Visual)

**WAJIB lakukan analisis menyeluruh dari menit 00:00 sampai kredit akhir — jangan menebak atau melompati bagian tengah/ending.**

1. **Baca semua file di `dialogue_chunks/` secara berurutan** dari awal hingga akhir. Catat:
   - Nama tokoh utama & hubungan antartokoh.
   - Urutan peristiwa kronologis + timestamp kunci.
   - Motivasi, konflik, petunjuk tersembunyi (*foreshadowing*), dan *plot twist*.
2. **Inspeksi visual lewat `view_file`** pada setiap `storyboards/sheet_XX.jpg` untuk memahami:
   - Penampilan/ciri visual tokoh, ekspresi wajah, lokasi/latar, dan adegan aksi atau horor yang tidak terucap di dialog.
   - Momen paling sinematik/ikonik untuk kandidat **Thumbnail** (catat timestamp persisnya!).
   - **Audit Sensor YouTube-Safe:** Catat semua timestamp yang mengandung adegan sensitif (darah/gore berlebihan, luka parah, senjata tajam menusuk, adegan dewasa/vulgar, rokok/narkoba close-up, tubuh tidak pantas) agar di `clips_plan.json` otomatis diberi `"blur"` (`"gore"`, `"center"`, `"full"`, atau `"box:x,y,w,h"`) atau diganti ke frame reaksi wajah yang aman!
3. Jika ada adegan penting yang kurang jelas di grid (misal teks di layar, ekspresi kunci, atau twist akhir), jalankan ulang `extract_movie_pack.py --focus START-END --interval 4 --only-frames` lalu lihat frame tersebut dengan `view_file`.
4. **Terapkan Ciri Khas Pembawaan Channel & Pilih Gaya (Tone):**
   - **WAJIB baca `references/channel-persona.md`** dan `references/tone-guides.md` sebelum menulis satu kalimat pun.
   - Selalu pertahankan identitas 3-in-1 channel (*teman nongkrong jago cerita* + *roasting ringan 1 kalimat* + *pengamat film tajam*), **Cold Open Hook + kalimat transisi khas**, **julukan singkat tokoh sampingan**, **bahasa aman monetisasi YouTube**, dan **kontras serius saat klimaks**.
   - Jika user meminta gaya tertentu, ikuti. Jika user tidak menyebut gaya, **otomatis sesuaikan dengan genre film** (dan tulis gaya yang dipilih di bagian atas output agar user bisa meminta ganti bila mau):
     - Action / Sci-Fi / Petualangan / Drama Populer → **Santai, Seru & Dramatis**
     - Thriller / Horor / Misteri / Psychological → **Misterius & Menegangkan**
     - Komedi / Film Absurd / Parodi → **Komedi & Roasting Ringan**
     - Drama Mendalam / Biopik / Arthouse → **Serius, Rapi & Analitis**

---

### Tahap 4 — Menyusun Paket Konten YouTube, `clips_plan.json` & `vo_script.json`

Baca `references/channel-persona.md` dan `references/output-template.md`, lalu susun tiga file utama di `<WORK_DIR>/output/`:

1. **`naskah_alur_cerita.md`** (juga sajikan sebagai artifact markdown yang rapi untuk user):
   - **Ringkasan Proyek & Review Singkat**: judul film, durasi asli, **target durasi WAJIB minimal 18 menit (ideal 18–24 menit, ≥ 2.500–3.200 kata VO)**, gaya narasi yang dipakai, skor/kesan singkat.
   - **Paket Packaging YouTube**:
     - **5 Ide Judul Menarik** (memicu rasa penasaran tinggi tanpa clickbait bohong).
     - **3 Konsep Thumbnail** (timestamp frame asli yang aman YouTube, teks singkat 2–4 kata, arahan ekspresi/warna).
     - **Deskripsi SEO YouTube** (ringkasan bebas spoiler besar, daftar chapter estimasi, hashtag, dan catatan Fair Use).
   - **Naskah Narasi Siap Voice-Over (WAJIB ≥ 18 Menit | Minimal 2.500 Kata):**
     - Bahasa Indonesia mengalir sesuai **`references/channel-persona.md`** (alami diucapkan lisan, eufemisme aman monetisasi YouTube, tidak kaku ala terjemahan mesin).
     - **Struktur Mendalam (12–16 Segmen agar mencapai ≥ 18 menit tanpa bertele-tele):**
       - `01_hook` — Cold Open Hook + Kalimat Transisi Khas Bang Vigor (~25–35 detik | ~60–80 kata)
       - `02_babak1_a` s/d `04_babak1_c` — Pengenalan tokoh, dunia cerita, & pemicu konflik secara mendetail (~4–5 menit | ~600–700 kata)
       - `05_babak2_a` s/d `10_babak2_f` — Eskalasi cerita, sub-konflik, detail penting, observasi pengamat film tajam, & celetukan roasting ringan (~8–10 menit | ~1.150–1.400 kata)
       - `11_klimaks_a` s/d `13_ending` — Klimaks, pengungkapan *plot twist*, & resolusi tuntas dalam mode tenang-serius (~4–5 menit | ~550–700 kata)
       - `14_outro` — Penutup, mini-review jujur Bang Vigor & pertanyaan pancing komentar (~40–60 detik | ~100–140 kata)
     - **Validasi Kata Sebelum TTS:** Hitung total kata di `vo_script.json`. Jika masih `< 2.500 kata` (untuk film panjang ≥ 60 menit), **WAJIB perdalam detail adegan** sebelum menjalankan `generate_vo.py` agar durasi final tidak kurang dari **18 menit**!
     - Setiap segmen mencantumkan:
       - Estimasi durasi baca VO (~140 kata/menit).
       - Petunjuk intonasi singkat (`[JEDA]`, `[TEGANG]`, `[NADA SANTAI]`).
       - Daftar **Timestamp Klip** spesifik (`[HH:MM:SS - HH:MM:SS]`).
   - **Aturan Emas Pemotongan Klip & Sensor YouTube-Safe:**
     - Jaga durasi tiap potongan klip cepat dan dinamis (**3–4 detik per scene**, maksimal 5 detik) — untuk video 18–22 menit siapkan sekitar **~280–360 klip** berurutan kronologis agar visual terus bergerak dinamis mengikuti narasi Bang Vigor.
     - Pastikan setiap klip di `clips_plan.json` memiliki `segment_id` yang cocok dengan `id` di `vo_script.json` (misal `"01_hook"`, `"02_babak1_a"`), variasi `effect` (`"zoom_in"`, `"zoom_out"`, `"slowmo"`, `"speedup"`, `"steady"`, `"auto"`), `"flip": true` hanya pada adegan tanpa teks penting, dan **`"blur"`** wajib diisi pada setiap adegan sensitif (`"gore"` hitam-putih+blur untuk darah/luka, `"center"` untuk objek sensitif tengah, `"full"` untuk adegan vulgar/terlarang penuh, atau `"box:x,y,w,h"` untuk area presisi).
     - Pastikan setiap timestamp berada dalam rentang durasi asli film (`metadata.json`) dan benar-benar cocok dengan isi kalimat narasinya.

2. **`clips_plan.json`** (skema lengkap ada di `references/output-template.md`):
   - Berisi daftar terurut semua klip 3–4 detik (`segment_id`, `start`, `end`, `effect`, `flip`, `blur`, `description`, `vo_cue`), plus daftar `thumbnail_frames` (timestamp 3 kandidat frame thumbnail beresolusi penuh yang aman YouTube).

3. **`vo_script.json`** (skema lengkap ada di `references/output-template.md`):
   - Berisi teks narasi bersih 100% bahasa lisan Indonesia siap baca per segmen (tanpa tag `[JEDA]` non-resmi; batasi `<short pause>` maksimal 1–2× per segmen, dan gunakan 1 `style` dasar yang konsisten & anti-teatrikal sesuai `references/channel-persona.md`).

---

### Tahap 5 — Generate Audio Voice-Over (`id-id-podcaster-1`) & Auto-Mix Musik Latar (BGM)

1. **Generate Voice-Over via Google AI Studio (`gemini-3.8-flash-tts`):**
   Jika `GEMINI_TTS_API_KEY` tersedia (dan user tidak menolak pembuatan VO):
   ```bash
   python3 "<SKILL_DIR>/scripts/generate_vo.py" \
     --script "<WORK_DIR>/output/vo_script.json" \
     --out "<WORK_DIR>/output/vo" \
     --model gemini-3.8-flash-tts \
     --voice id-id-podcaster-1 \
     --delay 2.0 \
     --resume
   ```
   - Suara default permanen **Bang Vigor (Vigor Film)** adalah **`id-id-podcaster-1`** (pria penyiar Jakarta asli `id-ID`; bisa dioverride dengan `--voice` jika user meminta suara lain seperti `id-id-assistant-1`, `Fenrir`, `Charon`, atau custom `voice_...` ID).
   - **Auto-Adjust Jeda VO:** Skrip otomatis memangkas *dead air* hening kepanjangan (>0.75s → 0.42s) di dalam setiap segmen, mengatur jeda adaptif antar segmen (`Hook`: 950ms, `Babak normal`: 600ms, `Klimaks/Twist`: 1100ms, atau sesuai `pause_after_ms`), dan mencatat `slot_duration_sec` presisi di `vo_manifest.csv` agar video selalu sinkron tanpa geser.
   - **Cek Syarat Durasi Minimum (≥ 18:00):** Periksa `full_vo_duration_hms` dari output `generate_vo.py`. Jika durasi masih `< 18:00` (untuk film panjang), tambahkan/perluas segmen yang masih terlalu ringkas lalu jalankan ulang dengan `--resume` sampai durasi final mencapai **≥ 18 menit** sebelum lanjut ke Tahap 6!
   - Output di `<WORK_DIR>/output/vo/`: `vo_segments/*.mp3`, `voice_over_full.mp3`, dan `vo_manifest.csv`.

2. **Auto-Deteksi Mood & Mix Musik Latar (BGM) dari Google Drive (`BGM_YouTube_Audio_Library`):**
   - Cek isi folder BGM di Google Drive user (termasuk `bgm_catalog.json` jika sudah pernah dianalisis):
     ```bash
     gdrive readonly search --name-exact "BGM_YouTube_Audio_Library" --type folder --json
     gdrive readonly ls <BGM_FOLDER_ID> --max 50
     ```
   - **User TIDAK perlu memberi nama genre/mood pada file musik!** Unduh file audio yang ada (plus `bgm_catalog.json` jika ada) ke `<WORK_DIR>/bgm_lib/`, lalu jalankan `scripts/analyze_bgm_library.py` agar AI otomatis "mendengarkan" setiap lagu baru (cuplikan 30 detik), mendeteksi mood/energi/vokal, menyimpan cache `bgm_catalog.json`, dan langsung memilih 1 lagu instrumental paling cocok untuk genre film:
     ```bash
     python3 "<SKILL_DIR>/scripts/analyze_bgm_library.py" \
       --dir "<WORK_DIR>/bgm_lib" \
       --pick-for "<genre dan suasana film, misal: thriller misteri gelap>"
     ```
   - Jika `tracks_analyzed_now > 0`, upload/update `bgm_catalog.json` kembali ke folder `BGM_YouTube_Audio_Library` di Drive supaya di proyek berikutnya analisis langsung instan dari cache!
   - Mix lagu terpilih dengan `voice_over_full.mp3`:
     ```bash
     python3 "<SKILL_DIR>/scripts/mix_vo_bgm.py" \
       --vo "<WORK_DIR>/output/vo/voice_over_full.mp3" \
       --bgm "<WORK_DIR>/bgm_lib/<selected_filename>" \
       --out "<WORK_DIR>/output/vo/voice_over_with_bgm.mp3" \
       --bgm-db -17.0
     ```
   - Hasilnya adalah **`voice_over_with_bgm.mp3`** (sudah looping mulus, *sidechain auto-ducking* otomatis mengecil saat Bang Vigor bicara, dan normalisasi `-14 LUFS` standar YouTube). Jika folder BGM masih kosong, beri tahu user singkat agar bisa meng-upload lagu YouTube Audio Library ke folder tersebut.

---

### Tahap 6 — Auto-Edit & Render Video 1080p (`VigorFilm_Final.mp4`) + Upload ke Google Drive

1. **Render Video Utuh 1080p 30fps + Ekstrak Klip Terpisah (`scripts/render_recap_video.py`):**
   Pilih audio final: pakai `voice_over_with_bgm.mp3` jika tersedia, atau fallback ke `voice_over_full.mp3`.
   ```bash
   python3 "<SKILL_DIR>/scripts/render_recap_video.py" \
     --video "<WORK_DIR>/movie.mp4" \
     --plan "<WORK_DIR>/output/clips_plan.json" \
     --audio "<WORK_DIR>/output/vo/voice_over_with_bgm.mp3" \
     --vo-manifest "<WORK_DIR>/output/vo/vo_manifest.csv" \
     --out "<WORK_DIR>/output/render" \
     --width 1920 --height 1080 --fps 30 \
     --shuffle-mode smart \
     --watermark "VIGOR FILM"
   ```
   - **Auto-Acak Scene Ringan (`--shuffle-mode smart`, aktif default):** Otomatis mengacak urutan klip secara terkendali di dalam jendela lokal per segmen (misal `A,B,C,D,E,F` → `A,C,E,B,F,D` + sisipan 1 *callback/reaction beat* seperti `A,F,H,B,H` pada segmen panjang) agar visual dinamis & tidak linier, sementara klip pembuka segmen dan klip `"pin": true` (misal momen *twist* penting) tetap terkunci di posisinya.
   - Otomatis merender **1 video jadi utuh 1080p Full HD (`VigorFilm_Final.mp4`)** lengkap dengan klip 3–4 detik yang disinkronkan per segmen VO, variasi efek (`zoom_in`, `zoom_out`, `slowmo`, `speedup`, `steady`), *selective flip*, sensor `blur` aman YouTube, color grading sinematik + vignette, transisi fade antar babak, watermark tipis `"VIGOR FILM"`, dan audio VO+BGM terpasang.
   - Sekaligus menghasilkan **`clips_all.zip`** (seluruh klip terpisah sudah diberi prefiks urutan tayang `001_`, `002_`, ... untuk poles cepat di CapCut), **`clips_manifest.csv`**, dan 3 gambar kandidat **`thumbnails/thumb_01..03.jpg`**.
   - *(Jika user secara eksplisit hanya minta potongan klip mentah tanpa render video utuh, gunakan `scripts/cut_clips.py`.)*

2. **Upload Seluruh Paket ke Google Drive (Video Jadi + Aset Terpisah):**
   - Buat folder hasil baru di Google Drive (di dalam folder yang sama dengan film asal jika memungkinkan, atau di root Drive user jika tidak ada parent):
     ```bash
     gdrive mutate mkdir "VigorFilm_<Judul_Film>" --parent <PARENT_FOLDER_ID>
     ```
   - Upload paket lengkap (default sesuai preferensi user: **video jadi + aset terpisah untuk CapCut**):
     - **`VigorFilm_Final.mp4`** (video jadi utuh 1080p Full HD siap review/upload!)
     - `naskah_alur_cerita.md`
     - `voice_over_with_bgm.mp3` (jika ada), `voice_over_full.mp3` (VO bersih), `vo_manifest.csv`, dan folder `vo_segments/`
     - `clips_all.zip`, `clips_plan.json`, & `clips_manifest.csv`
     - Gambar kandidat thumbnail (`thumb_01.jpg`, `thumb_02.jpg`, `thumb_03.jpg`)
   - Ambil tautan folder Google Drive hasil (`gdrive readonly url <OUTPUT_FOLDER_ID>`) dan laporkan ke user (serta bookmark sebagai URL artifact `UserFacing: true`).

---

## Catatan Kualitas & Etika

- **Anti-Halusinasi Plot:** Jangan mengarang adegan atau nama karakter yang tidak muncul di transkrip/storyboard. Jika ada bagian audio yang tidak jelas (misalnya karena tidak ada subtitle), jujur sebutkan timestamp-nya agar user bisa memverifikasi.
- **Privasi & Keamanan Drive:** Jangan pernah menjalankan `mutate trash`, `mutate empty-trash`, atau `mutate share --type anyone` kecuali diminta eksplisit oleh user.
- **Kejujuran Hak Cipta:** Sertakan catatan singkat bahwa potongan klip disediakan untuk tujuan narasi/ulasan transformatif (*fair use*) dan user tetap bertanggung jawab atas kepatuhan kebijakan hak cipta YouTube.
