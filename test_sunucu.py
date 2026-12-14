# -*- coding: utf-8 -*-
"""Sunucu istemcisi ve kurallari icin cevrimdisi testler (gercek ag kullanmaz). Calistir: python test_sunucu.py"""
import json, os, re, tempfile, time
from datetime import datetime, timezone

import sunucu_istemci as si
from sunucu_istemci import GONDERIM_ALANLARI, Ham, Istemci, SunucuHatasi, alanlar, deger

KURALLAR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sunucu", "firestore.rules")


class SahteAg:
    """http_istek yerine gecer: her istegi kaydeder, URL parcasina gore hazir yanit verir."""
    def __init__(self, yanitlar):
        self.yanitlar, self.cagrilar = yanitlar, []

    def __call__(self, url, yontem="GET", baslik=None, govde=None, zaman=20):
        self.cagrilar.append(dict(url=url, yontem=yontem, baslik=baslik or {}, govde=govde))
        for parca, yanit in self.yanitlar:
            if parca in url:
                return yanit
        raise AssertionError("beklenmeyen istek: " + url)


GIRIS = ("accounts:signUp", (200, {"localId": "u123", "idToken": "T1", "refreshToken": "R1", "expiresIn": "3600"}))
SON = "2026-12-13T10:00:00.123456Z"
MEYDAN_OKU = ("documents/meydan/u123", (200, {"fields": {"son": {"timestampValue": SON}}}))
COMMIT = ("documents:commit", (200, {"writeResults": [{}]}))
TEMEL = dict(takma_ad="Ali", exe_sha256="a" * 64, surum="1.0", os="Windows 10", cpu="Pentium", gpu="ATI",
             ram_gb=2.0, vram_gb=0.5, model="Qwen2.5 0.5B", hiz=3.1, olcum_turu="tahmin")


def hazir(ag=None):
    ag = ag or SahteAg([GIRIS, MEYDAN_OKU, COMMIT])
    i = Istemci("KEY", "proje-x", http=ag)
    i.anonim_giris()
    return i, ag


def test_deger_kodlama():
    assert deger("a") == {"stringValue": "a"} and deger(True) == {"booleanValue": True}
    assert deger(5) == {"integerValue": "5"} and deger(2.5) == {"doubleValue": 2.5} and deger(None) == {"nullValue": None}
    assert deger(datetime(2026, 12, 13, 10, 0, tzinfo=timezone.utc)) == {"timestampValue": "2026-12-13T10:00:00Z"}
    assert deger(datetime(2026, 12, 13, 10, 0)) == {"timestampValue": "2026-12-13T10:00:00Z"}
    assert deger(Ham({"timestampValue": "x"})) == {"timestampValue": "x"}
    for kotu in (float("nan"), float("inf")):
        try:
            deger(kotu); assert False
        except ValueError:
            pass
    try:
        deger([1]); assert False
    except TypeError:
        pass
    assert alanlar({"a": 1, "b": "x"}) == {"a": {"integerValue": "1"}, "b": {"stringValue": "x"}}


def test_kurallar_ve_istemci_ayni_alanlari_kullanir():
    metin = open(KURALLAR, encoding="utf-8").read()
    listeler = [set(re.findall(r"'([a-z0-9_]+)'", m)) for m in re.findall(r"keys\(\)\.(?:hasOnly|hasAll)\(\[(.*?)\]\)", metin, re.S)]
    gonderim = [l for l in listeler if "cihaz_id" in l]
    assert len(gonderim) == 2 and all(l == set(GONDERIM_ALANLARI) for l in gonderim), gonderim
    assert set(TEMEL) | {"cihaz_id", "zaman", "meydan_baslangic"} == set(GONDERIM_ALANLARI)


def test_kurallar_temel_saglik():
    m = open(KURALLAR, encoding="utf-8").read()
    kod = re.sub(r"//[^\n]*", "", m)                                    # yorumlari at
    assert "rules_version = '2'" in kod and "service cloud.firestore" in kod
    assert kod.count("{") == kod.count("}") and kod.count("(") == kod.count(")") and kod.count("[") == kod.count("]")
    assert "if true" not in kod and not re.search(r"allow\s+[^;]*write[^;]*:\s*if\s+true", kod)
    assert re.search(r"match /gonderimler/\{id\}\s*\{\s*allow create: if girisli\(\) && gecerliGonderim\(request\.resource\.data\);"
                     r"\s*allow get, list, update, delete: if false;", kod)       # okunamaz, degistirilemez, silinemez
    assert "getAfter(" in kod and "request.time" in kod and "duration.value(10, 'm')" in kod
    for yasak in ("puan", "test_gecti", "dogrulandi"):                  # istemci bu alanlari yazamaz
        assert f"'{yasak}'" not in kod, yasak


