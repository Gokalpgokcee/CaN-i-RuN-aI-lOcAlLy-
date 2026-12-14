# -*- coding: utf-8 -*-
"""Yonetici betigi, puan hesabi, GitHub is akisi ve site testleri. Calistir: python test_yonetici.py"""
import json, os, shutil, subprocess, sys, tempfile
from datetime import datetime, timedelta, timezone

KOK = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(KOK, "yonetici"))
import puan
import isleme
from isleme import durum_guncelle, isle, kimlik_hash, tahtalar_olustur, yeni_gonderimler

TUZ = "t" * 32
RESMI = "a" * 64
SIMDI = datetime(2026, 12, 13, 12, 0, tzinfo=timezone.utc)


def ham(**kw):
    """Firestore'dan gelen bir gonderimi taklit eder."""
    d = dict(cihaz_id="uid-ali", takma_ad="Ali", zaman=datetime(2026, 12, 13, 10, 0, 10, tzinfo=timezone.utc),
             meydan_baslangic=datetime(2026, 12, 13, 10, 0, 0, tzinfo=timezone.utc), exe_sha256=RESMI, surum="1.0",
             os="Windows 11", cpu="Ryzen 5", gpu="NVIDIA GeForce RTX 4060", ram_gb=32.0, vram_gb=8.0,
             model="Llama 3.1 8B", hiz=40.0, olcum_turu="test")
    d.update(kw)
    return d


# ---------------- puan ----------------
def test_puan_formulu():
    assert puan.flex_puani(ham(model="Llama 3.3 70B", hiz=6.0, ram_gb=64.0)) == 4060.0        # 100*40 + 10*6
    assert puan.flex_puani(ham(model="Qwen2.5 0.5B", hiz=3.0, ram_gb=2.0, gpu="ATI", vram_gb=0.0)) == 70.0
    assert puan.flex_puani(ham(hiz=500.0)) == puan.flex_puani(ham(hiz=100.0))                 # hiz tavani
    assert puan.flex_puani(ham(model="llama 3.1 8b")) == puan.flex_puani(ham(model="Llama 3.1 8B"))


def test_gecerlilik_makul_ve_makul_degil():
    assert puan.gecerlilik(ham()) is None
    assert puan.gecerlilik(ham(model="Sahte Model 999B")) == "model_bilinmiyor"
    assert puan.gecerlilik(ham(model="Llama 3.3 70B", ram_gb=2.0, vram_gb=0.5, gpu="ATI Radeon HD 4300")) == "model_sigmaz"
    assert puan.gecerlilik(ham(hiz=0)) == "hiz_yok" and puan.gecerlilik(ham(hiz=-3)) == "hiz_yok"
    assert puan.gecerlilik(ham(hiz=float("nan"))) == "sayi_hatasi" and puan.gecerlilik(ham(ram_gb="32")) == "sayi_hatasi"
    assert puan.gecerlilik(ham(hiz=True)) == "sayi_hatasi"
    # 2 GB RAM'li eski PC'de 8B model 40 tok/sn: fizik disi
    assert puan.gecerlilik(ham(ram_gb=2.0, vram_gb=0.0, gpu="ATI Radeon HD 4300", model="Qwen2.5 0.5B", hiz=900.0)) == "hiz_imkansiz"
    assert puan.gecerlilik(ham(ram_gb=2.0, vram_gb=0.0, gpu="ATI Radeon HD 4300", model="Qwen2.5 0.5B", hiz=3.0)) is None


def test_eski_gpu_hizlandirma_sayilmaz():
    # 0.5 GB VRAM'li eski kart: GPU hizi iddiasi reddedilir, ama CPU hizi makulse kabul edilir
    eski = dict(ram_gb=8.0, vram_gb=0.5, gpu="ATI Radeon HD 4300/4500 Series", model="Gemma 2 2B")
    assert puan.gecerlilik(ham(hiz=500.0, **eski)) == "hiz_imkansiz" and puan.gecerlilik(ham(hiz=10.0, **eski)) is None


def test_sunucu_zamanli_test():
    t0 = datetime(2026, 12, 13, 10, 0, 0, tzinfo=timezone.utc)
    ok = lambda sn, **kw: puan.test_gecti_mi(ham(meydan_baslangic=t0, zaman=t0 + timedelta(seconds=sn), **kw))
    assert ok(10, hiz=40.0)                                  # 128 token / 40 tok/sn = 3.2 sn <= 10 sn
    assert not ok(1, hiz=40.0)                               # cok hizli gonderim: iddia edilen hiza yetmez
    assert not ok(0, hiz=40.0) and not ok(-5, hiz=40.0)      # sure olmaz / negatif
    assert not ok(1801, hiz=40.0)                            # 30 dakikadan eski meydan
    assert ok(1800, hiz=0.1) and not ok(1200, hiz=0.1)      # 0.1 tok/sn icin 128 token >= 1280 sn gerekir
    assert not ok(10, hiz=40.0, olcum_turu="tahmin")         # tahmin 'test' sayilmaz
    assert not ok(10, hiz=0) and not ok(10, hiz=None)
    assert not puan.test_gecti_mi(ham(meydan_baslangic="bozuk"))


