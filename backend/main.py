"""TUAH Intelligence System — pelayan aplikasi.

FastAPI menyajikan API dan kotak hadapan (single-page) TUAH. Semua tindakan
yang mengubah data melalui polisi/pelaksana dalam backend/policy.py.
"""
from __future__ import annotations

import asyncio
import json
import logging
import os
import platform
import re
import time
from contextlib import asynccontextmanager
from datetime import datetime

from fastapi import FastAPI, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from starlette.exceptions import HTTPException as RalatHTTP
from starlette.middleware.base import BaseHTTPMiddleware

from . import auth, briefing, chat, gerak, ibadah, kadar, personality, policy, store
from .config import (
    FRONTEND_DIR,
    IDENTITI_BUDAYA,
    MODUL,
    MOTO,
    NAMA_PRODUK,
    NAMA_SISTEM,
    PALET,
    SLOGAN,
    TUAH_AKRONIM,
    VERSI,
    CORS_ORIGINS,
)
from .state import Keadaan, mesin

MULA = time.time()


@asynccontextmanager
async def _hayat(_app: FastAPI):
    """Sahkan token sambungan semasa mula; JANGAN cetak rahsia secara lalai.

    Token dimuatkan di sini supaya token lemah menghentikan pelayan serta-merta
    (fail-closed), bukan menjadi 401 pada permintaan pertama. Nilainya tidak
    pernah dicetak/dilog melainkan Tuan menetapkan TUAH_CETAK_TOKEN=1 secara
    sedar; laluan fail token (bukan token) dipaparkan supaya Tuan tahu di mana
    ia disimpan.
    """
    garis = "=" * 64
    if auth.terbuka():
        # Mod demo (TUAH_AUTH=mati): gerbang token dimatikan atas permintaan
        # Tuan. Ia HANYA selamat untuk mesin sendiri — Vercel bermakna API itu
        # awam, jadi kami enggan bermula daripada membuka TUAH kepada internet.
        if os.environ.get("VERCEL"):
            raise RuntimeError(
                "TUAH_AUTH=mati tidak dibenarkan pada Vercel: API akan terbuka "
                "kepada sesiapa sahaja. Tetapkan TUAH_AUTH=hidup dan TUAH_AUTH_TOKEN."
            )
        print(garis)
        print("  TUAH AI — MOD DEMO: gerbang token DIMATIKAN")
        print("  Hanya sambungan dari mesin ini (127.0.0.1 / ::1) diterima.")
        print("  Aktifkan semula: TUAH_AUTH=hidup")
        print(garis)
    else:
        # Vercel: setiap contoh fungsi mempunyai sistem fail sendiri, jadi token yang
        # dijana automatik akan berbeza pada setiap contoh dan sesi akan 401 secara
        # rawak. Tolak untuk bermula daripada melahirkan sistem yang tidak boleh
        # digunakan (audit 2026-12-04, P2-10).
        if os.environ.get("VERCEL") and not os.environ.get("TUAH_AUTH_TOKEN", "").strip():
            raise RuntimeError(
                "Vercel memerlukan TUAH_AUTH_TOKEN dalam pemboleh ubah persekitaran. "
                "Tanpanya setiap contoh fungsi menjana token berbeza dan tiada sesi "
                "yang boleh bertahan. Tetapkan: vercel env add TUAH_AUTH_TOKEN production"
            )
        auth.token_semasa()
        print(garis)
        print("  TUAH AI — sambungan disahkan")
        if os.environ.get("TUAH_CETAK_TOKEN") == "1":
            print(f"  Token: {auth.token_semasa()}")
        else:
            print(f"  Token: tidak dicetak (sumber: {auth.sumber()}).")
            print("  Papar bila perlu: .venv\\Scripts\\python.exe -m backend.auth --tunjuk")
        if auth.sumber() == "fail":
            print(f"  Fail token: {auth.laluan_token()}")
        ralat_kunci = auth.sumber_ralat_kunci()
        if ralat_kunci:
            print(f"  AMARAN: {ralat_kunci}")
        print(garis)
    # Retention dijalankan sekali semasa mula: jadual Warkah tidak membesar
    # tanpa had, dan WAL dimampatkan supaya alat luar nampak data terkini.
    try:
        dipadam = store.pangkas_warkah()
        if dipadam:
            print(f"  Warkah lama dipangkas: {dipadam} mesej (had 5000).")
        store.checkpoint("PASSIVE")
    except Exception as exc:  # noqa: BLE001 - penyelenggaraan tidak boleh menghalang mula
        print(f"  AMARAN: penyelenggaraan DB gagal ({type(exc).__name__}).")
    try:
        yield
    finally:
        # Tulis WAL ke fail .db semasa berhenti (bukan pada setiap permintaan).
        try:
            store.checkpoint("TRUNCATE")
        except Exception:  # noqa: BLE001
            pass



#: Swagger dimatikan pada Vercel (permukaan awam tanpa nilai operasi), kekal
#: dihidupkan secara tempatan untuk Tuan menyemak laluan.
_DOKUMEN = None if os.environ.get("VERCEL") else "/api/dokumen"

