---
name: alur-cerita-film
description: "Menganalisis film panjang (hingga 2+ jam) dari Google Drive atau file lokal, lalu menghasilkan paket konten YouTube Alur Cerita Film lengkap: naskah narasi siap voice-over (4 pilihan gaya sesuai genre), audio Voice-Over otomatis lewat Google AI Studio (Gemini 3.8 Flash TTS), daftar timestamp adegan, ide judul/thumbnail/SEO, serta auto-potong klip video pendek dengan FFmpeg dan upload hasilnya kembali ke Google Drive. Gunakan saat user ingin mereview film, merangkum alur cerita film, membuat skrip atau voice-over YouTube alur cerita, atau memberikan link/file film di Google Drive untuk diceritakan ulang."
---

# Alur Cerita Film (YouTube Movie Recap Pipeline)

Skill ini memandu alur kerja lengkap untuk mengubah file film berdurasi panjang (termasuk film 2+ jam di Google Drive atau lokal) menjadi paket produksi konten **YouTube Alur Cerita Film** siap pakai:

1. **Naskah Narasi Siap Voice-Over (VO)** bergaya **Bang Vigor — Vigor Film** lengkap dari Cold Open Hook → Babak 1 → Babak 2 → Babak 3/Ending → Penutup (`references/channel-persona.md`), menggunakan 100% bahasa lisan Indonesia natural dan **timestamp klip** di setiap segmen.
2. **Audio Voice-Over Otomatis (Google AI Studio — Gemini 3.8 TTS, suara default `id-id-podcaster-1`)** per segmen (`01_hook.mp3`, dst.) + 1 file utuh (`voice_over_full.mp3`), plus **auto-mix musik latar (BGM)** dari folder Google Drive `BGM_YouTube_Audio_Library` dengan *auto-ducking* (`voice_over_with_bgm.mp3`).
3. **Paket Packaging YouTube**: 5 ide judul menarik, 3 konsep thumbnail (+ gambar frame asli dari film), dan deskripsi SEO.
4. **Auto-Potong Klip Pendek (`ffmpeg`)** terurut per segmen naskah, siap drag-and-drop ke CapCut / Premiere Pro, dan di-upload kembali ke Google Drive.

## Resource Bundled

- `references/channel-persona.md` — **WAJIB DIBACA**: Ciri khas pembawaan **Vigor Film (Bang Vigor)** (suara asli Indonesia `id-id-podcaster-1`, 100% bahasa lisan anti-lebay, formula 3-in-1 teman nongkrong + roasting ringan + pengamat film tajam, Cold Open Hook, sapaan bro/bray, julukan tokoh, celetukan 1 kalimat, dan mode tenang-serius saat klimaks).
- `references/tone-guides.md` — Panduan 4 gaya penceritaan sesuai genre (Santai & Dramatis, Misterius & Menegangkan, Komedi & Roasting Ringan, Serius & Analitis).
- `references/output-template.md` — Template baku untuk naskah akhir, tabel timestamp, `vo_script.json`, dan skema `clips_plan.json`.
- `scripts/extract_movie_pack.py` — Ekstraksi metadata, subtitle/transkrip bertimestamp, dan lembar storyboard visual (contact sheet) dari video panjang.
- `scripts/generate_vo.py` — Generator audio Voice-Over otomatis lewat Google AI Studio (`gemini-3.8-flash-tts`, default suara `id-id-podcaster-1`) dengan pemecah kalimat panjang, retry rate-limit, normalisasi loudness, dan `vo_manifest.csv`.
- `scripts/mix_vo_bgm.py` — Auto-mix Voice-Over + musik latar BGM (YouTube Audio Library) dengan looping crossfade mulus, sidechain auto-ducking, dan normalisasi `-14 LUFS` standar YouTube.
- `scripts/cut_clips.py` — Auto-cut klip pendek per adegan dari `clips_plan.json` dengan opsi mute audio & mode transformasi ringan.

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
3. Jika ada adegan penting yang kurang jelas di grid (misal teks di layar, ekspresi kunci, atau twist akhir), jalankan ulang `extract_movie_pack.py --focus START-END --interval 4 --only-frames` lalu lihat frame tersebut dengan `view_file`.
4. **Terapkan Ciri Khas Pembawaan Channel & Pilih Gaya (Tone):**
   - **WAJIB baca `references/channel-persona.md`** dan `references/tone-guides.md` sebelum menulis satu kalimat pun.
   - Selalu pertahankan identitas 3-in-1 channel (*teman nongkrong jago cerita* + *roasting ringan 1 kalimat* + *pengamat film tajam*), **Cold Open Hook + kalimat transisi khas**, **julukan singkat tokoh sampingan**, dan **kontras serius saat klimaks**.
   - Jika user meminta gaya tertentu, ikuti. Jika user tidak menyebut gaya, **otomatis sesuaikan dengan genre film** (dan tulis gaya yang dipilih di bagian atas output agar user bisa meminta ganti bila mau):
     - Action / Sci-Fi / Petualangan / Drama Populer → **Santai, Seru & Dramatis**
     - Thriller / Horor / Misteri / Psychological → **Misterius & Menegangkan**
     - Komedi / Film Absurd / Parodi → **Komedi & Roasting Ringan**
     - Drama Mendalam / Biopik / Arthouse → **Serius, Rapi & Analitis**

