# 🎬 Alur Cerita Film — AI Agent Skill

Custom AI Agent Skill untuk mengubah file film berdurasi panjang (termasuk film 2+ jam di **Google Drive** atau lokal) menjadi paket produksi konten **YouTube Alur Cerita Film** yang lengkap dan siap edit.

## ✨ Fitur Utama

1. **Analisis Film 2+ Jam (Dialog + Visual)**
   - Mengambil film & subtitle pendamping langsung dari **Google Drive** (`gdrive`).
   - Otomatis mengekstrak subtitle tertanam (`.mkv`/`.mp4`) atau file `.srt`/`.ass`/`.vtt` eksternal, dengan fallback transkripsi otomatis via `faster-whisper`.
   - Mengekstrak lembar **Storyboard Visual** (grid contact sheet 4×4 dengan label timestamp tajam) menggunakan *fast input seeking* FFmpeg sehingga agen AI benar-benar melihat adegan visual & ekspresi tokoh.
2. **Naskah Narasi Berkarakter — Vigor Film (Bang Vigor) | Durasi Minimal 18 Menit**
   - Dilengkapi **`references/channel-persona.md`** (identitas pembawaan khas **Bang Vigor** di **Vigor Film**: 100% bahasa lisan Indonesia anti-lebay, sapaan *bro/bray*, formula 3-in-1 *teman nongkrong jago cerita* + *roasting ringan 1 kalimat* + *pengamat film tajam*, Cold Open Hook + kalimat transisi khas, julukan tokoh sampingan, eufemisme aman monetisasi YouTube, dan kontras tenang-serius saat klimaks).
   - Standar durasi video final **minimal 18 menit** (ideal 18–24 menit, ≥ 2.500–3.200 kata dalam 12–16 segmen mendetail) dengan verifikasi durasi aktual sebelum render video.
   - Mendukung 4 mode sesuai genre (*Santai & Dramatis*, *Misterius & Menegangkan*, *Komedi & Roasting Ringan*, *Serius & Analitis*).
3. **Audio Voice-Over Asli Indonesia (`id-id-podcaster-1`) + Auto-Jeda + Auto-Mix BGM**
   - Mengubah setiap segmen naskah menjadi audio Voice-Over Bahasa Indonesia natural menggunakan **`gemini-3.8-flash-tts`** (`id-id-podcaster-1`), otomatis memangkas *dead air* kepanjangan (>0.75s → 0.42s), dan menyesuaikan **jeda adaptif antar segmen** (`Hook` 950ms, `Babak normal` 600ms, `Klimaks/Twist` 1100ms).
   - Otomatis mengambil musik latar bebas hak cipta dari folder Google Drive **`BGM_YouTube_Audio_Library`** lalu mencampurnya via FFmpeg dengan **looping crossfade mulus**, **sidechain auto-ducking**, dan normalisasi `-14 LUFS` standar YouTube (`voice_over_with_bgm.mp3`).
4. **Paket Packaging YouTube**
   - 5 ide judul menarik & aman.
   - 3 konsep thumbnail beserta file gambar frame asli beresolusi penuh dari film.
   - Deskripsi SEO YouTube + daftar chapter + hashtag + catatan Fair Use.
5. **Auto-Edit & Render Video Utuh 1080p 30fps (`VigorFilm_Final.mp4`) + Acak Scene Ringan + Sensor Blur YouTube-Safe**
   - Merender otomatis video jadi utuh **1080p Full HD (`1920×1080`, 30fps)** dengan klip cepat **3–4 detik** sinkron otomatis terhadap `slot_duration_sec` VO, **acak ringan urutan scene di dalam tiap segmen + sisipan *callback beat*** (`A, C, E, B, F, D, C` — tetap menjaga alur antar babak & klip bertanda `pin: true`), variasi efek (`zoom_in`, `zoom_out`, `slowmo`, `speedup`, `steady`), *selective flip*, *color grading* sinematik + vignette, transisi fade antar babak, watermark **`VIGOR FILM`**, serta **sensor blur otomatis aman YouTube** (`gore`, `center`, `full`, `box:x,y,w,h`).
   - Sekaligus menyertakan **aset terpisah** (`clips_all.zip`, `voice_over_full.mp3`, `voice_over_with_bgm.mp3`, `vo_segments/`, `thumbnails/`, `clips_manifest.csv`) di Google Drive agar mudah dipoles lagi di CapCut jika diperlukan.