# ---------------- isleme ----------------
def test_isle_kabul_ve_gizlilik():
    k, neden = isle(ham(), TUZ)
    assert neden is None and k["takma_ad"] == "Ali" and k["test_gecti"] is True and k["puan"] > 0
    cikti = json.dumps(k)
    assert "uid-ali" not in cikti and k["cihaz_id"] == kimlik_hash("uid-ali", TUZ) and len(k["cihaz_id"]) == 16
    assert kimlik_hash("uid-ali", TUZ) != kimlik_hash("uid-ali", "u" * 32) and kimlik_hash("uid-ali", TUZ) != kimlik_hash("uid-veli", TUZ)
    for yok in ("os", "cpu", "gpu", "ram_gb"):                # donanim ayrintilari yayinlanan duruma girmez
        assert yok not in k


def test_isle_red_nedenleri():
    assert isle(ham(takma_ad="__test__"), TUZ) == (None, "test")
    assert isle(ham(cihaz_id=""), TUZ) == (None, "kimlik_yok")
    assert isle(ham(model="yok"), TUZ) == (None, "model_bilinmiyor")
    assert isle(ham(), TUZ, frozenset({kimlik_hash("uid-ali", TUZ)})) == (None, "yasakli")
    assert isle(ham(zaman="bozuk"), TUZ)[1] == "zaman_bozuk"
    try:
        isle(ham(), "kisa"); assert False
    except ValueError:
        pass


def test_isle_ad_temizleme():
    assert isle(ham(takma_ad="<b>Ali</b>"), TUZ)[0]["takma_ad"] == "bAli/b"


def kayit(cihaz, puan_, gun="2026-12-13", test=True, h=RESMI):
    return dict(cihaz_id=cihaz, takma_ad=cihaz, puan=puan_, zaman=f"{gun}T09:00:00+00:00", model="M", hiz=10.0,
                test_gecti=test, exe_sha256=h)


def test_durum_guncelle():
    d = durum_guncelle({}, [kayit("a", 100), kayit("a", 300), kayit("a", 200, test=False)], SIMDI)
    assert sorted((k["puan"], k["test_gecti"]) for k in d["son"]) == [(200, False), (300, True)]   # gun+dogrulama basina en iyi
    assert d["gecmis"]["a"]["puan"] == 300
    d2 = durum_guncelle(d, [kayit("a", 250)], SIMDI)
    assert d2["gecmis"]["a"]["puan"] == 300                                                        # daha dusuk puan gecmisi bozmaz
    d3 = durum_guncelle(d2, [kayit("a", 900, gun="2026-12-14")], SIMDI)
    assert d3["gecmis"]["a"]["puan"] == 900
    eski = durum_guncelle({}, [kayit("b", 5, gun="2026-10-01")], SIMDI)                            # 35 gunden eski atilir
    assert eski["son"] == [] and eski["gecmis"]["b"]["puan"] == 5                                  # ama tum zamanlar icin korunur


def test_tahtalar_kurallar():
    d = durum_guncelle({}, [kayit("dogru", 500), kayit("sahte", 99999, test=False, h="b" * 64), kayit("eski_dogru", 700, gun="2026-12-01")], SIMDI)
    t = tahtalar_olustur(d, [RESMI], SIMDI)
    assert [r["takma_ad"] for r in t["tum"]] == ["eski_dogru", "dogru"]                            # tum zamanlar: sadece dogrulanmis
    assert [r["takma_ad"] for r in t["gunluk"]] == ["sahte", "dogru"]                              # diger: hepsi, etiketli
    assert [r["dogrulandi"] for r in t["gunluk"]] == [False, True]
    assert "eski_dogru" in [r["takma_ad"] for r in t["aylik"]] and "eski_dogru" not in [r["takma_ad"] for r in t["haftalik"]]
    assert tahtalar_olustur(d, [], SIMDI)["tum"] == []                                             # hash listesi bos -> kimse dogrulanmaz


# ---------------- Firestore okuma (sahte db) ----------------
class SahteBelge:
    def __init__(self, d): self.d = d
    def to_dict(self): return self.d


