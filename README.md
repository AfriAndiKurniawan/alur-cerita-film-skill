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
3. **Paket Packaging YouTube**
   - 5 ide judul menarik & aman.
   - 3 konsep thumbnail beserta file gambar frame asli beresolusi penuh dari film.
   - Deskripsi SEO YouTube + daftar chapter + hashtag + catatan Fair Use.
4. **Auto-Potong Klip Pendek (`ffmpeg`) + Upload ke Google Drive**
   - Memotong otomatis setiap klip adegan sesuai timestamp di naskah (`01_hook_01.mp4`, `02_babak1_01.mp4`, dst.) dengan opsi mute audio (`--mute`) & transformasi visual ringan (`--safe-edit`).
   - Menghasilkan `clips_manifest.csv`, kandidat thumbnail, dan arsip `clips_all.zip` siap unduh 1-klik dari Google Drive.

## 📁 Struktur Skill

```text
alur-cerita-film-skill/
├── SKILL.md                        # Instruksi utama skill & alur kerja 5 tahap
├── README.md                       # Dokumentasi proyek
├── references/
│   ├── tone-guides.md              # Panduan 4 gaya narasi VO & checklist penulisan
│   └── output-template.md          # Template naskah YouTube & skema clips_plan.json
└── scripts/
    ├── extract_movie_pack.py       # Ekstrak metadata, dialog bertimestamp & storyboard visual
    └── cut_clips.py                # Auto-cut klip per adegan, thumbnail, CSV manifest & ZIP
```

## 🚀 Cara Penggunaan

Setelah skill aktif di Antigravity (atau AI agent lain yang mendukung format `SKILL.md`):

1. Upload film kamu ke **Google Drive** (opsional: sekalian upload file `.srt` di folder yang sama agar analisis jauh lebih cepat dan akurat).
2. Cukup kirim pesan seperti:
   - *"Tolong buatkan alur cerita film dari link Google Drive ini: `<URL_DRIVE>`"*
   - *"Review film `JudulFilm.mkv` di Drive pakai gaya komedi/roasting ringan dan sekalian potong klipnya."*

## ⚙️ Prasyarat Teknis (Otomatis Dicek oleh Skill)

- Python 3.10+
- `ffmpeg` & `ffprobe`
- `Pillow` (`pip install Pillow`)
- Opsional (jika film tanpa subtitle): `faster-whisper` (`pip install faster-whisper`)
- Plugin / CLI `gdrive` untuk mengambil film dan mengunggah hasil ke Google Drive.

## ⚖️ Catatan Hak Cipta

Skill ini dirancang untuk membantu pembuatan konten ulasan dan rangkuman film yang bersifat transformatif (*Fair Use*). Editing teknis (`--safe-edit`) tidak menjamin 100% bebas dari klaim Content ID; gunakan durasi klip pendek (4–6 detik) dengan narasi voice-over orisinal sebagai fokus utama.
