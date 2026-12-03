"""Titik masuk Vercel (juga dikenali sebagai *entrypoint*).

Vercel mencari pemboleh ubah peringkat atas bernama ``app`` dalam salah satu
fail ini di akar projek: ``app.py``, ``index.py``, ``server.py``, ``main.py``,
``wsgi.py`` atau ``asgi.py``. Fail ini hanya menyambung aplikasi sebenar supaya
cara menjalankan secara tempatan (``uvicorn backend.main:app``) tidak berubah.
"""
from backend.main import app

__all__ = ["app"]