app = FastAPI(
    title=NAMA_SISTEM,
    version=VERSI,
    docs_url=_DOKUMEN,
    # ReDoc dimatikan: ia laluan awam tambahan tanpa nilai operasi.
    redoc_url=None,
    lifespan=_hayat,
)


class TokenTengah(BaseHTTPMiddleware):
    """Tolak permintaan /api dan skema OpenAPI yang tidak membawa token sah.

    Didaftarkan SEBELUM CORS supaya CORS berada paling luar. Jika tidak,
    respons 401 keluar tanpa header CORS dan pelayar melaporkannya sebagai
    ralat rangkaian — Tuan melihat "pelayan tidak dapat dihubungi" padahal
    masalahnya token, bukan rangkaian.

    Kegagalan auth **diaudit** dan **dihadkan kadarnya**: tanpa itu tiada
    forensik dan tiada halangan untuk tekaan token tanpa had (audit
    2026-12-04, P1-3).
    """

    # Verdict: /api/dokumen SELAMAT dikecualikan kerana ia hanya cangkerang HTML
    # Swagger UI tanpa data aplikasi. Skema OpenAPI (/openapi.json) TIDAK
    # dikecualikan: pelayan ini bukan "loopback sahaja" — start_tuah_lan.bat
    # boleh mendengarnya pada IP Tailscale, jadi skema laluan (peta serangan)
    # mesti memerlukan token juga. /redoc dimatikan sepenuhnya.
    LALUAN_AWAM = ("/api/dokumen", "/api/gerbang")

    async def dispatch(self, request: Request, call_next):
        laluan = request.url.path
        dilindungi = laluan.startswith("/api") or laluan == "/openapi.json"
        if request.method == "OPTIONS" or not dilindungi or laluan in self.LALUAN_AWAM:
            return await call_next(request)
        if auth.terbuka():
            # Mod demo (TUAH_AUTH=mati): tiada token diperlukan, tetapi HANYA
            # dari mesin ini sendiri. Klien jauh ditolak 403 — penjaga ini yang
            # menghalang start_tuah_lan.bat daripada membuka API tanpa
            # pengesahan kepada seluruh rangkaian.
            hos = request.client.host if request.client else None
            if not auth.hos_loopback(hos):
                return JSONResponse(
                    status_code=403,
                    content={
                        "detail": (
                            "Pelayan berjalan dalam mod demo (tiada token) dan hanya "
                            "menerima sambungan dari mesin ini. Tetapkan TUAH_AUTH=hidup "
                            "dan masukkan token untuk akses jauh."
                        ),
                        "jenis": "mod_demo_jauh",
                    },
                )
            return await call_next(request)
        if not auth.sama(auth.dari_header(request.headers.get("authorization"))):
            ip = request.client.host if request and request.client else "tidak_dikenali"
            try:
                store.catat("auth.gagal", f"{ip} {request.method} {laluan}"[:200], "401")
            except Exception:  # noqa: BLE001 - kegagalan DB tidak boleh menukar 401 kepada 500
                pass
            if not kadar.AUTH_GAGAL.ambil(ip):
                return JSONResponse(
                    status_code=429,
                    content={
                        "detail": "Terlalu banyak cubaan pengesahan. Cuba semula sebentar lagi.",
                        "jenis": "had_kadar",
                    },
                    headers={
                        "WWW-Authenticate": 'Bearer realm="TUAH"',
                        "Retry-After": "60",
                    },
                )
            return JSONResponse(
                status_code=401,
                content={"detail": "Token TUAH diperlukan atau tidak sah.", "jenis": "tiada_token"},
                headers={"WWW-Authenticate": 'Bearer realm="TUAH"'},
            )
        return await call_next(request)


class HadBadan(BaseHTTPMiddleware):
    """Tolak badan permintaan yang terlalu besar sebelum ia dihurai.

    Had polisi (``policy.HAD_MUATAN_BAIT`` = 64 KB) mengawal muatan tindakan;
    ini had rangka kerja yang menahan JSON/PDF raksasa daripada sampai ke
    penghurai.
    """

    HAD_BAIT = 256 * 1024

    async def dispatch(self, request: Request, call_next):
        if request.method in ("POST", "PUT", "PATCH"):
            mentah = request.headers.get("content-length")
            if mentah:
                try:
                    panjang = int(mentah)
                except ValueError:
                    return JSONResponse(
                        status_code=400, content={"detail": "Header Content-Length tidak sah."}
                    )
                if panjang > self.HAD_BAIT:
                    return JSONResponse(
                        status_code=413,
                        content={
                            "detail": f"Badan permintaan melebihi {self.HAD_BAIT // 1024} KB.",
                            "jenis": "terlalu_besar",
                        },
                    )
        return await call_next(request)


