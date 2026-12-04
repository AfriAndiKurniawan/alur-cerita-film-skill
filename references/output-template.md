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

## 2. Skema `clips_plan.json` (v2.0)

File ini dibaca langsung oleh `scripts/render_recap_video.py`:
- `segment_id` harus sama persis dengan `id` di `vo_script.json` agar durasi klip tiap segmen sinkron presisi dengan durasi aktual VO (`slot_duration_sec` di `vo_manifest.csv`), dengan **batas tegas maksimal 5.0 detik/klip** dan **urutan kronologis mengikuti kalimat narasi** (`--shuffle-mode accent` default).
- `effect`: `"zoom_in"` | `"zoom_out"` | `"slowmo"` | `"speedup"` | `"steady"` | `"auto"`.
- `flip`: `true` (hanya untuk adegan tanpa teks penting) atau `false`.
- `character_label` & `character_role` *(WAJIB saat pengenalan tokoh utama/penting)*: Menampilkan lower-third nama & peran karakter di pojok kiri bawah layar.
- `keep_audio` *(Sisipan Dialog/SFX Asli Film — Anti-Flat!)*: `true` pada 6–10 momen ikonik berdurasi 2–4 detik agar suara asli film masuk (VO+BGM otomatis *ducking*) + opsional `"audio_subtitle"` untuk terjemahan singkat di bagian bawah layar.
- `ambient_sfx_db` *(opsional)*: Misal `-22.0` pada klip aksi/ledakan besar agar atmosfer suara asli film tetap terasa tipis di bawah VO+BGM.
- `blur` *(Sensor YouTube-Safe)*: `"none"` | `"gore"` | `"center"` | `"full"` | `"box:x,y,w,h"`.

```json
{
  "movie_title": "Judul Film",
  "tone": "santai_dramatis",
  "thumbnail_frames": [
    {
      "filename": "thumb_01.jpg",
      "timestamp": "00:45:12",
      "note": "Ekspresi tegang tokoh utama di adegan puncak"
    }
  ],
  "clips": [
    {
      "id": "01_hook_01",
      "segment_id": "01_hook",
      "segment": "SEG-01 Hook",
      "start": "00:45:10",
      "end": "00:45:14",
      "effect": "zoom_in",
      "flip": false,
      "blur": "none",
      "character_label": "DICK BEST",
      "character_role": "Pilot Pengebom Tukik AS",
      "description": "Pengenalan tokoh utama dengan lower-third nama",
      "vo_cue": "Kenalin tokoh utama kita, Letnan Dick Best..."
    },
    {
      "id": "02_babak1_05",
      "segment_id": "02_babak1",
      "segment": "SEG-02 Babak 1",
      "start": "00:25:50",
      "end": "00:25:53.5",
      "effect": "steady",
      "flip": false,
      "blur": "none",
      "keep_audio": true,
      "audio_subtitle": "\"Kita telah membangunkan raksasa yang tertidur.\"",
      "description": "Sisipan dialog asli film ikonik (VO+BGM auto-duck)",
      "vo_cue": "[JEDA DIALOG ASLI FILM]"
    },
    {
      "id": "02_babak1_06",
      "segment_id": "02_babak1",
      "segment": "SEG-02 Babak 1",
      "start": "00:13:20",
      "end": "00:13:24.5",
      "effect": "slowmo",
      "flip": false,
      "blur": "none",
      "ambient_sfx_db": -22.0,
      "description": "Ledakan besar dengan suara atmosfer film tipis",
      "vo_cue": "Ledakan demi ledakan langsung mengguncang pelabuhan..."
    }
  ]
}
```

---

## 3. Skema `vo_script.json` (untuk `scripts/generate_vo.py` v2.0)

File ini dibaca langsung oleh `scripts/generate_vo.py` (`gemini-3.8-flash-tts`, fallback otomatis `gemini-3.8-flash-lite-tts`):

> **Aturan v2.0 (WAJIB):**
> - **Sapaan 100% `"bray"`** (nol `"bro"`), **Opening ≤ 55 kata (12–20 detik)**, **Closing ≤ 60 kata (15–22 detik)**.
> - **Bebas Napas & Mengalir Cepat:** `generate_vo.py` v2 otomatis menghapus suara tarikan napas (`highpass + agate`), memadatkan jeda hening (`>0.20s → 0.14s`), jeda antar segmen singkat (`260ms`), dan mempercepat tempo halus `--speed 1.07` (pitch natural).
> - Jika setelah segmen tertentu akan disisipi klip dialog asli film, tambahkan `"dialogue_break_sec": 3.0` agar ada ruang bersih tanpa tabrakan VO.

```json
{
  "movie_title": "Judul Film",
  "model": "gemini-3.8-flash-tts",
  "voice": "id-id-podcaster-1",
  "tone": "santai_dramatis",
  "segments": [
    {
      "id": "01_hook",
      "title": "Cold Open Hook (Singkat)",
      "pause_after_ms": 360,
      "style": "brisk engaging conversational Indonesian male podcaster, snappy flowing storytelling pace, clear confident delivery, minimal pauses, grounded and never theatrical",
      "text": "Bayangin lo kejebak di dalam kokpit dengan paru-paru terbakar, tapi satu bom lo menentukan nasib satu negara. Bareng Bang Vigor di Vigor Film, langsung aja kita bedah filmnya dari awal, bray!"
    },
    {
      "id": "02_babak1",
      "title": "Babak 1 - Awal Cerita",
      "dialogue_break_sec": 3.0,
      "text": "Semuanya mulai empat tahun sebelumnya di Tokyo, pas Edwin Layton masih bertugas sebagai perwira intelijen..."
    }
  ]
}
```

