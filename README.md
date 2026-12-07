# TUAH AI — TUAH Intelligence System

**Pendamping Digital Berjiwa Melayu** · *Warisan bangsa, kecerdasan masa hadapan.*

TUAH AI ialah pendamping peribadi berasaskan web yang menggabungkan warisan Melayu dengan
kecerdasan buatan. Ia bukan JARVIS dengan nama baharu: identiti, bahasa, susun atur, modul dan
teras animasinya dibina daripada tradisi Melayu — dengan satu prinsip kejuruteraan yang
dipegang sepanjang sistem:

> **Jika TUAH tidak dapat mengesahkan sesuatu, TUAH berkata demikian.**

Tiada harga rekaan, tiada aliran kerja contoh, tiada sambungan yang didakwa berjaya.

---

## 1. Mula pantas

```bash
cd C:/Users/arifa/tuah-ai
uv venv --python 3.12 .venv
.venv/Scripts/python.exe -m pip install -r requirements.txt

# Kunci model bahasa (pilihan — Warkah akan berfungsi tanpanya? tidak: ia akan melaporkan belum disambung)
# Set dalam persekitaran, bukan dalam fail repo:
export TUAH_LLM_API_KEY="..."        # atau DEEPSEEK_API_KEY

.venv/Scripts/python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8765 --no-access-log
```

`--no-access-log` disyorkan: klien WebSocket menghantar tiket sekali guna melalui
subprotokol (bukan URL) dan tidak masuk log, tetapi fallback `?tiket=` untuk `curl`
**akan** muncul dalam log akses uvicorn. Lihat `docs/limitations.md` §1a.

Buka <http://127.0.0.1:8765>. Atau hanya jalankan **`start_tuah.bat`** —
ia memeriksa venv, pakej, `.env` dan konflik port sebelum memulakan pelayan.

> Selepas menukar CSS/JS, gunakan **Ctrl+F5** jika pelayar masih memaparkan versi lama.
> Pelayan kini menghantar `Cache-Control: no-cache` untuk `/css`, `/js` dan `/assets`.

| Perintah | Kegunaan |
|---|---|
| `pytest` | 244 ujian (polisi, perkenan, taklimat, persona, GERAK, Warkah, Ibadah, auth, ACL, ketahanan + kontrak antara muka) |
| `start_tuah.bat` | Skrip mula: semak .venv, pakej, .env, konflik port, kemudian jalankan uvicorn |
| `start_utusan.bat` / `stop_utusan.bat` | Bot Telegram UTUSAN: mula dan henti dengan fail kunci |
| `.venv\Scripts\python.exe -m utusan.uji_langsung` | 13 semakan integrasi langsung UTUSAN → API TUAH |
| `GET /api/dokumen` | OpenAPI (Swagger UI) |

### Pemboleh ubah persekitaran

| Nama | Lalai | Keterangan |
|---|---|---|
| `TUAH_LLM_API_KEY` | `DEEPSEEK_API_KEY` jika ada | Kunci model bahasa untuk Warkah |
| `TUAH_LLM_BASE_URL` | `https://api.deepseek.com/v1` | Sebarang API serasi OpenAI |
| `TUAH_LLM_MODEL` | `deepseek-chat` | Nama model |
| `TUAH_DB` | `data/tuah.db` | Laluan pangkalan data SQLite |
| `TUAH_N8N_BASE_URL` | `https://n8n.demoappchat.com` | Hos n8n untuk GERAK |
| `TUAH_N8N_WEBHOOK_PATH` | `/webhook/tuah/gerak-01` | Laluan webhook GERAK-01 |
| `TUAH_N8N_TOKEN` | — | Token `x-tuah-token` (mesti sama dengan data table `TUAH_Gerak_Konfigurasi`) |
| `TUAH_N8N_TIMEOUT` | `20` | Had masa permintaan ke n8n (saat) |
| `TUAH_DATA_DIR` | `data/` | Direktori data |
| `TUAH_AUTH` | `hidup` | `hidup` = gerbang token hidup (lalai). `mati` = **mod demo**: tiada token, tetapi pelayan hanya menerima sambungan dari mesin sendiri — lihat §1a |
| `TUAH_AUTH_TOKEN` | dijana ke `data/sesi.token` | Token tetap (>= 32 aksara, >= 3 kelas aksara) jika mahu mengawalnya sendiri |
| `TUAH_CORS_ORIGINS` | kosong | Senarai asal CORS dipisahkan koma. Kosong bermaksud tiada asal rentas dibenarkan |
| `TUAH_TIKET_TTL` | `30` | Masa hidup tiket WebSocket sekali guna (maksimum 60 saat) |
| `TUAH_CETAK_TOKEN` | `0` | `1` = cetak token ke konsol semasa mula (lalai: tidak dicetak) |