def test_anonim_giris_ve_kayit():
    i, ag = hazir()
    assert i.uid == "u123" and i.token() == "T1"
    c = ag.cagrilar[0]
    assert c["yontem"] == "POST" and "key=KEY" in c["url"] and c["govde"] == {"returnSecureToken": True}


def test_token_suresi_dolunca_yenilenir():
    ag = SahteAg([GIRIS, ("securetoken.googleapis.com", (200, {"user_id": "u123", "id_token": "T2", "refresh_token": "R2", "expires_in": "3600"}))])
    i, _ = hazir(ag)
    i.bitis = time.time() - 1
    assert i.token() == "T2" and i.yenileme == "R2"
    assert ag.cagrilar[-1]["govde"] == {"grant_type": "refresh_token", "refresh_token": "R1"}


def test_meydan_baslat_istek_bicimi():
    i, ag = hazir()
    assert i.meydan_baslat() == SON and i.meydan_son == SON
    commit = [c for c in ag.cagrilar if "documents:commit" in c["url"]][0]
    w = commit["govde"]["writes"][0]
    assert w["update"]["name"] == "projects/proje-x/databases/(default)/documents/meydan/u123"
    assert w["updateTransforms"] == [{"fieldPath": "son", "setToServerValue": "REQUEST_TIME"}]
    assert commit["baslik"]["Authorization"] == "Bearer T1"
    assert [c for c in ag.cagrilar if c["yontem"] == "GET"][0]["baslik"]["Authorization"] == "Bearer T1"


def test_gonderim_toplu_istek_bicimi():
    i, ag = hazir()
    i.meydan_baslat()
    i.gonder(TEMEL)
    w = [c for c in ag.cagrilar if "documents:commit" in c["url"]][-1]["govde"]["writes"]
    assert len(w) == 2                                                   # sinir belgesi + sonuc: tek istek (batch)
    assert w[0]["update"]["name"].endswith("/sinir_gonderim/u123")
    sonuc = w[1]
    assert "/gonderimler/" in sonuc["update"]["name"] and sonuc["currentDocument"] == {"exists": False}
    assert sonuc["updateTransforms"] == [{"fieldPath": "zaman", "setToServerValue": "REQUEST_TIME"}]
    f = sonuc["update"]["fields"]
    assert set(f) | {"zaman"} == set(GONDERIM_ALANLARI)                  # tam olarak kurallardaki alanlar
    assert f["cihaz_id"] == {"stringValue": "u123"} and f["meydan_baslangic"] == {"timestampValue": SON}
    assert f["ram_gb"] == {"doubleValue": 2.0} and f["takma_ad"] == {"stringValue": "Ali"}


def test_gonder_meydansiz_hata():
    i, _ = hazir()
    try:
        i.gonder(TEMEL); assert False
    except SunucuHatasi as e:
        assert e.kod == "MEYDAN_YOK"


def test_hata_esleme():
    ag = SahteAg([GIRIS, ("documents:commit", (403, {"error": {"code": 403, "message": "Missing or insufficient permissions.", "status": "PERMISSION_DENIED"}}))])
    i, _ = hazir(ag)
    try:
        i.commit([{}]); assert False
    except SunucuHatasi as e:
        assert e.reddedildi and e.durum == 403 and "PERMISSION_DENIED" in e.kod
    ag2 = SahteAg([GIRIS, ("documents:commit", (400, {"error": {"status": "INVALID_ARGUMENT", "message": "kotu"}}))])
    i2, _ = hazir(ag2)
    try:
        i2.commit([{}]); assert False
    except SunucuHatasi as e:
        assert not e.reddedildi                                          # 400 kural reddi degil, bizim hatamiz


def test_oturum_kaydet_yukle():
    with tempfile.TemporaryDirectory() as k:
        yol = os.path.join(k, "alt", "oturum.json")
        ag = SahteAg([GIRIS, ("securetoken.googleapis.com", (200, {"user_id": "u123", "id_token": "T9", "refresh_token": "R1", "expires_in": "3600"}))])
        i = Istemci("KEY", "proje-x", oturum_dosyasi=yol, http=ag)
        i.anonim_giris()
        assert json.load(open(yol))["uid"] == "u123"
        j = Istemci("KEY", "proje-x", oturum_dosyasi=yol, http=ag)
        assert j.oturum_yukle() and j.uid == "u123" and j.token() == "T9"
        assert not Istemci("KEY", "baska-proje", oturum_dosyasi=yol, http=ag).oturum_yukle()   # baska projenin oturumu kullanilmaz
        assert not Istemci("KEY", "proje-x", oturum_dosyasi=os.path.join(k, "yok.json"), http=ag).oturum_yukle()


