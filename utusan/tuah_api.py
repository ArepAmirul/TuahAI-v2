"""UTUSAN — klien HTTP ke aplikasi TUAH (satu-satunya sumber kebenaran).

Bot tidak pernah menulis ke SQLite secara terus. Semua tindakan melalui API
yang sama digunakan oleh laman web, jadi polisi Benteng, audit dan perkenan
terpakai tanpa pengecualian.
"""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from pathlib import Path


class ApiRalat(Exception):
    def __init__(self, mesej: str, kod: int | None = None):
        super().__init__(mesej)
        self.mesej = mesej
        self.kod = kod


def token_sambungan() -> str:
    """Token TUAH untuk header Authorization: TUAH_AUTH_TOKEN -> data/sesi.token.

    UTUSAN berjalan pada mesin yang sama secara lalai, jadi ia boleh membaca
    fail token yang dikunci. Jika UTUSAN dipindahkan ke hos lain, tetapkan
    TUAH_AUTH_TOKEN secara eksplisit dalam persekitarannya.
    """
    nilai = os.environ.get("TUAH_AUTH_TOKEN", "").strip()
    if nilai:
        return nilai
    data = Path(os.environ.get("TUAH_DATA_DIR") or (Path(__file__).resolve().parent.parent / "data"))
    try:
        return (data / "sesi.token").read_text(encoding="utf-8").strip()
    except OSError:
        return ""


class KlienTuah:
    def __init__(self, asas: str | None = None, timeout: float = 95.0):
        self.asas = (asas or os.environ.get("TUAH_API_BASE_URL", "http://127.0.0.1:8765")).rstrip("/")
        self.timeout = timeout

    # ------------------------------------------------------------- teras
    def _panggil(self, laluan: str, kaedah: str = "GET", muatan: dict | None = None) -> object:
        token = token_sambungan()
        if not token:
            raise ApiRalat(
                "Token sambungan TUAH tiada: tetapkan TUAH_AUTH_TOKEN atau pastikan "
                "data/sesi.token wujud pada hos ini.",
                kod=401,
            )
        data = json.dumps(muatan).encode("utf-8") if muatan is not None else None
        req = urllib.request.Request(
            self.asas + laluan,
            data=data,
            headers={
                "Content-Type": "application/json",
                "User-Agent": "TUAH-UTUSAN/1",
                "Authorization": f"Bearer {token}",
            },
            method=kaedah,
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:  # noqa: S310 - hos tempatan
                return json.loads(resp.read().decode("utf-8", "replace"))
        except urllib.error.HTTPError as exc:
            mentah = exc.read().decode("utf-8", "replace")[:600]
            cuba = {}
            try:
                cuba = json.loads(mentah)
            except ValueError:
                pass
            detail = cuba.get("detail") if isinstance(cuba, dict) else None
            if isinstance(detail, dict):
                mesej = detail.get("mesej") or detail.get("message") or "Ralat API"
            elif isinstance(detail, str):
                mesej = detail
            else:
                mesej = f"API TUAH memulangkan HTTP {exc.code}"
            raise ApiRalat(mesej, kod=exc.code) from exc
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            raise ApiRalat(f"Aplikasi TUAH tidak dapat dihubungi ({type(exc).__name__}).", kod=502) from exc

    # ------------------------------------------------------------ bacaan
    def kesihatan(self) -> dict:
        return self._panggil("/api/kesihatan")  # type: ignore[return-value]

    def identiti(self) -> dict:
        return self._panggil("/api/identiti")  # type: ignore[return-value]

    def tugasan(self) -> list[dict]:
        return self._panggil("/api/tugasan")  # type: ignore[return-value]

    def khazanah(self) -> list[dict]:
        return self._panggil("/api/khazanah")  # type: ignore[return-value]

    def waktu(self) -> list[dict]:
        return self._panggil("/api/waktu")  # type: ignore[return-value]

    def taklimat(self, cuaca: bool = True) -> dict:
        return self._panggil(f"/api/taklimat?cuaca={'1' if cuaca else '0'}")  # type: ignore[return-value]

    def perkenan(self, status: str | None = "menunggu") -> list[dict]:
        laluan = "/api/perkenan" + (f"?status={status}" if status else "")
        return self._panggil(laluan)  # type: ignore[return-value]

    def audit(self, had: int = 8) -> list[dict]:
        return self._panggil(f"/api/audit?had={had}")  # type: ignore[return-value]

    def siaga(self) -> dict:
        return self._panggil("/api/siaga")  # type: ignore[return-value]

    def gerak_status(self, semak: bool = False) -> dict:
        return self._panggil(f"/api/gerak/status?semak={'1' if semak else '0'}")  # type: ignore[return-value]

    def warkah_sejarah(self) -> dict:
        return self._panggil("/api/warkah")  # type: ignore[return-value]

    # ----------------------------------------------------------- tindakan
    def bincang(self, mesej: str) -> dict:
        return self._panggil("/api/warkah", "POST", {"mesej": mesej})  # type: ignore[return-value]

    def tindakan(self, tindakan: str, muatan: dict) -> dict:
        return self._panggil("/api/tindakan", "POST", {"tindakan": tindakan, "muatan": muatan})  # type: ignore[return-value]

    def putus_perkenan(self, pid: int, keputusan: str) -> dict:
        return self._panggil(f"/api/perkenan/{pid}/putus", "POST", {"keputusan": keputusan})  # type: ignore[return-value]

    def gerak_arahan(self, command: str, params: dict | None = None) -> dict:
        return self._panggil("/api/gerak/arahan", "POST", {"command": command, "params": params or {}})  # type: ignore[return-value]