### 1a. Mod demo — menjalankan TUAH tanpa gerbang token

Untuk kegunaan mesin sendiri semasa pembangunan, gerbang token boleh dimatikan:

```bash
# dalam .env
TUAH_AUTH=mati
```

Tiga penjaga berkuat kuasa secara automatik:

1. Pelayan **hanya menerima klien loopback** (`127.0.0.1`, `::1`). Klien dari LAN atau
   Tailscale ditolak `403` (HTTP) dan `4403` (WebSocket) — jadi mod demo tidak boleh
   membuka API kepada rangkaian secara tidak sengaja.
2. Pelayan **enggan bermula** jika `TUAH_AUTH=mati` dikesan pada Vercel.
3. `start_tuah_lan.bat` **memaksa** `TUAH_AUTH=hidup` tanpa mengira `.env`.

Antara muka menyemak `GET /api/gerbang` (laluan awam tunggal) dan terus memulakan sesi
tanpa meminta token. Kesan penting: **mod demo ialah desktop sahaja** — untuk akses dari
telefon melalui Tailscale, tetapkan `TUAH_AUTH=hidup` dan masukkan token.
`start_tuah.bat` membaca mod daripada `python -m backend.auth --mod`, jadi pelancar dan
pelayan tidak boleh tidak selaras.

---

## 2. Struktur

```
tuah-ai/
├── backend/
│   ├── main.py         API FastAPI + WebSocket keadaan + perkhidmatan fail statik
│   ├── config.py       Identiti, palet, senarai modul, laluan
│   ├── store.py        SQLite: tugasan, khazanah, waktu, perkenan, audit, tetapan, warkah
│   ├── policy.py       Polisi tindakan (auto / perlu perkenan / ditolak) + pelaksana
│   ├── state.py        Mesin keadaan Nadi TUAH + penyiar WebSocket
│   ├── personality.py  Persona, protokol bahasa, peribahasa disahkan, waktu Malaysia
│   ├── briefing.py     Taklimat Wawasan (cuaca Open-Meteo sebenar, jadual, tugasan)
│   ├── chat.py         Warkah → API serasi OpenAI, tanpa mendakwa kejayaan palsu
│   ├── gerak.py        Klien n8n: arahan berautentikasi, pemetaan ralat, daftar arahan
│   └── ibadah.py       Waktu solat (solat.my/JAKIM), kiblat (AlAdhan), doa (OpenDua)
├── utusan/             Bot Telegram (UTUSAN): penghala, klien Bot API, klien TUAH, ujian langsung
├── gerak/              Enjin automasi: sumber workflow SDK + kontrak + bukti ujian
├── frontend/
│   ├── index.html      Cangkerang: rel navigasi, bar, pandangan
│   ├── css/tuah.css    Sistem visual "Futuristic Malay Royal Intelligence"
│   ├── js/core.js      Nadi TUAH (SVG beranimasi, dipacu keadaan + audio sebenar)
│   ├── js/voice.js     Web Speech API: STT/TTS, frasa jaga, meter mikrofon
│   ├── js/views.js     19 pandangan modul (termasuk Waktu Solat, Kiblat, Doa-Doa)
│   ├── js/app.js       Laluan, API, WebSocket, jam MYT
│   └── assets/         Logo (penuh / cerah / mono / kecil) + favicon
├── tests/              244 ujian (termasuk 37 Ibadah, 58 auth ketat, 21 mod demo, 12 ketahanan)
└── docs/               Identiti jenama, persona, had sistem
```

---

## 3. Bagaimana "amanah" dikuatkuasakan

Setiap perubahan data melalui `POST /api/tindakan`, dan polisi dalam `backend/policy.py`
menentukan nasibnya:

| Tahap | Maksud | Contoh |
|---|---|---|
| `auto` | Dilaksanakan serta-merta, diaudit | `tugasan.cipta`, `nota.cipta`, `acara.cipta` |
| `perlu_perkenan` | Menjadi permintaan dalam Benteng sehingga Tuan meluluskan | `tugasan.hapus`, `nota.hapus`, `tetapan.kemas`, `audit.kosongkan` |
| `ditolak` | Tidak wujud dalam polisi → HTTP 403 | sebarang tindakan yang tidak dikenali |

Semasa menunggu, Nadi TUAH benar-benar bertukar kepada **Menanti Perkenan**; selepas diluluskan
ia kembali kepada **Bersedia**. Keadaan ini dihantar melalui WebSocket, bukan dipalsukan di pelayar.

