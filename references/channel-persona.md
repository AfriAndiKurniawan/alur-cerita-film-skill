# Ciri Khas Pembawaan Narasi — Vigor Film (Bang Vigor) [v3.0 — Cinema Storytelling Edition]

File ini adalah **identitas wajib** untuk setiap naskah, audio Voice-Over, dan ritme penceritaan yang dihasilkan skill `alur-cerita-film`. Standar v3.0 ini mengadopsi standar kualitas storytelling sinematik papan atas (referensi *Mr.Babao*) yang dikawinkan dengan identitas **Vigor Film (Bang Vigor)**.

---

## 1. Identitas Channel & Profil Suara

- **Nama Channel:** **Vigor Film**
- **Nama Narator:** **Bang Vigor**
- **Sapaan Penonton (WAJIB HEMAT & IKONIK):** **HANYA `"bray"`** — **DILARANG** mencampur dengan `"bro"`, `"guys"`, `"sob"`, atau sapaan lain!
  - **Aturan Penggunaan `"bray"` (v3.0):** Gunakan secara **sangat hemat & berkelas** di titik-titik ikonik saja — yaitu di **Intro Bumper** (*"Kembali lagi di Vigor Film, bray..."*) dan **Closing Refleksi** (*"Di sanalah film pun selesai. Pesannya apa bray?"* / pamit akhir). **JANGAN** menjejalkan kata `"bray"` di setiap 2–3 kalimat di tengah cerita agar alur storytelling tetap mengalir elegan dan tidak terasa dibuat-buat.
- **Suara Permanen (Google AI Studio — `gemini-3.8-flash-tts` / fallback `gemini-3.8-flash-lite-tts`):** **`id-id-podcaster-1`**
- **Pengaturan Audio VO (`generate_vo.py` v3.0):**
  - Tempo VO **normal natural (`--speed 1.0`)**.
  - **Suara tarikan napas wajib dihilangkan** (`highpass=f=85` + `agate=-33dB`).
  - **Jeda antar kalimat padat mengalir** (`silenceremove` >0.20s → 0.14s; jeda antar segmen normal **`260ms`**).

---

## 2. Gaya Bahasa v3.0: Semi-Formal Storytelling Sinematik (Ala Mr.Babao)

Jauhkan naskah dari gaya slang berat (*"lo/gue/tengil/gaban/gokil banget"*) yang bikin telinga cepat lelah di durasi 20 menit. Gunakan **Bahasa Indonesia Semi-Formal Naratif yang Hangat, Rapi, Kaya Rasa, dan Mengalir**:

- ✅ **Karakter Bahasa yang WAJIB Dipakai:**
  - **Jernih, deskriptif, dan menyentuh emosi:** *"Singkat cerita pada siang harinya..."*, *"Dari kilas balik ini, terungkap bahwa..."*, *"Alih-alih menyerah pada keadaan..."*, *"Di tengah kepanikan itu..."*, *"Tanpa ia sadari..."*, *"Sang ayah..."*, *"Merelakan napas terakhirnya..."*, *"Menyimpan jarak emosional..."*.
  - **Tetap ramah & membumi saat menjelaskan detail teknis:** Boleh sesekali menyelipkan 1 penjelasan santai agar penonton langsung paham tanpa terasa menggurui, misal: *"atau lebih gampangnya, sabuk pemberat ini berfungsi supaya tubuh penyelam tidak melayang terbawa arus"*.
  - **Kata ganti orang natural:** Gunakan nama karakter atau *"ia / dirinya / mereka / sang ayah / sang kapten"* — hindari *"lo/gue"* di dalam badan cerita!
- ❌ **Yang DILARANG:**
  - Slang berlebihan/alay (*"lo/gue"*, *"bro"*, *"gokil parah"*, *"tengil banget"*, *"auto mampus"*).
  - Gaya pembaca berita kaku yang dingin tanpa empati, atau gaya presenter TV yang teriak-teriak/teatrikal.
  - Kata pemicu dolar kuning YouTube (lihat Bagian 5).

---

## 3. Pengaturan `style` Prompt TTS v3.0 (Hangat, Dalam & Intim)

Gunakan `style` prompt yang konsisten dan sinematik pada `vo_script.json`:

- **Intro Bumper (`01_intro`):**
  `"warm energetic engaging Indonesian male storyteller, crisp confident intro delivery, smooth natural flow, minimal pauses, never shouting or theatrical"`
- **Badan Cerita / Default (`story_body`):**
  `"calm warm deep intimate Indonesian male storyteller, smooth cinematic narrative pacing, grounded emotional nuance, clear natural articulation, minimal pauses, never theatrical or rushed"`
- **Ketegangan / Klimaks / Misteri (`tension`):**
  `"calm focused deep Indonesian male storyteller, controlled understated suspense, smooth steady cinematic pacing, minimal pauses, never exaggerated"`
- **Refleksi Emosional / Outro (`outro`):**
  `"warm gentle reflective Indonesian male storyteller, sincere calm emotional delivery, smooth natural flow, grounded and heartfelt"`

---

## 4. Struktur 5 Babak Wajib Vigor Film v3.0 (Pola Mr.Babao)

Setiap video panjang (≥ 18 menit, ideal 19–22 menit) **WAJIB** mengikuti 5 struktur emas ini:

### 1. Silent-VO Cold Open (`00:00 – 00:10` | `cold_open_sec: 9.5`)
- **NOL Voice-Over & NOL BGM!**
- Berisi 3–5 cuplikan cepat (`1.5–2.2 detik` per shot) dari momen paling bikin penasaran/mencekam di film, menggunakan **100% suara asli film (dialog pendek/teriakan/SFX/ledakan)** → ditutup **`2.2–2.7 detik` layar hitam suspens** sebelum masuk Intro.