class SahteSorgu:
    def __init__(self, belgeler, imlec=None, limit=None):
        self.belgeler, self.imlec, self._limit = belgeler, imlec, limit
    def order_by(self, alan):
        assert alan == "zaman"; return SahteSorgu(sorted(self.belgeler, key=lambda b: b["zaman"]), self.imlec, self._limit)
    def where(self, filter):
        return SahteSorgu([b for b in self.belgeler if b["zaman"] > filter.deger], self.imlec, self._limit)
    def limit(self, n): return SahteSorgu(self.belgeler, self.imlec, n)
    def stream(self): return [SahteBelge(b) for b in self.belgeler[: self._limit]]


class SahteFiltre:
    def __init__(self, alan, op, deger): assert (alan, op) == ("zaman", ">"); self.deger = deger


class SahteDb:
    def __init__(self, belgeler): self.belgeler = belgeler
    def collection(self, ad): assert ad == "gonderimler"; return SahteSorgu(self.belgeler)


def test_yeni_gonderimler_imlec():
    z = lambda m: datetime(2026, 12, 13, 10, m, tzinfo=timezone.utc)
    db = SahteDb([dict(zaman=z(m), n=m) for m in (5, 1, 3)])
    b, im = yeni_gonderimler(db, None, limit=2, filtre_sinifi=SahteFiltre)
    assert [x["n"] for x in b] == [1, 3] and im == z(3)                                            # en eski iki belge
    b2, im2 = yeni_gonderimler(db, im, limit=2, filtre_sinifi=SahteFiltre)
    assert [x["n"] for x in b2] == [5] and im2 == z(5)                                             # imlecten sonrasi
    b3, im3 = yeni_gonderimler(db, im2, limit=2, filtre_sinifi=SahteFiltre)
    assert b3 == [] and im3 == im2                                                                 # yeni yoksa imlec degismez


def test_uctan_uca_calistir():
    import guncelle
    with tempfile.TemporaryDirectory() as k:
        for ad in ("DURUM", "HASHLER", "YASAKLI", "TAHTALAR"):
            setattr(guncelle, ad, os.path.join(k, os.path.basename(getattr(guncelle, ad))))
        json.dump([RESMI], open(guncelle.HASHLER, "w"))
        belgeler = [ham(zaman=datetime(2026, 12, 13, 10, 0, 10, tzinfo=timezone.utc)),
                    ham(cihaz_id="uid-test", takma_ad="__test__", zaman=datetime(2026, 12, 13, 10, 5, tzinfo=timezone.utc)),
                    ham(cihaz_id="uid-hileci", takma_ad="Hileci", model="Llama 3.3 70B", ram_gb=2.0, vram_gb=0.0,
                        gpu="ATI", zaman=datetime(2026, 12, 13, 10, 6, tzinfo=timezone.utc))]

        class Db(SahteDb):
            def collection(self, ad): return SahteSorgu(self.belgeler)
        # guncelle, FieldFilter'i google paketinden ister: sahte siniflarla yerine koy
        orijinal = isleme.yeni_gonderimler
        isleme.yeni_gonderimler = lambda db, imlec, limit=500, filtre_sinifi=None: orijinal(db, imlec, limit, SahteFiltre)
        try:
            assert guncelle.calistir(Db(belgeler), TUZ, SIMDI) == 2                                # durum + tahtalar yazildi
            t = json.load(open(guncelle.TAHTALAR))["tahtalar"]
            assert [r["takma_ad"] for r in t["tum"]] == ["Ali"] and t["tum"][0]["dogrulandi"] is True
            icerik = open(guncelle.TAHTALAR).read() + open(guncelle.DURUM).read()
            assert "uid-ali" not in icerik and "uid-hileci" not in icerik and "Hileci" not in icerik   # kimlik yok, hileci elendi
            assert guncelle.calistir(Db(belgeler), TUZ, SIMDI) == 0                                # yeni belge yok: dosya degismez, commit olmaz
            belgeler.append(ham(cihaz_id="uid-veli", takma_ad="Veli", zaman=datetime(2026, 12, 13, 11, 0, tzinfo=timezone.utc),
                                meydan_baslangic=datetime(2026, 12, 13, 10, 59, 30, tzinfo=timezone.utc), hiz=20.0))
            assert guncelle.calistir(Db(belgeler), TUZ, SIMDI) >= 1
            assert {r["takma_ad"] for r in json.load(open(guncelle.TAHTALAR))["tahtalar"]["tum"]} == {"Ali", "Veli"}
        finally:
            isleme.yeni_gonderimler = orijinal


