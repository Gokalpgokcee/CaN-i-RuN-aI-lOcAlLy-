# Yönetici betiği ve sıralama sitesi kurulumu (GitHub, ücretsiz)

Bu betik her 30 dakikada bir Firestore'daki **yeni** gönderimleri okur, puanı sunucuda hesaplar ve
`docs/tahtalar.json` dosyasını günceller. `docs/index.html` bu dosyayı okuyup sıralamayı gösterir.

## 1) GitHub deposu
1. GitHub'da **herkese açık (Public)** yeni bir depo aç (ör. `flex-siralama`). Ücretsiz GitHub Pages için depo açık olmalı.
2. Proje klasörünün **tamamını** yükle (`.github/workflows`, `docs`, `veri`, `yonetici` klasörleri dahil).
   Gizli hiçbir dosya yok: `.gitignore` service account anahtarlarını zaten dışarıda tutar.

## 2) Service account anahtarı (GİZLİ)
1. Firebase konsolu > ⚙ **Project settings** > **Service accounts** > **Generate new private key**.
2. İnen `.json` dosyasını **hiçbir yere yükleme, sohbete yapıştırma, depoya koyma.**
3. Dosyayı Not Defteri'nde aç, **tüm içeriği** kopyala.
4. GitHub deposu > **Settings > Secrets and variables > Actions > New repository secret**:
   - Ad: `FIREBASE_SERVICE_ACCOUNT`  Değer: kopyaladığın JSON metni.
5. Aynı yerde ikinci secret:
   - Ad: `ID_TUZU`  Değer: uzun rastgele bir metin. Üretmek için: `python -c "import secrets;print(secrets.token_hex(32))"`
   - Bu değer kullanıcı kimliklerini geri döndürülemez biçimde gizler. **Sonradan değiştirme** (herkesin kimliği değişir).
6. Anahtar dosyasını bilgisayarından sil.
   (Konsol anahtar üretmeye izin vermezse söyle, başka yol var.)

## 3) Actions izinleri ve ilk çalıştırma
1. **Settings > Actions > General > Workflow permissions** > **Read and write permissions** > Save.
2. **Actions** sekmesi > "Siralamayi guncelle" > **Run workflow**. Yeşil tik çıkmalı.

## 4) Siteyi yayınla
1. **Settings > Pages** > Source: **Deploy from a branch** > Branch: `main`, klasör: **/docs** > Save.
2. Birkaç dakika sonra adres: `https://<kullanici>.github.io/<depo>/`

## Notlar
- Gerçek gönderim gelene kadar sıralama boş görünür; bu normaldir.
- `veri/bilinen_hashler.json` içine resmi sürümlerin SHA-256 değerlerini koyarsın. Boşken hiçbir sonuç
  "Doğrulandı" sayılmaz (Tüm zamanlar sıralaması da boş kalır).
- Birini sıralamadan çıkarmak için `veri/yasakli.json` içine onun (tuzlu) kimlik kodunu eklersin.
- GitHub, 60 gün boyunca hiç etkinlik olmayan açık depolarda zamanlanmış çalıştırmaları durdurabilir;
  durursa Actions sekmesinden yeniden etkinleştirirsin.
- Anonim hesaplar sınırsız açılabildiği için bu sistem spam'i tamamen engellemez; şüpheli kayıtlar
  `yasakli.json` ile elle ayıklanabilir.
