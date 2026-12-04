# Alur Cerita Film — Vigor Film Skill (v3.0 Cinema Storytelling Edition)

Pipeline otomatis 2-Fase berbasis AI + FFmpeg untuk mengubah film panjang (2+ jam) menjadi video **YouTube Alur Cerita Film** berstandar sinematik papan atas (referensi *Mr.Babao*), khusus untuk channel **Vigor Film (Bang Vigor)**.

## Apa yang Baru di v3.0?

1. **Gaya Narasi Semi-Formal Storytelling Sinematik:** Hangat, dalam, mengalir, dan enak didengar 20 menit non-stop (nol slang berat `lo/gue`, sapaan **`"bray"`** hemat & ikonik di Intro & Closing `"Di sanalah film pun selesai. Pesannya apa bray?"`).
2. **Struktur 5 Babak Presisi (`timeline_manifest.json`):**
   - **Silent-VO Cold Open (`8–10s`)** murni audio/SFX asli film + `2.5s` layar hitam suspens.
   - **Channel Intro Bumper (`15–24s`)** + BGM upbeat enerjik.
   - **Clean Title Card (`4.0s`)** layar hitam + judul film bold uppercase animasi halus.
   - **Alur Cerita Kronologis + 8–14 Audio-Pivot Bridge** (jeda VO & mute BGM otomatis selama 2.5–8s untuk dialog/ledakan/SFX asli film!).
   - **Ending Reflection + Flashback Montage** (`5.5s` jeda hitam → pesan moral tulus di atas montase kilas balik).
3. **Engine Multi-BGM Dinamis (`mix_vo_bgm.py` v3.0):** Otomatis berpindah track BGM mengikuti emosi babak (`intro_upbeat`, `drama_piano`, `dark_suspense`, `action_epic`, `emotional_outro`) + otomatis fade-out bersih ke 0% di setiap momen audio asli film (`-15.5 LUFS`).
4. **Renderer Clean Cinema 24fps (`render_recap_video.py` v3.0):**
   - Native **`1920×1080` @ `24fps`**, nol `zoompan` palsu, nol vignette gelap, nol color grading paksa, nol fade-to-black antar bab.
   - **100% Kronologis Runtut** (nol acak klip!) dengan durasi shot elastis mengikuti adegan.
   - **Dual Watermark** tipis bersih (`Vigor Film` di kiri-atas & kanan-bawah) + **Subtitle Dialog Gaya Netflix** (putih bersih + drop shadow, tanpa kotak hitam).
5. **Gate Persetujuan Wajib 2-Fase:** Selalu berhenti di **Fase 1 (Naskah + VO + Draft Multi-BGM)** untuk review Bang Vigor sebelum masuk ke **Fase 2 (Editing Video)**.

## Struktur Direktori

```text
alur-cerita-film-skill/
├── SKILL.md                          # Alur kerja utama 2-Fase v3.0
├── README.md
├── references/
│   ├── channel-persona.md            # Identitas & gaya bahasa semi-formal Bang Vigor v3.0
│   ├── tone-guides.md                # Panduan genre & pemetaan Multi-BGM 5 Mood
│   └── output-template.md            # Skema naskah, vo_script.json, bgm_map.json, clips_plan.json
└── scripts/
    ├── extract_movie_pack.py         # Ekstraksi dialog + storyboard + Auto-SFX Peaks + Drill-Down 2s & Cut Detector
    ├── generate_vo.py                # Gemini 3.8 TTS + zero-drift PCM master + timeline_manifest.json
    ├── analyze_bgm_library.py        # Auto-tagging koleksi BGM YouTube Audio Library
    ├── mix_vo_bgm.py                 # Multi-BGM Dinamis + Audio-Pivot Mute Engine
    ├── render_recap_video.py         # Clean Cinema 24fps Auto-Editor + Title Card + Netflix Subtitle
    └── cut_clips.py                  # Pemotong klip cepat opsional
```