#: CSP ketat. Hash skrip inline pendaftaran service worker dalam index.html:
#: ``sha256-RTdtYl67fXAgRTvex9mXMkUMcLe/PDCw6gz9SOVj0as=``. Jika skrip itu
#: berubah, hash mesti dikemas kini — ada ujian yang mengesannya.
#:
#: ``connect-src`` sengaja membenarkan http/https/ws: gerbang "Sambungan"
#: menyokong alamat pelayan lain (contoh UI pada Vercel, API pada hos sendiri).
#: Perlindungan utama di sini ialah ``script-src``: tanpa skrip yang boleh
#: berjalan, tiada apa yang boleh mengeksfiltrasi data.
_CSP = (
    "default-src 'self'; "
    "script-src 'self' 'sha256-RTdtYl67fXAgRTvex9mXMkUMcLe/PDCw6gz9SOVj0as='; "
    "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
    "font-src 'self' https://fonts.gstatic.com; "
    "img-src 'self' data:; "
    "connect-src 'self' ws: wss: http: https:; "
    "object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'"
)


class KepalaKeselamatan(BaseHTTPMiddleware):
    """Tambah header keselamatan pada setiap respons.

    ``style-src`` memerlukan ``'unsafe-inline'`` kerana antara muka menggunakan
    atribut ``style=``; ``script-src`` TIDAK membenarkan inline melainkan hash
    tepat di atas, jadi XSS yang menyuntik ``<script>`` tetap disekat.
    """

    _TETAP = {
        "X-Content-Type-Options": "nosniff",
        "Referrer-Policy": "no-referrer",
        "X-Frame-Options": "DENY",
        "Permissions-Policy": "camera=(), geolocation=(self), microphone=(self)",
    }

    async def dispatch(self, request: Request, call_next):
        resp = await call_next(request)
        heads = resp.headers
        for kunci, nilai in self._TETAP.items():
            heads.setdefault(kunci, nilai)
        heads.setdefault("Content-Security-Policy", _CSP)
        return resp


app.add_middleware(HadBadan)
app.add_middleware(KepalaKeselamatan)
app.add_middleware(TokenTengah)

if CORS_ORIGINS:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=CORS_ORIGINS,
        allow_credentials=False,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["Content-Type", "Authorization"],
    )

try:  # psutil pilihan; aplikasi tetap berfungsi tanpanya
    import psutil
except Exception:  # pragma: no cover
    psutil = None


# ------------------------------------------------------------------ model
class TindakanMasuk(BaseModel):
    tindakan: str = Field(min_length=3, max_length=60)
    muatan: dict = Field(default_factory=dict)


class PutusPerkenan(BaseModel):
    keputusan: str = Field(pattern="^(lulus|tolak)$")


class MesejWarkah(BaseModel):
    mesej: str = Field(min_length=1, max_length=4000)


class KeadaanSuara(BaseModel):
    keadaan: str = Field(pattern="^(mendengar|menyampaikan|bersedia)$")


class ArahanGerak(BaseModel):
    command: str = Field(min_length=3, max_length=60)
    params: dict = Field(default_factory=dict)


# --------------------------------------------------------------- utiliti
def _label_modul() -> list[dict]:
    return [
        {"id": i, "nama": n, "inggeris": e, "status": s} for i, n, e, s in MODUL
    ]


#: Medan yang tidak boleh disalin mentah ke jadual audit (nota/isi peribadi).
_MEDAN_SENSITIF = ("nota", "isi")


def _butiran_audit(muatan: dict) -> str:
    """Ringkasan muatan untuk audit: medan sensitif diganti dengan panjangnya."""
    if not isinstance(muatan, dict):
        return str(muatan)[:400]
    ringkas = {
        k: (f"[disunting: {len(str(v))} aksara]" if k in _MEDAN_SENSITIF else v)
        for k, v in muatan.items()
    }
    return json.dumps(ringkas, ensure_ascii=False)[:400]


async def _laksana(tindakan: str, muatan: dict, request: Request | None = None) -> dict:
    tahap = policy.polisi_untuk(tindakan)
    aktor = (request.client.host if request and request.client else "tempatan")

    if tahap == "ditolak":
        store.catat(tindakan, f"ditolak: {aktor}", "ditolak")
        await mesin.set(Keadaan.GANGGUAN, f"Tindakan ditolak: {tindakan}")
        raise HTTPException(status_code=403, detail=f"Tindakan tidak dibenarkan: {tindakan}")

    if tahap == "perlu_perkenan":
        p = store.cipta_perkenan(tindakan, muatan, policy.SEBAB.get(tindakan, "Tindakan ini memerlukan perkenan."))
        store.catat(tindakan, "menunggu perkenan", "perkenan")
        await mesin.set(Keadaan.MENANTI_PERKENAN, tindakan)
        return {"status": "menunggu_perkenan", "perkenan": p, "pesanan": personality.frasa("perkenan")}

    try:
        async with mesin.semasa(Keadaan.MELAKSANAKAN, tindakan):
            hasil = policy.laksanakan(tindakan, muatan)
    except (ValueError, PermissionError) as exc:
        store.catat(tindakan, str(exc), "gagal")
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:  # noqa: BLE001
        store.catat(tindakan, f"{type(exc).__name__}: {exc}", "ralat")
        await mesin.set(Keadaan.GANGGUAN, tindakan)
        raise HTTPException(status_code=500, detail="Kekangan dalaman semasa melaksanakan tindakan.") from exc

    store.catat(tindakan, _butiran_audit(muatan), "ok")
    # Tiada checkpoint di sini: fsync pada setiap permintaan memegang kunci DB dan
    # melebarkan tetingkap pertindihan. WAL dimampatkan semasa mula/berhenti.
    return {"status": "selesai", "hasil": hasil, "pesanan": personality.frasa("amanah_selesai")}


