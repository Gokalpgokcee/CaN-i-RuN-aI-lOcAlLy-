# -*- coding: utf-8 -*-
"""Cekirdek mantik testleri. Calistir: python test_cekirdek.py"""
import json
import builtins
import ai_uyumluluk
import olcum
from diller import METIN, t
import string
from degerlendir import degerlendir, rapor_metni, modelleri_yukle, amaclar, uyarilar, ollama_uygun, KUANT


t_ = t


def cihaz(**kw):
    d = dict(os_ad="Test", mimari_32=False, cpu="Test CPU", cekirdek=8.0, avx=True, avx2=True,
             ram_toplam=16.0, ram_bos=12.0, disk_toplam=500.0, disk_bos=200.0,
             gpu_ad="Yok", vram=0.0, gpu_satici="yok")
    d.update(kw)
    return d


def durum(sonuc, ad):
    return next(x for x in sonuc if x["model"]["ad"] == ad)


def test_json_gecerli():
    ms = modelleri_yukle()
    adlar = [m["ad"] for m in ms]
    assert len(adlar) == len(set(adlar)), "ayni model adi iki kez var"
    for m in ms:
        for k in ("ad", "ram", "disk", "aciklama", "amac", "ollama"):
            assert k in m, f"{m.get('ad')} icinde {k} eksik"
        assert m["ram"] >= m["disk"], f"{m['ad']}: RAM disk boyutundan az olamaz"
    assert [m["disk"] for m in ms] == sorted(m["disk"] for m in ms)


def test_kullanicinin_eski_pc():
    d = cihaz(mimari_32=True, avx=False, avx2=False, ram_toplam=2.0, ram_bos=0.2, disk_bos=6.0,
              gpu_ad="ATI Radeon HD 4300", gpu_satici="amd")
    assert all(x["durum"] == "CALISMAZ" for x in degerlendir(d))
    t = rapor_metni(d)
    assert t_("tr", "hic_model") in t and t_("tr", "ollama_yok") not in t
    assert not ollama_uygun(d)


def test_guclu_pc_70b_kismi():
    d = cihaz(ram_toplam=256, ram_bos=256, vram=32, gpu_satici="nvidia")
    x = durum(degerlendir(d), "Llama 3.3 70B")
    assert x["mod"] == "kismi" and 0 < x["oran"] <= 0.95
    assert 0.5 < x["hiz"] < 10, x["hiz"]  # saf CPU'dan iyi, tam GPU'dan kotu
    assert durum(degerlendir(d), "Qwen2.5 32B")["mod"] == "gpu"


def test_sadece_cpu_16gb():
    x = degerlendir(cihaz())
    assert durum(x, "Llama 3.1 8B")["durum"] == "CALISIR"
    assert durum(x, "Qwen2.5 32B")["durum"] == "CALISMAZ"


def test_avx_cezasi():
    hizli = durum(degerlendir(cihaz()), "Llama 3.2 3B")["hiz"]
    avx2siz = durum(degerlendir(cihaz(avx2=False)), "Llama 3.2 3B")["hiz"]
    avxsiz = durum(degerlendir(cihaz(avx=False, avx2=False)), "Llama 3.2 3B")["hiz"]
    assert hizli > avx2siz > avxsiz > 0


def test_kuantizasyon():
    d = cihaz(ram_bos=12.0)
    assert durum(degerlendir(d, kuant="q4"), "Llama 3.1 8B")["durum"] == "CALISIR"
    assert durum(degerlendir(d, kuant="q8"), "Llama 3.1 8B")["durum"] != "CALISIR"  # 9*1.8=16.2 GB gerekir
    assert set(KUANT) == {"q4", "q8", "fp16"}


def test_disk_yetmez():
    x = durum(degerlendir(cihaz(disk_bos=2.0)), "Mistral 7B")
    assert x["durum"] == "DISK YETMEZ" and x["hiz"] == 0


def test_amac_filtresi():
    x = degerlendir(cihaz(), amac="kod")
    assert x and all("kod" in r["model"]["amac"] for r in x)
    assert "akil" in amaclar()


def test_32bit_ram_siniri():
    d = cihaz(mimari_32=True, ram_toplam=4.0, ram_bos=3.5, vram=8.0)
    x = degerlendir(d)
    assert durum(x, "Qwen2.5 1.5B")["durum"] == "CALISIR"      # 2.0 GB sinirina sigar
    assert durum(x, "Mistral 7B")["durum"] == "CALISMAZ"       # 32 bitte GPU'ya da guvenilmez
    assert all(r["mod"] == "cpu" for r in x)


def test_sifir_ve_bilinmeyen_degerler():
    d = cihaz(ram_toplam=0.0, ram_bos=0.0, disk_bos=0.0, avx=None, avx2=None)
    assert all(x["durum"] in ("CALISMAZ", "DISK YETMEZ") for x in degerlendir(d))
    rapor_metni(d)  # cokmemeli


