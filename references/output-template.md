# Template Output Paket Konten YouTube Alur Cerita Film

Gunakan struktur ini saat menyusun `naskah_alur_cerita.md` dan `clips_plan.json`.

---

## 1. Struktur `naskah_alur_cerita.md`

```markdown
# Paket Konten YouTube: [Judul Film] ([Tahun jika diketahui])

## 1. Info Film & Strategi Konten
- **Judul Film:** ...
- **Durasi Film Asli:** `HH:MM:SS`
- **Target Durasi Video Recap:** **Minimal 18 menit** (ideal 18–24 menit | estimasi total **2.500–3.200 kata VO** dalam 12–16 segmen)
- **Genre:** ...
- **Gaya Narasi (Tone):** [Santai, Seru & Dramatis / Misterius & Menegangkan / Komedi & Roasting Ringan / Serius, Rapi & Analitis]
- **Kesan / Review Singkat:** 2–3 kalimat penilaian jujur tentang kekuatan & daya tarik utama film ini.

---

## 2. Packaging YouTube (Judul, Thumbnail, SEO)

### A. 5 Ide Judul Menarik
1. ...
2. ...
3. ...
4. ...
5. ...

### B. 3 Konsep Thumbnail
1. **Konsep 1 (Paling Direkomendasikan):**
   - **Frame Sumber:** `[HH:MM:SS]` (`thumbnails/thumb_01.jpg`)
   - **Teks Thumbnail (2–4 kata):** "..."
   - **Arahan Visual:** (misal: zoom wajah tokoh + warna kontras merah/kuning + panah/lingkaran tipis pada objek kunci)
2. **Konsep 2:** ...
3. **Konsep 3:** ...

### C. Deskripsi SEO & Tag YouTube
> [Paragraf pembuka 2–3 kalimat menarik tanpa spoiler ending]
>
> **Timestamp Video (sesuaikan setelah render final):**
> - 00:00 Hook
> - 00:30 Awal Cerita
> - ...
>
> **Disclaimer:** Video ini merupakan rangkuman dan ulasan alur cerita film untuk tujuan hiburan dan edukasi sinema (Fair Use). Kami menyarankan untuk menonton film aslinya melalui platform resmi.
>
> **Hashtag:** #AlurCeritaFilm #ReviewFilm #RangkumanFilm #[Genre] #[JudulFilm]

---

## 3. Peta Karakter Utama (Referensi VO)
- **[Nama Tokoh 1]:** peran singkat & ciri visual
- **[Nama Tokoh 2]:** peran singkat & ciri visual

---

## 4. Naskah Narasi Siap Voice-Over (VO) + Timestamp Klip

### [SEG-01] HOOK PEMBUKA (~25 detik | ~60 kata)
- **Intonasi:** `[NADA PENASARAN / TEGANG]`
- **Klip Video:**
  - `01_hook_01.mp4` → `[00:45:10 - 00:45:15]` (deskripsi visual singkat)
  - `01_hook_02.mp4` → `[00:45:18 - 00:45:23]` (deskripsi visual singkat)
  - `01_hook_03.mp4` → `[00:02:12 - 00:02:17]` (transisi balik ke awal film)
- **Naskah VO:**
  > [Tulis narasi siap baca di sini...]

### [SEG-02] BABAK 1 — PENGENALAN & PEMICU KONFLIK (~2 menit | ~300 kata)
- **Intonasi:** `[NADA SANTAI -> MENINGKAT]`
- **Klip Video:**
  - `02_babak1_01.mp4` → `[00:03:05 - 00:03:11]` (...)
  - `02_babak1_02.mp4` → `[00:05:40 - 00:05:46]` (...)
  - ...
- **Naskah VO:**
  > [Tulis narasi siap baca di sini...]

### [SEG-03] BABAK 2 — ESKALASI & KONFLIK UTAMA
*(Pecah Babak 2 menjadi 3–5 segmen kecil agar nyaman dibaca VO dan mudah diedit!)*

### [SEG-0X] BABAK 3 — KLIMAKS, PLOT TWIST & ENDING
*(Pastikan resolusi & nasib tokoh utama dijelaskan tuntas.)*

### [SEG-FINAL] PENUTUP, MINI-REVIEW & CTA (~30 detik | ~70 kata)
- **Intonasi:** `[NADA HANGAT & INTERAKTIF]`
- **Klip Video:**
  - `99_outro_01.mp4` → `[01:52:10 - 01:52:16]` (adegan penutup ikonik)
- **Naskah VO:**
  > [Mini-review + pertanyaan pancing komentar + ajakan like/subscribe]

---

## 5. Catatan Editing & Kepatuhan Hak Cipta
- Gunakan klip hasil potong (`clips_all.zip`) yang sudah di-mute dan diurutkan sesuai nomor segmen.
- Tambahkan BGM bebas hak cipta (YouTube Audio Library / Epidemic Sound) yang berubah suasana sesuai babak.
- Catatan: Editing teknis (`--safe-edit`) tidak menjamin 100% bebas klaim Content ID; jaga durasi tiap klip pendek (4–6 detik) dan pastikan narasi VO terus mendominasi.
```

---

## 2. Skema `clips_plan.json`

