# -*- coding: utf-8 -*-
"""Can I Run AI Locally? - pencereli arayuz (Tkinter, Turkce / Ingilizce)."""
import datetime
import queue
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from degerlendir import (KUANT, aralik_metni, amac_etiket, amaclar, degerlendir, en_guclu, ollama_komutu,
                         ollama_uygun, rapor_metni, sayi_dogrula, tablo_satirlari, uyarilar, vram_metni)
from diller import DILLER, sistem_dili, t
from olcum import otomatik_degerler, satici_tahmin

RENK = {"CALISIR": ("#e3f6e8", "#1b6b32"), "ZORLANIR": ("#fff4cc", "#7a5b00"),
        "DISK YETMEZ": ("#ffe6cc", "#8a4a00"), "CALISMAZ": ("#fbdede", "#8c1c1c")}
KUANT_SIRA = ["q4", "q8", "fp16"]


def _secili(kutu):
    """Combobox'ta secili sira; secim yoksa -1 (Tk 8.6 ve Tk 9 farkina karsi)."""
    try:
        return int(kutu.current())
    except (tk.TclError, ValueError):
        return -1


def _sayi_yaz(x):
    return str(int(x)) if float(x) == int(x) else f"{x:.1f}"


class ManuelPencere(tk.Toplevel):
    """Degerleri elle girme penceresi. Sinirlar disindaki degerleri reddeder."""

    # (anahtar, etiket anahtari, tip)   tip: metin | mimari | uc | (sayi, en_az, en_cok | baska alan adi)
    ALANLAR = [
        ("os_ad", "os", "metin"), ("mimari", "m_mimari", "mimari"), ("cpu", "islemci", "metin"),
        ("cekirdek", "m_cekirdek", ("sayi", 1, 512)),
        ("avx", "m_avx", "uc"), ("avx2", "m_avx2", "uc"),
        ("ram_toplam", "m_ram_toplam", ("sayi", 0.25, 4096)), ("ram_bos", "m_ram_bos", ("sayi", 0, "ram_toplam")),
        ("disk_toplam", "m_disk_toplam", ("sayi", 1, 100000)), ("disk_bos", "m_disk_bos", ("sayi", 0, "disk_toplam")),
        ("gpu_ad", "gpu", "metin"), ("vram", "m_vram", ("sayi", 0, 512)),
    ]

    def __init__(self, ana, taban, dil, tamam_cb):
        super().__init__(ana)
        self.taban, self.dil, self.tamam_cb = taban, dil, tamam_cb
        self.title(t(dil, "m_baslik"))
        self.resizable(False, False)
        self.transient(ana)
        cerceve = ttk.Frame(self, padding=14)
        cerceve.pack(fill="both", expand=True)
        ttk.Label(cerceve, text=t(dil, "m_ipucu"), wraplength=460, justify="left").grid(row=0, column=0, columnspan=3, sticky="w", pady=(0, 10))
        uc = [t(dil, "bilinmiyor"), t(dil, "var"), t(dil, "yok")]
        self.degisken, self.hata, self.widget = {}, {}, {}
        for sira, (anahtar, etiket, tip) in enumerate(self.ALANLAR, start=1):
            ttk.Label(cerceve, text=t(dil, etiket)).grid(row=sira, column=0, sticky="w", pady=3, padx=(0, 10))
            v = tk.StringVar()
            if tip == "mimari":
                w = ttk.Combobox(cerceve, textvariable=v, values=["32", "64"], state="readonly", width=12)
                v.set("32" if taban["mimari_32"] else "64")
            elif tip == "uc":
                w = ttk.Combobox(cerceve, textvariable=v, values=uc, state="readonly", width=12)
                v.set(uc[{None: 0, True: 1, False: 2}[taban.get(anahtar)]])
            else:
                w = ttk.Entry(cerceve, textvariable=v, width=34 if tip == "metin" else 14)
                deger = taban[anahtar]
                if isinstance(tip, tuple):
                    deger = _sayi_yaz(deger)
                elif anahtar == "gpu_ad" and deger == "Bulunamadi":
                    deger = ""
                v.set(deger)
            w.grid(row=sira, column=1, sticky="w", pady=3)
            e = ttk.Label(cerceve, text="", foreground="#b00020")
            e.grid(row=sira, column=2, sticky="w", padx=(8, 0))
            self.degisken[anahtar], self.hata[anahtar], self.widget[anahtar] = v, e, w
        dugmeler = ttk.Frame(cerceve)
        dugmeler.grid(row=len(self.ALANLAR) + 1, column=0, columnspan=3, sticky="e", pady=(12, 0))
        ttk.Button(dugmeler, text=t(dil, "m_iptal"), command=self.destroy).pack(side="right", padx=(8, 0))
        ttk.Button(dugmeler, text=t(dil, "m_tamam"), command=self.tamam).pack(side="right")
        self.bind("<Return>", lambda _e: self.tamam())
        self.bind("<Escape>", lambda _e: self.destroy())
        self.update_idletasks()
        self.geometry("+%d+%d" % (ana.winfo_rootx() + 60, ana.winfo_rooty() + 40))
        self.grab_set()
        self.widget["os_ad"].focus_set()

    def tamam(self):
        dil, taban = self.dil, self.taban
        sayilar, hatali = {}, False
        for anahtar, _etiket, tip in self.ALANLAR:
            self.hata[anahtar].config(text="")
            if not isinstance(tip, tuple):
                continue
            _, az, cok = tip
            if isinstance(cok, str):
                cok = sayilar.get(cok)  # bagli alan gecersizse ust sinir uygulanmaz
            try:
                sayilar[anahtar] = sayi_dogrula(self.degisken[anahtar].get(), az, cok)
            except ValueError as e:
                hatali = True
                if str(e) == "sayi":
                    self.hata[anahtar].config(text=t(dil, "hata_sayi"))
                else:
                    self.hata[anahtar].config(text=t(dil, "hata_aralik", a=aralik_metni(az, cok)))
        if hatali:
            return
        uc = {0: None, 1: True, 2: False}
        sec = lambda a: uc[max(_secili(self.widget[a]), 0)]
        avx = sec("avx")
        gpu = self.degisken["gpu_ad"].get().strip()
        sonuc = dict(taban)
        sonuc.update(
            os_ad=self.degisken["os_ad"].get().strip() or taban["os_ad"],
            mimari_32=self.degisken["mimari"].get() == "32",
            cpu=self.degisken["cpu"].get().strip() or taban["cpu"],
            cekirdek=sayilar["cekirdek"], avx=avx, avx2=False if avx is False else sec("avx2"),
            ram_toplam=sayilar["ram_toplam"], ram_bos=sayilar["ram_bos"],
            disk_toplam=sayilar["disk_toplam"], disk_bos=sayilar["disk_bos"], vram=sayilar["vram"])
        if gpu and gpu != taban["gpu_ad"]:
            sonuc["gpu_ad"], sonuc["gpu_satici"] = gpu, satici_tahmin(gpu)
        elif not gpu:
            sonuc["gpu_ad"], sonuc["gpu_satici"] = "Bulunamadi", "yok"
        self.destroy()
        self.tamam_cb(sonuc)


