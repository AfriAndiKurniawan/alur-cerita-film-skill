# Template Output & Skema JSON — Vigor Film v3.0 (Cinema Storytelling Edition)

Gunakan struktur ini untuk menyusun `naskah_alur_cerita.md`, `vo_script.json`, `bgm_map.json`, dan `clips_plan.json` versi **v3.0**.

---

## 1. Struktur `naskah_alur_cerita.md`

```markdown
# Paket Konten YouTube: [Judul Film] ([Tahun])

## 1. Info Film & Strategi Konten
- **Judul Film:** [Judul] ([Tahun])
- **Durasi Film Asli:** `HH:MM:SS`
- **Target Durasi Video Recap:** **≥ 18 menit** (ideal 19–22 menit | ~2.600–3.200 kata VO + Cold Open + Title Card + 8–14 Audio-Pivot)
- **Genre & Gaya:** Semi-Formal Cinema Storytelling (Vigor Film v3.0)
- **Peta Multi-BGM (5 Mood):**
  - `intro_upbeat`: ...
  - `drama_piano`: ...
  - `dark_suspense`: ...
  - `action_epic`: ...
  - `emotional_outro`: ...

---

## 2. Packaging YouTube (Judul, Thumbnail, SEO)
- **5 Ide Judul CTR Tinggi**
- **3 Konsep Thumbnail (`thumbnails/thumb_01..03.jpg`)**
- **Deskripsi SEO, Chapters Timestamp & Disclaimer Fair Use**

---

## 3. Peta Karakter Utama & Daftar Audio-Pivot Bridge
- **Karakter Utama:** Nama, peran, dan timestamp kemunculan pertama
- **8–14 Titik Audio-Pivot Bridge (Suara Asli Film):** Timestamp film, durasi (`2.5–8.0s`), kutipan dialog + terjemahan Indonesia bersih (untuk subtitle gaya Netflix), dan transisi mood BGM sebelum → sesudah.

---

## 4. Naskah 5 Babak Siap Voice-Over (VO)

### [00] SILENT-VO COLD OPEN (`00:00 – 00:09.5` | TANPA VO & TANPA BGM)
- 3–5 shot cepat (`1.5–2.2s`) momen paling mencekam + 100% audio/SFX asli film → `2.5s` layar hitam suspens.

### [SEG-01] CHANNEL INTRO BUMPER (`01_intro` | 15–24 detik | 40–65 kata | BGM: `intro_upbeat`)
> Kembali lagi di Vigor Film, bray... Langsung saja kita masuk ke filmnya.

### [TITLE CARD] `JUDUL FILM TAHUN` (`4.0 detik` | Layar hitam bersih)

### [SEG-02 .. SEG-14] ALUR CERITA KRONOLOGIS + AUDIO-PIVOT BRIDGES
*(Sertakan label `BGM Mood` dan tanda `[AUDIO-PIVOT: Xs — dialog/SFX asli film]` di setiap pergantian suasana!)*

### [SEG-FINAL] REFLEKSI PESAN MORAL & OUTRO (`outro` | `5.0s` layar hitam → 35–55 detik | BGM: `emotional_outro`)
- Visual: **Ending Flashback Montage** (momen-momen hangat/emosional dari sepanjang film).
- Naskah dibuka dengan: *"Di sanalah film pun selesai. Pesannya apa bray?"* → refleksi menyentuh → pamit singkat & ramah.
```

---

## 2. Skema `vo_script.json` (v3.0 — Timeline & Multi-BGM Aware)

Dibaca oleh `scripts/generate_vo.py` v3.0 untuk menghasilkan `voice_over_full.mp3`, `vo_manifest.csv`, dan **`timeline_manifest.json`**:

```json
{
  "movie_title": "MIDWAY",
  "movie_year": "2019",
  "title_card_text": "MIDWAY 2019",
  "cold_open_sec": 9.5,
  "model": "gemini-3.8-flash-tts",
  "voice": "id-id-podcaster-1",
  "tone": "cinema_storytelling",
  "segments": [
    {
      "id": "01_intro",
      "title": "Channel Intro Bumper",
      "bgm_mood": "intro_upbeat",
      "title_card_after_sec": 4.0,
      "style": "warm energetic engaging Indonesian male storyteller, crisp confident intro delivery, smooth natural flow, minimal pauses, never shouting or theatrical",
      "text": "Kembali lagi di Vigor Film, bray. Kali ini kita akan menyelami kisah nyata penuh ketegangan dalam film Midway. Tanpa berlama-lama, langsung saja kita masuk ke filmnya."
    },
    {
      "id": "02_babak1_awal",
      "title": "Babak 1 - Awal Mula Konflik",
      "bgm_mood": "drama_piano",
      "dialogue_break_sec": 4.0,
      "dialogue_note": "Dialog ikonik Admiral Yamamoto + pindah mood ke dark_suspense",
      "text": "Cerita dibuka empat tahun sebelum pertempuran besar itu pecah..."
    },
    {
      "id": "03_babak1_krisis",
      "title": "Babak 1 - Serangan Mendadak",
      "bgm_mood": "dark_suspense",
      "text": "Singkat cerita pada pagi hari yang awalnya tenang itu..."
    },
    {
      "id": "99_outro",
      "title": "Refleksi Moral & Penutup",
      "bgm_mood": "emotional_outro",
      "pause_before_sec": 5.5,
      "style": "warm gentle reflective Indonesian male storyteller, sincere calm emotional delivery, smooth natural flow, grounded and heartfelt",
      "text": "Di sanalah film pun selesai. Pesannya apa bray? ... Sekian dari Bang Vigor di Vigor Film, sampai jumpa di film berikutnya... bye-bye!"
    }
  ]
}
```

> **Penjelasan Field Timeline v3.0:**
> - `cold_open_sec`: Slot hening di detik `0.0` (BGM otomatis dimatikan; diisi klip Cold Open dengan audio asli film + jeda hitam).
> - `title_card_after_sec`: Slot hening tepat setelah `01_intro` (BGM otomatis fade-out; diisi Title Card layar hitam `JUDUL FILM TAHUN`).
> - `dialogue_break_sec`: Slot **Audio-Pivot Bridge** setelah segmen selesai (BGM otomatis di-fade out habis agar audio asli film `keep_audio: true` terdengar 100% jernih, lalu BGM segmen berikutnya fade-in mulus!).
> - `pause_before_sec`: Slot hening tepat sebelum segmen (misal `5.5s` layar hitam dramatis sebelum `99_outro`!).

---

## 3. Skema `bgm_map.json` (untuk `scripts/mix_vo_bgm.py` v3.0)

Peta sederhana dari nama `bgm_mood` ke file MP3 lokal (diambil dari folder Drive `BGM_YouTube_Audio_Library`):

```json
{
  "default_bgm_db": -15.5,
  "moods": {
    "intro_upbeat": {
      "file": "/path/to/bgm/Otis McDonald - Not For Nothing.mp3",
      "volume_db": -14.5
    },
    "drama_piano": {
      "file": "/path/to/bgm/Esther Abrami - No.2 Remembering Her.mp3",
      "volume_db": -15.5
    },
    "dark_suspense": {
      "file": "/path/to/bgm/Biz Baz Studio - Apprehensive at Best.mp3",
      "volume_db": -15.0
    },
    "action_epic": {
      "file": "/path/to/bgm/Aakash Gandhi - Chariots of War.mp3",
      "volume_db": -16.0
    },
    "emotional_outro": {
      "file": "/path/to/bgm/Esther Abrami - No.4 Piano Journey.mp3",
      "volume_db": -15.0
    }
  }
}
```

---

## 4. Skema `clips_plan.json` (v3.0 — Clean Cinema 24fps, Chronological, Elastic Shots)