File ini dibaca langsung oleh `scripts/render_recap_video.py` (dan `scripts/cut_clips.py`):
- `segment_id` harus sama persis dengan `id` di `vo_script.json` agar durasi klip tiap segmen otomatis sinkron dengan durasi aktual audio VO (`slot_duration_sec` di `vo_manifest.csv`).
- `effect`: `"zoom_in"` | `"zoom_out"` | `"slowmo"` (aksi/klimaks/twist) | `"speedup"` (transisi) | `"steady"` | `"auto"`.
- `flip`: `true` (horizontal mirror selektif — **hanya** untuk adegan tanpa teks penting di layar) atau `false`.
- `pin` *(opsional)*: `true` jika posisi klip ini tidak boleh digeser saat pengacakan ringan dalam segmen (`--shuffle-mode smart`), misal momen *plot twist* puncak.
- `blur` *(Sensor YouTube-Safe — diterapkan sebelum watermark)*:
  - `"none"` (default — normal)
  - `"gore"` — hitam-putih + blur ringan (untuk adegan darah / luka / kekerasan agar aman dari deteksi warna merah darah YouTube)
  - `"center"` — blur pekat di area 55%×55% tengah layar (untuk objek sensitif di tengah frame)
  - `"full"` — blur penuh seluruh layar (untuk adegan dewasa/vulgar/sangat sensitif)
  - `"box:x,y,w,h"` — blur kotak presisi dalam rasio `0.0–1.0` (misal `"box:0.30,0.20,0.40,0.50"`)

```json
{
  "movie_title": "Judul Film",
  "tone": "santai_dramatis",
  "thumbnail_frames": [
    {
      "filename": "thumb_01.jpg",
      "timestamp": "00:45:12",
      "note": "Ekspresi tegang tokoh utama di adegan puncak"
    },
    {
      "filename": "thumb_02.jpg",
      "timestamp": "01:12:30",
      "note": "Momen plot twist"
    },
    {
      "filename": "thumb_03.jpg",
      "timestamp": "01:48:05",
      "note": "Adegan klimaks paling sinematik"
    }
  ],
  "clips": [
    {
      "id": "01_hook_01",
      "segment_id": "01_hook",
      "segment": "SEG-01 Hook",
      "start": "00:45:10",
      "end": "00:45:13.5",
      "effect": "zoom_in",
      "flip": false,
      "blur": "none",
      "description": "Tokoh utama membuka pintu ruangan rahasia",
      "vo_cue": "Bayangin ya bro, lo tiba-tiba bangun..."
    },
    {
      "id": "01_hook_02",
      "segment_id": "01_hook",
      "segment": "SEG-01 Hook",
      "start": "00:45:18",
      "end": "00:45:21.5",
      "effect": "slowmo",
      "flip": true,
      "blur": "gore",
      "description": "Adegan luka berdarah (disensor hitam-putih + blur aman YouTube)",
      "vo_cue": "dan ternyata ada luka parah di tangannya..."
    },
    {
      "id": "02_babak1_01",
      "segment_id": "02_babak1",
      "segment": "SEG-02 Babak 1",
      "start": "00:03:05",
      "end": "00:03:09",
      "effect": "speedup",
      "flip": false,
      "blur": "none",
      "description": "Kehidupan normal tokoh utama sebelum kejadian",
      "vo_cue": "Semuanya mulai tiga hari sebelumnya..."
    }
  ]
}
```

---

## 3. Skema `vo_script.json` (untuk `scripts/generate_vo.py`)

File ini dibaca langsung oleh `scripts/generate_vo.py` untuk menghasilkan audio Voice-Over lewat Google AI Studio (`gemini-3.8-flash-tts` / `gemini-3.8-flash-lite-tts`).

> **Penting:**
> - Gemini 3.8 TTS membaca field `text` secara verbatim (apa adanya). Jangan tulis instruksi seperti `[JEDA DRAMATIS]` di dalam `text`; pindahkan arahan emosi/gaya ke field `style`.
> - **Jeda VO Otomatis:** `generate_vo.py` otomatis memangkas *dead air* kepanjangan (>0.75s → 0.42s) di dalam tiap segmen dan menyesuaikan jeda antar segmen secara adaptif (`Hook`: 950ms, `Babak normal`: 600ms, `Klimaks/Twist`: 1100ms), atau bisa diisi manual via `"pause_after_ms"` per segmen.

```json
{
  "movie_title": "Judul Film",
  "model": "gemini-3.8-flash-tts",
  "voice": "id-id-podcaster-1",
  "tone": "santai_dramatis",
  "segments": [
    {
      "id": "01_hook",
      "title": "Hook Pembuka",
      "pause_after_ms": 950,
      "style": "natural conversational Indonesian male podcaster, relaxed steady pacing, clear confident storytelling, grounded and never theatrical",
      "text": "Bayangin ya bro, lo tiba-tiba bangun di ruangan besi terkunci, dan di depan lo ada tombol merah dengan hitungan mundur sepuluh menit. Nah, sebelum pada nebak yang aneh-aneh, bareng Bang Vigor di Vigor Film, duduk santai dulu bro, kita bedah ceritanya dari menit pertama."
    },
    {
      "id": "02_babak1",
      "title": "Babak 1 - Awal Cerita",
      "text": "Semuanya mulai tiga hari sebelumnya, pas Bima masih kerja santai di bengkel kecil pinggir kota..."
    }
  ]
}
```

