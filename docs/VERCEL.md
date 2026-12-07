# Menyambung TUAH AI ke Vercel

Dokumen ini menerangkan cara menghos TUAH AI pada Vercel Functions. Aplikasi
tempatan **tidak berubah**: `uvicorn backend.main:app` masih berjalan seperti
biasa. Vercel hanya memuatkan `app.py` di akar projek, yang menyambung semula
`backend.main:app`.

## Fail yang ditambah khas untuk Vercel

| Fail | Tujuan |
| --- | --- |
| `app.py` | Titik masuk yang dicari Vercel; mengeksport `app`. |
| `vercel.json` | Rantau `sin1` (Singapura), `maxDuration` 300s, senarai fail untuk dibuang daripada bundel. |
| `.vercelignore` | Menghalang `.venv/`, `data/`, `docs/`, `backups/`, `.env` daripada dihantar. |
| `.python-version` | Mengunci Python 3.12 (lalai Vercel, disokong penuh). |
| `backend/config.py` | `DATA_DIR` berpindah ke `/tmp/tuah` apabila `VERCEL` ditetapkan, kerana sistem fail fungsi baca-sahaja. |
| `frontend/js/app.js` | Tinjauan berkala `/api/keadaan` apabila WebSocket tidak tersedia. |

## Pemboleh ubah persekitaran (Vercel → Project → Settings → Environment Variables)

| Nama | Wajib | Nota |
| --- | --- | --- |
| `TUAH_AUTH_TOKEN` | Ya | >= 32 aksara dengan campuran huruf besar/kecil + digit. Tanpanya pelayan gagal bermula (fail-closed). Jana: `python -c "import secrets;print(secrets.token_urlsafe(32))"` |
| `TUAH_LLM_API_KEY` | Ya untuk Warkah | Kunci DeepSeek. Jangan masukkan ke dalam repo. |
| `TUAH_LLM_BASE_URL` | Tidak | Lalai `https://api.deepseek.com/v1`. |
| `TUAH_LLM_MODEL` | Tidak | Lalai `deepseek-chat`. |
| `TUAH_CORS_ORIGINS` | Tidak | Kosongkan; kotak hadapan dihidang dari asal yang sama. |
| `TUAH_N8N_*` | Tidak | Hanya jika GERAK (n8n) digunakan. |

Selepas deploy, buka `https://<projek>.vercel.app/?token=<TUAH_AUTH_TOKEN>` sekali.
Token disimpan dalam `localStorage` peranti itu dan dibuang daripada bar alamat.

## Had Vercel yang perlu difahami

1. **Sistem fail baca-sahaja kecuali `/tmp`.** SQLite berjalan, tetapi fail
   `tuah.db` berada dalam `/tmp` sesuatu contoh fungsi: data **hilang** apabila
   contoh itu dimatikan (`/tmp` juga tidak dikongsi antara contoh serentak).
   Untuk data kekal, `backend/store.py` perlu dialihkan ke pangkalan data
   rangkaian (Turso/libSQL atau Postgres).
2. **Tiada WebSocket.** `/ws/keadaan` tidak akan berfungsi; antara muka beralih
   ke tinjauan 5 saat secara automatik.
3. **Had masa 300 saat** (Hobby) untuk setiap permintaan. Aliran Warkah (SSE)
   disokong, jadi jawapan panjang masih mengalir.
4. **Bundel fungsi 500 MB** untuk Python. `excludeFiles` dalam `vercel.json`
   membuang `.venv/`, `docs/`, `presentation/` dan fail ujian.

## Langkah deploy

### 1. Satukan cawangan deploy ke `main`

`main` semasa **tidak boleh bermula**: `backend/main.py` mengimport `auth` dan
`CORS_ORIGINS` yang hanya wujud dalam cawangan `fix/auth-recovery`.

```bash
cd ~/tuah-ai
git merge --no-ff deploy/vercel   # sudah termasuk fix/auth-recovery
git push origin main
```

### 2. Kaedah A — Vercel CLI

```bash
npm i -g vercel
vercel login
cd ~/tuah-ai
vercel link          # pilih akaun, cipta projek baharu
vercel env add TUAH_AUTH_TOKEN production
vercel env add TUAH_LLM_API_KEY production
vercel --prod
```

### 3. Kaedah B — Papan pemuka Vercel

1. vercel.com → **Add New → Project** → import `ArepAmirul/TUAH-AI`.
2. Framework Preset: **Other** (Vercel mengesan FastAPI daripada `requirements.txt`).
3. Tambah pemboleh ubah persekitaran di atas.
4. **Deploy**.

### 4. Sahkan

```bash
curl -s -H "Authorization: Bearer $TUAH_AUTH_TOKEN" https://<projek>.vercel.app/api/kesihatan
curl -s -o /dev/null -w "%{http_code}\n" https://<projek>.vercel.app/            # 200
curl -s -o /dev/null -w "%{http_code}\n" https://<projek>.vercel.app/api/kesihatan # 401 tanpa token
```

## Nota keselamatan

* Token menghalang orang awam menggunakan API, tetapi sesiapa yang mempunyai
  token boleh membaca semua nota, tugasan dan sejarah Warkah. Jangan kongsikan
  token, dan jangan simpan data peribadi dalam TUAH awan jika tidak perlu.
* `TUAH_LLM_API_KEY` dihoskan sebagai rahsia Vercel; jangan pernah menulisnya
  dalam `frontend/` atau dalam commit.
