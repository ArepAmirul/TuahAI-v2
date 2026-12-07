# Had, Risiko dan Keperluan Persediaan

Dokumen ini menyenaraikan apa yang **belum** berfungsi, mengapa, dan apa yang diperlukan.
Ia sengaja terperinci supaya tiada sesiapa menganggap sistem ini lebih lengkap daripada realitinya.

## 1. Belum dilaksanakan (dan mengapa)

| Kawasan | Status | Sebab / keperluan |
|---|---|---|
| Gerak (n8n) | **GERAK-01 aktif** | Router berautentikasi berjalan: `gerak.ping`, `gerak.senarai_arahan`, audit ke `TUAH_Audit`, perkenan untuk arahan berisiko. GERAK-02 hingga GERAK-10 belum dibina — lihat §1a. |
| Saluran Telegram / WhatsApp | Tiada | Hermes pada mesin ini mempunyai saluran Telegram, tetapi ia berjalan sebagai proses berasingan daripada aplikasi web. Persona dikongsi melalui skill `tuah-melayu-personality`; penyatuan memori memerlukan satu daripada: (a) Hermes sebagai enjin utama dengan web sebagai UI, atau (b) endpoint kongsi memori. |
| Perbendaharaan | Skrin + prinsip sahaja | Tiada penyedia harga berlesen dikonfigurasi. Harga kewangan mesti membawa sumber + tanda masa; TUAH tidak memaparkan angka tanpa itu. |
| Pustaka, Musafir, Bengkel, Utusan, Wawasan | Skrin skop sahaja | Setiap satu memerlukan kelayakan API, dasar privasi dan polisi perkenan tersendiri. |
| Suara Bahasa Melayu | Bergantung hos | Web Speech API menggunakan suara sistem. Chrome di mesin ini melaporkan 3 suara sistem dan **0 suara `ms-MY`**, jadi sebutan Melayu akan menggunakan suara terdekat. Windows: Tetapan → Masa & Bahasa → Pertuturan → tambah Bahasa Melayu. |
| Pengecaman suara | Bergantung pelayar | `SpeechRecognition` tersedia dalam Chrome/Edge; Firefox tidak menyokongnya. Kualiti bergantung pada enjin pelayar (selalunya berasaskan awan). |
| Kunci model bahasa | Berfungsi | `TUAH_LLM_API_KEY` dibaca daripada `tuah-ai/.env`. Jika tiada, Warkah melaporkan `belum_dikonfigurasi` (bukan jawapan olok-olok). |
| Warkah & Hermes | DeepSeek terus | Warkah **tidak** melalui Hermes. Laluan naik taraf (Hermes API Server serasi OpenAI di `http://localhost:8642/v1`) didokumenkan dalam `docs/hermes-integration.md`. |
| Format jawapan | Subset kecil | Warkah menyokong **tebal**, *condong*, `kod`, senarai bulet/nombor. Jadual dan tajuk Markdown dipaparkan sebagai teks — prompt meminta model mengelakkannya. |
| Papan pemuka mudah alih | Berfungsi | Diuji pada 390×844: tiada limpahan mendatar, rel menjadi laci. |

## 1a. GERAK — status setiap workflow dan penyekat sebenar

| Workflow | Status | Penyekat (apa yang perlu dibuat) |
|---|---|---|
| GERAK-01 Router | **aktif & diuji** | — |
| GERAK-02 Telegram | tersekat | Cipta kredensial **Telegram API** dalam n8n UI (BotFather token). Instance hanya ada 1 kredensial (DeepSeek). |
| GERAK-03 Taklimat pagi | boleh dibina | Penghantaran bergantung pada GERAK-02 |
| GERAK-04 Amanah & peringatan | boleh dibina | Hanya perlukan data table + polisi perkenan (sudah ada) |
| GERAK-05 Gmail | tersekat | Kredensial **Gmail OAuth2** (Google Cloud project + consent screen) |
| GERAK-06 Google Calendar | tersekat | Kredensial **Google Calendar OAuth2** (skop kalendar) |
| GERAK-07 Kerjaya | terhad | Sumber peluang kerja sah (API/suapan rasmi); penyekat data, bukan kod |
| GERAK-08 Kewangan | tersekat | Penyedia harga berbayar/berkunci |
| GERAK-09 Memori permohonan | boleh dibina | Data table sahaja |
| GERAK-10 Audit penuh | separa | Jadual audit + bacaan sudah ada; perlukan arahan `audit.senarai` |