# ------------------------------------------------------------------- API
@app.get("/api/gerbang")
async def gerbang() -> dict:
    """Keadaan gerbang pengesahan — AWAM dan tanpa rahsia.

    Klien memerlukannya SEBELUM ia mempunyai token: jika pelayan berjalan dalam
    mod demo (``TUAH_AUTH=mati``), antara muka terus memulakan sesi tanpa
    meminta token yang tidak diperlukan. Ia tidak mendedahkan apa-apa selain
    mod, versi dan nama sistem.
    """
    return {"auth": auth.mod(), "versi": VERSI, "sistem": NAMA_SISTEM}


@app.get("/api/identiti")
async def identiti() -> dict:
    return {
        "nama_produk": NAMA_PRODUK,
        "nama_sistem": NAMA_SISTEM,
        "identiti_budaya": IDENTITI_BUDAYA,
        "konsep": "Malay Heritage Meets Artificial Intelligence",
        "moto": MOTO,
        "slogan": SLOGAN,
        "akronim": TUAH_AKRONIM,
        "palet": PALET,
        "versi": VERSI,
        "salam": personality.sapaan_mengikut_masa(),
        "panggilan": store.semua_tetapan().get("panggilan", "Tuan"),
        "modul": _label_modul(),
        "frasa_jaga": store.semua_tetapan().get("frasa_jaga", "Hey TUAH"),
    }


@app.get("/api/kesihatan")
async def kesihatan() -> dict:
    return {
        "status": "sihat",
        "versi": VERSI,
        "masa_pelayan": round(time.time() - MULA, 1),
        "masa_myt": personality.masa_sekarang().isoformat(timespec="seconds"),
        "keadaan": mesin.snapshot(),
        "warkah": chat.status(),
    }


@app.get("/api/taklimat")
async def taklimat(cuaca: bool = True) -> dict:
    return briefing.taklimat(dayakan_cuaca=cuaca)


@app.get("/api/tugasan")
async def tugasan() -> list[dict]:
    return store.senarai_tugasan()


@app.get("/api/khazanah")
async def khazanah() -> list[dict]:
    return store.senarai_nota()


@app.get("/api/waktu")
async def waktu() -> list[dict]:
    return store.senarai_acara()


@app.get("/api/perkenan")
async def perkenan(status: str | None = None) -> list[dict]:
    return store.senarai_perkenan(status)


@app.get("/api/audit")
async def audit(had: int = 100) -> list[dict]:
    """Rekod audit terkini. ``had`` dikepung supaya ``?had=-1`` bukan dump penuh."""
    return store.senarai_audit(max(1, min(had, 500)))


@app.get("/api/tetapan")
async def tetapan() -> dict:
    return store.semua_tetapan()


@app.get("/api/statistik")
async def statistik() -> dict:
    return store.kira_statistik()


@app.get("/api/warkah")
async def warkah() -> dict:
    return {"mesej": store.sejarah_warkah(50), "status": chat.status()}


#: Had panggilan Warkah per alamat: setiap panggilan membayar token penyedia.
def _had_kadar_warkah(request: Request) -> None:
    ip = request.client.host if request and request.client else "tidak_dikenali"
    if not kadar.WARKAH.ambil(ip):
        raise HTTPException(
            status_code=429,
            detail={
                "mesej": "Terlalu banyak permintaan Warkah. Cuba semula sebentar lagi.",
                "jenis": "had_kadar",
            },
            headers={"Retry-After": "60"},
        )


@app.post("/api/warkah")
async def hantar_warkah(m: MesejWarkah, request: Request) -> dict:
    _had_kadar_warkah(request)
    try:
        async with mesin.semasa(Keadaan.MENIMBANG, "Warkah"):
            hasil = await asyncio.to_thread(chat.bincang, m.mesej)
    except Exception as exc:  # noqa: BLE001 - jangan biarkan pelayar menunggu tanpa jawapan
        store.catat("warkah.hantar", f"{type(exc).__name__}: {exc}"[:300], "ralat")
        await mesin.set(Keadaan.GANGGUAN, "Warkah")
        raise HTTPException(
            status_code=500,
            detail={
                "mesej": personality.frasa("ralat") + " Warkah gagal diproses pada pelayan.",
                "jenis": type(exc).__name__,
            },
        ) from exc
    store.catat("warkah.hantar", m.mesej[:120], hasil.get("status", "ok"))
    return hasil


def _sse(peristiwa: dict) -> str:
    return f"data: {json.dumps(peristiwa, ensure_ascii=False)}\n\n"