class Uygulama(tk.Tk):
    def __init__(self):
        super().__init__()
        self.dil = sistem_dili()
        self.d = None          # kullanilan cihaz bilgisi
        self.oto = None        # son otomatik olcum
        self.komut = ""
        self.satirlar = []
        self.kuyruk = queue.Queue()
        self.geometry("1040x800")
        self.minsize(900, 680)
        self._kur()
        self.ciz()
        self.olc()

    # ------------------------------------------------------------ yapi
    def _kur(self):
        stil = ttk.Style(self)
        if "vista" in stil.theme_names():
            stil.theme_use("vista")
        elif "clam" in stil.theme_names():
            stil.theme_use("clam")
        stil.configure("Treeview", rowheight=26)
        stil.configure("Baslik.TLabel", font=("Segoe UI", 17, "bold"))
        stil.configure("Kalin.TLabel", font=("Segoe UI", 10, "bold"))

        ust = ttk.Frame(self, padding=(16, 12, 16, 4))
        ust.pack(fill="x")
        self.lbl_baslik = ttk.Label(ust, style="Baslik.TLabel")
        self.lbl_baslik.pack(side="left")
        self.cmb_dil = ttk.Combobox(ust, values=list(DILLER.values()), state="readonly", width=10)
        self.cmb_dil.current(list(DILLER).index(self.dil))
        self.cmb_dil.pack(side="right")
        self.cmb_dil.bind("<<ComboboxSelected>>", self.dil_degis)
        self.lbl_dil = ttk.Label(ust)
        self.lbl_dil.pack(side="right", padx=(0, 6))

        self.cerceve_cihaz = ttk.LabelFrame(self, padding=10)
        self.cerceve_cihaz.pack(fill="x", padx=16, pady=6)
        self.c_etiket, self.c_deger = {}, {}
        yerler = {"os": (0, 0), "islemci": (1, 0), "avx": (2, 0), "ram": (0, 3), "disk": (1, 3), "gpu": (2, 3)}
        for anahtar, (satir, sutun) in yerler.items():
            e = ttk.Label(self.cerceve_cihaz, style="Kalin.TLabel")
            v = ttk.Label(self.cerceve_cihaz, wraplength=420, justify="left")
            e.grid(row=satir, column=sutun, sticky="nw", padx=(0, 8), pady=2)
            v.grid(row=satir, column=sutun + 1, sticky="nw", pady=2)
            self.c_etiket[anahtar], self.c_deger[anahtar] = e, v
        self.cerceve_cihaz.columnconfigure(1, weight=1)
        self.cerceve_cihaz.columnconfigure(2, minsize=24)
        self.cerceve_cihaz.columnconfigure(4, weight=1)

        kontrol = ttk.Frame(self, padding=(16, 6))
        kontrol.pack(fill="x")
        self.lbl_filtre = ttk.Label(kontrol)
        self.lbl_filtre.pack(side="left")
        self.cmb_filtre = ttk.Combobox(kontrol, state="readonly", width=14)
        self.cmb_filtre.pack(side="left", padx=(6, 16))
        self.lbl_hass = ttk.Label(kontrol)
        self.lbl_hass.pack(side="left")
        self.cmb_hass = ttk.Combobox(kontrol, values=[k.upper() for k in KUANT_SIRA], state="readonly", width=7)
        self.cmb_hass.current(0)
        self.cmb_hass.pack(side="left", padx=6)
        for c in (self.cmb_filtre, self.cmb_hass):
            c.bind("<<ComboboxSelected>>", lambda _e: self.tablo_guncelle())
        self.btn_kaydet = ttk.Button(kontrol, command=self.kaydet)
        self.btn_kaydet.pack(side="right")
        self.btn_manuel = ttk.Button(kontrol, command=self.manuel_ac)
        self.btn_manuel.pack(side="right", padx=6)
        self.btn_olc = ttk.Button(kontrol, command=self.olc)
        self.btn_olc.pack(side="right")

        # alttaki bolumler tablodan once paketlenir: pencere kuculse bile uyarilar ve durum cubugu kesilmez
        alt = ttk.Frame(self, padding=(16, 2, 16, 8))
        alt.pack(side="bottom", fill="x")
        self.cerceve_ozet = ttk.LabelFrame(self, padding=10)
        self.cerceve_ozet.pack(side="bottom", fill="x", padx=16, pady=(6, 4))

        tablo_cerceve = ttk.Frame(self, padding=(16, 4))
        tablo_cerceve.pack(fill="both", expand=True)
        kolonlar = ("durum", "model", "ram", "disk", "hiz", "aciklama")
        self.tablo = ttk.Treeview(tablo_cerceve, columns=kolonlar, show="headings", selectmode="browse", height=6)
        for k, g, h in (("durum", 125, "w"), ("model", 165, "w"), ("ram", 115, "e"), ("disk", 80, "e"),
                        ("hiz", 190, "w"), ("aciklama", 300, "w")):
            self.tablo.column(k, width=g, anchor=h, stretch=(k == "aciklama"))
        kay = ttk.Scrollbar(tablo_cerceve, orient="vertical", command=self.tablo.yview)
        self.tablo.configure(yscrollcommand=kay.set)
        self.tablo.pack(side="left", fill="both", expand=True)
        kay.pack(side="right", fill="y")
        for durum, (arka, yazi) in RENK.items():
            self.tablo.tag_configure(durum, background=arka, foreground=yazi)
        self.tablo.bind("<Double-1>", self.satir_kopyala)

        self.lbl_ozet = ttk.Label(self.cerceve_ozet, style="Kalin.TLabel", wraplength=960, justify="left")
        self.lbl_ozet.pack(fill="x")
        komut_satiri = ttk.Frame(self.cerceve_ozet)
        komut_satiri.pack(fill="x", pady=(6, 0))
        self.komut_var = tk.StringVar()
        self.ent_komut = ttk.Entry(komut_satiri, textvariable=self.komut_var, state="readonly", font=("Consolas", 10))
        self.ent_komut.pack(side="left", fill="x", expand=True)
        self.btn_kopyala = ttk.Button(komut_satiri, command=self.kopyala)
        self.btn_kopyala.pack(side="left", padx=(8, 0))
        self.lbl_uyari = ttk.Label(self.cerceve_ozet, foreground="#8a4a00", wraplength=960, justify="left")
        self.lbl_uyari.pack(fill="x", pady=(6, 0))

        self.lbl_durum = ttk.Label(alt)
        self.lbl_durum.pack(side="left")
        self.ilerleme = ttk.Progressbar(alt, mode="indeterminate", length=130)
        self.ilerleme.pack(side="right")
        self.bind("<Configure>", self._boyut)

    def _boyut(self, olay):
        if olay.widget is self:
            w = max(320, self.winfo_width() - 80)
            self.lbl_ozet.configure(wraplength=w)
            self.lbl_uyari.configure(wraplength=w)

    # ------------------------------------------------------------ cizim
    def amac_secili(self):
        i = _secili(self.cmb_filtre)
        return ([None] + amaclar())[i if i >= 0 else 0]

    def kuant_secili(self):
        i = _secili(self.cmb_hass)
        return KUANT_SIRA[i if i >= 0 else 0]

    def ciz(self):
        dil = self.dil
        self.title(t(dil, "baslik"))
        self.lbl_baslik.configure(text=t(dil, "baslik"))
        self.lbl_dil.configure(text=t(dil, "dil"))
        self.cerceve_cihaz.configure(text=t(dil, "cihaz"))
        for k in self.c_etiket:
            self.c_etiket[k].configure(text=t(dil, k))
        self.cerceve_ozet.configure(text=t(dil, "ozet"))
        self.lbl_filtre.configure(text=t(dil, "filtre"))
        self.lbl_hass.configure(text=t(dil, "hassasiyet"))
        secili = max(_secili(self.cmb_filtre), 0)
        self.cmb_filtre.configure(values=[amac_etiket(a, dil) for a in [None] + amaclar()])
        self.cmb_filtre.current(secili)
        self.btn_olc.configure(text=t(dil, "btn_olc"))
        self.btn_manuel.configure(text=t(dil, "btn_manuel"))
        self.btn_kaydet.configure(text=t(dil, "btn_kaydet"))
        self.btn_kopyala.configure(text=t(dil, "btn_kopyala"))
        for k in ("durum", "model", "ram", "disk", "hiz", "aciklama"):
            self.tablo.heading(k, text=t(dil, "kol_" + k))
        self.cihaz_degerleri()
        self.tablo_guncelle()

    def cihaz_degerleri(self):
        dil, d = self.dil, self.d
        if not d:
            for v in self.c_deger.values():
                v.configure(text="…")
            return
        durum = {True: t(dil, "var"), False: t(dil, "yok"), None: t(dil, "bilinmiyor")}
        gpu = t(dil, "gpu_yok") if d["gpu_ad"] == "Bulunamadi" else d["gpu_ad"]
        if d["vram"]:
            gpu += "  (" + vram_metni(d["vram"], dil) + ")"
        cek = "%d" % round(d["cekirdek"])
        self.c_deger["os"].configure(text=d["os_ad"] + "  (" + t(dil, "bit", n=32 if d["mimari_32"] else 64) + ")")
        self.c_deger["islemci"].configure(text=d["cpu"] + "  (" + t(dil, "cekirdek", n=cek) + ")")
        self.c_deger["avx"].configure(text=durum[d.get("avx")] + " / " + durum[d.get("avx2")])
        self.c_deger["ram"].configure(text=t(dil, "ram_deger", toplam=d["ram_toplam"], bos=d["ram_bos"]))
        self.c_deger["disk"].configure(text=t(dil, "disk_deger", toplam=d["disk_toplam"], bos=d["disk_bos"]))
        self.c_deger["gpu"].configure(text=gpu)

    def tablo_guncelle(self):
        self.tablo.delete(*self.tablo.get_children())
        self.satirlar = []
        if not self.d:
            self.ozet_guncelle()
            return
        self.satirlar = tablo_satirlari(self.d, self.amac_secili(), self.kuant_secili(), self.dil)
        for i, r in enumerate(self.satirlar):
            self.tablo.insert("", "end", iid=str(i), tags=(r["durum"],), values=(
                "●  " + r["durum_etiket"], r["ad"], f"{r['ram']:.1f} GB", f"{r['disk']:.1f} GB", r["hiz"], r["aciklama"]))
        self.ozet_guncelle()

    def ozet_guncelle(self):
        dil, d = self.dil, self.d
        self.komut = ""
        if not d:
            self.lbl_ozet.configure(text="")
            self.lbl_uyari.configure(text="")
        else:
            en = en_guclu(degerlendir(d, self.amac_secili(), self.kuant_secili()))
            if en and ollama_uygun(d):
                self.komut = ollama_komutu(en)
                metin = t(dil, "en_guclu", ad=en["ad"])
                if self.kuant_secili() != "q4":
                    metin += "\n" + t(dil, "ollama_q", k=self.kuant_secili().upper())
                self.lbl_ozet.configure(text=metin)
            elif en:
                self.lbl_ozet.configure(text=t(dil, "en_guclu", ad=en["ad"]) + "\n" + t(dil, "ollama_yok"))
            else:
                self.lbl_ozet.configure(text=t(dil, "hic_model") + "\n" + t(dil, "cozum"))
            self.lbl_uyari.configure(text="\n".join("•  " + w for w in uyarilar(d, dil)))
        self.komut_var.set(self.komut)
        self.btn_kopyala.state(["!disabled"] if self.komut else ["disabled"])

    # ------------------------------------------------------------ islemler
    def dil_degis(self, _olay=None):
        self.dil = list(DILLER)[max(_secili(self.cmb_dil), 0)]
        self.ciz()
        self.lbl_durum.configure(text=t(self.dil, "st_manuel" if self.manuel else "st_oto") if self.d else "")

    manuel = False

    def olc(self):
        if getattr(self, "olcuyor", False):
            return
        self.olcuyor = True
        self.btn_olc.state(["disabled"])
        self.btn_manuel.state(["disabled"])
        self.lbl_durum.configure(text=t(self.dil, "st_olculuyor"))
        self.ilerleme.start(14)

        def is_parcacigi():
            try:
                self.kuyruk.put(("ok", otomatik_degerler()))
            except Exception as e:  # olcum hicbir zaman arayuzu dondurmamali
                self.kuyruk.put(("hata", str(e)))

        threading.Thread(target=is_parcacigi, daemon=True).start()
        self.after(150, self.kuyruk_kontrol)

    def kuyruk_kontrol(self):
        try:
            tur, veri = self.kuyruk.get_nowait()
        except queue.Empty:
            self.after(150, self.kuyruk_kontrol)
            return
        self.olcuyor = False
        self.ilerleme.stop()
        self.btn_olc.state(["!disabled"])
        self.btn_manuel.state(["!disabled"])
        if tur == "ok":
            self.oto = self.d = veri
            self.manuel = False
            self.ciz()
            self.lbl_durum.configure(text=t(self.dil, "st_oto"))
        else:
            self.lbl_durum.configure(text=t(self.dil, "hata_olcum", e=veri))
            messagebox.showerror(t(self.dil, "baslik"), t(self.dil, "hata_olcum", e=veri))

    def manuel_ac(self):
        taban = self.d or self.oto
        if taban:
            ManuelPencere(self, taban, self.dil, self.manuel_sonuc)

    def manuel_sonuc(self, d):
        self.d, self.manuel = d, True
        self.ciz()
        self.lbl_durum.configure(text=t(self.dil, "st_manuel"))

    def _panoya(self, metin):
        self.clipboard_clear()
        self.clipboard_append(metin)
        self.update()  # pano icerigi program kapanirken kaybolmasin
        self.lbl_durum.configure(text=t(self.dil, "st_kopyalandi", k=metin))

    def kopyala(self):
        if self.komut:
            self._panoya(self.komut)

    def satir_kopyala(self, _olay):
        sec = self.tablo.selection()
        if not sec or not self.d or not ollama_uygun(self.d):
            return
        r = self.satirlar[int(sec[0])]
        if r["durum"] in ("CALISIR", "ZORLANIR"):
            self._panoya("ollama run " + r["ollama"])

    def kaydet(self):
        if not self.d:
            return
        ad = "sonuc_" + datetime.datetime.now().strftime("%Y%m%d_%H%M%S") + ".txt"
        yol = filedialog.asksaveasfilename(parent=self, defaultextension=".txt", initialfile=ad,
                                           filetypes=[("Text", "*.txt")])
        if not yol:
            return
        with open(yol, "w", encoding="utf-8-sig") as f:  # BOM: eski Not Defteri Turkce karakterleri bozmasin
            f.write(rapor_metni(self.d, self.amac_secili(), self.kuant_secili(), self.dil))
        self.lbl_durum.configure(text=t(self.dil, "st_kaydedildi", y=yol))


def main():
    try:  # Windows'ta bulanik yazi olmasin
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass
    Uygulama().mainloop()


if __name__ == "__main__":
    main()
