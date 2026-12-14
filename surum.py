# -*- coding: utf-8 -*-
"""SHA-256 yardimcilari.

ONEMLI: Bu hash 'hile engelleyici' DEGILDIR. Calisan program kendi hash'ini gonderirse, degistirilmis bir program
resmi surumun hash'ini yazip gonderebilir. Gercek faydalari:
  1) Indirme butunlugu: kullanici indirdigi dosyanin hash'ini resmi SHA256SUMS ile karsilastirir.
  2) Surum kimligi: sunucu bilinmeyen / eski / elle degistirilmis surumleri 'dogrulanmadi' sayar.
"""
import hashlib
import hmac
import os
import sys


def dosya_sha256(yol, parca=1024 * 1024):
    h = hashlib.sha256()
    with open(yol, "rb") as f:
        while True:
            blok = f.read(parca)
            if not blok:
                break
            h.update(blok)
    return h.hexdigest()


def calisan_program_yolu():
    """PyInstaller .exe icinde .exe'nin kendisi, normal calismada ana .py dosyasi."""
    if getattr(sys, "frozen", False):
        return sys.executable
    return os.path.abspath(sys.argv[0] or __file__)


def calisan_sha256():
    try:
        return dosya_sha256(calisan_program_yolu())
    except OSError:
        return ""


def esit_mi(a, b):
    """Buyuk/kucuk harf ve bosluktan bagimsiz, sabit sureli karsilastirma."""
    return hmac.compare_digest(str(a).strip().lower().encode(), str(b).strip().lower().encode())


def sums_satiri(yol):
    """sha256sum ile ayni bicim: '<hash> *<dosya adi>'"""
    return f"{dosya_sha256(yol)} *{os.path.basename(yol)}"


if __name__ == "__main__":
    # python surum.py dosya1 dosya2 ...   -> SHA256SUMS icerigini yazdirir
    for yol in sys.argv[1:] or [calisan_program_yolu()]:
        print(sums_satiri(yol))
