# 🎬 Alur Cerita Film — AI Agent Skill

Custom AI Agent Skill untuk mengubah file film berdurasi panjang (termasuk film 2+ jam di **Google Drive** atau lokal) menjadi paket produksi konten **YouTube Alur Cerita Film** yang lengkap dan siap edit.

## ✨ Fitur Utama

1. **Analisis Film 2+ Jam (Dialog + Visual)**
   - Mengambil film & subtitle pendamping langsung dari **Google Drive** (`gdrive`).
   - Otomatis mengekstrak subtitle tertanam (`.mkv`/`.mp4`) atau file `.srt`/`.ass`/`.vtt` eksternal, dengan fallback transkripsi otomatis via `faster-whisper`.
   - Mengekstrak lembar **Storyboard Visual** (grid contact sheet 4×4 dengan label timestamp tajam) menggunakan *fast input seeking* FFmpeg sehingga agen AI benar-benar melihat adegan visual & ekspresi tokoh.
2. **Naskah Narasi Siap Voice-Over (4 Gaya Penceritaan)**
   - **Santai, Seru & Dramatis** *(default gaya channel alur cerita YouTube Indonesia)*
   - **Misterius & Menegangkan** *(thriller, horor, plot twist)*
   - **Komedi & Roasting Ringan** *(komedi, film absurd)*
   - **Serius, Rapi & Analitis** *(drama mendalam, biopik, bedah makna)*
   - Otomatis menyesuaikan genre film, atau bisa dipilih manual di prompt.
3. **Audio Voice-Over Otomatis (Google AI Studio — Gemini 3.8 TTS)**
   - Mengubah setiap segmen naskah menjadi audio Voice-Over Bahasa Indonesia yang natural dan ekspresif menggunakan `gemini-3.8-flash-tts` (atau `gemini-3.8-flash-lite-tts`).
   - Mendukung kontrol intonasi per segmen (`speechMetadata.style`), tag jeda alami (`<short pause>`, `<sigh>`), normalisasi loudness YouTube, ekspor MP3 per segmen, gabungan `voice_over_full.mp3`, dan `vo_manifest.csv`.
4. **Paket Packaging YouTube**
   - 5 ide judul menarik & aman.
   - 3 konsep thumbnail beserta file gambar frame asli beresolusi penuh dari film.
   - Deskripsi SEO YouTube + daftar chapter + hashtag + catatan Fair Use.
5. **Auto-Potong Klip Pendek (`ffmpeg`) + Upload ke Google Drive**
   - Memotong otomatis setiap klip adegan sesuai timestamp di naskah (`01_hook_01.mp4`, `02_babak1_01.mp4`, dst.) dengan opsi mute audio (`--mute`) & transformasi visual ringan (`--safe-edit`).
   - Menghasilkan `clips_manifest.csv`, kandidat thumbnail, dan arsip `clips_all.zip` siap unduh 1-klik dari Google Drive.

## 📁 Struktur Skill

```text
alur-cerita-film-skill/
├── SKILL.md                        # Instruksi utama skill & alur kerja 6 tahap
├── README.md                       # Dokumentasi proyek
├── references/
│   ├── tone-guides.md              # Panduan 4 gaya narasi VO & checklist penulisan
│   └── output-template.md          # Template naskah YouTube, vo_script.json & clips_plan.json
└── scripts/
    ├── extract_movie_pack.py       # Ekstrak metadata, dialog bertimestamp & storyboard visual
    ├── generate_vo.py              # Generator audio Voice-Over otomatis via Google AI Studio TTS
    └── cut_clips.py                # Auto-cut klip per adegan, thumbnail, CSV manifest & ZIP
```

## 🚀 Cara Penggunaan

Setelah skill aktif di Antigravity (atau AI agent lain yang mendukung format `SKILL.md`):

1. Pastikan `GEMINI_TTS_API_KEY` (API key dari Google AI Studio) sudah tersimpan jika ingin membuat audio Voice-Over otomatis.
2. Upload film kamu ke **Google Drive** (opsional: sekalian upload file `.srt` di folder yang sama agar analisis jauh lebih cepat dan akurat).
3. Cukup kirim pesan seperti:
   - *"Tolong buatkan alur cerita film dari link Google Drive ini: `<URL_DRIVE>` lengkap dengan Voice-Over dan potongan klipnya."*
   - *"Review film `JudulFilm.mkv` di Drive pakai gaya misterius & menegangkan, suara Charon, lalu upload semua hasilnya ke Drive."*

## ⚙️ Prasyarat Teknis (Otomatis Dicek oleh Skill)

- Python 3.10+
- `ffmpeg` & `ffprobe`
- `Pillow` (`pip install Pillow`)
- Opsional (jika film tanpa subtitle): `faster-whisper` (`pip install faster-whisper`)
- API Key Google AI Studio (`GEMINI_TTS_API_KEY`) untuk fitur Voice-Over otomatis (`gemini-3.8-flash-tts` / `gemini-3.8-flash-lite-tts`).
- Plugin / CLI `gdrive` untuk mengambil film dan mengunggah hasil ke Google Drive.

## ⚖️ Catatan Hak Cipta

Skill ini dirancang untuk membantu pembuatan konten ulasan dan rangkuman film yang bersifat transformatif (*Fair Use*). Editing teknis (`--safe-edit`) tidak menjamin 100% bebas dari klaim Content ID; gunakan durasi klip pendek (4–6 detik) dengan narasi voice-over orisinal sebagai fokus utama.
