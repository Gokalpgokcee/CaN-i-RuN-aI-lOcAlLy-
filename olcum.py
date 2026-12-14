# -*- coding: utf-8 -*-
"""Cihaz bilgisini olcen katman (arayuzden bagimsiz). Sadece standart kutuphane."""
import ctypes, os, platform, shutil, struct, subprocess


def _calistir(komut, zaman=20):
    kw = {}
    if os.name == "nt":
        kw["creationflags"] = 0x08000000  # CREATE_NO_WINDOW: konsol penceresi aciklmasin
    try:
        return subprocess.check_output(komut, stderr=subprocess.DEVNULL, timeout=zaman, **kw).decode(errors="ignore")
    except Exception:
        return ""


def _wmic_veya_ps(wmic_komut, ps_komut):
    """Once wmic, bos donerse (yavas/yok) PowerShell dener. Satir listesi dondurur."""
    satirlar = [s.strip() for s in _calistir(wmic_komut).splitlines()[1:] if s.strip()]
    if satirlar:
        return satirlar
    c = _calistir(["powershell", "-NoProfile", "-Command", ps_komut])
    return [s.strip() for s in c.splitlines() if s.strip()]


def en_iyi_gpu(adlar):
    """Birden cok ekran karti varsa en guclu adayi sec: NVIDIA > AMD/Apple > Intel > digerleri."""
    sira = {"nvidia": 0, "amd": 1, "apple": 1, "intel": 2}
    return sorted(adlar, key=lambda a: sira.get(satici_tahmin(a), 3))[0]


def ram_bilgisi():
    """(toplam_gb, bos_gb)"""
    if os.name == "nt":
        class MEM(ctypes.Structure):
            _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                        ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                        ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                        ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                        ("sullAvailExtendedVirtual", ctypes.c_ulonglong)]
        m = MEM(); m.dwLength = ctypes.sizeof(MEM)
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
        return m.ullTotalPhys / 1024**3, m.ullAvailPhys / 1024**3
    try:
        d = {}
        with open("/proc/meminfo") as f:
            for satir in f:
                k, v = satir.split(":"); d[k] = int(v.split()[0])
        return d["MemTotal"] / 1024**2, d.get("MemAvailable", d["MemFree"]) / 1024**2
    except Exception:
        pass
    c = _calistir(["sysctl", "-n", "hw.memsize"])
    if c.strip().isdigit():
        t = int(c) / 1024**3
        return t, t * 0.6
    return 0.0, 0.0


def disk_bilgisi():
    toplam, _, bos = shutil.disk_usage(os.path.abspath(os.sep))
    return toplam / 1024**3, bos / 1024**3


def satici_tahmin(ad):
    k = ad.lower()
    if "nvidia" in k or "geforce" in k or "rtx" in k or "gtx" in k:
        return "nvidia"
    if "amd" in k or "radeon" in k or "ati" in k:
        return "amd"
    if "apple" in k:
        return "apple"
    if "intel" in k:
        return "intel"
    return "yok"


def vram_esle(ad, kayitlar):
    """kayitlar: {kucuk_harf_ad: gb}. Tam eslesme, yoksa biri digerini iceriyorsa; yoksa 0."""
    k = ad.lower()
    if k in kayitlar:
        return kayitlar[k]
    for a, v in kayitlar.items():
        if a in k or k in a:
            return v
    return 0.0


def kayit_vram_gb(deger):
    """Windows kayit defteri degeri (sayi veya bayt dizisi) -> GB. Gecersizse 0."""
    try:
        if isinstance(deger, (bytes, bytearray)):
            deger = int.from_bytes(bytes(deger)[:8], "little")
        return max(0.0, int(deger) / 1024**3)
    except (TypeError, ValueError):
        return 0.0


def _windows_vram_kayitlari():
    """Kayit defterinden {ad: vram_gb}. 64 bit deger okur, WMI'nin 4 GB sinirina takilmaz."""
    sonuc = {}
    try:
        import winreg
        yol = r"SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}"
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, yol) as ana:
            i = 0
            while True:
                try:
                    alt = winreg.EnumKey(ana, i)
                except OSError:
                    break
                i += 1
                if not alt.isdigit():
                    continue
                try:
                    with winreg.OpenKey(ana, alt) as k:
                        ad = winreg.QueryValueEx(k, "DriverDesc")[0]
                        gb = 0.0
                        for isim in ("HardwareInformation.qwMemorySize", "HardwareInformation.MemorySize"):
                            try:
                                gb = kayit_vram_gb(winreg.QueryValueEx(k, isim)[0])
                            except OSError:
                                continue
                            if gb:
                                break
                        if gb:
                            sonuc[ad.lower()] = gb
                except OSError:
                    continue
    except Exception:
        pass
    return sonuc