---

## 4. Keadaan Nadi TUAH dan puncanya

| Keadaan | Dicetuskan oleh |
|---|---|
| Bersedia | Tiada operasi berjalan |
| Mendengar | Mikrofon pelayar benar-benar aktif (Web Speech API) |
| Menimbang | Permintaan Warkah sedang menunggu jawapan model |
| Melaksanakan Amanah | Pengendali sedang menulis ke pangkalan data |
| Menyampaikan | Sintesis suara sedang bercakap (peristiwa `onstart`/`onboundary`) |
| Menanti Perkenan | Ada permintaan dalam giliran Benteng |
| Gangguan Sistem | Ralat pelayan atau tindakan ditolak |
| Tidak Bersambung | WebSocket terputus (dikesan oleh pelayar) |

Gelombang audio pada teras menggunakan amplitud mikrofon sebenar (RMS melalui `AnalyserNode`)
apabila mendengar, dan peristiwa sempadan perkataan apabila bercakap. Jika tiada isyarat, ia
kekal rendah — tiada bunyi rekaan.

---

## 5. Modul

19 modul dinamakan semula mengikut istana dan kehidupan Melayu. Status sebenar:

| Modul | Inggeris | Status | Nota |
|---|---|---|---|
| Balai Utama | Command Center | berfungsi | Nadi, statistik, Taklimat Wawasan |
| Warkah | Conversation | berfungsi | DeepSeek terus (serasi OpenAI); laluan Hermes API Server didokumenkan dalam `docs/hermes-integration.md` |
| Amanah | Task Management | berfungsi | CRUD + perkenan untuk hapus |
| Waktu | Calendar | berfungsi | Acara tempatan |
| Khazanah | Memory Center | berfungsi | Nota + tag |
| Benteng | Security | berfungsi | Giliran perkenan, audit, polisi |
| Siaga | System Monitor | berfungsi | Metrik hos sebenar (psutil) |
| Istiadat | Settings | berfungsi | Melalui perkenan |
| Balai Bicara | Voice Assistant | berfungsi | bergantung suara sistem |
| Waktu Solat | Prayer Times | berfungsi | JAKIM melalui solat.my; GPS atau zon manual, kiraan detik, jadual bulanan |
| Kiblat | Qibla Compass | berfungsi | AlAdhan; kompas sensor dengan fallback statik yang dinyatakan |
| Doa-Doa | Supplications Library | berfungsi | OpenDua (Hisn al-Muslim); carian, salin, simpanan localStorage |
| Gerak | Automation Hub | berfungsi | GERAK-01 aktif di n8n: ping, daftar arahan, audit, perkenan |
| Perbendaharaan | Finance | separa | Sengaja tiada harga tanpa penyedia sah |
| Pustaka, Musafir, Bengkel, Utusan, Wawasan | Academic / Travel / Dev / Comms / Career | fasa 2 | Skrin skop + keperluan, tiada data palsu |
| UTUSAN (Telegram) | — | siap, belum dimulakan | Bot dalam `utusan/`; perlukan token bot kedua — lihat `docs/TELEGRAM_SETUP.md` |

Butiran had: [`docs/limitations.md`](docs/limitations.md).

---

## 6. API

