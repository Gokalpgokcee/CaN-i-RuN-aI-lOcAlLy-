# -*- coding: utf-8 -*-
"""Firebase (ucretsiz Spark plani) ile REST uzerinden konusan istemci.
Sadece standart kutuphane kullanir: 32 bit Python'da ve PyInstaller .exe'de ek kurulum gerekmez.

Akis:  anonim_giris() -> meydan_baslat() -> (olcum yapilir) -> gonder(...)
"""
import json
import math
import os
import secrets
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone

AYAR_DOSYASI = "sunucu_ayar.json"
KIMLIK = "https://identitytoolkit.googleapis.com/v1"
TOKEN = "https://securetoken.googleapis.com/v1/token"
FIRESTORE = "https://firestore.googleapis.com/v1"

# Kurallardaki 'hasOnly' listesiyle ayni olmali (test_sunucu.py bunu otomatik kontrol eder)
GONDERIM_ALANLARI = ("cihaz_id", "takma_ad", "zaman", "meydan_baslangic", "exe_sha256", "surum",
                     "os", "cpu", "gpu", "ram_gb", "vram_gb", "model", "hiz", "olcum_turu")


class SunucuHatasi(Exception):
    def __init__(self, durum, mesaj, kod=""):
        super().__init__(f"[{durum}] {kod} {mesaj}".strip())
        self.durum, self.mesaj, self.kod = durum, mesaj, kod

    @property
    def reddedildi(self):
        """Guvenlik kurallari istegi reddetti mi?"""
        return self.durum in (401, 403) or "PERMISSION_DENIED" in self.kod


class Ham(dict):
    """Firestore'un tipli degerini oldugu gibi gonderir, ornek: Ham({'timestampValue': '2026-...Z'})"""


def _json(bayt):
    try:
        return json.loads(bayt.decode("utf-8")) if bayt else {}
    except (ValueError, UnicodeDecodeError):
        return {"ham": bayt[:300].decode("utf-8", "replace")}


def http_istek(url, yontem="GET", baslik=None, govde=None, zaman=20):
    """(durum, sozluk) dondurur. HTTP hata kodlarinda cokmez; baglanti kopmasinda SunucuHatasi firlatir."""
    basliklar = {"Content-Type": "application/json"}
    basliklar.update(baslik or {})
    veri = json.dumps(govde).encode("utf-8") if govde is not None else None
    istek = urllib.request.Request(url, data=veri, method=yontem, headers=basliklar)
    try:
        with urllib.request.urlopen(istek, timeout=zaman) as y:
            return y.status, _json(y.read())
    except urllib.error.HTTPError as e:
        return e.code, _json(e.read())
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise SunucuHatasi(0, f"Baglanti kurulamadi: {e}", "BAGLANTI")


def _kontrol(durum, yanit):
    if durum >= 400:
        h = yanit.get("error", {}) if isinstance(yanit, dict) else {}
        raise SunucuHatasi(durum, str(h.get("message", yanit))[:300], str(h.get("status", "")))
    return yanit


