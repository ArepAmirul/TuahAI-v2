"""Pengesahan TUAH — token sambungan jangka panjang dan tiket WebSocket sekali guna.

Prinsip modul ini:

* **Fail-closed.** Token yang lemah (kurang 32 aksara, kurang 12 aksara unik,
  atau tiada campuran kelas aksara) membaling ``RuntimeError`` semasa pelayan
  bermula, bukan 401 kemudian. Pelayan tidak boleh hidup dengan token yang
  boleh diteka.
* **Rahsia tidak dicetak.** Tiada fungsi di sini mencetak atau menulis token ke
  log/audit. Hanya pemanggil yang memilih (``TUAH_CETAK_TOKEN=1``) boleh
  memaparkannya.
* **Token tahan restart.** Sumber: ``TUAH_AUTH_TOKEN`` -> ``data/sesi.token`` ->
  dijana sekali dan ditulis secara atomik. Fail itu dikunci kepada pengguna
  semasa (warisan ACL dimatikan pada Windows).
* **WebSocket tidak membawa token jangka panjang dalam URL.** Klien menukar
  tokennya kepada tiket sekali guna berumur <= 60 saat melalui
  ``GET /api/ws-tiket``. Tiket dalam URL hanya bernilai satu sambungan dan
  luput hampir serta-merta, jadi ia tidak boleh dipakai semula atau dikongsi.
"""
from __future__ import annotations

import hmac
import os
import re
import secrets
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

from . import config

#: Panjang minimum token yang diterima. Di bawah ini = konfigurasi rosak.
#: 32 aksara base64url ≈ 192 bit entropi; 24 aksara membenarkan token yang
#: boleh diteka (audit 2026-12-04, P1-4).
PANJANG_MIN_TOKEN = 32

#: Bilangan aksara unik minimum — menolak "aaaa…" dan token berulang.
MIN_AKSARA_UNIK = 12

#: Heksadesimal panjang (contoh: keluaran `openssl rand -hex 32`) diterima
#: walaupun ia hanya mengandungi dua kelas aksara.
_HEKS_PANJANG = re.compile(r"^[0-9a-fA-F]{48,}$")

#: Tiket WebSocket: lalai 30 saat, tidak pernah melebihi 60 saat.
TTL_TIKET_LALAI = 30.0
TTL_TIKET_MAKS = 60.0

_kunci = threading.Lock()
_token: str | None = None
_sumber: str = ""
_ralat_kunci: str = ""
_tiket: dict[str, float] = {}


# --------------------------------------------------------------------- mod
#: Mod pengesahan lalai: gerbang token hidup.
MOD_LALAI = "hidup"

#: Nilai yang bermaksud "matikan gerbang" (mod demo). Sengaja menerima beberapa
#: ejaan supaya tersilap menulis ``TUAH_AUTH=off`` tidak menghasilkan gerbang
#: yang hidup tanpa disedari.
_MATI = frozenset({"mati", "off", "0", "false", "tidak", "no"})


def mod() -> str:
    """Mod pengesahan aktif: ``"hidup"`` (lalai) atau ``"mati"``.

    Dibaca daripada persekitaran pada setiap panggilan — bukan di-cache — supaya
    ujian dan pelancar boleh menukarnya tanpa memulakan semula proses.
    """
    nilai = (os.environ.get("TUAH_AUTH") or MOD_LALAI).strip().lower()
    return "mati" if nilai in _MATI else "hidup"


def terbuka() -> bool:
    """True apabila gerbang token dimatikan (mod demo).

    Mod ini BUKAN pengesahan: ia hanya selamat untuk mesin sendiri. Lihat
    ``hos_loopback`` dan penjaga dalam ``main.TokenTengah`` serta
    ``main.ws_keadaan``.
    """
    return mod() == "mati"