**Kesan praktikal:** tanpa kredensial Telegram/Gmail/Calendar, TUAH tidak boleh menghantar atau
membaca apa-apa daripada saluran itu. Ia tidak akan memaparkan mesej atau e-mel rekaan — ia
melaporkan modul berkenaan sebagai belum disambung.

## 2. Had keselamatan (baca sebelum mendedahkan kepada rangkaian)

1. **Token sambungan (bukan pengguna berbilang).** API `/api/*` dan skema
   `/openapi.json` memerlukan
   `Authorization: Bearer <token>`. Token datang daripada `TUAH_AUTH_TOKEN`, atau dijana sekali
   dalam `data/sesi.token` (dikunci kepada pengguna OS semasa, diabaikan git). Ini menghalang
   capaian tanpa kebenaran, tetapi ia **satu rahsia kongsi**, bukan akaun pengguna: tiada peranan,
   tiada penyahaktifan individu, dan sesiapa yang memegang token mempunyai akses penuh.
   `start_tuah_lan.bat` **tidak** mencetak token dan **tidak** mengikat `0.0.0.0`.
   Ia mendengar pada IP Tailscale (disulitkan WireGuard) jika dikesan; jika tiada,
   ia kekal pada `127.0.0.1` dan memberitahu bahawa LAN/WiFi tidak dibenarkan tanpa
   TLS. Papar token secara sedar dengan
   `.venv\Scripts\python.exe -m backend.auth --tunjuk`, kemudian masukkan melalui
   gerbang sambungan di pelayar. Jangan dedahkan melalui `0.0.0.0`, terowong atau
   proksi songsang tanpa TLS + pengesahan tambahan.
1a. **WebSocket menggunakan tiket sekali guna melalui subprotokol.** `GET /api/ws-tiket`
   menukar token kepada tiket (<= 60 saat, sekali guna). Klien menghantar tiket dalam
   senarai `Sec-WebSocket-Protocol` sebagai `tuah.tiket.<tiket>`; pelayan memilih
   `tuah.v1` dan menebus tiket itu. Header handshake tidak muncul dalam log akses
   uvicorn, jadi tiket **tidak** direkod. Fallback `?tiket=` masih disokong untuk
   `curl`/ujian, tetapi URL itu **akan** muncul dalam log akses — sebab itu arahan
   mula yang disyorkan (`start_tuah.bat`, `start_tuah_lan.bat`, README) menggunakan
   `--no-access-log`. Token jangka panjang tidak pernah masuk URL.
1b. **Skema OpenAPI dilindungi, ReDoc dimatikan.** `/openapi.json` memerlukan token yang sama
   seperti `/api/*`; `/redoc` tiada langsung. `/api/dokumen` (cangkerang Swagger UI) masih boleh
   dibuka tanpa token tetapi tidak dapat memuatkan skema tanpanya — halaman itu tiada data aplikasi.
   Ini penting kerana pelayan boleh didengar pada IP Tailscale, bukan loopback sahaja.
1c. **Gelung sambung semula WebSocket terhad.** Klien berhenti serta-merta pada 401/403 (tiket)
   dan kod tutup 4401/1008, lalu memaparkan gerbang sambungan; cubaan rangkaian lain dihadkan
   kepada 6 kali sebelum berhenti dengan mesej jelas. Tiada gelung tanpa had.