def _adapterram_ps():
    """Yedek: WMI AdapterRAM (en fazla 4 GB gosterir) PowerShell uzerinden."""
    c = _calistir(["powershell", "-NoProfile", "-Command",
                   "Get-CimInstance Win32_VideoController | ForEach-Object { $_.Name + '|' + $_.AdapterRAM }"])
    sonuc = {}
    for s in c.splitlines():
        if "|" in s:
            ad, ram = s.rsplit("|", 1)
            gb = kayit_vram_gb(ram.strip() or 0)
            if gb:
                sonuc[ad.strip().lower()] = gb
    return sonuc


def _linux_vram():
    from glob import glob
    en = 0.0
    for yol in glob("/sys/class/drm/card*/device/mem_info_vram_total"):
        try:
            with open(yol) as f:
                en = max(en, int(f.read().strip()) / 1024**3)
        except (OSError, ValueError):
            pass
    return en


def _nvidia_vram():
    """(ad, vram_gb) veya None. PATH'te olmasa bile bilinen yollari dener."""
    yollar = ["nvidia-smi"]
    if os.name == "nt":
        yollar += [r"C:\Program Files\NVIDIA Corporation\NVSMI\nvidia-smi.exe", r"C:\Windows\System32\nvidia-smi.exe"]
    for yol in yollar:
        c = _calistir([yol, "--query-gpu=name,memory.total", "--format=csv,noheader,nounits"])
        kartlar = []
        for s in c.strip().splitlines():
            if "," in s:
                ad, vram = [x.strip() for x in s.rsplit(",", 1)]
                try:
                    kartlar.append((float(vram) / 1024, ad))
                except ValueError:
                    pass
        if kartlar:
            v, ad = max(kartlar)
            return ad, v
    return None


def gpu_bilgisi():
    """(ad, vram_gb, satici)  satici: nvidia / amd / intel / apple / yok"""
    nv = _nvidia_vram()
    if nv:
        return nv[0], nv[1], "nvidia"
    adlar = []
    if os.name == "nt":
        adlar = _wmic_veya_ps(["wmic", "path", "win32_VideoController", "get", "name"],
                              "(Get-CimInstance Win32_VideoController).Name")
    elif platform.system() == "Linux":
        adlar = [s.split(": ", 1)[-1] for s in _calistir(["lspci"]).splitlines() if "VGA" in s or "3D" in s]
    elif platform.system() == "Darwin":
        adlar = [s.split(":", 1)[1].strip() for s in _calistir(["system_profiler", "SPDisplaysDataType"]).splitlines() if "Chipset Model" in s]
    if not adlar:
        return "Bulunamadi", 0.0, "yok"
    en = en_iyi_gpu(adlar)
    vram = 0.0
    if os.name == "nt":
        vram = vram_esle(en, _windows_vram_kayitlari()) or vram_esle(en, _adapterram_ps())
    elif platform.system() == "Linux":
        vram = _linux_vram()
    return en, vram, satici_tahmin(en)


def avx_bilgisi():
    """(avx, avx2) -> her biri True / False / None (anlasilamadi)"""
    if os.name == "nt":
        try:
            f = ctypes.windll.kernel32.IsProcessorFeaturePresent
            return bool(f(39)), bool(f(40))  # PF_AVX, PF_AVX2
        except Exception:
            return None, None
    if platform.system() == "Linux":
        try:
            with open("/proc/cpuinfo") as fh:
                bayraklar = fh.read()
            return " avx " in bayraklar or " avx\n" in bayraklar, " avx2" in bayraklar
        except Exception:
            return None, None
    if platform.system() == "Darwin":
        return True, True  # Apple Silikon veya yeni Intel Mac
    return None, None


def islemci_adi():
    if os.name == "nt":
        ad = _wmic_veya_ps(["wmic", "cpu", "get", "name"], "(Get-CimInstance Win32_Processor).Name")
        if ad:
            return " ".join(ad[0].split())
    return " ".join((platform.processor() or platform.machine()).split())


def otomatik_degerler():
    rt, rb = ram_bilgisi(); dt, db = disk_bilgisi(); g, v, s = gpu_bilgisi(); avx, avx2 = avx_bilgisi()
    bit32 = struct.calcsize("P") * 8 == 32 or platform.machine().lower() in ("x86", "i386", "i686")
    return dict(os_ad=f"{platform.system()} {platform.release()} ({platform.machine()})",
                mimari_32=bit32, cpu=islemci_adi(), cekirdek=float(os.cpu_count() or 1),
                avx=avx, avx2=avx2, ram_toplam=rt, ram_bos=rb, disk_toplam=dt, disk_bos=db,
                gpu_ad=g, vram=v, gpu_satici=s)