def hos_loopback(hos: str | None) -> bool:
    """Adakah hos klien datang daripada mesin ini sendiri?

    Penjaga mod demo: tanpa token, API hanya boleh dicapai dari ``127.0.0.0/8``
    atau ``::1``. Ini yang menghalang ``start_tuah_lan.bat`` daripada membuka
    API tanpa pengesahan kepada seluruh rangkaian Tailscale.

    ``testclient`` ialah sentinel yang digunakan oleh
    ``starlette.testclient.TestClient``; ia diterima supaya suite ujian boleh
    menguji mod demo tanpa rangkaian sebenar. Ia tidak boleh muncul dalam
    permintaan HTTP sebenar — hos itu bukan alamat IP yang sah.
    """
    h = (hos or "").strip().lower()
    if not h:
        return False
    if h in {"localhost", "::1", "testclient"}:
        return True
    if h.startswith("::ffff:"):
        h = h[len("::ffff:") :]
    bahagian = h.split(".")
    if len(bahagian) != 4 or bahagian[0] != "127":
        return False
    return all(b.isdigit() and 0 <= int(b) <= 255 for b in bahagian)


# ------------------------------------------------------------------ token
def jana_token() -> str:
    """Jana token sambungan baharu (32 bait entropi, ~43 aksara base64url)."""
    return secrets.token_urlsafe(32)


def _kelas_aksara(nilai: str) -> int:
    """Bilangan kelas aksara yang hadir: huruf kecil, besar, digit, simbol."""
    return sum(
        (
            any(c.islower() for c in nilai),
            any(c.isupper() for c in nilai),
            any(c.isdigit() for c in nilai),
            any(not c.isalnum() for c in nilai),
        )
    )


def sahkan_token(nilai: str | None) -> str:
    """Kembalikan token yang sah atau baling ``RuntimeError`` (fail-closed).

    Token lemah dianggap konfigurasi rosak, bukan permintaan tidak dibenarkan:
    pelayan mesti berhenti, bukan terus hidup dengan pintu yang mudah diteka.

    Tiga syarat, bukan satu: panjang (>= 32), kepelbagaian aksara (>= 12 unik)
    dan campuran kelas aksara (>= 3, atau heksadesimal panjang). Semakan
    panjang sahaja menerima ``"a" * 24`` sebagai "selamat" (audit 2026-12-04).
    """
    token = (nilai or "").strip()
    if not token:
        raise RuntimeError(
            "Token TUAH tiada. Tetapkan TUAH_AUTH_TOKEN (>= 32 aksara) atau "
            "biarkan TUAH menjana data/sesi.token."
        )
    if len(token) < PANJANG_MIN_TOKEN:
        raise RuntimeError(
            f"Token TUAH terlalu pendek ({len(token)} aksara). Minimum "
            f"{PANJANG_MIN_TOKEN} aksara. Pelayan tidak akan bermula dengan "
            "token yang boleh diteka."
        )
    if len(set(token)) < MIN_AKSARA_UNIK:
        raise RuntimeError(
            f"Token TUAH hanya mempunyai {len(set(token))} aksara unik "
            f"(minimum {MIN_AKSARA_UNIK}) — terlalu mudah diteka. "
            'Jana yang baharu: python -c "import secrets;print(secrets.token_urlsafe(32))"'
        )
    if _kelas_aksara(token) < 3 and not _HEKS_PANJANG.match(token):
        raise RuntimeError(
            "Token TUAH mesti mengandungi sekurang-kurangnya tiga kelas aksara "
            "(huruf kecil, huruf besar, digit, simbol) atau heksadesimal >= 48 "
            'aksara. Jana: python -c "import secrets;print(secrets.token_urlsafe(32))"'
        )
    return token


def sama(diberi: str | None, dijangka: str | None = None) -> bool:
    """Bandingkan token secara pemalar-masa terhadap token semasa.

    ``dijangka`` membolehkan ujian membandingkan dua nilai tanpa menyentuh
    keadaan global. Nilai kosong sentiasa palsu.
    """
    calon = (diberi or "").strip()
    if not calon:
        return False
    rujukan = dijangka if dijangka is not None else token_semasa()
    if not rujukan:
        return False
    return hmac.compare_digest(calon.encode("utf-8"), rujukan.encode("utf-8"))


