# -*- coding: utf-8 -*-
"""Arayuz ve rapor metinleri: Turkce / Ingilizce."""
import locale
import os

METIN = {
    "tr": {
        "baslik": "Yerel AI Çalıştırabilir miyim?",
        "cihaz": "Cihaz bilgisi",
        "r_cihaz": "CİHAZ BİLGİSİ",
        "r_uyum": "MODEL UYUMLULUĞU",
        "os": "İşletim sistemi", "islemci": "İşlemci", "cekirdek": "{n} çekirdek",
        "avx": "AVX / AVX2", "ram": "RAM", "disk": "Disk", "gpu": "Ekran kartı",
        "ram_deger": "{toplam:.1f} GB toplam, {bos:.1f} GB boş",
        "disk_deger": "{toplam:.0f} GB toplam, {bos:.0f} GB boş",
        "bit": "{n} bit", "gpu_yok": "Bulunamadı", "vram": "{v:.1f} GB VRAM", "vram_mb": "{v:.0f} MB VRAM",
        "var": "var", "yok": "YOK", "bilinmiyor": "bilinmiyor",
        "filtre": "Amaç", "hassasiyet": "Hassasiyet", "hepsi": "Hepsi",
        "amac_sohbet": "Sohbet", "amac_kod": "Kod", "amac_turkce": "Türkçe", "amac_akil": "Akıl yürütme",
        "d_CALISIR": "Çalışır", "d_ZORLANIR": "Zorlanır", "d_DISK YETMEZ": "Disk yetmez", "d_CALISMAZ": "Çalışmaz",
        "kol_durum": "Durum", "kol_model": "Model", "kol_ram": "Gereken RAM", "kol_disk": "Disk",
        "kol_hiz": "Tahmini hız", "kol_aciklama": "Açıklama",
        "hiz": "~{h:.1f} tok/sn", "hiz_gpu": " GPU", "hiz_kismi": " kısmi GPU %{o:.0f}", "cok_yavas": " - çok yavaş",
        "r_filtre": ", filtre: {f}",
        "en_guclu": "En güçlü rahat çalışan model: {ad}",
        "ollama_kur": "Kurmak için (Ollama): {komut}",
        "ollama_indir": "Ollama indirme: https://ollama.com/download",
        "ollama_q": "(Ollama varsayılan olarak Q4 indirir; {k} için ollama.com/library sayfasından ilgili etiketi seç.)",
        "ollama_yok": "Ollama bu cihazda çalışmaz (64 bit ve AVX gerekir); llama.cpp'yi elle derlemek gerekir.",
        "hic_model": "Bu cihazda hiçbir model rahat çalışmaz.",
        "cozum": "Çözüm: Yerel model yerine tarayıcıdan çalışan bulut tabanlı bir AI asistanı kullanabilirsin; "
                 "bunlar senin bilgisayarını değil şirketin sunucularını kullanır, eski cihazda da çalışır.",
        "uyari": "UYARI: {m}",
        "u_32": "32 bit sistemde işlem başına ~2 GB bellek sınırı var; büyük modeller çalışmaz. Ollama 32 bit Windows'u desteklemez.",
        "u_avx": "İşlemcide AVX yok: Ollama ve çoğu hazır program açılmaz, elle derlenen programlar çok yavaş çalışır.",
        "u_avx2": "İşlemcide AVX2 yok; modeller yavaş çalışır.",
        "u_ram": "Boş RAM düşük ({bos:.1f} / {toplam:.1f} GB). Diğer programları kapatıp tekrar ölçersen sonuç değişebilir.",
        "u_gpu_vram": "Ekran kartının video belleği (VRAM) okunamadı; GPU hızlandırma hesaba katılmadı. \"Manuel gir\" ile VRAM'i kendin yazabilirsin.",
        "u_gpu_destek": "Ekran kartı ({v}) yapay zekâ hızlandırması için yetersiz veya desteklenmiyor; hesap işlemci ve RAM'e göre yapıldı.",
        "not_tahmin": "NOT: Hız ve bellek değerleri kabaca tahmindir.",
        "dogrulandi": "Doğrulandı", "dogrulanmadi": "Doğrulanmadı", "puan": "puan", "tahta_bos": "Henüz kayıt yok.",
        "kapsam_tum": "Tüm zamanlar", "kapsam_gunluk": "Bugün", "kapsam_haftalik": "Bu hafta", "kapsam_aylik": "Bu ay",
        "btn_olc": "Yeniden ölç", "btn_manuel": "Manuel gir", "btn_kaydet": "Sonucu kaydet",
        "btn_kopyala": "Komutu kopyala", "dil": "Dil",
        "st_olculuyor": "Ölçülüyor… (birkaç saniye sürebilir)", "st_oto": "Otomatik ölçüm sonucu",
        "st_manuel": "Manuel değerler kullanılıyor", "st_kopyalandi": "Kopyalandı: {k}",
        "st_kaydedildi": "Kaydedildi: {y}", "hata_olcum": "Ölçüm başarısız: {e}",
        "ozet": "Sonuç", "uyarilar": "Uyarılar",
        "m_baslik": "Manuel bilgi gir", "m_ipucu": "Başka bir cihazı denemek veya yanlış ölçümü düzeltmek için değerleri elle gir.",
        "m_tamam": "Tamam", "m_iptal": "İptal", "m_mimari": "Mimari",
        "m_avx": "AVX var mı?", "m_avx2": "AVX2 var mı?", "m_cekirdek": "Çekirdek sayısı",
        "m_ram_toplam": "Toplam RAM (GB)", "m_ram_bos": "Boş RAM (GB)",
        "m_disk_toplam": "Toplam disk (GB)", "m_disk_bos": "Boş disk (GB)", "m_vram": "VRAM (GB, yoksa 0)",
        "hata_sayi": "Geçerli bir sayı gir.", "hata_aralik": "Makul bir değer gir ({a}).",
    },
    "en": {
        "baslik": "Can I Run AI Locally?",
        "cihaz": "Device info",
        "r_cihaz": "DEVICE INFO",
        "r_uyum": "MODEL COMPATIBILITY",
        "os": "Operating system", "islemci": "CPU", "cekirdek": "{n} cores",
        "avx": "AVX / AVX2", "ram": "RAM", "disk": "Disk", "gpu": "Graphics card",
        "ram_deger": "{toplam:.1f} GB total, {bos:.1f} GB free",
        "disk_deger": "{toplam:.0f} GB total, {bos:.0f} GB free",
        "bit": "{n}-bit", "gpu_yok": "Not found", "vram": "{v:.1f} GB VRAM", "vram_mb": "{v:.0f} MB VRAM",
        "var": "yes", "yok": "NO", "bilinmiyor": "unknown",
        "filtre": "Purpose", "hassasiyet": "Precision", "hepsi": "All",
        "amac_sohbet": "Chat", "amac_kod": "Code", "amac_turkce": "Turkish", "amac_akil": "Reasoning",
        "d_CALISIR": "Runs well", "d_ZORLANIR": "Struggles", "d_DISK YETMEZ": "Not enough disk", "d_CALISMAZ": "Won't run",
        "kol_durum": "Status", "kol_model": "Model", "kol_ram": "RAM needed", "kol_disk": "Disk",
        "kol_hiz": "Est. speed", "kol_aciklama": "Description",
        "hiz": "~{h:.1f} tok/s", "hiz_gpu": " GPU", "hiz_kismi": " partial GPU {o:.0f}%", "cok_yavas": " - very slow",
        "r_filtre": ", filter: {f}",
        "en_guclu": "Strongest model that runs comfortably: {ad}",
        "ollama_kur": "To install (Ollama): {komut}",
        "ollama_indir": "Download Ollama: https://ollama.com/download",
        "ollama_q": "(Ollama downloads Q4 by default; for {k}, pick the matching tag on ollama.com/library.)",
        "ollama_yok": "Ollama won't run on this device (it needs 64-bit and AVX); you would have to compile llama.cpp by hand.",
        "hic_model": "No model runs comfortably on this device.",
        "cozum": "Fix: use a cloud-based AI assistant in your browser instead of a local model; "
                 "it uses the company's servers, not your computer, so it works on old devices too.",
        "uyari": "WARNING: {m}",
        "u_32": "A 32-bit system limits each process to ~2 GB of memory; large models won't run. Ollama doesn't support 32-bit Windows.",
        "u_avx": "The CPU has no AVX: Ollama and most ready-made programs won't start, and hand-compiled ones run very slowly.",
        "u_avx2": "The CPU has no AVX2; models will run slowly.",
        "u_ram": "Free RAM is low ({bos:.1f} / {toplam:.1f} GB). Close other programs and measure again; the result may change.",
        "u_gpu_vram": "The graphics card's video memory (VRAM) could not be read; GPU acceleration was not counted. Use \"Enter manually\" to type the VRAM yourself.",
        "u_gpu_destek": "The graphics card ({v}) is too weak or unsupported for AI acceleration; the estimate uses the CPU and RAM only.",
        "not_tahmin": "NOTE: Speed and memory figures are rough estimates.",
        "dogrulandi": "Verified", "dogrulanmadi": "Unverified", "puan": "points", "tahta_bos": "No entries yet.",
        "kapsam_tum": "All time", "kapsam_gunluk": "Today", "kapsam_haftalik": "This week", "kapsam_aylik": "This month",
        "btn_olc": "Measure again", "btn_manuel": "Enter manually", "btn_kaydet": "Save result",
        "btn_kopyala": "Copy command", "dil": "Language",
        "st_olculuyor": "Measuring… (may take a few seconds)", "st_oto": "Automatic measurement",
        "st_manuel": "Using manual values", "st_kopyalandi": "Copied: {k}",
        "st_kaydedildi": "Saved: {y}", "hata_olcum": "Measurement failed: {e}",
        "ozet": "Result", "uyarilar": "Warnings",
        "m_baslik": "Enter device info manually", "m_ipucu": "Type values by hand to try another device or to correct a wrong measurement.",
        "m_tamam": "OK", "m_iptal": "Cancel", "m_mimari": "Architecture",
        "m_avx": "Has AVX?", "m_avx2": "Has AVX2?", "m_cekirdek": "Core count",
        "m_ram_toplam": "Total RAM (GB)", "m_ram_bos": "Free RAM (GB)",
        "m_disk_toplam": "Total disk (GB)", "m_disk_bos": "Free disk (GB)", "m_vram": "VRAM (GB, 0 if none)",
        "hata_sayi": "Enter a valid number.", "hata_aralik": "Enter a reasonable value ({a}).",
    },
}

DILLER = {"tr": "Türkçe", "en": "English"}


def t(dil, anahtar, **kw):
    s = METIN[dil][anahtar]
    return s.format(**kw) if kw else s


def sistem_dili():
    """Bilgisayarin diline gore tr / en. Anlasilamazsa en."""
    kod = ""
    try:
        if os.name == "nt":
            import ctypes
            tampon = ctypes.create_unicode_buffer(85)
            ctypes.windll.kernel32.GetUserDefaultLocaleName(tampon, 85)
            kod = tampon.value
        else:
            kod = os.environ.get("LC_ALL") or os.environ.get("LANG") or (locale.getlocale()[0] or "")
    except Exception:
        kod = ""
    return "tr" if kod.lower().startswith("tr") else "en"