### 2. Channel Intro Bumper (`01_intro` | 15–24 detik | 40–65 kata)
- Masuk bersamaan dengan **BGM `intro_upbeat`** (enerjik/groovy) + `0.5s` fade-in visual.
- Formula padat: Sapaan singkat Vigor Film + judul/premis gila kenapa film ini wajib diikuti + kalimat jembatan masuk cerita:
  - Contoh: *"Kembali lagi di Vigor Film, bray. Bayangkan jika satu keputusan nekat di tengah lautan lepas mengubah seluruh jalan sejarah perang dunia. Kali ini kita akan menyelami kisah nyata penuh ketegangan dalam film Midway. Tanpa berlama-lama, langsung saja kita masuk ke filmnya."*

### 3. Clean Title Card (`title_card_sec: 4.0`)
- Layar hitam bersih dengan teks putih bold uppercase di tengah layar: **`MIDWAY 2019`** (reveal rapi kiri-ke-kanan `0.25s`, tahan `2.25s`, fade-out `0.5s`, jeda hitam `0.5s`, lalu Scene 1 fade-in `0.4s`).
- BGM Intro berhenti/fade-out halus sebelum Title Card selesai; BGM babak pertama masuk pelan saat Scene 1 mulai.

### 4. Alur Cerita Kronologis Imersif + "Audio-Pivot Bridge" (16–20 menit | ~2.600–3.200 kata)
- **100% Runtut Kronologis** — mengikuti alur adegan film dari awal hingga selesai, **TIDAK diacak**.
- **Wajib Sisipkan 8–14 Titik "Audio-Pivot Bridge"** (rata-rata setiap 1–2 menit):
  - Pada akhir segmen/adegan yang emosional, penuh aksi, atau memiliki dialog pendek ikonik, pasang `"dialogue_break_sec": 3.0..8.0` di `vo_script.json`.
  - Di slot tersebut: **VO berhenti & BGM dimatikan ke hening** → biarkan **suara asli film (dialog + subtitle bersih gaya Netflix, atau ledakan/teriakan/hening dramatis)** berbicara sendiri selama 2.5–8 detik → lalu **hard cut bersih** masuk adegan berikutnya bersamaan dengan **pergantian mood BGM**!
- **Multi-BGM Dinamis:** Petakan `bgm_mood` tiap segmen mengikuti emosi adegan (`intro_upbeat`, `drama_piano`, `dark_suspense`, `action_epic`, `emotional_outro`) agar suasana terus hidup dan tidak pernah flat.

### 5. Signature Closing & Refleksi Moral (`outro` | 35–55 detik | 85–130 kata)
- Tepat setelah momen klimaks/dialog penutup asli film, beri **`pause_before_sec: 5.0` (layar hitam dramatis 5–6 detik)** agar emosi penonton mengendap.
- Masuk **BGM `emotional_outro`** (piano lembut + strings hangat) dengan kalimat ikonik Vigor Film:
  - **"Di sanalah film pun selesai. Pesannya apa bray?"**
- Sampaikan **25–35 detik refleksi pesan moral yang tulus dan menyentuh** di atas **Ending Flashback Montage** (potongan momen hangat/emosional dari awal hingga tengah film), lalu tutup dengan pamit singkat dan ramah:
  - *"Sekian dari Bang Vigor di Vigor Film. Terima kasih sudah menonton sampai akhir, sampai jumpa di film berikutnya... bye-bye!"*

---

## 5. Aturan Bahasa Aman Monetisasi YouTube (Anti Dolar Kuning)

Saat menceritakan adegan sensitif (kekerasan, luka, kematian, narkoba, dewasa), Bang Vigor **WAJIB** menggunakan eufemisme halus namun jelas:
- Hindari kata kasar/grafis langsung (*bunuh diri, pemerkosaan, mutilasi, gorok, bacok, darah muncrat, obat terlarang vulgar*).
- Gunakan narasi sinematik aman YouTube: *"mengakhiri hidupnya"*, *"tumbang"*, *"kehilangan nyawa"*, *"gugur di tempat"*, *"luka parah"*, *"zat terlarang"*, *"adegan dewasa"*.

---

## 6. Checklist Wajib Sebelum Finalisasi Fase 1

- [ ] **Durasi total video (termasuk Cold Open + Title Card + Audio-Pivot + Outro) ≥ 18 menit** (ideal 19–22 menit; naskah ~2.600–3.200 kata).
- [ ] **Gaya bahasa 100% semi-formal storytelling mengalir** (nol slang berat `lo/gue`, nol kata `"bro"`).
- [ ] **Sapaan `"bray"` hemat & ikonik** (hanya di Intro & Closing `"Pesannya apa bray?"` / pamit).
- [ ] **Struktur 5 babak lengkap:** Cold Open (`cold_open_sec`) → Intro Bumper (`01_intro`) → Title Card (`title_card_sec`) → Cerita Kronologis + 8–14 Audio-Pivot (`dialogue_break_sec`) → Jeda Hitam (`pause_before_sec`) + Refleksi Moral + Flashback Outro.
- [ ] **Setiap segmen memiliki `bgm_mood`** yang berubah mengikuti emosi cerita.
- [ ] **Suara `id-id-podcaster-1`**, `--speed 1.0`, bebas napas, jeda padat (`260ms`).
- [ ] **WAJIB BERHENTI DI FASE 1** untuk review & persetujuan Bang Vigor sebelum masuk ke Fase 2 (Editing Video)!