---

### Tahap 4 — Menyusun Paket Konten YouTube, `clips_plan.json` & `vo_script.json`

Baca `references/channel-persona.md` dan `references/output-template.md`, lalu susun tiga file utama di `<WORK_DIR>/output/`:

1. **`naskah_alur_cerita.md`** (juga sajikan sebagai artifact markdown yang rapi untuk user):
   - **Ringkasan Proyek & Review Singkat**: judul film, durasi asli, target durasi video recap (~10–18 menit), gaya narasi yang dipakai, skor/kesan singkat.
   - **Paket Packaging YouTube**:
     - **5 Ide Judul Menarik** (memicu rasa penasaran tinggi tanpa clickbait bohong).
     - **3 Konsep Thumbnail** (timestamp frame asli, teks singkat 2–4 kata, arahan ekspresi/warna).
     - **Deskripsi SEO YouTube** (ringkasan bebas spoiler besar, daftar chapter estimasi, hashtag, dan catatan Fair Use).
   - **Naskah Narasi Siap Voice-Over**:
     - Bahasa Indonesia mengalir sesuai **`references/channel-persona.md`** (alami diucapkan lisan, tidak kaku ala terjemahan mesin).
     - Struktur: **Cold Open Hook + Transisi Khas (0–25 detik)** → **Babak 1** → **Babak 2** → **Babak 3 & Ending (mode serius/sinematik)** → **Penutup / Mini-Review & CTA**.
     - Setiap segmen mencantumkan:
       - Estimasi durasi baca VO (~145 kata/menit).
       - Petunjuk intonasi singkat (`[JEDA]`, `[TEGANG]`, `[NADA SANTAI]`).
       - Daftar **Timestamp Klip** spesifik (`[HH:MM:SS - HH:MM:SS]`).
   - **Aturan Emas Pemotongan Klip (Anti-Monoton & Ramah Fair Use):**
     - Jaga durasi tiap potongan klip pendek (**4–6 detik**, maksimal 8 detik) — pecah adegan panjang menjadi beberapa klip pendek yang dinamis agar visual terus bergerak mengikuti narasi VO.
     - Pastikan setiap timestamp berada dalam rentang durasi asli film (`metadata.json`) dan benar-benar cocok dengan isi kalimat narasinya.

2. **`clips_plan.json`** (skema lengkap ada di `references/output-template.md`):
   - Berisi daftar terurut semua klip yang dirujuk dalam naskah, plus daftar `thumbnail_frames` (timestamp 3 kandidat frame thumbnail beresolusi penuh).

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
   - Output di `<WORK_DIR>/output/vo/`: `vo_segments/*.mp3`, `voice_over_full.mp3`, dan `vo_manifest.csv`.

