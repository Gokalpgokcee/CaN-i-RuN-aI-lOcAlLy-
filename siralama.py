# -*- coding: utf-8 -*-
"""Liderlik tablosu mantigi (sunucu tarafi: GitHub'daki zamanli betik bunu kullanir).

Kurallar:
  - 'tum' (tum zamanlar): SADECE dogrulanmis sonuclar.
  - 'gunluk' / 'haftalik' / 'aylik': dogrulanmislar VE dogrulanmamislar; dogrulanmamislar etiketle gosterilir.
  - Her cihaz bir sirada en fazla bir kez gorunur (o doneme ait en iyi puani).
  - Donemler UTC takvimine gore: gun 00:00, hafta pazartesi 00:00, ay 1'i 00:00.
"""
import math
import re
from datetime import datetime, timedelta, timezone

from diller import t

KAPSAMLAR = ("tum", "aylik", "haftalik", "gunluk")
EN_COK_AD = 24
GELECEK_TOLERANS = timedelta(minutes=5)


def zaman_coz(deger):
    """ISO metin veya datetime -> UTC datetime. Gecersizse None."""
    try:
        z = deger if isinstance(deger, datetime) else datetime.fromisoformat(str(deger).replace("Z", "+00:00"))
    except (ValueError, TypeError):
        return None
    if z.tzinfo is None:
        z = z.replace(tzinfo=timezone.utc)
    return z.astimezone(timezone.utc)


def ad_temizle(ad):
    """Takma adi guvenli hale getirir. (Siteyi yazarken yine de HTML kacisi yapilmali.)"""
    s = re.sub(r"[\t\n\r]", " ", str(ad or ""))             # sekme/satir sonu bosluga donusur, kelimeler yapismaz
    s = re.sub(r"[\x00-\x1f\x7f<>]", "", s)
    s = " ".join(s.split())
    return s[:EN_COK_AD] or "anonim"


def dogrulandi_mi(g, bilinen_hashler):
    """Dogrulanmis = sunucu zamanli test GECILDI ve exe'nin sha256'si resmi surum listesinde."""
    h = str(g.get("exe_sha256") or "").strip().lower()
    return g.get("test_gecti") is True and h != "" and h in {str(x).strip().lower() for x in bilinen_hashler}


def kapsam_basi(kapsam, simdi):
    gun = simdi.replace(hour=0, minute=0, second=0, microsecond=0)
    if kapsam == "gunluk":
        return gun
    if kapsam == "haftalik":
        return gun - timedelta(days=gun.weekday())
    if kapsam == "aylik":
        return gun.replace(day=1)
    return None


def _gecerli(g, simdi):
    puan = g.get("puan")
    if isinstance(puan, bool) or not isinstance(puan, (int, float)) or not math.isfinite(puan) or puan < 0:
        return None
    z = zaman_coz(g.get("zaman"))
    cid = str(g.get("cihaz_id") or "").strip()
    if z is None or z > simdi + GELECEK_TOLERANS or not cid:
        return None
    return float(puan), z, cid


def sirala(gonderimler, kapsam, bilinen_hashler, simdi=None, en_cok=100):
    if kapsam not in KAPSAMLAR:
        raise ValueError(kapsam)
    simdi = simdi or datetime.now(timezone.utc)
    basi = kapsam_basi(kapsam, simdi)
    en_iyi = {}
    for g in gonderimler:
        gecerli = _gecerli(g, simdi)
        if not gecerli:
            continue
        puan, z, cid = gecerli
        dogr = dogrulandi_mi(g, bilinen_hashler)
        if kapsam == "tum" and not dogr:
            continue
        if basi is not None and z < basi:
            continue
        anahtar = (puan, dogr, -z.timestamp())            # yuksek puan, esitse dogrulanmis, esitse daha once gonderen
        if cid not in en_iyi or anahtar > en_iyi[cid][0]:
            en_iyi[cid] = (anahtar, g, puan, z, dogr)
    sirali = sorted(en_iyi.values(), key=lambda x: x[0], reverse=True)[:en_cok]
    return [dict(sira=i, takma_ad=ad_temizle(g.get("takma_ad")), puan=round(p, 1), model=str(g.get("model") or ""),
                 hiz=g.get("hiz") if isinstance(g.get("hiz"), (int, float)) and not isinstance(g.get("hiz"), bool) else None,
                 dogrulandi=dogr, zaman=z.isoformat())            # cihaz_id bilerek yayinlanmaz (gizlilik)
            for i, (_k, g, p, z, dogr) in enumerate(sirali, start=1)]


def tum_tahtalar(gonderimler, bilinen_hashler, simdi=None, en_cok=100):
    simdi = simdi or datetime.now(timezone.utc)
    gonderimler = list(gonderimler)
    return {"uretildi": simdi.isoformat(),
            "tahtalar": {k: sirala(gonderimler, k, bilinen_hashler, simdi, en_cok) for k in KAPSAMLAR}}


def tahta_metni(satirlar, kapsam, dil="tr"):
    cizgi = [f"== {t(dil, 'kapsam_' + kapsam)} =="]
    if not satirlar:
        return "\n".join(cizgi + [t(dil, "tahta_bos")])
    for r in satirlar:
        etiket = t(dil, "dogrulandi") if r["dogrulandi"] else "!! " + t(dil, "dogrulanmadi") + " !!"
        hiz = f"  ~{r['hiz']:.1f} tok/s" if r["hiz"] else ""
        cizgi.append(f"{r['sira']:>3}. {r['takma_ad']:<24} {r['puan']:>8.1f} {t(dil, 'puan')}  {r['model']}{hiz}  [{etiket}]")
    return "\n".join(cizgi)