def test_ayardan():
    with tempfile.TemporaryDirectory() as k:
        yol = os.path.join(k, "a.json")
        json.dump({"apiKey": "BURAYA_X", "projectId": "BURAYA_Y"}, open(yol, "w"))
        try:
            Istemci.ayardan(yol); assert False
        except ValueError:
            pass
        json.dump({"apiKey": "AIza123", "projectId": "flex-1"}, open(yol, "w"))
        i = Istemci.ayardan(yol)
        assert i.api_key == "AIza123" and i.proje == "flex-1"


def test_baglanti_hatasi_sunucu_hatasi_olur():
    import urllib.error
    eski = si.urllib.request.urlopen
    si.urllib.request.urlopen = lambda *a, **k: (_ for _ in ()).throw(urllib.error.URLError("yok"))
    try:
        si.http_istek("https://ornek.invalid/"); assert False
    except SunucuHatasi as e:
        assert e.kod == "BAGLANTI" and e.durum == 0
    finally:
        si.urllib.request.urlopen = eski


def _fabrika(ag_olustur):
    def f():
        i = Istemci("KEY", "proje-x", http=ag_olustur())
        i.anonim_giris(); i.meydan_baslat()
        return i
    return f


def test_canli_test_betigi_her_seyi_kabul_eden_sunucuyu_yakalar():
    """Kurallar yanlislikla cok gevsekse (hile kabul ediliyorsa) betik KALDI demeli."""
    import sunucu_testi as st
    s = st.testleri_calistir(_fabrika(lambda: SahteAg([GIRIS, MEYDAN_OKU, COMMIT, ("documents/", (200, {}))])))
    assert s[0][3] is True                                           # gecerli gonderim: kabul beklenir, kabul edildi
    assert not any(x[3] for x in s[1:]), [x[0] for x in s[1:] if x[3]]   # hile vakalarinin HICBIRI gecmemeli
    assert len(s) == len(st.VAKALAR)
    # Her vaka hatasiz kurulabilmeli: kabul eden sahte sunucuda hepsi 'kabul' donmeli (programlama hatasi = 'hata')
    assert all(x[2] == "kabul" for x in s), [(x[0], x[2]) for x in s if x[2] != "kabul"]


def test_canli_test_betigi_her_seyi_reddeden_sunucuyu_yakalar():
    """Kurallar cok siki ise (gecerli gonderim reddediliyorsa) betik bunu ilk vakada gostermeli ve ipucu vermeli."""
    import sunucu_testi as st
    red = (403, {"error": {"code": 403, "message": "Missing or insufficient permissions.", "status": "PERMISSION_DENIED"}})
    s = st.testleri_calistir(_fabrika(lambda: SahteAg([GIRIS, MEYDAN_OKU, ("documents:commit", red), ("documents/", red)])))
    assert s[0][3] is False and s[0][2] == "red"
    assert "reddedildi" in st.ipucu(s)


def test_canli_test_betigi_kural_reddini_baska_hatadan_ayirir():
    import sunucu_testi as st
    bozuk = (400, {"error": {"code": 400, "message": "Invalid JSON", "status": "INVALID_ARGUMENT"}})
    s = st.testleri_calistir(_fabrika(lambda: SahteAg([GIRIS, MEYDAN_OKU, ("documents:commit", bozuk), ("documents/", bozuk)])))
    assert isinstance(s[1][2], tuple) and s[1][2][0] == "hata" and not s[1][3]      # 400 = 'red' sayilmaz


def test_on_kontrol_aciklamalari():
    import sunucu_testi as st
    def yap(yanit):
        return st.on_kontrol(lambda: (_ for _ in ()).throw(SunucuHatasi(*yanit)))
    assert "Anonymous" in yap((400, "OPERATION_NOT_ALLOWED", "INVALID_ARGUMENT"))
    assert "apiKey" in yap((400, "API key not valid. Please pass a valid API key.", "INVALID_ARGUMENT"))
    assert "veritaban" in yap((404, "database (default) does not exist", "NOT_FOUND"))
    assert "bağlantı" in yap((0, "yok", "BAGLANTI"))
    assert "kurallar" in yap((403, "Missing or insufficient permissions.", "PERMISSION_DENIED"))
    assert st.on_kontrol(lambda: None) is None
    assert "bulunamadı" in st.on_kontrol(lambda: (_ for _ in ()).throw(FileNotFoundError()))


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