def dari_header(nilai: str | None) -> str:
    """Ekstrak token daripada header ``Authorization: Bearer <token>``.

    Skema lain (Basic, Token, tiada skema) ditolak dengan memulangkan string
    kosong — pemanggil tidak perlu meneka.
    """
    if not nilai:
        return ""
    bahagian = nilai.strip().split(None, 1)
    if len(bahagian) != 2 or bahagian[0].lower() != "bearer":
        return ""
    return bahagian[1].strip()


# --------------------------------------------------------------- simpanan
def laluan_token() -> Path:
    """Laluan fail token yang tahan restart (``data/sesi.token``)."""
    return Path(config.DATA_DIR) / "sesi.token"


def token_semasa() -> str:
    """Token sambungan aktif, dimuatkan malas dan disimpan dalam proses."""
    global _token
    if _token is not None:
        return _token
    with _kunci:
        if _token is None:
            _token = _muat_token()
        return _token


def sumber() -> str:
    """Dari mana token berasal: ``persekitaran``, ``fail`` atau ``dijana``."""
    if not _sumber and _token is None:
        token_semasa()
    return _sumber


def sumber_ralat_kunci() -> str:
    """Mesej kegagalan mengunci ACL fail token (kosong jika berjaya)."""
    return _ralat_kunci


def _muat_token() -> str:
    global _sumber, _ralat_kunci
    persekitaran = os.environ.get("TUAH_AUTH_TOKEN", "").strip()
    if persekitaran:
        _sumber = "persekitaran"
        return sahkan_token(persekitaran)

    laluan = laluan_token()
    if laluan.exists():
        teks = laluan.read_text(encoding="utf-8").strip()
        if not teks:
            raise RuntimeError(
                f"Fail token {laluan} kosong. Padam fail itu supaya TUAH "
                "menjana token baharu, atau tetapkan TUAH_AUTH_TOKEN."
            )
        _sumber = "fail"
        # Fail sedia ada mungkin dicipta versi lama, disalin, atau dipulihkan
        # daripada backup tanpa ACL. Kunci semula pada setiap mula — bukan
        # hanya semasa penciptaan — supaya token tidak kekal boleh dibaca
        # pengguna lain selepas restart (audit JEBAT a326792, syarat S3).
        _ralat_kunci = _kunci_fail(laluan)
        return sahkan_token(teks)

    token = jana_token()
    _tulis_token(token, laluan)
    _sumber = "dijana"
    return token


