# -*- coding: utf-8 -*-
"""Yonetici betiginin saf (agdan bagimsiz) mantigi: gonderimi isle, durumu guncelle, tahtalari olustur."""
import hashlib
import os
import sys
from datetime import timedelta

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import puan                                                       # noqa: E402
from siralama import ad_temizle, sirala, zaman_coz               # noqa: E402

SAKLAMA_GUN = 35          # gunluk/haftalik/aylik tahtalar icin tutulan gecmis
SIRA_SAYISI = 100


def kimlik_hash(uid, tuz):
    """Anonim kullanici kimligini tuzlu hash'e cevirir: yayinlanan dosyalarda gercek kimlik gorunmez."""
    if not tuz or len(tuz) < 16:
        raise ValueError("ID_TUZU en az 16 karakter olmali (gizli tutulur).")
    return hashlib.sha256((tuz + "|" + uid).encode("utf-8")).hexdigest()[:16]


def isle(g, tuz, yasakli=frozenset()):
    """Ham gonderim -> (kayit, None) veya (None, neden)."""
    ad = str(g.get("takma_ad") or "")
    if ad == "__test__":
        return None, "test"
    uid = str(g.get("cihaz_id") or "")
    if not uid:
        return None, "kimlik_yok"
    kimlik = kimlik_hash(uid, tuz)
    if kimlik in yasakli:
        return None, "yasakli"
    neden = puan.gecerlilik(g)
    if neden:
        return None, neden
    zaman = zaman_coz(g.get("zaman"))
    if zaman is None:
        return None, "zaman_bozuk"
    return dict(cihaz_id=kimlik, takma_ad=ad_temizle(ad), puan=puan.flex_puani(g), zaman=zaman.isoformat(),
                model=str(g["model"]), hiz=round(float(g["hiz"]), 2), test_gecti=puan.test_gecti_mi(g),
                exe_sha256=str(g.get("exe_sha256") or "").lower()), None


def durum_guncelle(durum, yeni, simdi, saklama_gun=SAKLAMA_GUN):
    """durum: {'son_zaman', 'son': [kayit], 'gecmis': {kimlik: en iyi dogrulanmis kayit}}"""
    d = {"son_zaman": durum.get("son_zaman"), "gecmis": dict(durum.get("gecmis", {}))}
    sinir = simdi - timedelta(days=saklama_gun)
    en_iyi = {}                                             # (cihaz, gun, test_gecti) basina tek kayit: dosya boyutu kontrol altinda
    for k in list(durum.get("son", [])) + list(yeni):
        z = zaman_coz(k["zaman"])
        if z is None or z < sinir:
            continue
        anahtar = (k["cihaz_id"], z.date().isoformat(), bool(k["test_gecti"]))
        if anahtar not in en_iyi or k["puan"] > en_iyi[anahtar]["puan"]:
            en_iyi[anahtar] = k
    d["son"] = sorted(en_iyi.values(), key=lambda k: k["zaman"])
    for k in yeni:
        if k["test_gecti"]:
            eski = d["gecmis"].get(k["cihaz_id"])
            if eski is None or k["puan"] > eski["puan"]:
                d["gecmis"][k["cihaz_id"]] = k
    return d


def tahtalar_olustur(durum, bilinen_hashler, simdi, en_cok=SIRA_SAYISI):
    """'tum' uzun sureli dogrulanmis kayitlardan, digerleri son 35 gunluk kayitlardan."""
    t = {"tum": sirala(list(durum.get("gecmis", {}).values()), "tum", bilinen_hashler, simdi, en_cok)}
    for k in ("aylik", "haftalik", "gunluk"):
        t[k] = sirala(durum.get("son", []), k, bilinen_hashler, simdi, en_cok)
    return t


def yeni_gonderimler(db, imlec, limit=500, filtre_sinifi=None):
    """Firestore'dan imlecten sonraki gonderimleri getirir. (belgeler, yeni_imlec)
    Sadece YENILERI okur: ucretsiz gunluk 50.000 okuma kotasini korur."""
    if filtre_sinifi is None:
        from google.cloud.firestore_v1.base_query import FieldFilter as filtre_sinifi
    sorgu = db.collection("gonderimler").order_by("zaman")
    if imlec is not None:
        sorgu = sorgu.where(filter=filtre_sinifi("zaman", ">", imlec))
    belgeler = [b.to_dict() for b in sorgu.limit(limit).stream()]
    yeni = belgeler[-1]["zaman"] if belgeler else imlec
    return belgeler, yeni
