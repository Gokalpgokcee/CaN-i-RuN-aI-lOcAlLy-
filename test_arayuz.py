# -*- coding: utf-8 -*-
"""Arayuz duman testi. Ekran gerektirir (Linux'ta: xvfb-run python test_arayuz.py)."""
import sys, time
import tkinter as tk
import arayuz
from diller import t


def bekle(app, kosul, sn=20):
    bitis = time.time() + sn
    while not kosul() and time.time() < bitis:
        app.update(); time.sleep(0.05)
    assert kosul(), "zaman asimi"


def main(ekran_goruntusu=None):
    app = arayuz.Uygulama()
    app.geometry("1040x800+0+0")
    bekle(app, lambda: app.d is not None)
    assert len(app.tablo.get_children()) == 27 and app.dil in ("tr", "en")

    # dil degistir
    for dil in ("tr", "en", "tr"):
        app.cmb_dil.current(0 if dil == "tr" else 1); app.dil_degis()
        assert app.title() == t(dil, "baslik") and app.btn_olc.cget("text") == t(dil, "btn_olc")
        assert app.tablo.heading("hiz", "text") == t(dil, "kol_hiz")
    # filtre ve hassasiyet
    app.cmb_filtre.current(2); app.tablo_guncelle()
    kod = len(app.tablo.get_children()); assert 0 < kod < 27
    app.cmb_filtre.current(0); app.cmb_hass.current(2); app.tablo_guncelle()
    assert len(app.tablo.get_children()) == 27
    app.cmb_hass.current(0); app.tablo_guncelle()

    # manuel pencere: gecersiz degerler reddedilir, gecerliler uygulanir
    app.manuel_ac(); app.update()
    pencere = [w for w in app.winfo_children() if isinstance(w, arayuz.ManuelPencere)][0]
    pencere.degisken["cekirdek"].set("100000"); pencere.degisken["ram_toplam"].set("abc")
    pencere.degisken["ram_bos"].set("5"); pencere.degisken["vram"].set("-1")
    pencere.tamam(); app.update()
    assert pencere.winfo_exists()
    assert pencere.hata["cekirdek"].cget("text") and pencere.hata["ram_toplam"].cget("text") and pencere.hata["vram"].cget("text")
    for k, v in dict(cekirdek="8", ram_toplam="16", ram_bos="12", disk_toplam="500", disk_bos="200", vram="12").items():
        pencere.degisken[k].set(v)
    pencere.degisken["gpu_ad"].set("NVIDIA GeForce RTX 3060")
    pencere.tamam(); app.update()
    assert app.manuel and app.d["ram_bos"] == 12 and app.d["gpu_satici"] == "nvidia" and app.d["vram"] == 12
    assert app.komut.startswith("ollama run "), app.komut

    # kopyala
    app.kopyala(); assert app.clipboard_get() == app.komut
    # tablo ciftle-tikla (secili satir)
    app.tablo.selection_set("0"); app.satir_kopyala(None)

    # tekrar olc -> otomatik degerlere doner
    app.olc(); bekle(app, lambda: not app.olcuyor)
    assert not app.manuel
    if ekran_goruntusu:
        app.manuel_sonuc(dict(app.d, mimari_32=False, avx=True, avx2=True, ram_toplam=32.0, ram_bos=24.0,
                              vram=8.0, gpu_ad="NVIDIA GeForce RTX 4060", gpu_satici="nvidia", cpu="AMD Ryzen 5 5600",
                              os_ad="Windows 11", disk_bos=300.0, disk_toplam=1000.0))
        app.update(); time.sleep(0.3); app.update()
        from PIL import ImageGrab
        import os
        ImageGrab.grab(xdisplay=os.environ["DISPLAY"]).crop((0, 0, 1040, 800)).save(ekran_goruntusu)
    app.destroy()
    print("Arayuz testi gecti.")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else None)
