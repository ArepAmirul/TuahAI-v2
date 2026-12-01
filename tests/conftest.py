"""Persediaan ujian: pangkalan data berasingan supaya data sebenar tidak tersentuh.

Token sambungan disuntik di sini — ujian sedia ada tidak perlu diubah. Setiap
permintaan melalui ``klien`` membawa ``Authorization: Bearer <token ujian>``
seperti klien sebenar. Ujian yang menguji penolakan 401 mencipta ``TestClient``
tanpa header secara eksplisit.
"""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

AKAR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(AKAR))

_tmp = Path(tempfile.mkdtemp(prefix="tuah-ujian-"))
os.environ["TUAH_DATA_DIR"] = str(_tmp)
os.environ["TUAH_DB"] = str(_tmp / "ujian.db")
os.environ.pop("TUAH_LLM_API_KEY", None)
os.environ.pop("DEEPSEEK_API_KEY", None)

#: Token ujian yang sah (>= 24 aksara). Bukan rahsia: hanya wujud dalam proses ujian.
TOKEN_UJIAN = "token-ujian-tuah-0123456789-abcdef"
os.environ["TUAH_AUTH_TOKEN"] = TOKEN_UJIAN
os.environ.pop("TUAH_CETAK_TOKEN", None)
# Ujian mesti deterministik: CORS kosong bermaksud tiada CORSMiddleware dipasang.
os.environ["TUAH_CORS_ORIGINS"] = ""

# GERAK diuji tanpa .env sebenar: token n8n palsu membolehkan laluan webhook
# diuji dengan urlopen tiruan. Ujian "belum dikonfigurasi" memadamnya sendiri.
os.environ.setdefault("TUAH_N8N_TOKEN", "token-n8n-ujian")

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from backend import auth, store  # noqa: E402
from backend.main import app  # noqa: E402


@pytest.fixture(autouse=True)
def _tiada_kunci_lalai(monkeypatch):
    """Ujian tidak boleh menyentuh penyedia sebenar secara tidak sengaja."""
    monkeypatch.setenv("TUAH_LLM_API_KEY", "")
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
    monkeypatch.delenv("TUAH_CETAK_TOKEN", raising=False)
    # Tiket WS dan token cache tidak boleh bocor antara ujian.
    auth.reset_untuk_ujian()


@pytest.fixture()
def klien():
    store.reset_untuk_ujian()
    with TestClient(app, headers={"Authorization": f"Bearer {TOKEN_UJIAN}"}) as c:
        yield c


@pytest.fixture()
def klien_tanpa_token():
    store.reset_untuk_ujian()
    with TestClient(app) as c:
        yield c