| Laluan | Kaedah | Keterangan |
|---|---|---|
| `/api/identiti` | GET | Jenama, akronim, palet, senarai modul |
| `/api/kesihatan` | GET | Status perkhidmatan + status Warkah |
| `/api/taklimat` | GET | Taklimat Wawasan (`?cuaca=false` untuk ujian) |
| `/api/tugasan`, `/api/khazanah`, `/api/waktu` | GET | Senarai data |
| `/api/perkenan?status=menunggu` | GET | Giliran perkenan |
| `/api/audit?had=100` | GET | Rekod audit |
| `/api/polisi` | GET | Jadual polisi tindakan |
| `/api/tetapan` | GET | Tetapan semasa |
| `/api/statistik` | GET | Kiraan ringkas |
| `/api/warkah` | GET/POST | Sejarah + hantar mesej |
| `/api/siaga` | GET | Metrik hos |
| `/api/keadaan` | GET | Keadaan Nadi semasa |
| `/api/tindakan` | POST | `{tindakan, muatan}` → selesai / menunggu_perkenan |
| `/api/perkenan/{id}/putus` | POST | `{keputusan: "lulus"\|"tolak"}` |
| `/api/suara/keadaan` | POST | Keadaan suara daripada pelayar |
| `/api/gerak/status` | GET | Status GERAK; `?semak=1` melakukan denyutan hidup sebenar ke n8n |
| `/api/gerak/arahan` | POST | `{command, params}` → dihantar ke webhook GERAK-01 (risiko diurus Benteng) |
| `/api/ibadah/lokasi` | GET | 60 zon waktu solat JAKIM mengikut negeri |
| `/api/ibadah/waktu-solat` | GET | `?latitude&longitude` atau `?zon`; `&segarkan=1` memintas cache |
| `/api/ibadah/waktu-solat/bulanan` | GET | `?zon=WLY01&bulan=12` — jadual sebulan (tahun semasa) |
| `/api/ibadah/kiblat` | GET | `?latitude&longitude` → bearing 0–360° daripada AlAdhan |
| `/api/ibadah/doa/koleksi` | GET | Koleksi OpenDua (Hisn al-Muslim) |
| `/api/ibadah/doa/kategori/{koleksi}` | GET | Senarai bab |
| `/api/ibadah/doa/kategori/{koleksi}/{kategori}` | GET | `?mula&had` — entri bab dengan teks penuh |
| `/api/ibadah/doa/entri/{entri}` | GET | Satu entri doa |
| `/api/ibadah/doa/carian` | GET | `?q=…&had=10` — carian teks |
| `/api/ibadah/doa/tag` | GET | Tag koleksi |
| `/ws/keadaan` | WS | Penyiaran keadaan + denyut 20 s |

---

## 6b. IBADAH — waktu solat, kiblat dan doa

Tiga modul baharu di bawah kumpulan navigasi **Ibadah**. Semuanya menggunakan data
sebenar daripada penyedia luar melalui `backend/ibadah.py`; tiada data contoh.