async def _aliran_warkah(mesej: str):
    """Bungkus aliran chat sebagai SSE, dengan denyut untuk proksi yang senyap.

    Denyut penting: rangkaian mudah alih dan proksi memutuskan sambungan yang
    tidak menghantar apa-apa selama 30–60 saat, dan penyedia model kadangkala
    berfikir lama sebelum kepingan pertama.

    Penghasil chat berjalan sebagai tugasan berasingan dan menulis ke baris gilir.
    Jangan `wait_for` pada `__anext__` penjana: membatalkannya menutup penjana,
    jadi denyut pertama akan membunuh aliran. Membatalkan `queue.get()` selamat.
    """
    status_akhir = "ok"
    baris: asyncio.Queue = asyncio.Queue()
    tamat = object()

    async def penghasil() -> None:
        try:
            async for ev in chat.aliran_async(mesej):
                await baris.put(ev)
        except Exception as exc:  # noqa: BLE001 - jangan biarkan pengeluar hilang senyap
            await baris.put({"jenis": "ralat", "kod": 500, "mesej": f"Ralat dalaman ({type(exc).__name__})."})
        finally:
            await baris.put(tamat)

    tugas = asyncio.create_task(penghasil())
    try:
        async with mesin.semasa(Keadaan.MENIMBANG, "Warkah"):
            while True:
                try:
                    ev = await asyncio.wait_for(baris.get(), timeout=15.0)
                except asyncio.TimeoutError:
                    yield ": denyut\n\n"
                    continue
                if ev is tamat:
                    break
                if ev.get("jenis") == "ralat":
                    status_akhir = "ralat"
                yield _sse(ev)
        if status_akhir == "ralat":
            await mesin.set(Keadaan.GANGGUAN, "Warkah")
        yield "data: [DONE]\n\n"
    finally:
        if not tugas.done():
            tugas.cancel()
        # Pelanggan yang memutuskan sambungan tetap meninggalkan jejak audit.
        store.catat("warkah.hantar", mesej[:120], status_akhir)


@app.post("/api/warkah/aliran")
async def warkah_aliran(m: MesejWarkah, request: Request) -> StreamingResponse:
    """Warkah dalam mod aliran (SSE): cebisan dihantar sebaik model menghasilkannya."""
    _had_kadar_warkah(request)
    return StreamingResponse(
        _aliran_warkah(m.mesej),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache, no-transform",
            "X-Accel-Buffering": "no",
            "Connection": "keep-alive",
        },
    )


@app.get("/api/polisi")
async def polisi() -> dict:
    return {
        "tindakan": policy.POLISI,
        "nota": "auto = dilaksanakan sebaik permintaan diterima; perlu_perkenan = menunggu kelulusan Tuan dalam Benteng.",
    }


@app.get("/api/siaga")
async def siaga() -> dict:
    data: dict = {
        "hos": platform.node(),
        "sistem": f"{platform.system()} {platform.release()}",
        "python": platform.python_version(),
        "masa_pelayan_s": round(time.time() - MULA, 1),
        "masa_myt": personality.masa_sekarang().isoformat(timespec="seconds"),
        "psutil": bool(psutil),
    }
    if psutil:
        vm = psutil.virtual_memory()
        disk = psutil.disk_usage("C:\\" if platform.system() == "Windows" else "/")
        data.update(
            {
                "cpu_peratus": psutil.cpu_percent(interval=0.2),
                "ram_peratus": vm.percent,
                "ram_tersedia_gb": round(vm.available / 1024**3, 2),
                "cakera_peratus": disk.percent,
                "cakera_bebas_gb": round(disk.free / 1024**3, 2),
                "proses": len(psutil.pids()),
                "but_dalam_s": int(time.time() - psutil.boot_time()),
            }
        )
    return data


@app.get("/api/keadaan")
async def keadaan() -> dict:
    return mesin.snapshot()


@app.post("/api/tindakan")
async def tindakan(t: TindakanMasuk, request: Request) -> dict:
    return await _laksana(t.tindakan, t.muatan, request)


@app.post("/api/perkenan/{pid}/putus")
async def putus(pid: int, p: PutusPerkenan, request: Request) -> dict:
    rekod = store.ambil_perkenan(pid)
    if not rekod:
        raise HTTPException(status_code=404, detail="Permintaan perkenan tidak dijumpai.")
    if rekod["status"] != "menunggu":
        raise HTTPException(status_code=409, detail=f"Permintaan sudah diputuskan: {rekod['status']}.")

    if p.keputusan == "tolak":
        store.putus_perkenan(pid, "ditolak")
        store.catat(f"perkenan.tolak:{rekod['tindakan']}", f"#{pid}", "ditolak")
        await _segarkan_keadaan_perkenan()
        return {"status": "ditolak", "perkenan": store.ambil_perkenan(pid)}

    try:
        async with mesin.semasa(Keadaan.MELAKSANAKAN, rekod["tindakan"]):
            hasil = policy.laksanakan(rekod["tindakan"], rekod["muatan"])
    except Exception as exc:  # noqa: BLE001
        store.catat(f"perkenan.gagal:{rekod['tindakan']}", str(exc)[:200], "ralat")
        await mesin.set(Keadaan.GANGGUAN, rekod["tindakan"])
        raise HTTPException(status_code=400, detail=f"Pelaksanaan gagal: {exc}") from exc

    store.putus_perkenan(pid, "diluluskan")
    store.catat(f"perkenan.lulus:{rekod['tindakan']}", f"#{pid}", "ok")
    await _segarkan_keadaan_perkenan()
    return {"status": "diluluskan", "hasil": hasil, "perkenan": store.ambil_perkenan(pid)}


