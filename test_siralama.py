# -*- coding: utf-8 -*-
"""Liderlik tablosu ve SHA-256 testleri. Calistir: python test_siralama.py"""
import hashlib, json, os, tempfile
from datetime import datetime, timedelta, timezone

import siralama, surum
from diller import METIN
from siralama import ad_temizle, dogrulandi_mi, kapsam_basi, sirala, tahta_metni, tum_tahtalar

SIMDI = datetime(2026, 12, 13, 10, 0, tzinfo=timezone.utc)      # pazar
RESMI = "a" * 64


def g(cid, puan, zaman="2026-12-13T08:00:00Z", dogr=False, ad=None, **kw):
    d = dict(cihaz_id=cid, takma_ad=ad or cid, puan=puan, zaman=zaman, model="Llama 3.1 8B", hiz=20.0,
             test_gecti=dogr, exe_sha256=RESMI if dogr else "b" * 64)
    d.update(kw)
    return d


def adlar(satirlar):
    return [r["takma_ad"] for r in satirlar]


def test_tum_zamanlar_sadece_dogrulanmis():
    veri = [g("a", 900, dogr=True), g("b", 5000, dogr=False)]
    assert adlar(sirala(veri, "tum", [RESMI], SIMDI)) == ["a"]


def test_diger_tahtalarda_dogrulanmamis_etiketle_var():
    veri = [g("a", 900, dogr=True), g("b", 5000, dogr=False)]
    for kapsam in ("gunluk", "haftalik", "aylik"):
        s = sirala(veri, kapsam, [RESMI], SIMDI)
        assert adlar(s) == ["b", "a"], kapsam
        assert [r["dogrulandi"] for r in s] == [False, True]
    assert "Doğrulanmadı" in tahta_metni(sirala(veri, "gunluk", [RESMI], SIMDI), "gunluk", "tr")
    assert "Unverified" in tahta_metni(sirala(veri, "gunluk", [RESMI], SIMDI), "gunluk", "en")
    assert "Doğrulanmadı" not in tahta_metni(sirala(veri, "tum", [RESMI], SIMDI), "tum", "tr")


def test_donem_sinirlari():
    veri = [g("bugun", 1, "2026-12-13T00:00:00Z", True), g("dun", 2, "2026-12-12T23:59:59Z", True),
            g("pzt", 3, "2026-12-07T00:00:00Z", True), g("onceki_hafta", 4, "2026-12-06T23:59:59Z", True),
            g("ay_basi", 5, "2026-12-01T00:00:00Z", True), g("onceki_ay", 6, "2026-11-30T23:59:59Z", True)]
    assert set(adlar(sirala(veri, "gunluk", [RESMI], SIMDI))) == {"bugun"}
    assert set(adlar(sirala(veri, "haftalik", [RESMI], SIMDI))) == {"bugun", "dun", "pzt"}
    assert set(adlar(sirala(veri, "aylik", [RESMI], SIMDI))) == {"bugun", "dun", "pzt", "onceki_hafta", "ay_basi"}
    assert len(sirala(veri, "tum", [RESMI], SIMDI)) == 6
    pazartesi = datetime(2026, 12, 7, 15, 0, tzinfo=timezone.utc)
    assert kapsam_basi("haftalik", pazartesi) == datetime(2026, 12, 7, tzinfo=timezone.utc)


def test_cihaz_basina_tek_satir_en_iyi_puan():
    veri = [g("a", 100, "2026-12-13T01:00:00Z"), g("a", 300, "2026-12-13T02:00:00Z"), g("a", 200, "2026-12-13T03:00:00Z")]
    s = sirala(veri, "gunluk", [RESMI], SIMDI)
    assert len(s) == 1 and s[0]["puan"] == 300


def test_esitlikte_dogrulanmis_once_sonra_eski_gonderen():
    veri = [g("x", 500, "2026-12-13T05:00:00Z"), g("y", 500, "2026-12-13T06:00:00Z", True), g("z", 500, "2026-12-13T04:00:00Z")]
    assert adlar(sirala(veri, "gunluk", [RESMI], SIMDI)) == ["y", "z", "x"]


def test_gecersiz_kayitlar_atilir():
    kotu = [g("a", float("nan")), g("b", -1), g("c", True), g("d", "900"), g("e", 5, zaman="bozuk"),
            g("f", 5, zaman="2026-12-14T10:00:00Z"), g("", 5), g(None, 5), dict(puan=5)]
    assert sirala(kotu, "gunluk", [RESMI], SIMDI) == []
    assert sirala([g("ok", 5)], "gunluk", [RESMI], SIMDI)[0]["takma_ad"] == "ok"
    assert len(sirala([g("sinirda", 5, "2026-12-13T10:04:00Z")], "gunluk", [RESMI], SIMDI)) == 1   # 5 dk tolerans


