# -*- coding: utf-8 -*-
"""Zamanli yonetici betigi (GitHub Actions'ta calisir).
Firestore'dan YENI gonderimleri okur, puani sunucuda hesaplar, tahtalari uretir:
    veri/durum.json   -> kalici durum (imlec + son 35 gun + dogrulanmis en iyiler)
    docs/tahtalar.json -> sitenin okudugu dosya
Gerekli ortam degiskenleri: FIREBASE_SERVICE_ACCOUNT (JSON metni), ID_TUZU (gizli, uzun rastgele metin)
"""
import json
import os
import sys
from datetime import datetime, timezone

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, KOK)
sys.path.insert(0, os.path.join(KOK, "yonetici"))
import isleme                                                     # noqa: E402
from siralama import zaman_coz                                    # noqa: E402

DURUM = os.path.join(KOK, "veri", "durum.json")
HASHLER = os.path.join(KOK, "veri", "bilinen_hashler.json")
YASAKLI = os.path.join(KOK, "veri", "yasakli.json")
TAHTALAR = os.path.join(KOK, "docs", "tahtalar.json")


def oku(yol, varsayilan):
    try:
        with open(yol, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return varsayilan


def yaz(yol, veri, girinti=None):
    os.makedirs(os.path.dirname(yol), exist_ok=True)
    with open(yol, "w", encoding="utf-8") as f:
        json.dump(veri, f, ensure_ascii=False, indent=girinti, sort_keys=True)
        f.write("\n")


def calistir(db, tuz, simdi=None):
    """Tum akis (ag haric degil: db verilir). Dosyalari gunceller; degisen dosya sayisini dondurur."""
    simdi = simdi or datetime.now(timezone.utc)
    durum = oku(DURUM, {"son_zaman": None, "son": [], "gecmis": {}})
    bilinen = oku(HASHLER, [])
    yasakli = frozenset(oku(YASAKLI, []))
    imlec = zaman_coz(durum["son_zaman"]) if durum.get("son_zaman") else None

    yeni, sayac, ret = [], 0, {}
    while True:
        belgeler, yeni_imlec = isleme.yeni_gonderimler(db, imlec)
        for b in belgeler:
            sayac += 1
            kayit, neden = isleme.isle(b, tuz, yasakli)
            if kayit:
                yeni.append(kayit)
            else:
                ret[neden] = ret.get(neden, 0) + 1
        imlec = yeni_imlec
        if len(belgeler) < 500:
            break
    yeni_durum = isleme.durum_guncelle(durum, yeni, simdi)
    yeni_durum["son_zaman"] = imlec.isoformat() if imlec else None

    degisen = 0
    if yeni_durum != durum:
        yaz(DURUM, yeni_durum); degisen += 1
    tahtalar = isleme.tahtalar_olustur(yeni_durum, bilinen, simdi)
    eski = oku(TAHTALAR, {})
    if eski.get("tahtalar") != tahtalar:                          # sadece icerik degistiyse yaz: gereksiz commit olmaz
        yaz(TAHTALAR, {"uretildi": simdi.isoformat(), "tahtalar": tahtalar}, girinti=1); degisen += 1
    print(f"okunan: {sayac}, kabul: {len(yeni)}, reddedilen: {ret or 0}, degisen dosya: {degisen}")
    return degisen


def main():
    hesap, tuz = os.environ.get("FIREBASE_SERVICE_ACCOUNT"), os.environ.get("ID_TUZU")
    if not hesap or not tuz:
        print("FIREBASE_SERVICE_ACCOUNT ve ID_TUZU ortam degiskenleri gerekli (GitHub Secrets).")
        return 2
    import firebase_admin
    from firebase_admin import credentials, firestore
    firebase_admin.initialize_app(credentials.Certificate(json.loads(hesap)))
    calistir(firestore.client(), tuz)
    return 0


if __name__ == "__main__":
    sys.exit(main())