| Modul | Penyedia | Lesen / sumber | Cache |
|---|---|---|---|
| Waktu Solat | [solat.my](https://solat.my) | JAKIM e-Solat | 3 j (hari), 12 j (bulan), 24 j (zon) |
| Kiblat | [AlAdhan](https://aladhan.com) | Qibla API | 30 hari |
| Doa-Doa | [OpenDua](https://opendua.org) | Hisn al-Muslim, [OpenDua Data Licence](https://opendua.org/licence/data) | 7 h (entri), 6 j (bab), 30 min (carian) |

**Kebenaran lokasi.** Waktu Solat dan Kiblat memerlukan GPS (HTTPS atau localhost) atau
pilihan zon manual daripada 60 zon JAKIM. TUAH meminta GPS sekali setiap sesi; selepas
ditolak ia tidak mengulangi permintaan dan memaparkan pemilih zon. Koordinat tidak
disimpan pada pelayan — hanya dalam `sessionStorage` pelayar selama 30 minit.

**Kiblat.** Bearing dikira daripada koordinat (AlAdhan) dan dipaparkan dalam darjah.
Kompas berputar mengikut `DeviceOrientation` hanya apabila bacaan sensor benar-benar
diterima; jika tidak, kad itu dinyatakan sebagai **statik** dan bukan bacaan peranti.
iOS memerlukan butang kebenaran sensor.

**Doa.** Teks Arab (RTL, fon Amiri), transliterasi dan terjemahan dipaparkan seperti
asal daripada OpenDua. TUAH tidak menterjemah semula, tidak menambah rujukan dan tidak
mencipta darjat kesahihan. Carian, salin dan simpanan (`localStorage`) disediakan;
bab besar dimuatkan 8 entri setiap halaman untuk menghormati had 60 permintaan/minit.

Butiran penuh, bentuk respons sebenar penyedia, pemetaan ralat dan had:
[`docs/ibadah-integration.md`](docs/ibadah-integration.md).

```bash
# Contoh pengesahan pantas dengan pelayan berjalan di 127.0.0.1:8765
curl "http://127.0.0.1:8765/api/ibadah/waktu-solat?latitude=3.139&longitude=101.6869"
curl "http://127.0.0.1:8765/api/ibadah/kiblat?latitude=3.139&longitude=101.6869"
curl "http://127.0.0.1:8765/api/ibadah/doa/kategori/hisn-al-muslim/chapter-000001?had=4"
```

---

## 7. Ujian dan pengesahan sebenar

```
244 ujian dikumpul — 243 lulus, 1 skip (kira-kira 14 saat):
16 ujian API (polisi auto, perkenan, penolakan, medan wajib, tetapan, taklimat,
  tugasan lewat, audit, Warkah tanpa kunci, keadaan suara, metrik hos, tarikh Melayu),
89 ujian pengesahan (25 auth + 6 ACL fail token + 58 auth ketat: entropi token,
  tiket WS sekali guna dan TTL, had kadar 401/429, laluan awam, openapi dilindungi),
12 ujian ketahanan (kunci DB 6 benang, had input, had badan, CSP, arkib audit),
21 ujian mod demo (penjaga loopback 403/4403, Vercel enggan bermula, CLI --mod),
10 ujian GERAK (token, 403/401/404/501/503/504, retry, audit),
10 ujian Warkah (jawapan sah, kosong, 401/402/404, JSON rosak, audit, kontrak frontend),
24 ujian UTUSAN (allowlist, kumpulan, had kadar, arahan, callback, media, ralat),
7 ujian notifikasi, 7 ujian perlumbaan WS + 11 ujian wayar WS, dan
37 ujian Ibadah (waktu solat, kiblat, doa, cache, had kadar, kontrak frontend).
```

1 skip ialah ujian ACL POSIX (`test_mod_fail_token_posix_0600`), yang hanya berjalan
pada Linux/macOS.

Yang disahkan secara manual dalam pelayar (Chrome, 1440×960 dan 390×844):

- Kesemua 19 laluan memaparkan kandungan tanpa ralat.
- Cipta tugasan melalui borang → tersimpan; hapus → **Menanti Perkenan**; luluskan dalam
  Benteng → rekod dipadam dan Nadi kembali **Bersedia**.
- Taklimat menunjukkan cuaca sebenar Open-Meteo (25.5 °C, Berawan separa, 91% kelembapan).
- Warkah dengan kunci DeepSeek sebenar menjawab dalam Bahasa Melayu dan **enggan mencipta
  peribahasa** apabila tiada dalam senarai disahkan — tingkah laku yang dikehendaki.

---

## 8. GERAK — enjin automasi n8n

Hermes = **AKAL**, n8n = **GERAK**, TUAH = persona. Kontrak penuh, seni bina dan bukti ujian:
[`gerak/README.md`](gerak/README.md).

| Perkara | Nilai sebenar |
|---|---|
| Workflow | `GERAK-01 Intelligent Command Router` (id `pcZV8FawnStfa4IJ`, folder `GERAK - TUAH Automation`) |
| Webhook | `POST https://n8n.demoappchat.com/webhook/tuah/gerak-01` — **diterbitkan** |
| Autentikasi | `x-tuah-token` disahkan dalam nod Code terhadap data table `TUAH_Gerak_Konfigurasi` |
| Arahan aktif | `gerak.ping`, `gerak.senarai_arahan` |
| Audit | Data table `TUAH_Audit`, ditulis pada setiap panggilan (termasuk yang ditolak) |
| Perkenan | `notifikasi.hantar` dan `amanah.cipta` → giliran Benteng dahulu |
| Ujian | 5/5 denyutan hidup HTTP 200 melalui aplikasi; ujian automatik 26 lulus |

GERAK-02 hingga GERAK-10 **belum dibina** kerana kredensial yang diperlukan tiada pada instance
(lihat [`docs/limitations.md`](docs/limitations.md) §1a).

## 8b. UTUSAN — Telegram

Bot Telegram yang berkongsi data yang **sama** dengan laman web. Ia tidak menyimpan data sendiri:
setiap tindakan melalui API TUAH, jadi Benteng, audit dan perkenan terpakai.

| Perkara | Nilai |
|---|---|
| Kod | `utusan/utama.py` (polling), `penghala.py` (arahan/menu/callback), `telegram.py`, `tuah_api.py`, `teks.py` |
| Arahan | `/start /menu /status /warkah /amanah /waktu /taklimat /khazanah /gerak /benteng /siaga /wawasan /perkenan /help` |
| Bot sedia ada | `@TuahIntelligenceBot` — diundi oleh **Hermes gateway**, jadi UTUSAN menolak token yang sama |
| Status | Siap & diuji; **belum dimulakan** kerana tiada token bot kedua dalam `.env` |
| Panduan | [`docs/TELEGRAM_SETUP.md`](docs/TELEGRAM_SETUP.md) · skill Hermes `tuah-utus` (jalan tanpa bot kedua) |

## 9. Selanjutnya

1. GERAK-04 (Amanah & peringatan) dan GERAK-09 (memori permohonan) boleh dibina sekarang — kedua-duanya
   hanya memerlukan data table yang sudah wujud.
2. GERAK-02 (Telegram), GERAK-05 (Gmail), GERAK-06 (Calendar) memerlukan kredensial dicipta dalam UI n8n.
3. Suara Bahasa Melayu: pasang pakej `ms-MY` Windows untuk sebutan yang tepat.
4. Penyedia harga untuk Perbendaharaan (dengan tanda masa + sumber wajib).