def test_dogrulandi_kurali_test_VE_resmi_hash():
    assert dogrulandi_mi(g("a", 1, dogr=True), [RESMI])
    assert not dogrulandi_mi(g("a", 1, dogr=True), ["c" * 64])                        # bilinmeyen surum
    assert not dogrulandi_mi(g("a", 1, dogr=True, test_gecti=False), [RESMI])         # test gecilmedi
    assert not dogrulandi_mi(g("a", 1, dogr=True, test_gecti="true"), [RESMI])        # metin 'true' sayilmaz
    assert not dogrulandi_mi(g("a", 1, dogr=True, exe_sha256=""), [RESMI])
    assert not dogrulandi_mi(g("a", 1, dogr=True, exe_sha256=None), [RESMI])
    assert not dogrulandi_mi(g("a", 1, dogr=True), [])
    assert dogrulandi_mi(g("a", 1, dogr=True, exe_sha256=RESMI.upper() + " "), [RESMI])  # buyuk/kucuk, bosluk farki


def test_ad_temizleme():
    assert ad_temizle("<script>alert(1)</script>") == "scriptalert(1)/script"
    assert ad_temizle("") == "anonim" and ad_temizle(None) == "anonim" and ad_temizle("  \x00\n ") == "anonim"
    assert len(ad_temizle("x" * 100)) == 24 and ad_temizle("a   b\tc") == "a b c"


def test_cikti_gizlilik_ve_json():
    s = tum_tahtalar([g("gizli-cihaz-id", 10, dogr=True, ad="Ali")], [RESMI], SIMDI)
    metin = json.dumps(s)                                   # JSON'a cevrilebilmeli
    assert "gizli-cihaz-id" not in metin and "exe_sha256" not in metin and set(s["tahtalar"]) == set(siralama.KAPSAMLAR)


def test_en_cok_siniri_ve_bos_tahta():
    veri = [g(f"c{i}", i) for i in range(10)]
    assert len(sirala(veri, "gunluk", [], SIMDI, en_cok=3)) == 3
    assert "Henüz kayıt yok." in tahta_metni([], "tum", "tr") and "No entries yet." in tahta_metni([], "tum", "en")


def test_dil_anahtarlari_esit():
    assert set(METIN["tr"]) == set(METIN["en"])


# ---------------- SHA-256 ----------------
def test_sha256_bilinen_deger_ve_parcali_okuma():
    with tempfile.TemporaryDirectory() as k:
        yol = os.path.join(k, "abc.bin")
        open(yol, "wb").write(b"abc")
        assert surum.dosya_sha256(yol) == "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
        buyuk = os.path.join(k, "buyuk.bin")
        veri = os.urandom(3 * 1024 * 1024 + 123)
        open(buyuk, "wb").write(veri)
        assert surum.dosya_sha256(buyuk, parca=4096) == hashlib.sha256(veri).hexdigest()
        assert surum.sums_satiri(yol).endswith(" *abc.bin")


def test_sha256_karsilastirma():
    h = "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
    assert surum.esit_mi(h, h.upper() + "\n") and not surum.esit_mi(h, "0" * 64) and not surum.esit_mi(h, "")


def test_calisan_program_hash_uretilir():
    h = surum.calisan_sha256()
    assert len(h) == 64 and all(c in "0123456789abcdef" for c in h)


def test_hash_sahte_gonderilebilir_gercegi():
    """Belgeleme testi: hash tek basina hile engellemez; bu yuzden 'dogrulandi' hash VE sunucu zamanli test ister."""
    sahte = g("hileci", 99999, dogr=False, exe_sha256=RESMI)          # resmi hash'i kopyalamis ama test gecmemis
    assert not dogrulandi_mi(sahte, [RESMI])


if __name__ == "__main__":
    hatalar = 0
    for ad, f in sorted(globals().items()):
        if ad.startswith("test_") and callable(f):
            try:
                f(); print(f"  gecti  {ad}")
            except Exception as e:
                hatalar += 1; print(f"  HATA   {ad}: {type(e).__name__}: {e}")
    print("\nTum testler gecti." if not hatalar else f"\n{hatalar} test basarisiz.")
    raise SystemExit(1 if hatalar else 0)