1d. **Mod demo (`TUAH_AUTH=mati`) mematikan gerbang token — hanya untuk mesin sendiri.**
   Bendera ini wujud untuk kegunaan pembangunan pada mesin yang sama, bukan untuk
   mengurangkan keselamatan secara senyap. Tiga penjaga berkuat kuasa: (i) permintaan
   `/api/*`, `/openapi.json` dan WebSocket hanya diterima daripada klien loopback
   (`127.0.0.0/8`, `::1`) — klien lain ditolak `403` (HTTP) dan `4403` (WebSocket), jadi
   `start_tuah_lan.bat` **tidak** boleh membuka API tanpa pengesahan walaupun `.env`
   menetapkan `mati`; (ii) pelayan **enggan bermula** apabila `VERCEL` diset, kerana
   deploy awam tanpa token bermakna API terbuka kepada dunia; (iii) `start_tuah_lan.bat`
   memaksa `TUAH_AUTH=hidup`. Kesan sampingan yang mesti diingati: **mod demo menjadikan
   TUAH tidak boleh dicapai dari telefon** melalui Tailscale — gerbang token perlu hidup
   untuk itu. Lalai kekal `hidup`, dan pelancar membaca mod daripada
   `python -m backend.auth --mod` supaya `.bat` dan pelayan tidak boleh tidak selaras.
2. **Tiada CSRF protection (header bearer mengurangkan risiko).** Kerana kelayakan dihantar
   sebagai header `Authorization` dan bukan kuki, pelayar tidak menambahnya secara automatik pada
   permintaan rentas asal. Jika sesi kuki ditambah kemudian, CSRF mesti ditangani.
3. **Had kadar terhad kepada dua titik.** TUAH menghadkan kegagalan auth (10/minit/IP,
   kemudian 429 + `Retry-After`) dan panggilan Warkah (12/minit/IP, kos model). Laluan
   baca lain **tiada** had: itu masih tanggungjawab rangkaian (Tailscale/loopback), bukan
   aplikasi. Baldi disimpan dalam memori proses — ia kosong semula selepas restart dan
   tidak dikongsi antara proses/pekerja.
4. **Perkenan ialah kawalan aplikasi, bukan kriptografi.** Ia menghalang kemalangan dan
   menggalakkan semakan, bukan penyerang yang mempunyai akses ke pangkalan data.
4a. **Had input dikuatkuasakan dalam polisi, bukan laluan.** Setiap medan teks
   (`tajuk` 200, `nota` 4000, `isi` 20000 aksara), muatan tindakan (64 KB), badan HTTP
   (256 KB) dan `had` senarai (maksimum 500) ditolak sebelum disimpan. Tetapan hanya
   menerima kunci yang dikenali dengan corak nilai (contoh `waktu_taklimat` `HH:MM`).
   Ini menghalang satu nilai raksasa memutuskan Warkah secara kekal.
4b. **Token mesti kuat, bukan sekadar panjang.** Minimum 32 aksara, >= 12 aksara unik
   dan >= 3 kelas aksara (atau heksadesimal >= 48). Token lemah menghentikan pelayan
   semasa mula (fail-closed).
4c. **CSP ketat + header keselamatan.** `script-src 'self'` dengan hash skrip inline
   pendaftaran service worker; `style-src` masih memerlukan `'unsafe-inline'` kerana
   antara muka menggunakan atribut `style=`. Token masih dalam `localStorage` (had
   klien statik tanpa sesi pelayan): CSP mengurangkan, bukan menghapuskan, risiko XSS.
5. **Data tidak disulitkan di cakera.** SQLite dalam `data/tuah.db` boleh dibaca oleh sesiapa yang
   mempunyai capaian fail. Jangan simpan rahsia, kata laluan atau dokumen sensitif dalam Khazanah.
6. **Audit diarkib, bukan dimusnahkan — tetapi masih tidak kalis-sunting.**
   `audit.kosongkan` (perlu perkenan) memindahkan baris ke jadual `audit_arkib`; tiada
   API yang memadam arkib. Sesiapa yang mempunyai capaian fail ke `data/tuah.db` masih
   boleh menyunting kedua-dua jadual: ini kawalan aplikasi, bukan rantaian hash.
