# -*- coding: utf-8 -*-
"""CANLI sunucu testi: kendi Firebase projene karsi calisir ve guvenlik kurallarini dener.

Calistir:  python sunucu_testi.py
Once  sunucu_ayar.json  dosyasini doldur (sunucu/KURULUM.md).  Her vaka yeni bir anonim kullanici acar,
test belgeleri takma_ad='__test__' ile yazilir (yonetici betigi bunlari yok sayar; istersen konsoldan silebilirsin).
"""
import secrets
import sys
from datetime import datetime, timezone

from sunucu_istemci import Ham, Istemci, SunucuHatasi, deger

TEMEL = dict(takma_ad="__test__", exe_sha256="a" * 64, surum="test", os="TestOS", cpu="TestCPU", gpu="TestGPU",
             ram_gb=16.0, vram_gb=8.0, model="Test 1B", hiz=10.0, olcum_turu="tahmin")


def _onkosul_gonderim(i):
    """Okuma/silme/guncelleme vakalari icin once gecerli bir belge yazar, belge kimligini dondurur."""
    bid = "t" + secrets.token_hex(8)
    try:
        i.commit(i.gonderim_yazilari(i.tam_alanlar(TEMEL), belge_id=bid))
    except SunucuHatasi as e:
        raise RuntimeError("on kosul basarisiz (gecerli gonderim yazilamadi): " + str(e))
    return bid


def _degistir(**kw):
    def f(i, _yeni):
        a = i.tam_alanlar(TEMEL)
        for k, v in kw.items():
            if v is _SIL:
                a.pop(k, None)
            else:
                a[k] = v
        i.commit(i.gonderim_yazilari(a))
    return f


_SIL = object()


def _istemci_saati(i, _yeni):
    yazilar = i.gonderim_yazilari(i.tam_alanlar(TEMEL))
    w = yazilar[-1]
    w["updateTransforms"] = []                                   # sunucu saati yerine istemci saati yaz
    w["update"]["fields"]["zaman"] = deger(datetime.now(timezone.utc))
    i.commit(yazilar)


def _ikinci_gonderim(i, _yeni):
    try:
        i.gonder(TEMEL)
    except SunucuHatasi as e:
        raise RuntimeError("on kosul basarisiz (ilk gonderim): " + str(e))
    i.gonder(TEMEL)


def _okuma(i, _yeni):
    i.belge_oku("gonderimler/" + _onkosul_gonderim(i))


def _silme(i, _yeni):
    i.belge_sil("gonderimler/" + _onkosul_gonderim(i))


def _guncelleme(i, _yeni):
    bid = _onkosul_gonderim(i)
    i.commit([{"update": {"name": i._belge_adi("gonderimler/" + bid), "fields": {"takma_ad": deger("hileci")}},
               "updateMask": {"fieldPaths": ["takma_ad"]}}])


VAKALAR = [
    ("Geçerli gönderim kabul edilir",                       "kabul", lambda i, y: i.gonder(TEMEL)),
    ("Başkasının kimliğiyle gönderim",                      "red",   _degistir(cihaz_id="baska_kisi")),
    ("İstemci saatiyle zaman yazma",                        "red",   _istemci_saati),
    ("Fazladan alan: puan",                                 "red",   _degistir(puan=99999)),
    ("Fazladan alan: test_gecti",                           "red",   _degistir(test_gecti=True)),
    ("Aşırı büyük RAM değeri",                              "red",   _degistir(ram_gb=1e9)),
    ("Aşırı hız değeri",                                    "red",   _degistir(hiz=1e6)),
    ("Çok uzun takma ad (25 karakter)",                     "red",   _degistir(takma_ad="x" * 25)),
    ("Boş takma ad",                                        "red",   _degistir(takma_ad="")),
    ("Bozuk SHA-256",                                       "red",   _degistir(exe_sha256="xyz")),
    ("Geçersiz ölçüm türü",                                 "red",   _degistir(olcum_turu="hile")),
    ("Yanlış meydan başlangıcı",                            "red",   _degistir(meydan_baslangic=Ham({"timestampValue": "2020-01-01T00:00:00Z"}))),
    ("Eksik alan (meydan başlangıcı yok)",                  "red",   _degistir(meydan_baslangic=_SIL)),
    ("Sıklık sınırı belgesi olmadan gönderim",              "red",   lambda i, y: i.commit(i.gonderim_yazilari(i.tam_alanlar(TEMEL), sinir=False))),
    ("İkinci gönderim 10 dakika dolmadan",                  "red",   _ikinci_gonderim),
    ("Meydanı 10 sn dolmadan yeniden başlatma",             "red",   lambda i, y: i.commit([i.zaman_yazisi("meydan/" + i.uid)])),
    ("Giriş yapmadan yazma",                                "red",   lambda i, y: i.commit(i.gonderim_yazilari(i.tam_alanlar(TEMEL)), girisli=False)),
    ("Gönderimi okuma",                                     "red",   _okuma),
    ("Başkasının meydan belgesini okuma",                   "red",   lambda i, y: i.belge_oku("meydan/" + y().uid)),
    ("Gönderimi silme",                                     "red",   _silme),
    ("Gönderimi değiştirme",                                "red",   _guncelleme),
]