2. **Auto-Mix Musik Latar (BGM) dari Google Drive (`BGM_YouTube_Audio_Library`):**
   - Cek isi folder BGM di Google Drive user:
     ```bash
     gdrive readonly search --name-exact "BGM_YouTube_Audio_Library" --type folder --json
     gdrive readonly ls <BGM_FOLDER_ID> --max 50
     ```
   - Jika terdapat file audio (`.mp3`/`.wav`) di folder tersebut, pilih lagu yang paling sesuai dengan genre/suasana film (misal `misteri_tegang.mp3`, `drama_sedih.mp3`, `santai_cerita.mp3`, `aksi_seru.mp3`, `komedi_ringan.mp3`), unduh ke `<WORK_DIR>/bgm.mp3`, lalu jalankan:
     ```bash
     python3 "<SKILL_DIR>/scripts/mix_vo_bgm.py" \
       --vo "<WORK_DIR>/output/vo/voice_over_full.mp3" \
       --bgm "<WORK_DIR>/bgm.mp3" \
       --out "<WORK_DIR>/output/vo/voice_over_with_bgm.mp3" \
       --bgm-db -17.0
     ```
   - Hasilnya adalah **`voice_over_with_bgm.mp3`** (sudah looping mulus, *sidechain auto-ducking* otomatis mengecil saat Bang Vigor bicara, dan normalisasi `-14 LUFS` standar YouTube). Jika folder BGM masih kosong, beri tahu user singkat agar bisa meng-upload lagu YouTube Audio Library ke folder tersebut.

---

### Tahap 6 — Auto-Potong Klip (FFmpeg) & Upload ke Google Drive

1. Jalankan `scripts/cut_clips.py`:
   ```bash
   python3 "<SKILL_DIR>/scripts/cut_clips.py" \
     --video "<WORK_DIR>/movie.mp4" \
     --plan "<WORK_DIR>/output/clips_plan.json" \
     --out "<WORK_DIR>/output/clips" \
     --mute \
     --safe-edit
   ```
   - `--mute` menghapus audio asli film (standar konten alur cerita yang memakai VO + BGM sendiri). Hapus flag ini hanya jika user ingin mempertahankan suara asli.
   - `--safe-edit` menerapkan zoom/crop halus `1.04x`, warna sedikit disesuaikan, dan membersihkan metadata asli agar visual lebih transformatif. *(Selalu ingatkan user bahwa editing teknis tidak menjamin 100% bebas klaim Content ID; narasi transformatif & durasi klip pendek tetap kunci utama.)*
   - Script otomatis mengekstrak juga 3 gambar **kandidat thumbnail PNG/JPG** dari `thumbnail_frames` ke folder `thumbnails/` dan membuat `clips_manifest.csv` sebagai panduan editor di CapCut/Premiere.
   - Arsip `clips_all.zip` (tanpa kompresi ulang video) otomatis dibuat agar user bisa mengunduh semua klip sekaligus dari Google Drive dengan 1 klik.

2. **Upload Hasil ke Google Drive:**
   - Buat folder hasil baru di Google Drive (di dalam folder yang sama dengan film asal jika memungkinkan, atau di root Drive user jika tidak ada parent):
     ```bash
     gdrive mutate mkdir "Alur_Cerita_<Judul_Film>" --parent <PARENT_FOLDER_ID>
     ```
   - Upload paket hasil:
     - `naskah_alur_cerita.md`
     - `voice_over_full.mp3` (VO bersih), `voice_over_with_bgm.mp3` (VO + musik latar BGM jika tersedia), `vo_manifest.csv`, dan folder `vo_segments/`
     - `clips_plan.json` & `clips_manifest.csv`
     - Gambar kandidat thumbnail (`thumb_01.jpg`, `thumb_02.jpg`, `thumb_03.jpg`)
     - Arsip `clips_all.zip` (dan/atau subfolder `clips/` jika jumlah klip sedikit ≤ 25 file, atau sesuai permintaan user)
   - Ambil tautan folder Google Drive hasil (`gdrive readonly url <OUTPUT_FOLDER_ID>`) dan laporkan ke user (serta bookmark sebagai URL artifact `UserFacing: true`).

---

## Catatan Kualitas & Etika

- **Anti-Halusinasi Plot:** Jangan mengarang adegan atau nama karakter yang tidak muncul di transkrip/storyboard. Jika ada bagian audio yang tidak jelas (misalnya karena tidak ada subtitle), jujur sebutkan timestamp-nya agar user bisa memverifikasi.
- **Privasi & Keamanan Drive:** Jangan pernah menjalankan `mutate trash`, `mutate empty-trash`, atau `mutate share --type anyone` kecuali diminta eksplisit oleh user.
- **Kejujuran Hak Cipta:** Sertakan catatan singkat bahwa potongan klip disediakan untuk tujuan narasi/ulasan transformatif (*fair use*) dan user tetap bertanggung jawab atas kepatuhan kebijakan hak cipta YouTube.