def test_baslangic_dosyalari_gecerli():
    for yol in ("veri/durum.json", "veri/bilinen_hashler.json", "veri/yasakli.json", "docs/tahtalar.json"):
        json.load(open(os.path.join(KOK, yol), encoding="utf-8"))
    t = json.load(open(os.path.join(KOK, "docs/tahtalar.json")))["tahtalar"]
    assert set(t) == {"tum", "aylik", "haftalik", "gunluk"}
    assert ".json" in open(os.path.join(KOK, ".gitignore")).read() and "adminsdk" in open(os.path.join(KOK, ".gitignore")).read()


def test_is_akisi_yaml():
    try:
        import yaml
    except ImportError:
        return                                                    # PyYAML yoksa atla
    d = yaml.safe_load(open(os.path.join(KOK, ".github", "workflows", "guncelle.yml"), encoding="utf-8"))
    tetik = d.get("on", d.get(True))
    assert "schedule" in tetik and "workflow_dispatch" in tetik and d["permissions"]["contents"] == "write"
    adimlar = d["jobs"]["guncelle"]["steps"]
    env = [a for a in adimlar if a.get("env")][0]["env"]
    assert set(env) == {"FIREBASE_SERVICE_ACCOUNT", "ID_TUZU"} and all("secrets." in v for v in env.values())
    metin = open(os.path.join(KOK, ".github", "workflows", "guncelle.yml"), encoding="utf-8").read()
    assert "adminsdk" not in metin and "private_key" not in metin


# ---------------- site (Node varsa) ----------------
def _site_js():
    html = open(os.path.join(KOK, "docs", "index.html"), encoding="utf-8").read()
    return html.split("<script>")[1].split("</script>")[0]


def test_site_guvenlik_ve_yapi():
    html = open(os.path.join(KOK, "docs", "index.html"), encoding="utf-8").read()
    js = _site_js()
    assert "innerHTML" not in js and "document.write" not in js and "eval(" not in js         # takma adlar HTML olarak yorumlanmaz
    assert "textContent" in js and "<script src" not in html and "http://" not in html          # disaridan kod yuklenmez
    assert "Doğrulanmadı" in js and "Unverified" in js and "tahtalar.json" in js


def test_site_mantigi_node_ile():
    if not shutil.which("node"):
        return
    kod = _site_js() + r'''
    const assert = require("assert");
    const m = module.exports;
    assert.strictEqual(m.degisenHarf("can i run ai locally"), "CaN i RuN aI lOcAlLy");
    assert.strictEqual(m.degisenHarf("flex my local ai"), "FlEx My LoCaL aI");
    const t = {tum: [], gunluk: [
      {takma_ad: "<img src=x onerror=alert(1)>", puan: 5000, model: "M", hiz: 12.34, dogrulandi: false},
      {takma_ad: "Ali", puan: 900, model: "M", hiz: null, dogrulandi: true}]};
    let s = m.satirlariHazirla(t, "gunluk", false);
    assert.strictEqual(s.length, 2); assert.strictEqual(s[0].dogrulandi, false); assert.strictEqual(s[0].sira, 1);
    assert.strictEqual(s[0].takma_ad, "<img src=x onerror=alert(1)>");        // ham metin olarak tasinir; sayfa textContent ile gosterir
    s = m.satirlariHazirla(t, "gunluk", true);
    assert.strictEqual(s.length, 1); assert.strictEqual(s[0].takma_ad, "Ali"); assert.strictEqual(s[0].sira, 1);   // filtre sonrasi yeniden numara
    assert.strictEqual(m.satirlariHazirla(t, "tum", false).length, 0);
    assert.strictEqual(m.satirlariHazirla(null, "tum", false).length, 0);
    assert.strictEqual(m.satirlariHazirla({gunluk: [{takma_ad: "x", puan: "1", model: "m", dogrulandi: "true"}]}, "gunluk", false)[0].dogrulandi, false); // 'true' metni dogrulanmis sayilmaz
    assert.deepStrictEqual(Object.keys(m.METIN.tr).sort(), Object.keys(m.METIN.en).sort());
    assert.deepStrictEqual(Object.keys(m.METIN.tr.kapsam), Object.keys(m.METIN.en.kapsam));
    assert.strictEqual(m.METIN.tr.dip.length, m.METIN.en.dip.length);
    console.log("ok");
    '''
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as f:
        f.write(kod)
    try:
        r = subprocess.run(["node", f.name], capture_output=True, text=True, timeout=30)
        assert r.returncode == 0 and "ok" in r.stdout, r.stderr[-500:]
    finally:
        os.unlink(f.name)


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