def _tulis_token(token: str, laluan: Path) -> None:
    """Tulis token secara atomik, kemudian kunci fail kepada pengguna semasa.

    Fail sementara dicipta dalam direktori yang sama supaya ``os.replace``
    atomik pada satu volum; pembaca tidak pernah melihat fail separuh tulis.
    """
    global _ralat_kunci
    laluan.parent.mkdir(parents=True, exist_ok=True)
    fd, sementara = tempfile.mkstemp(prefix=".sesi-", suffix=".tmp", dir=str(laluan.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
            f.write(token + "\n")
            f.flush()
            os.fsync(f.fileno())
        os.replace(sementara, laluan)
    except BaseException:
        try:
            os.unlink(sementara)
        except OSError:
            pass
        raise
    _ralat_kunci = _kunci_fail(laluan)


def _kunci_fail(laluan: Path) -> str:
    """Hadkan fail token kepada pengguna semasa. Pulangkan mesej ralat (jika ada).

    Windows: DACL diganti sepenuhnya, bukan sekadar dikemas kini.

    * ``/inheritance:r`` sahaja TIDAK membuang ACE eksplisit — fail yang pernah
      dikongsi (salinan, backup, versi lama) akan kekal boleh dibaca pengguna
      lain walaupun selepas dikunci semula (audit JEBAT B1).
    * ``/reset`` memulihkan DACL daripada warisan induk, iaitu membuang SEMUA
      ACE eksplisit termasuk ``Everyone``. Ia tidak boleh dicampur dengan
      pilihan lain dalam satu panggilan ``icacls`` (kod 87), jadi dua langkah
      berasingan diperlukan.
    * DACL kemudian disahkan: tepat satu ACE, milik pemilik, tanpa warisan.
      Kod pulangan ``icacls`` sahaja tidak cukup untuk membuktikan penggantian.

    POSIX: mod 0600. Token tidak pernah dimasukkan ke dalam arahan.
    """
    try:
        if os.name == "nt":
            pengguna = os.environ.get("USERNAME") or os.environ.get("USER") or ""
            if not pengguna:
                return "USERNAME tidak diketahui; ACL token tidak dikunci."
            # Langkah 1: buang semua ACE eksplisit asing dengan memulihkan DACL
            # warisan induk. Jika ini gagal, langkah 2 masih dijalankan supaya
            # fail sekurang-kurangnya tidak boleh dibaca pengguna lain secara
            # meluas, dan kegagalan dilaporkan melalui mesej ralat.
            hasil = subprocess.run(
                ["icacls", str(laluan), "/reset"],
                capture_output=True,
                text=True,
                timeout=15,
                check=False,
            )
            ralat = "" if hasil.returncode == 0 else f"icacls /reset gagal (kod {hasil.returncode}). "
            # Langkah 2: matikan warisan dan beri akses penuh kepada pemilik sahaja.
            hasil = subprocess.run(
                ["icacls", str(laluan), "/inheritance:r", "/grant:r", f"{pengguna}:F"],
                capture_output=True,
                text=True,
                timeout=15,
                check=False,
            )
            if hasil.returncode != 0:
                return ralat + f"icacls gagal (kod {hasil.returncode})."
            # Langkah 3: sahkan hasilnya, jangan percaya kod pulangan sahaja.
            return ralat + _sahkan_dacl_tunggal(laluan, pengguna)
        laluan.chmod(0o600)
        return ""
    except Exception as exc:  # noqa: BLE001 - kegagalan ACL tidak boleh mendedahkan token
        return f"ACL token gagal: {type(exc).__name__}."


def _sahkan_dacl_tunggal(laluan: Path, pengguna: str) -> str:
    """Sahkan DACL fail mengandungi tepat satu ACE milik ``pengguna``.

    ``icacls`` mencetak satu baris bagi setiap ACE (baris pertama turut
    memuatkan laluan fail). Penanda ``(I)`` bermakna ACL masih diwarisi, dan
    lebih daripada satu baris bermakna ada prinsipal asing yang tinggal.
    Pulangkan mesej ralat, atau string kosong jika DACL betul.
    """
    hasil = subprocess.run(
        ["icacls", str(laluan)], capture_output=True, text=True, timeout=15, check=False
    )
    if hasil.returncode != 0:
        return f"Pengesahan ACL gagal (kod {hasil.returncode})."
    baris_ace = [baris for baris in hasil.stdout.splitlines() if ":(" in baris]
    if len(baris_ace) != 1:
        return f"ACL token mengandungi {len(baris_ace)} ACE (sepatutnya 1)."
    ace = baris_ace[0].lower()
    if "(i)" in ace:
        return "ACL token masih mewarisi kebenaran induk."
    nama = pengguna.lower()
    # icacls memaparkan prinsipal sebagai DOMAIN\pengguna:(...); terima juga
    # bentuk tanpa domain supaya pengesahan tidak bergantung pada format.
    if f"\\{nama}:(" not in ace and f" {nama}:(" not in ace:
        return "ACL token tidak eksklusif kepada pengguna semasa."
    return ""


# ---------------------------------------------------------------- tiket WS
def _sekarang() -> float:
    """Jam monotonik (boleh diganti dalam ujian untuk ujian luput)."""
    return time.monotonic()


def _ttl(ttl: float | None) -> float:
    if ttl is None:
        mentah = os.environ.get("TUAH_TIKET_TTL", "")
        try:
            ttl = float(mentah) if mentah.strip() else TTL_TIKET_LALAI
        except ValueError:
            ttl = TTL_TIKET_LALAI
    ttl = float(ttl)
    if ttl <= 0:
        ttl = TTL_TIKET_LALAI
    return min(ttl, TTL_TIKET_MAKS)


def _bersih_tiket() -> None:
    kini = _sekarang()
    for nilai, tamat in list(_tiket.items()):
        if tamat <= kini:
            _tiket.pop(nilai, None)


def cipta_tiket(ttl: float | None = None) -> dict:
    """Cipta tiket WebSocket sekali guna berumur pendek.

    Pemanggil mesti sudah disahkan. Tiket ialah rahsia sementara: ia hanya
    membenarkan SATU sambungan dan luput dalam <= 60 saat.
    """
    masa = _ttl(ttl)
    with _kunci:
        _bersih_tiket()
        nilai = secrets.token_urlsafe(24)
        _tiket[nilai] = _sekarang() + masa
    return {"tiket": nilai, "ttl": masa}


def guna_tiket(nilai: str | None) -> bool:
    """Tebus tiket: pulangkan True sekali sahaja untuk tiket yang sah & belum luput.

    Tiket luput tetap dibuang (bukan dikekalkan) supaya ia tidak boleh dicuba
    berulang kali.
    """
    diberi = (nilai or "").strip()
    if not diberi:
        return False
    with _kunci:
        for kunci_tiket, tamat in list(_tiket.items()):
            if hmac.compare_digest(kunci_tiket.encode("utf-8"), diberi.encode("utf-8")):
                _tiket.pop(kunci_tiket, None)
                return tamat > _sekarang()
    return False


def reset_untuk_ujian() -> None:
    """Kosongkan keadaan dalam-proses (token & tiket). Khas untuk ujian."""
    global _token, _sumber, _ralat_kunci
    with _kunci:
        _token = None
        _sumber = ""
        _ralat_kunci = ""
        _tiket.clear()


# -------------------------------------------------------------------- CLI
def _cli(argv: list[str] | None = None) -> int:
    """CLI kecil untuk pelancar: ``--semak``, ``--tunjuk`` atau ``--mod``.

    ``--semak`` hanya mengesahkan token boleh dimuatkan dan menyatakan
    sumbernya — ia tidak pernah mencetak nilai token. ``--tunjuk`` mencetak
    token kerana Tuan memintanya secara eksplisit pada konsol yang dia kawal;
    itulah satu-satunya jalan token dipaparkan tanpa TUAH_CETAK_TOKEN.

    ``--mod`` mencetak ``hidup``/``mati`` sahaja. Ia wujud supaya pelancar
    (.bat) tidak perlu mentafsir ``.env`` sendiri — satu sumber kebenaran untuk
    mod pengesahan. Ia dijawab SEBELUM token disentuh, kerana dalam mod demo
    token tidak diperlukan: pelancar mesti tahu mod walaupun token rosak.
    """
    import argparse

    penghurai = argparse.ArgumentParser(
        prog="python -m backend.auth",
        description="Token sambungan TUAH: semak (selamat), papar (sedar), atau mod.",
    )
    pilihan = penghurai.add_mutually_exclusive_group(required=True)
    pilihan.add_argument(
        "--semak",
        action="store_true",
        help="Sahkan token boleh dimuatkan/dijana; jangan cetak nilainya.",
    )
    pilihan.add_argument(
        "--tunjuk",
        action="store_true",
        help="Cetak token sambungan (untuk dimasukkan ke gerbang pelayar).",
    )
    pilihan.add_argument(
        "--mod",
        action="store_true",
        help="Cetak mod pengesahan aktif: hidup atau mati.",
    )
    args = penghurai.parse_args(argv)

    if args.mod:
        print(mod())
        return 0

    try:
        token = token_semasa()
    except RuntimeError as exc:
        print(f"RALAT: {exc}", file=sys.stderr)
        return 1

    if args.tunjuk:
        print(token)
        return 0

    print(f"Token sah (sumber: {sumber()}).")
    if sumber() == "fail":
        print(f"Fail token: {laluan_token()}")
    return 0


if __name__ == "__main__":  # pragma: no cover - laluan CLI
    raise SystemExit(_cli())