async def _segarkan_keadaan_perkenan() -> None:
    baki = store.senarai_perkenan("menunggu")
    if baki:
        await mesin.set(Keadaan.MENANTI_PERKENAN, f"{len(baki)} permintaan menunggu")
    else:
        await mesin.set(Keadaan.BERSEDIA, "")


@app.get("/api/gerak/status")
async def gerak_status(semak: bool = False) -> dict:
    """Status sambungan GERAK. `?semak=1` melakukan denyutan hidup sebenar ke n8n."""
    asas = gerak.status()
    if not semak:
        return {**asas, "semakan": None}
    try:
        hasil = await asyncio.to_thread(gerak.hantar, "gerak.ping", {})
        return {
            **asas,
            "semakan": {
                "ok": bool(hasil.get("ok")),
                "masa": gerak.masa_semak(),
                "hasil": hasil.get("hasil"),
                "kod": hasil.get("kod"),
            },
        }
    except gerak.GerakRalat as exc:
        return {
            **asas,
            "semakan": {"ok": False, "masa": gerak.masa_semak(), "mesej": exc.mesej, "kod": exc.kod},
        }


@app.post("/api/gerak/arahan")
async def gerak_arahan(a: ArahanGerak) -> dict:
    """Hantar satu arahan ke GERAK. Arahan berisiko melalui perkenan Benteng."""
    tahap = gerak.risiko(a.command)
    if tahap == "ditolak":
        store.catat(f"gerak.arahan:{a.command}", "arahan tidak dikenali", "ditolak")
        raise HTTPException(status_code=403, detail=f"Arahan tidak dibenarkan: {a.command}")

    if tahap == "perlu_perkenan":
        p = store.cipta_perkenan(
            "gerak.arahan",
            {"command": a.command, "params": a.params},
            f"Arahan GERAK '{a.command}' boleh mengubah rekod luar atau menghantar mesej.",
        )
        store.catat(f"gerak.arahan:{a.command}", "menunggu perkenan", "perkenan")
        await mesin.set(Keadaan.MENANTI_PERKENAN, f"GERAK: {a.command}")
        return {"status": "menunggu_perkenan", "perkenan": p, "pesanan": personality.frasa("perkenan")}

    async with mesin.semasa(Keadaan.MELAKSANAKAN, f"GERAK: {a.command}"):
        try:
            hasil = await asyncio.to_thread(gerak.hantar, a.command, a.params)
        except gerak.GerakRalat as exc:
            hasil_audit = "tidak_disahkan" if exc.kod == 504 else "gagal"
            store.catat(f"gerak.arahan:{a.command}", exc.butiran or exc.mesej, hasil_audit)
            await mesin.set(Keadaan.GANGGUAN, f"GERAK: {a.command}")
            raise HTTPException(
                status_code=exc.kod or 502,
                detail={"mesej": exc.mesej, "kod": exc.kod, "butiran": exc.butiran},
            ) from exc

    store.catat(f"gerak.arahan:{a.command}", json.dumps(hasil.get("hasil"), ensure_ascii=False)[:400], "ok")
    return {
        "status": "selesai" if hasil.get("ok") else "gagal",
        "hasil": hasil,
        "pesanan": gerak.ringkas_untuk_tuan(hasil),
    }


@app.post("/api/suara/keadaan")
async def suara_keadaan(k: KeadaanSuara) -> dict:
    """Keadaan suara sebenar daripada pelayar (mikrofon/sintesis aktif)."""
    await mesin.set(Keadaan(k.keadaan), "antara muka suara")
    return mesin.snapshot()


@app.get("/favicon.ico")
async def favicon() -> FileResponse:
    return FileResponse(FRONTEND_DIR / "assets" / "favicon.svg", media_type="image/svg+xml")


@app.get("/api/ws-tiket")
async def ws_tiket() -> dict:
    """Tukar token sambungan (header) kepada tiket WebSocket sekali guna.

    Tiket hanya hidup <= 60 saat dan hanya boleh ditebus sekali, jadi ia tidak
    boleh menggantikan token jangka panjang walaupun ia muncul dalam URL/log.
    """
    return auth.cipta_tiket()


# ----------------------------------------------------------------- Ibadah
# Integrasi luar (solat.my, AlAdhan, OpenDua) semuanya dalam backend/ibadah.py.
# Laluan di sini hanya memetakan ralat penyedia kepada JSON yang konsisten.
async def _ibadah(panggilan, *args, **kwargs) -> dict:
    try:
        return await panggilan(*args, **kwargs)
    except ibadah.RalatIbadah as exc:
        raise HTTPException(status_code=exc.kod, detail=exc.ke_dict()) from exc


@app.get("/api/ibadah/lokasi")
async def ibadah_lokasi() -> dict:
    """Senarai zon waktu solat Malaysia (dikumpul mengikut negeri)."""
    return await _ibadah(ibadah.lokasi)