7. **Kunci API dibaca daripada persekitaran proses atau `tuah-ai/.env`**, bukan daripada fail repo.
   `.env` disenaraikan dalam `.gitignore`; jangan tulis kunci ke dalam `docs/`, nota Khazanah atau commit.
8. **Webhook GERAK-01 boleh dicapai dari Internet.** Ia dikawal oleh satu token yang disimpan dalam
   data table n8n dan `.env`. Tiada had kadar dan tiada pengesahan pengguna kedua. Untuk menutupnya:
   `unpublish_workflow` pada workflow, atau putar token. Log audit merekod setiap panggilan, termasuk
   percubaan yang ditolak.

## 3. Had teknikal lain

- **SQLite satu proses.** Cocok untuk satu pengguna; bukan untuk berbilang pengguna serentak.
- **Tiada penghalaan kerja latar.** Tiada baris gilir, tiada cubaan semula untuk panggilan model.
- **Keadaan Nadi** disiarkan dalam memori proses; jika pelayan dimulakan semula, keadaan bermula
  semula sebagai `bersedia` dan pelayar akan menyambung semula secara automatik (backoff).
- **Waktu Malaysia** menggunakan `zoneinfo`; pakej `tzdata` disenaraikan dalam `requirements.txt`
  kerana Windows tiada pangkalan data IANA terbina dalam. Tanpanya, kod jatuh ke UTC+8 tetap.
- **Cuaca** daripada Open-Meteo (percuma, tanpa kunci) di cache 10 minit, termasuk kegagalan.
  Sekiranya rangkaian menyekat, kad cuaca menyatakan sebabnya dan tidak memaparkan angka.
- **Fon** dimuatkan daripada Google Fonts; tanpa Internet, sistem akan menggunakan Georgia/Segoe UI.

## 3a. Kegagalan sementara GERAK

Semasa ujian, beberapa permintaan ke `n8n.demoappchat.com` mengalami tamat masa TLS ~20 s walaupun
n8n memprosesnya (pelaksanaan 18617 berjaya pada waktu yang sama curl melaporkan `HTTP 000`).
Sebabnya di luar kawalan aplikasi (rangkaian/hos n8n).

Langkah yang diambil:

- Arahan baca sahaja (`gerak.ping`, `gerak.senarai_arahan`) diulang **sekali** secara automatik.
- Tamat masa dilaporkan sebagai **504 “tidak dapat disahkan”**, bukan “gagal” — kerana pelaksanaan
  mungkin sudah berlaku. Audit menyimpan hasil `tidak_disahkan` supaya Tuan boleh semak `TUAH_Audit`.
- Naikkan `TUAH_N8N_TIMEOUT` jika hos n8n perlahan.

## 4. Persediaan disyorkan selepas ini

```bash
# 1. Kunci model (jangan commit)
setx TUAH_LLM_API_KEY "..."            # Windows, sesi baharu
# atau jalankan pelayan dengan pemboleh ubah sementara:
TUAH_LLM_API_KEY="..." .venv/Scripts/python.exe -m uvicorn backend.main:app --port 8765

# 2. Suara Melayu
#    Windows Settings → Time & Language → Speech → Add voices → Bahasa Melayu

# 3. Ujian
.venv/Scripts/python.exe -m pytest -q
```

## 5. Kriteria untuk mengaktifkan modul "fasa 2"

Sesuatu modul hanya boleh bertukar daripada "fasa 2" kepada "aktif" apabila:

1. Sumber data sebenar disahkan (API, kelayakan, had kadar, terma penggunaan).
2. Polisi kebenarannya ditulis dalam `backend/policy.py`.
3. Laluan audit ditambah dan diuji.
4. Ada ujian automatik yang membuktikan data yang dipaparkan datang daripada sumber itu.
5. `docs/` dikemas kini — termasuk apa yang modul itu **tidak** lakukan.
