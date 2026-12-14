# -*- coding: utf-8 -*-
"""AI Uyumluluk Olcer - konsol surumu (arayuz sonra eklenecek)."""
import datetime
from olcum import otomatik_degerler, satici_tahmin
from degerlendir import rapor_metni, amaclar, KUANT


def sayi_sor(soru, varsayilan, en_az=0.0, en_cok=None):
    """Sayi ister; sinir disindaysa veya sayi degilse tekrar sorar. Enter = varsayilan."""
    varsayilan = max(en_az, varsayilan if en_cok is None else min(varsayilan, en_cok))
    sayi = lambda x: f"{x:,.0f}".replace(",", ".") if x >= 100 else f"{x:.4g}"  # 1e+05 yerine 100.000
    aralik = f"{sayi(en_az)}-{sayi(en_cok)}" if en_cok is not None else f">={sayi(en_az)}"
    while True:
        c = input(f" {soru} [{varsayilan:.1f}]: ").strip().replace(",", ".")
        if not c:
            return varsayilan
        try:
            v = float(c)
        except ValueError:
            print("  Gecerli bir sayi gir.")
            continue
        if v != v or not (en_az <= v <= (en_cok if en_cok is not None else float("inf"))):
            print(f"  Makul bir deger gir ({aralik}).")
            continue
        return v


def evet_hayir(soru, varsayilan):
    ad = {True: "var", False: "yok", None: "bilinmiyor"}[varsayilan]
    c = input(f" {soru} (e/h) [{ad}]: ").strip().lower()
    return True if c == "e" else False if c == "h" else varsayilan


def manuel_degerler(taban):
    print("\n Manuel giris: Enter'a basarsan koseli parantezdeki deger kalir.\n")
    d = dict(taban)
    d["os_ad"] = input(f" OS [{d['os_ad']}]: ").strip() or d["os_ad"]
    m = input(f" Mimari 32 mi 64 mu? [{'32' if d['mimari_32'] else '64'}]: ").strip()
    if m in ("32", "64"):
        d["mimari_32"] = m == "32"
    d["cpu"] = input(f" Islemci [{d['cpu']}]: ").strip() or d["cpu"]
    d["cekirdek"] = sayi_sor("Cekirdek sayisi", d["cekirdek"], 1, 512)
    d["avx"] = evet_hayir("Islemcide AVX var mi?", d.get("avx"))
    d["avx2"] = False if d["avx"] is False else evet_hayir("Islemcide AVX2 var mi?", d.get("avx2"))
    d["ram_toplam"] = sayi_sor("Toplam RAM (GB)", d["ram_toplam"], 0.25, 4096)
    d["ram_bos"] = sayi_sor("Bos RAM (GB)", d["ram_bos"] or d["ram_toplam"], 0, d["ram_toplam"])
    d["disk_toplam"] = sayi_sor("Toplam disk (GB)", d["disk_toplam"], 1, 100000)
    d["disk_bos"] = sayi_sor("Bos disk (GB)", d["disk_bos"], 0, d["disk_toplam"])
    gpu = input(f" Ekran karti [{d['gpu_ad']}]: ").strip()
    if gpu:
        d["gpu_ad"], d["gpu_satici"] = gpu, satici_tahmin(gpu)
    d["vram"] = sayi_sor("VRAM (GB, yoksa 0)", d["vram"], 0, 512)
    return d


def main():
    oto = otomatik_degerler()
    amac, kuant, son_rapor = None, "q4", ""
    while True:
        print("=" * 66 + "\n AI UYUMLULUK OLCER\n" + "=" * 66)
        print(" 1) Bu cihazi otomatik olc")
        print(" 2) Manuel bilgi gir")
        print(f" 3) Kullanim amaci filtresi (simdi: {amac or 'hepsi'})")
        print(f" 4) Model hassasiyeti Q4/Q8/FP16 (simdi: {kuant.upper()})")
        print(" 5) Son sonucu dosyaya kaydet")
        print(" 0) Cikis")
        s = input("\n Secim: ").strip()
        if s in ("1", "2"):
            d = oto if s == "1" else manuel_degerler(oto)
            son_rapor = rapor_metni(d, amac, kuant)
            print("\n" + son_rapor)
        elif s == "3":
            a = input(f" {' / '.join(amaclar())} (hepsi icin Enter): ").strip().lower()
            amac = a if a in amaclar() else None
        elif s == "4":
            k = input(" q4 (varsayilan, hafif) / q8 (daha kaliteli) / fp16 (tam kalite): ").strip().lower()
            kuant = k if k in KUANT else "q4"
        elif s == "5":
            if not son_rapor:
                print(" Once bir olcum yap.\n")
            else:
                ad = "sonuc_" + datetime.datetime.now().strftime("%Y%m%d_%H%M%S") + ".txt"
                with open(ad, "w", encoding="utf-8") as f:
                    f.write(son_rapor)
                print(f" Kaydedildi: {ad}\n")
        elif s == "0":
            break


if __name__ == "__main__":
    main()