## 📁 Struktur Skill

```text
alur-cerita-film-skill/
├── SKILL.md                        # Instruksi utama skill & alur kerja 6 tahap
├── README.md                       # Dokumentasi proyek
├── references/
│   ├── channel-persona.md          # Ciri khas pembawaan Vigor Film (Bang Vigor) & suara id-id-podcaster-1
│   ├── tone-guides.md              # Panduan 4 gaya narasi VO & checklist penulisan
│   └── output-template.md          # Template naskah YouTube, vo_script.json & clips_plan.json
└── scripts/
    ├── extract_movie_pack.py       # Ekstrak metadata, dialog bertimestamp & storyboard visual
    ├── generate_vo.py              # Generator audio Voice-Over otomatis + auto-jeda & pangkas dead-air
    ├── analyze_bgm_library.py      # Deteksi otomatis mood/genre musik BGM tanpa perlu rename file
    ├── mix_vo_bgm.py               # Auto-mix VO + BGM YouTube Audio Library (loop + auto-ducking)
    ├── render_recap_video.py       # Auto-editor & renderer video final 1080p 30fps (zoom/slowmo/flip/blur/grade/watermark)
    └── cut_clips.py                # Alternatif pemotong klip cepat tanpa render video penuh
```

## 🚀 Cara Penggunaan

Setelah skill aktif di Antigravity (atau AI agent lain yang mendukung format `SKILL.md`):

1. Pastikan `GEMINI_TTS_API_KEY` (API key dari Google AI Studio) sudah tersimpan untuk Voice-Over & analisis BGM otomatis.
2. *(Opsional, sekali setup)* Upload beberapa lagu instrumental dari YouTube Audio Library ke folder Google Drive **`BGM_YouTube_Audio_Library`** — **tidak perlu repot ganti nama file**, karena `analyze_bgm_library.py` akan mendengarkan & mendeteksi mood/genre tiap lagu otomatis dan menyimpannya ke `bgm_catalog.json`.
3. Upload film kamu ke **Google Drive** (opsional: sekalian upload file `.srt` di folder yang sama agar analisis jauh lebih cepat dan akurat).
4. Cukup kirim pesan seperti:
   - *"/goal Buatkan alur cerita film dari link Google Drive ini: `<URL_DRIVE>` lengkap dengan Voice-Over, musik latar BGM, dan potongan klipnya."*

## ⚙️ Prasyarat Teknis (Otomatis Dicek oleh Skill)

- Python 3.10+
- `ffmpeg` & `ffprobe`
- `Pillow` (`pip install Pillow`)
- Opsional (jika film tanpa subtitle): `faster-whisper` (`pip install faster-whisper`)
- API Key Google AI Studio (`GEMINI_TTS_API_KEY`) untuk fitur Voice-Over otomatis (`gemini-3.8-flash-tts` / `gemini-3.8-flash-lite-tts`).
- Plugin / CLI `gdrive` untuk mengambil film dan mengunggah hasil ke Google Drive.

## ⚖️ Catatan Hak Cipta

Skill ini dirancang untuk membantu pembuatan konten ulasan dan rangkuman film yang bersifat transformatif (*Fair Use*). Editing teknis (`--safe-edit`) tidak menjamin 100% bebas dari klaim Content ID; gunakan durasi klip pendek (4–6 detik) dengan narasi voice-over orisinal sebagai fokus utama.