@app.get("/api/ibadah/waktu-solat")
async def ibadah_waktu_solat(
    latitude: float | None = None,
    longitude: float | None = None,
    zon: str | None = None,
    segarkan: bool = False,
) -> dict:
    """Waktu solat hari ini daripada JAKIM melalui solat.my.

    Sama ada `latitude`+`longitude` (zon dikesan automatik) atau `zon` manual.
    """
    if segarkan:
        ibadah.kosongkan_cache()
    return await _ibadah(ibadah.waktu_solat, latitude, longitude, zon)


@app.get("/api/ibadah/waktu-solat/bulanan")
async def ibadah_waktu_bulanan(zon: str, bulan: int | None = None, segarkan: bool = False) -> dict:
    """Jadual sebulan bagi satu zon (tahun semasa sahaja, had solat.my)."""
    if segarkan:
        ibadah.kosongkan_cache()
    return await _ibadah(ibadah.jadual_bulanan, zon, bulan)


@app.get("/api/ibadah/kiblat")
async def ibadah_kiblat(latitude: float | None = None, longitude: float | None = None) -> dict:
    """Bearing kiblat (darjah dari Utara benar) daripada AlAdhan."""
    return await _ibadah(ibadah.kiblat, latitude, longitude)


@app.get("/api/ibadah/doa/koleksi")
async def ibadah_doa_koleksi() -> dict:
    return await _ibadah(ibadah.doa_koleksi)


@app.get("/api/ibadah/doa/kategori/{koleksi}")
async def ibadah_doa_kategori(koleksi: str) -> dict:
    return await _ibadah(ibadah.doa_kategori, koleksi)


@app.get("/api/ibadah/doa/kategori/{koleksi}/{kategori}")
async def ibadah_doa_entri_kategori(koleksi: str, kategori: str, mula: int = 0, had: int = 12) -> dict:
    return await _ibadah(ibadah.doa_entri_kategori, koleksi, kategori, mula, had)


@app.get("/api/ibadah/doa/entri/{entri}")
async def ibadah_doa_entri(entri: str) -> dict:
    return await _ibadah(ibadah.doa_entri, entri)


@app.get("/api/ibadah/doa/carian")
async def ibadah_doa_carian(q: str, had: int = 10) -> dict:
    return await _ibadah(ibadah.doa_carian, q, had)


@app.get("/api/ibadah/doa/tag")
async def ibadah_doa_tag() -> dict:
    return await _ibadah(ibadah.doa_tag)


# ------------------------------------------------------------- WebSocket
#: Subprotokol tetap yang dipilih pelayan. Klien menghantar tiket sebagai
#: ``tuah.tiket.<tiket>`` dalam senarai ``Sec-WebSocket-Protocol`` dan pelayan
#: memilih ``tuah.v1``. Header handshake tidak masuk log akses uvicorn, jadi
#: tiket tidak lagi muncul dalam log (berbeza dengan ``?tiket=``).
SUBPROTOKOL_WS = "tuah.v1"
AWALAN_TIKET_WS = "tuah.tiket."

#: Aksara sah nilai subprotokol (token RFC 7230). Nilai pelik ditolak sebelum
#: ia boleh masuk header respons.
_AKSARA_PROTOKOL = frozenset(
    "!#$%&'*+-.^_`|~0123456789"
    "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"
)


class _SuntingTiketLog(logging.Filter):
    """Ganti nilai ``?tiket=`` dengan ``<disunting>`` dalam baris log uvicorn.

    Uvicorn merekod baris ``"WebSocket /ws/keadaan?tiket=..." [accepted]``
    melalui logger ``uvicorn.error`` (bukan ``uvicorn.access``), jadi
    ``--no-access-log`` sahaja TIDAK memadai untuk fallback query. Penapis ini
    menjadikan fallback selamat juga, tanpa menyembunyikan baris log lain.
    """

    _corak = re.compile(r"([?&]tiket=)[^&\s\"]+")

    def filter(self, record: logging.LogRecord) -> bool:  # noqa: A003 - API logging
        try:
            mesej = record.getMessage()
        except Exception:  # noqa: BLE001 - log tidak boleh menggagalkan permintaan
            return True
        if "tiket=" not in mesej:
            return True
        if "<disunting>" in mesej:
            return True
        record.msg = self._corak.sub(r"\1<disunting>", mesej)
        record.args = ()
        return True


def _pasang_penapis_log() -> None:
    """Pasang penapis sekali sahaja pada logger akses/ralat uvicorn."""
    for nama in ("uvicorn.access", "uvicorn.error"):
        logger = logging.getLogger(nama)
        if not any(isinstance(f, _SuntingTiketLog) for f in logger.filters):
            logger.addFilter(_SuntingTiketLog())


_pasang_penapis_log()


def _protokol_sah(nilai: str) -> bool:
    return bool(nilai) and len(nilai) <= 128 and all(a in _AKSARA_PROTOKOL for a in nilai)


def _tiket_daripada_subprotokol(protokol: list[str]) -> str:
    """Ambil tiket daripada ``tuah.tiket.<tiket>`` dalam senarai subprotokol."""
    for nilai in protokol:
        if nilai.startswith(AWALAN_TIKET_WS) and _protokol_sah(nilai):
            return nilai[len(AWALAN_TIKET_WS):]
    return ""