def dene(fn):
    """'kabul' | 'red' | ('hata', mesaj). Kural reddi ile beklenmeyen hatayi ayirir."""
    try:
        fn()
        return "kabul"
    except SunucuHatasi as e:
        return "red" if e.reddedildi else ("hata", str(e))
    except Exception as e:                                    # on kosul / programlama hatalari
        return ("hata", f"{type(e).__name__}: {e}")


def testleri_calistir(fabrika, vakalar=VAKALAR):
    """fabrika() -> giris yapmis ve meydan baslatmis yeni Istemci. [(ad, beklenen, sonuc, gecti), ...]"""
    sonuclar = []
    for ad, beklenen, fn in vakalar:
        sonuc = dene(lambda: fn(fabrika(), fabrika))
        sonuclar.append((ad, beklenen, sonuc, sonuc == beklenen))
    return sonuclar


def ipucu(sonuclar):
    """Ilk (geçerli gönderim) vakası kaldıysa olası nedenleri açıklar."""
    ad, beklenen, sonuc, gecti = sonuclar[0]
    if gecti:
        return ""
    if sonuc == "red":
        return ("Geçerli gönderim reddedildi. Olası nedenler: kurallar yayınlanmadı ya da eksik yapıştırıldı; "
                "Firestore veritabanı oluşturulmadı; kurallarda bir mantık hatası var. "
                "Konsolda Firestore > Rules sekmesinde 'Publish' yaptığından ve hata uyarısı olmadığından emin ol.")
    if isinstance(sonuc, tuple):
        return f"Beklenmeyen hata: {sonuc[1]}"
    return ""


def _fabrika_olustur(ayar_yolu):
    def fabrika():
        i = Istemci.ayardan(ayar_yolu)           # oturum_dosyasi yok: her seferinde yeni anonim kullanici
        i.anonim_giris()
        i.meydan_baslat()
        return i
    return fabrika


def on_kontrol(fabrika):
    """Giris ve meydan baslatmayi dener; sorun varsa anlasilir bir aciklama dondurur, yoksa None."""
    try:
        fabrika()
        return None
    except FileNotFoundError:
        return "sunucu_ayar.json bulunamadı. sunucu_ayar.ornek.json dosyasını kopyalayıp doldur."
    except ValueError as e:
        return str(e)
    except SunucuHatasi as e:
        if e.kod == "BAGLANTI":
            return "İnternet bağlantısı kurulamadı: " + e.mesaj
        m = (e.mesaj + " " + e.kod).upper()
        if "OPERATION_NOT_ALLOWED" in m or "ADMIN_ONLY" in m:
            return "Anonim giriş kapalı. Firebase konsolu > Authentication > Sign-in method > Anonymous > Enable."
        if "API_KEY" in m or "API KEY" in m:
            return "apiKey geçersiz. Proje ayarları > Genel > Uygulamalarınız bölümündeki web uygulamasının apiKey değerini kullan."
        if e.durum == 404 or "NOT_FOUND" in m:
            return "Firestore veritabanı bulunamadı: projectId yanlış ya da veritabanı henüz oluşturulmadı."
        if e.reddedildi:
            return "Meydan belgesi yazılamadı (kural reddi): kurallar yayınlanmamış ya da eksik. Rules sekmesini kontrol et."
        return "Sunucu hatası: " + str(e)


def main(ayar_yolu="sunucu_ayar.json"):
    fabrika = _fabrika_olustur(ayar_yolu)
    print("Sunucu bağlantısı ve giriş kontrol ediliyor...")
    sorun = on_kontrol(fabrika)
    if sorun:
        print("\n[SORUN] " + sorun)
        return 2
    print(f"{len(VAKALAR)} vaka çalıştırılıyor (her biri yeni bir anonim kullanıcıyla; birkaç dakika sürebilir)...\n")
    sonuclar = testleri_calistir(fabrika)
    for ad, beklenen, sonuc, gecti in sonuclar:
        durum = "GEÇTİ" if gecti else "KALDI"
        ayrinti = ""
        if not gecti:
            ayrinti = f"   -> beklenen: {beklenen}, olan: {sonuc if not isinstance(sonuc, tuple) else sonuc[1]}"
        print(f"[{durum}] {ad}{ayrinti}")
    kalan = [s for s in sonuclar if not s[3]]
    print(f"\n{len(sonuclar) - len(kalan)}/{len(sonuclar)} vaka geçti.")
    if kalan:
        print(ipucu(sonuclar) or "Kaldığı vakaları (özellikle 'kabul edilmesi gerekirken' veya 'reddedilmesi gerekirken') bana yapıştır.")
    else:
        print("Kurallar beklendiği gibi çalışıyor: geçerli gönderim kabul ediliyor, hile denemeleri reddediliyor.")
    return 1 if kalan else 0


if __name__ == "__main__":
    sys.exit(main(*(sys.argv[1:2])))
