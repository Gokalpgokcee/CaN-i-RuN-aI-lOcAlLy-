# -*- coding: utf-8 -*-
"""Sunucu tarafi puan hesabi ve makullulugu kontrolleri.
Istemcinin iddiasina degil, gonderilen HAM veriye ve model tablosuna (modeller.json) bakar.

Flex puani = 100 x (modelin Q4 boyutu, GB) + 10 x hiz (tok/sn, en fazla 100)
  -> model boyutu belirleyici, hiz esitlikte fark yaratir.   (70B, 6 tok/sn ~ 4060 puan)
"""
import math
from functools import lru_cache

from degerlendir import gpu_hizlandirir, modelleri_yukle
from olcum import satici_tahmin
from siralama import zaman_coz

MODEL_CARPANI = 100.0
HIZ_CARPANI = 10.0
HIZ_TAVAN = 100.0          # puanda sayilan en yuksek hiz
TEST_TOKEN = 128           # sunucu zamanli testte uretilen token sayisi (istemci ayni degeri kullanmali)
TEST_EN_COK_SN = 1800      # testin baslangici ile gonderimi arasi en fazla 30 dakika
GPU_HIZ_KATSAYI, CPU_HIZ_KATSAYI, PAY = 250.0, 20.0, 4.0   # fizik ust siniri: tahmin formulunun 4 kati (cok gevsek)


def _sayi(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


@lru_cache(maxsize=1)
def _tablo():
    return {m["ad"].lower(): m for m in modelleri_yukle()}


def model_bul(ad):
    return _tablo().get(str(ad or "").strip().lower())


def _gpu_sayilir(g):
    vram = g.get("vram_gb")
    return _sayi(vram) and gpu_hizlandirir({"vram": vram, "gpu_satici": satici_tahmin(str(g.get("gpu") or ""))})


def gecerlilik(g):
    """None = makul. Aksi halde reddetme nedeni (kisa kod)."""
    m = model_bul(g.get("model"))
    if m is None:
        return "model_bilinmiyor"
    ram, vram, hiz = g.get("ram_gb"), g.get("vram_gb"), g.get("hiz")
    if not all(_sayi(x) for x in (ram, vram, hiz)):
        return "sayi_hatasi"
    if hiz <= 0:
        return "hiz_yok"
    gpu = _gpu_sayilir(g)
    # model iddia edilen belleklere sigmali (degerlendir.py'deki 'zorlanir' esigi kadar hosgoruyle)
    sigar = ram >= m["ram"] or (gpu and vram >= m["disk"] * 1.2) or (ram + (vram if gpu else 0) >= m["ram"] * 0.8)
    if not sigar:
        return "model_sigmaz"
    # fizik ust siniri: iddia edilen donanim bu hizi veremez
    ust = PAY * (GPU_HIZ_KATSAYI if gpu else CPU_HIZ_KATSAYI) / max(m["disk"], 0.3)
    if hiz > ust:
        return "hiz_imkansiz"
    return None


def flex_puani(g):
    m = model_bul(g.get("model"))
    return round(MODEL_CARPANI * m["disk"] + HIZ_CARPANI * min(float(g["hiz"]), HIZ_TAVAN), 1)


def test_gecti_mi(g):
    """Sunucu zamanli test: gercek bir olcum ('test') ve gecen sure iddia edilen hizla tutarli.
    UYARI: Bekleyerek asilabilir; tek basina kanit degildir. Resmi surum hash'i ile birlikte 'dogrulandi' sayilir."""
    if g.get("olcum_turu") != "test":
        return False
    z0, z1, hiz = zaman_coz(g.get("meydan_baslangic")), zaman_coz(g.get("zaman")), g.get("hiz")
    if z0 is None or z1 is None or not _sayi(hiz) or hiz <= 0:
        return False
    gecen = (z1 - z0).total_seconds()
    return TEST_TOKEN / hiz <= gecen <= TEST_EN_COK_SN
