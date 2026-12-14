# -*- coding: utf-8 -*-
"""Model uyumluluk mantigi (arayuzden bagimsiz)."""
import json, os, sys

from diller import t

KUANT = {"q4": 1.0, "q8": 1.8, "fp16": 3.4}  # Q4'e gore bellek/disk carpani


def _kaynak(dosya):
    # Programin yanindaki dosya oncelikli, yoksa PyInstaller paketi icindeki
    taban = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    harici = os.path.join(os.path.dirname(os.path.abspath(sys.argv[0])), dosya)
    return harici if os.path.exists(harici) else os.path.join(taban, dosya)


def modelleri_yukle():
    with open(_kaynak("modeller.json"), encoding="utf-8") as f:
        return sorted(json.load(f), key=lambda m: m["disk"])


def amaclar():
    return sorted({a for m in modelleri_yukle() for a in m["amac"]})


def gpu_hizlandirir(d):
    """Ekran karti yapay zeka hizlandirmasi icin sayilir mi? Eski/zayif kartlar ve entegre kartlar sayilmaz."""
    v, s = d["vram"], d["gpu_satici"]
    if s == "nvidia":
        return v >= 2.0
    if s in ("amd", "intel"):
        return v >= 4.0
    return False


def efektif_vram(d):
    return d["vram"] if gpu_hizlandirir(d) and not d["mimari_32"] else 0.0


def vram_metni(v, dil):
    return t(dil, "vram_mb", v=v * 1024) if v < 1 else t(dil, "vram", v=v)


def cpu_hizi(boyut, d):
    h = 20.0 / boyut
    if d.get("avx") is False:
        h /= 5
    elif d.get("avx2") is False:
        h /= 2
    return h


def hiz_tahmini(boyut, d, mod, oran=0.0):
    """Yaklasik token/saniye. mod: gpu | kismi | cpu"""
    cpu = cpu_hizi(boyut, d)
    if mod == "gpu":
        h = 250.0 / boyut
    elif mod == "kismi":
        h = 1.0 / (oran / (250.0 / boyut) + (1 - oran) / cpu)
    else:
        h = cpu
    return max(0.1, min(h, 120.0))


def degerlendir(d, amac=None, kuant="q4"):
    carpan = KUANT[kuant]
    ram_kullan = min(d["ram_bos"], 2.0) if d["mimari_32"] else d["ram_bos"]
    vr = efektif_vram(d)
    sonuc = []
    for m in modelleri_yukle():
        if amac and amac not in m["amac"]:
            continue
        boyut = m["disk"] * carpan
        ram_gerek = m["ram"] * carpan
        tamgpu = vr >= boyut * 1.2
        ram_ok = ram_kullan >= ram_gerek
        disk_ok = d["disk_bos"] >= boyut + 1
        if tamgpu or ram_ok:
            durum = "CALISIR" if disk_ok else "DISK YETMEZ"
        elif ram_kullan + vr >= ram_gerek * 0.8 and disk_ok and not d["mimari_32"]:
            durum = "ZORLANIR"
        else:
            durum = "CALISMAZ"
        mod, oran, hiz = "cpu", 0.0, 0.0
        if durum in ("CALISIR", "ZORLANIR"):
            if tamgpu:
                mod = "gpu"
            elif vr >= 1.0:
                mod, oran = "kismi", min(0.95, vr * 0.9 / boyut)
            hiz = hiz_tahmini(boyut, d, mod, oran)
            if durum == "CALISIR" and hiz < 2:
                durum = "ZORLANIR"  # sigiyor ama cok yavas: kullanisli degil
        sonuc.append(dict(model=m, durum=durum, mod=mod, oran=oran, hiz=hiz,
                          ram_gerek=ram_gerek, disk_gerek=boyut))
    return sonuc


def ollama_uygun(d):
    return not d["mimari_32"] and d.get("avx") is not False


def uyarilar(d, dil="tr"):
    u = []
    if d["mimari_32"]:
        u.append(t(dil, "u_32"))
    if d.get("avx") is False:
        u.append(t(dil, "u_avx"))
    elif d.get("avx2") is False:
        u.append(t(dil, "u_avx2"))
    if d["ram_toplam"] - d["ram_bos"] > 0.5 and d["ram_bos"] < d["ram_toplam"] * 0.5:
        u.append(t(dil, "u_ram", bos=d["ram_bos"], toplam=d["ram_toplam"]))
    if d["vram"] == 0 and d["gpu_satici"] in ("nvidia", "amd", "intel"):
        u.append(t(dil, "u_gpu_vram"))
    elif d["vram"] > 0 and not gpu_hizlandirir(d):
        u.append(t(dil, "u_gpu_destek", v=vram_metni(d["vram"], dil)))
    return u


def en_guclu(sonuc):
    """Rahat calisan modeller arasindan en buyugu (liste boyuta gore sirali). Yoksa None."""
    uygun = [x for x in sonuc if x["durum"] == "CALISIR"]
    return uygun[-1]["model"] if uygun else None


