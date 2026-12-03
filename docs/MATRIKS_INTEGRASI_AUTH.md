# Matriks keserasian integrasi selepas auth TUAH diaktifkan

**Skop:** Fasa 4B — inventori baca-sahaja semua klien yang memanggil API TUAH, dan sama ada ia
masih berfungsi selepas token Bearer + tiket WebSocket dikuatkuasakan (commit `a326792`, dibetulkan
dalam Fasa 4A-b).

**Kaedah:** imbasan `grep` ke atas repo kerja `tuah-auth-fix` (salinan kerja `tuah-ai`), profil
Hermes `lekir`/`jebat`, dan semakan laluan sebenar dalam `backend/main.py`. Tiada panggilan dibuat
ke pelayan produksi `127.0.0.1:8765`, dan tiada fail di `tuah-ai` diubah.

**Ringkasan:** 3 komponen **terputus** (semua daripadanya klien Hermes/skill yang menggunakan
`curl` tanpa header), 1 dokumen **basi**, dan semua komponen lain sama ada sudah membawa token,
tidak memerlukan auth, atau tidak memanggil API TUAH langsung.

---

## 1. Jadual keserasian

| # | Klien / komponen | Laluan API TUAH yang dipanggil | Perlukan token? | Sumber token disyorkan | Status selepas auth | Tindakan |
|---|---|---|---|---|---|---|
| 1 | **Frontend SPA** (`frontend/js/app.js`, `views.js`) | `/api/kesihatan`, `/api/identiti`, `/api/statistik`, `/api/taklimat`, `/api/tugasan`, `/api/waktu`, `/api/khazanah`, `/api/perkenan` (+`/{id}/putus`), `/api/audit`, `/api/polisi`, `/api/tetapan`, `/api/warkah` (+`/aliran`), `/api/tindakan`, `/api/gerak/status`, `/api/gerak/arahan`, `/api/ibadah/*`, `/api/ws-tiket` | **Ya** (Bearer) | `localStorage` (`tuah.sambungan.v1`) melalui gerbang **Sambungan**; `config.js` menambah header | **Berfungsi** | Tiada. Deploy bersama backend (lihat §3). |
| 2 | **WebSocket** (`/ws/keadaan`) | Tukar token → tiket: `GET /api/ws-tiket`; sambung dengan subprotokol `tuah.v1` + `tuah.tiket.<tiket>` | **Ya** (tiket sekali guna ≤ 60 s) | Tiket daripada `/api/ws-tiket` (membawa Bearer). Fallback `?tiket=` untuk `curl` | **Berfungsi**; kod 4401 kini benar-benar sampai ke pelayar | Tiada. |
| 3 | **PWA / service worker** (`frontend/sw.js`, `manifest.json`) | Tiada. Cache hanya cangkerang statik; `/api` dan `/ws` dikecualikan secara eksplisit (`sw.js:87`) | **Tidak** | — | **Berfungsi** | Tiada. |
| 4 | **Hermes LEKIR — skill `tuah-melayu-personality`** (`references/project-map.md`, `references/persona-pipeline.md`) | `curl http://127.0.0.1:8765/api/kesihatan`, `/api/tugasan`, `POST /api/warkah`, `/api/taklimat` — **tanpa header** | **Ya** | Baca `data/sesi.token` semasa panggilan (contoh: `-H "Authorization: Bearer $(cat data/sesi.token)"`), atau `TUAH_AUTH_TOKEN` dalam persekitaran proses Hermes | **TERPUTUS** — setiap `curl` kini 401 | Kemas kini contoh arahan dalam skill. Jangan simpan nilai token dalam fail skill. |
| 5 | **Hermes LEKIR/JEBAT — skill `tuah-utus`** (`SKILL.md`, `references/telegram.md`) | `GET /api/kesihatan`, `/api/tugasan`, `POST /api/tindakan`, `/api/perkenan/*`, `/api/taklimat`, `/api/khazanah`, `/api/waktu`, `/api/audit`, `/api/siaga`, `/api/gerak/*`, `POST /api/warkah` — **tanpa header** | **Ya** | Sama seperti #4 | **TERPUTUS** | Kemas kini blok `curl` dalam kedua-dua profil. |
| 6 | **Hermes — skill operasi** (`software-development/windows-local-services`, `software-development/dogfood`) | `curl http://127.0.0.1:8765/api/identiti` (semakan kesihatan) | **Ya** | Sama seperti #4 | **TERPUTUS** untuk semakan kesihatan | Tambah header pada satu baris semakan. |
| 7 | **Hermes gateway** (Telegram `@TuahIntelligenceBot`) | Tiada panggilan API TUAH. Gateway hanya mengundi Telegram dan menyampaikan mesej; alat ejen yang memanggil API (baris #4–#6) | **Tidak** (gateway sendiri) | — | **Berfungsi** | Tiada konfigurasi gateway. |
| 8 | **Hermes cron** (profil `jebat`, job “Peringatan 11 pagi”) | Tiada. Prompt Telegram sahaja | **Tidak** | — | **Berfungsi** | Tiada. |
| 9 | **GERAK backend** (`backend/gerak.py`) | Tiada panggilan ke API TUAH. Ia berjalan **dalam** proses TUAH dan memanggil **keluar** ke n8n `POST /webhook/tuah/gerak-01` dengan `x-tuah-token` (token n8n, bukan token TUAH) | **Tidak** | — | **Berfungsi** | Tiada. Jangan beri `TUAH_AUTH_TOKEN` kepada `gerak.py`. |
| 10 | **n8n GERAK-01** (`gerak/workflows/gerak-01.router.workflow.ts`) | Tiada panggilan balik ke API TUAH. Menerima webhook, mengesahkan `x-tuah-token`, menulis ke data table n8n (`TUAH_Audit`) | **Tidak** | Token n8n sedia ada (`TUAH_N8N_TOKEN` di sisi TUAH, data table `TUAH_Gerak_Konfigurasi` di sisi n8n) | **Berfungsi** | Tiada. |
| 11 | **Notifikasi Telegram GERAK-02** | Tiada panggilan ke API TUAH; n8n → Telegram Bot API sahaja | **Tidak** | — | **Tersekat** (bukan isu auth): tiada kredensial Telegram dalam n8n | Tiada tindakan auth. |
| 12 | **`tools/pelayan.py`** (autostart Windows) | Tiada. Hanya memulakan uvicorn; `access_log=False` sudah ditetapkan | **Tidak** | — | **Berfungsi** | Tiada. |
| 13 | **`tools/semak_db.py`** | Tiada API. Membaca SQLite terus | **Tidak** (laluan fail) | — | **Berfungsi** | Perhatian: akses DB terus memintas auth sepenuhnya. Hanya untuk operator pada mesin yang sama. |
| 14 | **`tools/mcp_n8n.py`, `tools/gerak_tambah_io.py`** | Tiada API TUAH. Klien MCP n8n | **Tidak** | `MCP_MCP_N8N_API_KEY` (n8n) | **Berfungsi** | Tiada. |
| 15 | **UTUSAN (pensioned)** (`utusan/tuah_api.py`, `start_utusan.bat`) | Semua `/api/*` melalui `_panggil()` dengan `Authorization: Bearer` | **Ya** — sudah dilaksanakan | `TUAH_AUTH_TOKEN` atau `data/sesi.token` (sudah dibaca oleh `utusan/tuah_api.py`) | **Berfungsi jika dihidupkan semula**; kini tidak berjalan | Jangan hidupkan dengan token bot Hermes (satu token = satu pengundi). |
| 16 | **Akses LAN/Tailscale** (`start_tuah_lan.bat`) | Semua `/api/*` dan `/ws/keadaan` daripada pelayar telefon | **Ya** | Gerbang **Sambungan** pada peranti; papar token pada hos dengan `python -m backend.auth --tunjuk` | **Berfungsi**; `--no-access-log` ditambah; tiket tidak lagi dalam URL | Kekalkan Tailscale (WireGuard). Jangan `--host 0.0.0.0`, terowong atau proksi tanpa TLS. |
| 17 | **Swagger `/api/dokumen`** | Skema `/openapi.json` (butang **Authorize**) | **Ya** untuk skema | Token yang sama, dimasukkan melalui Authorize | **Berfungsi** (cangkerang awam, skema 401) | Tiada. |
| 18 | **Skrip persembahan** (`presentation/bina_deck.py`, `bina_pptx.py`) | Tiada API. Teks/binaan slaid sahaja | **Tidak** | — | **Berfungsi** | Tiada. |
| 19 | **Suite ujian** (`tests/`) | TestClient + uvicorn ujian pada port sementara | **Ya** (token ujian) | `TOKEN_UJIAN` dalam `tests/conftest.py` | **Berfungsi** (205 lulus, 1 skip) | Tiada. |

---

## 2. Komponen yang **tidak** memerlukan token (jangan beri)

- **n8n / GERAK-01 / GERAK-02** — tiada panggilan ke API TUAH. Token n8n (`x-tuah-token`) ialah
  rahsia berasingan dan tidak boleh ditukar ganti dengan `TUAH_AUTH_TOKEN`.
- **Hermes gateway dan cron** — tiada panggilan API; hanya saluran mesej.
- **PWA / service worker** — cache statik sahaja.
- **`tools/*.py`** kecuali yang membaca API secara langsung — tiada satupun berbuat demikian kini.
- **Skrip persembahan** — tiada API.
- **`utusan/tuah_api.py`** sudah membaca token sendiri; jangan tanam token dalam fail.

## 3. Perubahan yang memerlukan tindakan (bukan dalam repo ini)

1. **Skill Hermes (4 fail, 2 profil).** Ganti setiap `curl -s http://127.0.0.1:8765/api/...`
   dengan bentuk yang membaca token pada masa panggilan, contoh:

   ```bash
   T=$(cat C:/Users/arifa/tuah-ai/data/sesi.token)
   curl -s -H "Authorization: Bearer $T" http://127.0.0.1:8765/api/kesihatan
   ```

   Untuk profil yang tidak sepatutnya membaca fail hos, tetapkan `TUAH_AUTH_TOKEN` dalam
   persekitaran proses Hermes itu sahaja. **Jangan** tulis nilai token ke dalam SKILL.md.
2. **`docs/TELEGRAM_SETUP.md` §2** masih mendakwa “Tiada token baharu … tiada perubahan
   konfigurasi”. Itu tidak lagi benar: Hermes yang memanggil API TUAH mesti menghantar Bearer.
3. **Deploy serentak frontend + backend.** Frontend lama (tiket dalam `?tiket=`) masih berfungsi
   dengan backend baharu, tetapi frontend **baharu** dengan backend **lama** akan gagal WebSocket
   kerana backend lama tidak memilih subprotokol. Naik taraf kedua-duanya serentak.
4. **Putaran token.** Padam `data/sesi.token` (atau tukar `TUAH_AUTH_TOKEN`) dan mulakan semula
   pelayan; semua klien yang membaca fail itu akan menggunakan token baharu secara automatik.

## 4. Had yang masih tinggal

- Token ialah **satu rahsia kongsi**, bukan akaun pengguna: tiada peranan dan tiada pencabutan
  individu. Sesiapa yang memegang token mempunyai akses penuh.
- `TUAH_AUTH_TOKEN` dalam persekitaran proses mengatasi fail token. Jika dua proses menggunakan
  nilai berbeza, hanya satu akan berfungsi.
- Tiket WS disimpan dalam memori proses; `--workers > 1` akan menyebabkan kegagalan tertutup
  (fail-closed) kerana tiket dicipta dalam proses lain.
- Fallback `?tiket=` masih muncul dalam log `uvicorn.error`, tetapi nilainya kini disunting
  (`tiket=<disunting>`) oleh penapis dalam `backend/main.py`, dan arahan mula yang disyorkan
  menggunakan `--no-access-log`.
