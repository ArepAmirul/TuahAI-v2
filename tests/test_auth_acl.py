"""Ujian penguncian fail token (syarat S3 audit JEBAT a326792 + B1 audit B1).

Audit mendapati mutasi M6 — membuang pemanggilan ``_kunci_fail`` — masih
lulus seluruh suite. Ujian di sini memeriksa tiga lapisan:

* **Spy**: ``_kunci_fail`` MESTI dipanggil selepas token ditulis dan setiap
  kali fail token sedia ada dimuatkan semula (restart).
* **ACL sebenar**: ``icacls`` fail token hanya mengandungi SATU ACE (pemilik)
  dan tiada ACE warisan ``(I)``. Ini gagal jika penguncian dibuang.
* **DACL diganti (B1)**: ACE eksplisit asing (``Everyone``) yang sudah ada
  pada fail token mesti DIBUANG oleh penguncian semula, bukan dikekalkan.
  Ujian ini gagal jika ``_kunci_fail`` kembali kepada ``/inheritance:r``
  sahaja tanpa ``/reset``.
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
    """Fail yang diwujudkan tanpa penguncian mesti dikunci semasa mula.

    Prasyarat TIDAK boleh bergantung pada pewarisan ACL direktori induk. Pada
    runner GitHub, direktori ``%TEMP%`` mempunyai ACE tanpa bendera ``(OI)(CI)``,
    jadi fail baharu di sana mendapat ACE eksplisit dan TIADA penanda ``(I)``
    walaupun DACL-nya masih longgar (SYSTEM, Administrators, OWNER RIGHTS).
    Ujian yang menuntut ``(I)`` gagal di sana tanpa menunjukkan sebarang pepijat.

    Jadi "belum dikunci" ditakrifkan secara terus: DACL bukan lagi tepat satu
    ACE milik pengguna semasa — takrif yang sama pada mana-mana mesin.
    """
    monkeypatch.delenv("TUAH_AUTH_TOKEN", raising=False)
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    laluan = tmp_path / "sesi.token"
    laluan.write_text(TOKEN_CONTOH + "\n", encoding="utf-8")

    sebelum = _icacls(laluan)
    entri_sebelum = _entri_acl(sebelum)
    sudah_dikunci = (
        len(entri_sebelum) == 1 and os.environ["USERNAME"].lower() in entri_sebelum[0].lower()
    )
    assert not sudah_dikunci, (
        f"prasyarat gagal — fail itu sudah dikunci sebelum diuji:\n{sebelum}"
    )

    auth.reset_untuk_ujian()
    assert auth.token_semasa() == TOKEN_CONTOH

    selepas = _icacls(laluan)
    assert "(I)" not in selepas, f"fail sedia ada TIDAK dikunci semula:\n{selepas}"
    entri = _entri_acl(selepas)
    assert len(entri) == 1, f"sepatutnya hanya satu ACE (pemilik):\n{selepas}"
    assert os.environ["USERNAME"].lower() in entri[0].lower(), selepas


@pytest.mark.skipif(not WINDOWS, reason="icacls hanya tersedia pada Windows")
def test_kunci_semula_membuang_ace_asing(monkeypatch, tmp_path):
    """B1: ACE eksplisit ``Everyone`` pada fail token mesti dibuang.

    Senario sebenar: ``data/sesi.token`` disalin/dipulihkan daripada backup
    dengan ACE eksplisit yang lebih longgar. Mengunci semula mesti MENGGANTI
    DACL, bukan menambah baiknya sedikit.

    Mutasi: pulangkan ``_kunci_fail`` kepada ``/inheritance:r /grant:r`` sahaja
    (tanpa ``/reset``) -> ACE Everyone kekal -> ujian ini GAGAL.
    """
    monkeypatch.delenv("TUAH_AUTH_TOKEN", raising=False)
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    laluan = tmp_path / "sesi.token"
    laluan.write_text(TOKEN_CONTOH + "\n", encoding="utf-8")

    tambah = subprocess.run(
        ["icacls", str(laluan), "/grant", "*S-1-1-0:(R)"],
        capture_output=True,
        text=True,
        timeout=15,
        check=False,
    )
    assert tambah.returncode == 0, f"prasyarat gagal — tidak dapat menambah ACE: {tambah.stderr}"
    sebelum = _icacls(laluan)
    assert "everyone" in sebelum.lower(), f"prasyarat gagal — ACE Everyone tiada:\n{sebelum}"

    auth.reset_untuk_ujian()
    assert auth.token_semasa() == TOKEN_CONTOH

    selepas = _icacls(laluan)
    assert auth.sumber_ralat_kunci() == "", f"penguncian melaporkan ralat:\n{selepas}"
    assert "everyone" not in selepas.lower(), f"ACE Everyone TIDAK dibuang:\n{selepas}"
    assert "s-1-1-0" not in selepas.lower(), f"SID Everyone masih ada:\n{selepas}"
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