def test_dusuk_bos_ram_uyarisi():
    assert any("Boş RAM düşük" in w for w in uyarilar(cihaz(ram_toplam=8.0, ram_bos=1.0)))
    assert any("Free RAM is low" in w for w in uyarilar(cihaz(ram_toplam=8.0, ram_bos=1.0), "en"))
    assert not any("RAM" in w and "düşük" in w for w in uyarilar(cihaz(ram_toplam=8.0, ram_bos=6.0)))


def test_q8_notu_ve_ollama_komutu():
    t = rapor_metni(cihaz(ram_bos=40.0), kuant="q8")
    assert "ollama run" in t and "varsayılan olarak Q4" in t
    assert "downloads Q4 by default" in rapor_metni(cihaz(ram_bos=40.0), kuant="q8", dil="en")


def _girdiler(liste):
    it = iter(liste)
    builtins.input = lambda *_: next(it)


def test_giris_dogrulama():
    gercek = builtins.input
    try:
        _girdiler(["abc", "-5", "1e16", "nan", "300"])
        assert ai_uyumluluk.sayi_sor("Cekirdek", 4, 1, 512) == 300.0   # ilk dort gecersiz, sonuncu gecerli
        _girdiler([""])
        assert ai_uyumluluk.sayi_sor("RAM", 16, 0.25, 4096) == 16.0     # Enter = varsayilan
        _girdiler([""])
        assert ai_uyumluluk.sayi_sor("Bos RAM", 500, 0, 8) == 8.0       # varsayilan sinira indirilir
        _girdiler(["12,5"])
        assert ai_uyumluluk.sayi_sor("RAM", 16, 0.25, 4096) == 12.5     # virgullu sayi
        _girdiler(["9", "7"])
        assert ai_uyumluluk.sayi_sor("Bos RAM", 4, 0, 8) == 7.0         # toplamdan buyuk bos RAM reddedilir
    finally:
        builtins.input = gercek


def test_wmic_bossa_powershell_yedegi():
    gercek = olcum._calistir
    try:
        cagrilar = []
        def sahte(komut, zaman=20):
            cagrilar.append(komut[0])
            return "" if komut[0] == "wmic" else "ATI Radeon HD 4300/4500 Series\r\n"
        olcum._calistir = sahte
        assert olcum._wmic_veya_ps(["wmic", "x"], "ps") == ["ATI Radeon HD 4300/4500 Series"]
        assert cagrilar == ["wmic", "powershell"]
        olcum._calistir = lambda komut, zaman=20: "Name\nNVIDIA GeForce RTX 4060\n"   # wmic calisirsa PowerShell'e gerek yok
        assert olcum._wmic_veya_ps(["wmic", "x"], "ps") == ["NVIDIA GeForce RTX 4060"]
        olcum._calistir = lambda komut, zaman=20: ""
        assert olcum._wmic_veya_ps(["wmic", "x"], "ps") == []                          # ikisi de bossa cokmeden bos liste
    finally:
        olcum._calistir = gercek


def test_en_iyi_gpu_secimi():
    assert olcum.en_iyi_gpu(["Intel(R) UHD Graphics 620", "NVIDIA GeForce MX150"]) == "NVIDIA GeForce MX150"
    assert olcum.en_iyi_gpu(["Intel(R) HD Graphics", "AMD Radeon RX 6600"]) == "AMD Radeon RX 6600"
    assert olcum.en_iyi_gpu(["Microsoft Basic Display Adapter", "Intel(R) HD Graphics"]) == "Intel(R) HD Graphics"
    assert olcum.satici_tahmin("ATI Radeon HD 4300/4500 Series") == "amd"


def test_diller_ayni_anahtar_ve_alanlar():
    tr, en = METIN["tr"], METIN["en"]
    assert set(tr) == set(en), set(tr) ^ set(en)
    alan = lambda s: sorted(f for _, f, _, _ in string.Formatter().parse(s) if f)
    for k in tr:
        assert alan(tr[k]) == alan(en[k]), f"{k}: TR ve EN yer tutucular farkli"


def test_modellerde_iki_dil_aciklama():
    for m in modelleri_yukle():
        assert m["aciklama"].strip() and m["aciklama_en"].strip(), m["ad"]


def test_rapor_tum_dil_ve_kombinasyonlar():
    cihazlar = [cihaz(), cihaz(mimari_32=True, avx=False, avx2=False, ram_bos=0.3, gpu_satici="amd"),
                cihaz(ram_toplam=256, ram_bos=256, vram=32, gpu_satici="nvidia")]
    for d in cihazlar:
        for dil in ("tr", "en"):
            for kuant in KUANT:
                for amac in [None] + amaclar():
                    r = rapor_metni(d, amac, kuant, dil)
                    assert r.count("\n") > 10 and "{" not in r and "}" not in r, (dil, kuant, amac)