def _subprotokol_balas(protokol: list[str]) -> str | None:
    """Pilih SATU subprotokol yang ditawarkan klien untuk diecho semula.

    Pelayar menggagalkan sambungan (1006) jika pelayan tidak memilih mana-mana
    subprotokol yang ditawarkan. Jadi echo WAJIB berlaku pada laluan terima
    DAN laluan tolak — jika tidak, kod 4401 tidak sampai ke pelayar.
    """
    sah = [p for p in protokol if _protokol_sah(p)]
    if SUBPROTOKOL_WS in sah:
        return SUBPROTOKOL_WS
    return sah[0] if sah else None


@app.websocket("/ws/keadaan")
async def ws_keadaan(ws: WebSocket) -> None:
    # Token jangka panjang TIDAK dibenarkan dalam URL: URL tersimpan dalam log
    # akses, sejarah pelayar dan proksi. Klien menukar token (header Authorization
    # pada /api/ws-tiket) kepada tiket sekali guna, kemudian membuka
    # /ws/keadaan dengan subprotokol ``tuah.tiket.<tiket>`` (jalur utama) atau
    # ``?tiket=<tiket>`` (fallback curl/ujian). Tiket luput <= 60 saat dan
    # hangus selepas satu cubaan.
    protokol = list(ws.scope.get("subprotocols") or [])
    balas = _subprotokol_balas(protokol)
    tiket = _tiket_daripada_subprotokol(protokol) or ws.query_params.get("tiket")
    if auth.terbuka():
        # Mod demo: tiada tiket diperlukan, tetapi hanya dari mesin ini sendiri.
        # Sama seperti TokenTengah — tanpanya /ws/keadaan akan terbuka kepada
        # seluruh rangkaian apabila start_tuah_lan.bat digunakan.
        hos = ws.client.host if ws.client else None
        if not auth.hos_loopback(hos):
            await ws.accept(subprotocol=balas)
            await ws.close(code=4403, reason="mod demo: hanya mesin ini")
            return
    elif not auth.guna_tiket(tiket):
        # PENTING: accept() DAHULU, baru close(4401). Uvicorn menukar close()
        # sebelum accept() menjadi penolakan handshake HTTP 403; pelayar
        # kemudian melaporkan 1006, bukan 4401, dan cabang 4401 di app.js
        # menjadi kod mati (audit JEBAT a326792, syarat S1).
        await ws.accept(subprotocol=balas)
        await ws.close(code=4401, reason="tiket tidak sah atau sudah luput")
        return
    await ws.accept(subprotocol=balas)
    q = mesin.langgan()
    await ws.send_text(json.dumps({"jenis": "keadaan", **mesin.snapshot()}, ensure_ascii=False))
    try:
        while True:
            cuba = asyncio.create_task(q.get())
            terima = asyncio.create_task(ws.receive_text())
            await asyncio.wait({cuba, terima}, timeout=20, return_when=asyncio.FIRST_COMPLETED)
            if cuba.done():
                await ws.send_text(json.dumps(cuba.result(), ensure_ascii=False))
            else:
                cuba.cancel()
            if terima.done():
                teks = terima.result()
                try:
                    mesej = json.loads(teks)
                except json.JSONDecodeError:
                    mesej = {}
                if mesej.get("jenis") == "ping":
                    await ws.send_text(json.dumps({"jenis": "pong", "masa": time.time()}))
            else:
                terima.cancel()
                await ws.send_text(json.dumps({"jenis": "denyut", **mesin.snapshot()}, ensure_ascii=False))
    except (WebSocketDisconnect, asyncio.CancelledError, RuntimeError):
        pass
    finally:
        mesin.berhenti_langgan(q)


@app.middleware("http")
async def aset_tanpa_cache(request: Request, call_next):
    """Halang Chrome menyimpan CSS/JS lama secara heuristik.

    Tanpa ini, perubahan antara muka tidak kelihatan selepas pelayan dimulakan semula
    (Chrome menganggap fail statik boleh di-cache walaupun tiada Cache-Control).
    """
    resp = await call_next(request)
    laluan = request.url.path
    if laluan == "/" or laluan.startswith(("/css/", "/js/", "/assets/")):
        resp.headers["Cache-Control"] = "no-cache, must-revalidate"
    return resp


@app.exception_handler(RalatHTTP)
async def ralat_http(request: Request, exc: RalatHTTP) -> JSONResponse | FileResponse:
    """404 API kekal JSON; 404 bukan-API memulangkan kotak hadapan (SPA).

    Penting: pengendali ini mesti menerima ``HTTPException``, bukan kod 404
    semata-mata. Pengendali berkunci-kod menelan 404 yang sengaja dilempar oleh
    API (contoh: zon waktu solat tidak sah) lalu menukarnya menjadi "laluan
    tidak dijumpai" — mesej penyedia yang berguna hilang.
    """
    if exc.status_code == 404 and not request.url.path.startswith("/api"):
        return FileResponse(FRONTEND_DIR / "index.html")
    return JSONResponse(
        {"detail": exc.detail},
        status_code=exc.status_code,
        headers=getattr(exc, "headers", None),
    )


# ------------------------------------------------------------ kotak hadapan
app.mount("/", StaticFiles(directory=FRONTEND_DIR, html=True), name="kotak-hadapan")