def deger(v):
    """Python degerini Firestore'un tipli JSON degerine cevirir."""
    if isinstance(v, Ham):
        return dict(v)
    if isinstance(v, bool):
        return {"booleanValue": v}
    if isinstance(v, int):
        return {"integerValue": str(v)}
    if isinstance(v, float):
        if not math.isfinite(v):
            raise ValueError("NaN/sonsuz sayi gonderilemez")
        return {"doubleValue": v}
    if isinstance(v, datetime):
        z = v if v.tzinfo else v.replace(tzinfo=timezone.utc)
        return {"timestampValue": z.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")}
    if isinstance(v, str):
        return {"stringValue": v}
    if v is None:
        return {"nullValue": None}
    raise TypeError(f"Desteklenmeyen tur: {type(v).__name__}")


def alanlar(sozluk):
    return {k: deger(v) for k, v in sozluk.items()}


def oturum_yolu():
    kok = os.environ.get("APPDATA") or os.path.join(os.path.expanduser("~"), ".config")
    return os.path.join(kok, "FlexMyLocalAI", "oturum.json")


class Istemci:
    def __init__(self, api_key, proje, oturum_dosyasi=None, http=http_istek):
        self.api_key, self.proje, self.oturum_dosyasi, self.http = api_key, proje, oturum_dosyasi, http
        self.uid = self.id_token = self.yenileme = None
        self.bitis = 0.0
        self.meydan_son = None

    @classmethod
    def ayardan(cls, yol=AYAR_DOSYASI, **kw):
        with open(yol, encoding="utf-8") as f:
            a = json.load(f)
        if not a.get("apiKey") or not a.get("projectId") or "BURAYA" in a["apiKey"] + a["projectId"]:
            raise ValueError(f"{yol} icindeki apiKey ve projectId degerlerini doldur.")
        return cls(a["apiKey"], a["projectId"], **kw)

    # ---------------- oturum ----------------
    def anonim_giris(self):
        d, y = self.http(f"{KIMLIK}/accounts:signUp?key={self.api_key}", "POST", None, {"returnSecureToken": True})
        y = _kontrol(d, y)
        self._oturum_ata(y["localId"], y["idToken"], y["refreshToken"], int(y.get("expiresIn", 3600)))
        self.oturum_kaydet()

    def _oturum_ata(self, uid, id_token, yenileme, sure):
        self.uid, self.id_token, self.yenileme = uid, id_token, yenileme
        self.bitis = time.time() + sure - 60

    def oturum_kaydet(self):
        if not self.oturum_dosyasi:
            return
        os.makedirs(os.path.dirname(self.oturum_dosyasi), exist_ok=True)
        with open(self.oturum_dosyasi, "w", encoding="utf-8") as f:
            json.dump({"uid": self.uid, "refresh": self.yenileme, "proje": self.proje}, f)

    def oturum_yukle(self):
        """Kayitli oturum varsa yukler (ayni cihaz hep ayni kimlikle gorunsun). Basarili ise True."""
        try:
            with open(self.oturum_dosyasi, encoding="utf-8") as f:
                k = json.load(f)
            if k.get("proje") != self.proje or not k.get("refresh"):
                return False
            self.uid, self.yenileme, self.bitis = k["uid"], k["refresh"], 0.0
            self.token()                                   # gecerli bir token al
            return True
        except (OSError, ValueError, KeyError, SunucuHatasi):
            return False

    def giris(self):
        if not (self.oturum_dosyasi and self.oturum_yukle()):
            self.anonim_giris()

    def token(self):
        if not self.id_token or time.time() >= self.bitis:
            if not self.yenileme:
                raise SunucuHatasi(401, "Giris yapilmadi", "GIRIS_YOK")
            d, y = self.http(f"{TOKEN}?key={self.api_key}", "POST", None,
                             {"grant_type": "refresh_token", "refresh_token": self.yenileme})
            y = _kontrol(d, y)
            self._oturum_ata(y["user_id"], y["id_token"], y["refresh_token"], int(y.get("expires_in", 3600)))
        return self.id_token

    def _baslik(self, girisli=True):
        return {"Authorization": "Bearer " + self.token()} if girisli else {}

    # ---------------- Firestore ----------------
    def _belge_adi(self, yol):
        return f"projects/{self.proje}/databases/(default)/documents/{yol}"

    def commit(self, yazilar, girisli=True):
        d, y = self.http(f"{FIRESTORE}/projects/{self.proje}/databases/(default)/documents:commit", "POST",
                         self._baslik(girisli), {"writes": yazilar})
        return _kontrol(d, y)

    def belge_oku(self, yol, girisli=True):
        d, y = self.http(f"{FIRESTORE}/projects/{self.proje}/databases/(default)/documents/{yol}", "GET",
                         self._baslik(girisli))
        return _kontrol(d, y)

    def belge_sil(self, yol):
        d, y = self.http(f"{FIRESTORE}/projects/{self.proje}/databases/(default)/documents/{yol}", "DELETE",
                         self._baslik())
        return _kontrol(d, y)

    def zaman_yazisi(self, yol, alan="son"):
        """Belgeye sunucu saatini yazan 'write' (alan degeri istegin sunucuya ulastigi an)."""
        return {"update": {"name": self._belge_adi(yol), "fields": {}},
                "updateTransforms": [{"fieldPath": alan, "setToServerValue": "REQUEST_TIME"}]}

    def meydan_baslat(self):
        """Sure olcumunun baslangicini sunucu saatiyle kaydeder ve kaydedilen degeri dondurur."""
        self.commit([self.zaman_yazisi(f"meydan/{self.uid}")])
        b = self.belge_oku(f"meydan/{self.uid}")
        self.meydan_son = b["fields"]["son"]["timestampValue"]
        return self.meydan_son

    def tam_alanlar(self, temel):
        """Kullanicinin verdigi ham alanlara kimlik ve meydan baslangicini ekler."""
        a = dict(temel)
        a["cihaz_id"] = self.uid
        a["meydan_baslangic"] = Ham({"timestampValue": self.meydan_son})
        return a

    def gonderim_yazilari(self, alanlar_py, sinir=True, belge_id=None):
        """Sonuc belgesi + (sinir=True ise) gonderim sikligi belgesi: ikisi tek istekte (batch) gider."""
        govde = {k: v for k, v in alanlar_py.items() if k != "zaman"}
        yazilar = []
        if sinir:
            yazilar.append(self.zaman_yazisi(f"sinir_gonderim/{self.uid}"))
        yazilar.append({"update": {"name": self._belge_adi(f"gonderimler/{belge_id or secrets.token_hex(10)}"),
                                   "fields": alanlar(govde)},
                        "updateTransforms": [{"fieldPath": "zaman", "setToServerValue": "REQUEST_TIME"}],
                        "currentDocument": {"exists": False}})
        return yazilar

    def gonder(self, temel):
        """temel: kimlik/zaman disindaki ham alanlar (takma_ad, exe_sha256, os, cpu, gpu, ram_gb, ...)."""
        if not self.meydan_son:
            raise SunucuHatasi(0, "Once meydan_baslat() cagrilmali", "MEYDAN_YOK")
        return self.commit(self.gonderim_yazilari(self.tam_alanlar(temel)))