def test_tablo_satirlari_ve_en_guclu():
    from degerlendir import tablo_satirlari, en_guclu, ollama_komutu
    s = tablo_satirlari(cihaz(), None, "q4", "en")
    assert len(s) == 27 and all(r["aciklama"] and r["durum_etiket"] for r in s)
    assert {r["durum"] for r in s} <= {"CALISIR", "ZORLANIR", "DISK YETMEZ", "CALISMAZ"}
    en = en_guclu(degerlendir(cihaz()))
    assert en and ollama_komutu(en) == "ollama run " + en["ollama"]
    assert en_guclu(degerlendir(cihaz(ram_bos=0.1))) is None


def test_sayi_dogrula_ortak():
    from degerlendir import sayi_dogrula, aralik_metni
    assert sayi_dogrula("12,5", 0, 100) == 12.5 and sayi_dogrula(" 7 ", 1) == 7
    for kotu, neden in (("abc", "sayi"), ("", "sayi"), ("nan", "aralik"), ("-1", "aralik"), ("101", "aralik")):
        try:
            sayi_dogrula(kotu, 0, 100); assert False, kotu
        except ValueError as e:
            assert str(e) == neden, (kotu, str(e))
    assert aralik_metni(1, 100000) == "1 - 100.000" and aralik_metni(0.25, 4096) == "0.25 - 4.096"


def test_sistem_dili_tr_en():
    import os, diller
    eski = {k: os.environ.get(k) for k in ("LC_ALL", "LANG")}
    try:
        os.environ["LC_ALL"] = "tr_TR.UTF-8"; assert diller.sistem_dili() == "tr"
        os.environ["LC_ALL"] = "de_DE.UTF-8"; assert diller.sistem_dili() == "en"
        os.environ["LC_ALL"] = ""; os.environ["LANG"] = ""; assert diller.sistem_dili() in ("tr", "en")
    finally:
        for k, v in eski.items():
            os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)


def test_gpu_hizlandirma_kurali():
    from degerlendir import gpu_hizlandirir, efektif_vram, vram_metni
    assert gpu_hizlandirir(cihaz(gpu_satici="nvidia", vram=8))
    assert not gpu_hizlandirir(cihaz(gpu_satici="nvidia", vram=1))
    assert gpu_hizlandirir(cihaz(gpu_satici="amd", vram=8))
    assert not gpu_hizlandirir(cihaz(gpu_satici="amd", vram=0.5))    # eski Radeon HD
    assert not gpu_hizlandirir(cihaz(gpu_satici="intel", vram=1))    # entegre kart
    assert not gpu_hizlandirir(cihaz(gpu_satici="yok", vram=8))
    assert efektif_vram(cihaz(gpu_satici="nvidia", vram=8, mimari_32=True)) == 0
    assert vram_metni(0.5, "tr") == "512 MB VRAM" and vram_metni(8, "en") == "8.0 GB VRAM"


def test_eski_gpu_hizlandirma_saymaz():
    d = cihaz(gpu_satici="amd", vram=0.5, gpu_ad="ATI Radeon HD 4300/4500 Series")
    assert all(x["mod"] == "cpu" for x in degerlendir(d))
    assert any("yetersiz" in w for w in uyarilar(d)) and any("insufficient" in w or "too weak" in w for w in uyarilar(d, "en"))
    assert not any("okunamadı" in w for w in uyarilar(d))
    sorun = uyarilar(cihaz(gpu_satici="amd", vram=0.0))
    assert any("okunamadı" in w for w in sorun)                       # kart var ama VRAM okunamadi


def test_modern_amd_gpu_sayilir():
    d = cihaz(gpu_satici="amd", vram=12.0, gpu_ad="AMD Radeon RX 6700 XT")
    assert durum(degerlendir(d), "Qwen2.5 14B")["mod"] in ("gpu", "kismi")
    assert not any("yetersiz" in w for w in uyarilar(d))


def test_kayit_defteri_vram_okuma():
    import olcum
    assert abs(olcum.kayit_vram_gb(512 * 1024**2) - 0.5) < 1e-9                       # sayi
    assert abs(olcum.kayit_vram_gb((8 * 1024**3).to_bytes(8, "little")) - 8) < 1e-9   # 64 bit bayt dizisi
    assert abs(olcum.kayit_vram_gb((256 * 1024**2).to_bytes(4, "little")) - 0.25) < 1e-9  # 32 bit bayt dizisi
    assert olcum.kayit_vram_gb(None) == 0 and olcum.kayit_vram_gb("x") == 0 and olcum.kayit_vram_gb(-5) == 0
    k = {"ati radeon hd 4300/4500 series": 0.5, "nvidia geforce rtx 3060": 12.0}
    assert olcum.vram_esle("ATI Radeon HD 4300/4500 Series", k) == 0.5
    assert olcum.vram_esle("NVIDIA GeForce RTX 3060 Laptop GPU", k) == 12.0         # kismi eslesme
    assert olcum.vram_esle("Baska Kart", k) == 0.0 and olcum.vram_esle("x", {}) == 0.0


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
