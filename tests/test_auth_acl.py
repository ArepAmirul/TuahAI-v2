"""Ujian penguncian fail token (syarat S3 audit JEBAT a326792).

Audit mendapati mutasi M6 — membuang pemanggilan ``_kunci_fail`` — masih
lulus seluruh suite. Ujian di sini memeriksa dua lapisan:

* **Spy**: ``_kunci_fail`` MESTI dipanggil selepas token ditulis dan setiap
  kali fail token sedia ada dimuatkan semula (restart).
* **ACL sebenar**: ``icacls`` fail token hanya mengandungi SATU ACE (pemilik)
  dan tiada ACE warisan ``(I)``. Ini gagal jika penguncian dibuang.
"""
from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest

from backend import auth, config

WINDOWS = os.name == "nt"
TOKEN_CONTOH = "token-lama-0123456789-abcdefghij"


def _icacls(laluan: Path) -> str:
    hasil = subprocess.run(
        ["icacls", str(laluan)], capture_output=True, text=True, timeout=15, check=False
    )
    return hasil.stdout


def _entri_acl(teks: str) -> list[str]:
    """Baris ACE sebenar (setiap ACE mengandungi ``:(``)."""
    return [baris for baris in teks.splitlines() if ":(" in baris]


def test_tulis_token_memanggil_kunci_fail(monkeypatch, tmp_path):
    """Mutasi: buang ``_ralat_kunci = _kunci_fail(laluan)`` -> ujian GAGAL."""
    dipanggil: list[Path] = []
    monkeypatch.setattr(auth, "_kunci_fail", lambda laluan: dipanggil.append(laluan) or "")
    laluan = tmp_path / "sesi.token"
    auth._tulis_token(TOKEN_CONTOH, laluan)
    assert laluan.exists()
    assert dipanggil == [laluan], "ACL tidak dikunci selepas token ditulis"


def test_muat_fail_sedia_ada_mengunci_semula(monkeypatch, tmp_path):
    """Mutasi: buang penguncian semula dalam ``_muat_token`` -> ujian GAGAL."""
    monkeypatch.delenv("TUAH_AUTH_TOKEN", raising=False)
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    laluan = tmp_path / "sesi.token"
    laluan.write_text(TOKEN_CONTOH + "\n", encoding="utf-8")

    dipanggil: list[Path] = []
    monkeypatch.setattr(auth, "_kunci_fail", lambda p: dipanggil.append(p) or "")
    auth.reset_untuk_ujian()
    assert auth.token_semasa() == TOKEN_CONTOH
    assert auth.sumber() == "fail"
    assert dipanggil == [laluan], "fail token sedia ada tidak dikunci semula semasa mula"


@pytest.mark.skipif(not WINDOWS, reason="icacls hanya tersedia pada Windows")
def test_acl_fail_baharu_hanya_pemilik(monkeypatch, tmp_path):
    monkeypatch.delenv("TUAH_AUTH_TOKEN", raising=False)
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    auth.reset_untuk_ujian()
    auth.token_semasa()

    teks = _icacls(tmp_path / "sesi.token")
    assert auth.sumber_ralat_kunci() == ""
    assert "(I)" not in teks, f"ACL masih mewarisi kebenaran:\n{teks}"
    entri = _entri_acl(teks)
    assert len(entri) == 1, f"sepatutnya hanya satu ACE (pemilik), dapat:\n{teks}"
    assert os.environ["USERNAME"].lower() in entri[0].lower(), teks


@pytest.mark.skipif(not WINDOWS, reason="icacls hanya tersedia pada Windows")
def test_fail_sedia_ada_dikunci_semula_acl(monkeypatch, tmp_path):
    """Fail yang diwujudkan tanpa penguncian mesti dikunci semasa mula."""
    monkeypatch.delenv("TUAH_AUTH_TOKEN", raising=False)
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    laluan = tmp_path / "sesi.token"
    laluan.write_text(TOKEN_CONTOH + "\n", encoding="utf-8")

    sebelum = _icacls(laluan)
    assert "(I)" in sebelum, f"prasyarat gagal — fail baharu sepatutnya mewarisi ACL:\n{sebelum}"

    auth.reset_untuk_ujian()
    assert auth.token_semasa() == TOKEN_CONTOH

    selepas = _icacls(laluan)
    assert "(I)" not in selepas, f"fail sedia ada TIDAK dikunci semula:\n{selepas}"
    entri = _entri_acl(selepas)
    assert len(entri) == 1, f"sepatutnya hanya satu ACE (pemilik):\n{selepas}"
    assert os.environ["USERNAME"].lower() in entri[0].lower(), selepas


@pytest.mark.skipif(WINDOWS, reason="mod POSIX")
def test_mod_fail_token_posix_0600(monkeypatch, tmp_path):
    monkeypatch.delenv("TUAH_AUTH_TOKEN", raising=False)
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    auth.reset_untuk_ujian()
    auth.token_semasa()
    assert (tmp_path / "sesi.token").stat().st_mode & 0o777 == 0o600