def model_aciklama(m, dil):
    return m.get("aciklama_en") if dil == "en" and m.get("aciklama_en") else m["aciklama"]


def amac_etiket(amac, dil):
    return t(dil, "amac_" + amac) if amac else t(dil, "hepsi")


def hiz_metni(x, dil):
    if not x["hiz"]:
        return ""
    s = t(dil, "hiz", h=x["hiz"])
    if x["mod"] == "gpu":
        s += t(dil, "hiz_gpu")
    elif x["mod"] == "kismi":
        s += t(dil, "hiz_kismi", o=x["oran"] * 100)
    if x["hiz"] < 2:
        s += t(dil, "cok_yavas")
    return s


def tablo_satirlari(d, amac=None, kuant="q4", dil="tr"):
    """Arayuz ve rapor icin hazir satirlar."""
    satirlar = []
    for x in degerlendir(d, amac, kuant):
        m = x["model"]
        satirlar.append(dict(durum=x["durum"], durum_etiket=t(dil, "d_" + x["durum"]), ad=m["ad"],
                             ram=x["ram_gerek"], disk=x["disk_gerek"], hiz=hiz_metni(x, dil),
                             aciklama=model_aciklama(m, dil), ollama=m["ollama"]))
    return satirlar


def ollama_komutu(model):
    return "ollama run " + model["ollama"]


# ---- giris dogrulama (konsol ve arayuz ortak kullanir) ----
def sayi_dogrula(metin, en_az, en_cok=None):
    """Sayiya cevirir. Gecersizse ValueError('sayi') veya ValueError('aralik')."""
    try:
        v = float(str(metin).strip().replace(",", "."))
    except ValueError:
        raise ValueError("sayi")
    if v != v or v < en_az or (en_cok is not None and v > en_cok):
        raise ValueError("aralik")
    return v


def aralik_metni(en_az, en_cok=None):
    s = lambda x: f"{x:,.0f}".replace(",", ".") if x >= 100 else f"{x:.4g}"
    return f"{s(en_az)} - {s(en_cok)}" if en_cok is not None else f">= {s(en_az)}"


def rapor_metni(d, amac=None, kuant="q4", dil="tr"):
    ayrac = "=" * 66
    durum_ad = {True: t(dil, "var"), False: t(dil, "yok"), None: t(dil, "bilinmiyor")}
    s = [ayrac, " " + t(dil, "r_cihaz"), ayrac]
    gpu = d["gpu_ad"] if d["gpu_ad"] != "Bulunamadi" else t(dil, "gpu_yok")
    if d["vram"]:
        gpu += " (" + vram_metni(d["vram"], dil) + ")"
    s.append(f" {t(dil, 'os'):<17}: {d['os_ad']}  ({t(dil, 'bit', n=32 if d['mimari_32'] else 64)})")
    cek = "%d" % round(d["cekirdek"])
    s.append(f" {t(dil, 'islemci'):<17}: {d['cpu']} ({t(dil, 'cekirdek', n=cek)})")
    s.append(f" {t(dil, 'avx'):<17}: {durum_ad[d.get('avx')]} / {durum_ad[d.get('avx2')]}")
    s.append(f" {t(dil, 'ram'):<17}: {t(dil, 'ram_deger', toplam=d['ram_toplam'], bos=d['ram_bos'])}")
    s.append(f" {t(dil, 'disk'):<17}: {t(dil, 'disk_deger', toplam=d['disk_toplam'], bos=d['disk_bos'])}")
    s.append(f" {t(dil, 'gpu'):<17}: {gpu}")
    baslik = f" {t(dil, 'r_uyum')}  ({kuant.upper()}" + (t(dil, "r_filtre", f=amac_etiket(amac, dil)) if amac else "") + ")"
    s += ["", ayrac, baslik, ayrac]
    satirlar = tablo_satirlari(d, amac, kuant, dil)
    gen = max(len(r["durum_etiket"]) for r in satirlar) + 2
    for r in satirlar:
        s.append(f" {'[' + r['durum_etiket'] + ']':<{gen + 1}} {r['ad']:<19} RAM>={r['ram']:>5.1f} Disk>={r['disk']:>5.1f}  {r['hiz']}")
    s.append("")
    en = en_guclu(degerlendir(d, amac, kuant))
    if en:
        s.append(" " + t(dil, "en_guclu", ad=en["ad"]))
        if ollama_uygun(d):
            s.append(" " + t(dil, "ollama_kur", komut=ollama_komutu(en)))
            s.append(" " + t(dil, "ollama_indir"))
            if kuant != "q4":
                s.append(" " + t(dil, "ollama_q", k=kuant.upper()))
        else:
            s.append(" " + t(dil, "ollama_yok"))
    else:
        s.append(" " + t(dil, "hic_model"))
        s.append(" " + t(dil, "cozum"))
    for w in uyarilar(d, dil):
        s.append(" " + t(dil, "uyari", m=w))
    s.append(" " + t(dil, "not_tahmin") + "\n")
    return "\n".join(s)