Dibaca langsung oleh `scripts/render_recap_video.py` v3.0:
- **100% Kronologis Runtut** (tidak diacak!), **durasi elastis** mengikuti adegan (`1.2s – 12.0s+`), **footage bersih native 24fps** (default `"effect": "steady"`, tanpa zoompan/vignette/fade-to-black antar bab).
- Mendukung 3 tipe khusus struktural (`type`):
  - `"cold_open"` → ditempatkan di `"segment_id": "__cold_open__"` (klip cepat `1.5–2.2s` + `"keep_audio": true`).
  - `"black_pause"` → layar hitam bersih (tetap menampilkan *dual watermark*), misal jeda `2.5s` di akhir Cold Open atau `5.5s` sebelum Outro.
  - `"title_card"` → ditempatkan di `"segment_id": "__title_card__"` (layar hitam + teks putih bold condensed reveal kiri-kanan + fade-out halus).
  - `"clip"` *(default)* → klip cerita reguler (`segment_id` cocok dengan `id` di `vo_script.json`, atau `"<segment_id>__break"` untuk klip Audio-Pivot raw movie audio!).

```json
{
  "movie_title": "MIDWAY 2019",
  "cinema_bars": 21,
  "watermark": "Vigor Film",
  "watermark_style": "dual",
  "thumbnail_frames": [
    {
      "filename": "thumb_01.jpg",
      "timestamp": "00:45:12",
      "note": "Ekspresi tegang tokoh utama di kokpit"
    }
  ],
  "clips": [
    {
      "id": "co_01",
      "type": "clip",
      "segment_id": "__cold_open__",
      "start": "01:28:10",
      "end": "01:28:12.2",
      "keep_audio": true,
      "description": "Cold open shot 1 - pesawat menukik di tengah tembakan"
    },
    {
      "id": "co_02",
      "type": "clip",
      "segment_id": "__cold_open__",
      "start": "01:28:15",
      "end": "01:28:17.3",
      "keep_audio": true,
      "description": "Cold open shot 2 - ledakan besar di dek kapal induk"
    },
    {
      "id": "co_black",
      "type": "black_pause",
      "segment_id": "__cold_open__",
      "duration": 2.5,
      "description": "Layar hitam suspens pemisah Cold Open -> Intro"
    },
    {
      "id": "01_intro_01",
      "type": "clip",
      "segment_id": "01_intro",
      "start": "00:12:40",
      "end": "00:12:46",
      "fade_in": 0.5,
      "description": "Intro bumper fade-in halus bareng gitar upbeat"
    },
    {
      "id": "tc_main",
      "type": "title_card",
      "segment_id": "__title_card__",
      "text": "MIDWAY 2019",
      "duration": 4.0
    },
    {
      "id": "02_babak1_01",
      "type": "clip",
      "segment_id": "02_babak1_awal",
      "start": "00:01:20",
      "end": "00:01:26.5",
      "fade_in": 0.4,
      "description": "Scene 1 mulai mengalir dengan fade-in halus"
    },
    {
      "id": "02_babak1_pivot",
      "type": "clip",
      "segment_id": "02_babak1_awal__break",
      "start": "00:25:50",
      "end": "00:25:54",
      "keep_audio": true,
      "audio_subtitle": "Kita telah membangunkan raksasa yang tertidur.",
      "description": "Audio-Pivot Bridge 4 detik dialog asli film (subtitle Netflix bersih)"
    },
    {
      "id": "99_pre_outro_black",
      "type": "black_pause",
      "segment_id": "99_outro__pre",
      "duration": 5.5,
      "description": "Layar hitam hening 5.5s sebelum Pesannya apa bray?"
    },
    {
      "id": "99_outro_fb1",
      "type": "clip",
      "segment_id": "99_outro",
      "start": "00:05:10",
      "end": "00:05:14.5",
      "description": "Ending Flashback Montage 1 - momen persahabatan awal film"
    }
  ]
}
```
