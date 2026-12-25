# Sima

Sıradan web kameraları için Linux yüz tanıma: `sudo`, GDM giriş ve kilit ekranı.

- **Değişen halini öğrenir.** Gözlük, sakal ya da yeni saç yüzünden emin olamazsa şifreni ister. Şifre doğruysa o halini hatırlar.
- **Yönlendirmeli ayarlama ekranı var.** Sabit dur, sonra başını sağdan sola çevir. Çember doldukça ilerler. Gözlük için ikinci tarama yapılır.
- **Ekranda simge çıkar.** GNOME masaüstünde ve kilit ekranında ne yapacağını söyler: hareket etme, soluna çevir, gözlüğünü çıkar.
- **Dik otur uyarısı verir (isteğe bağlı).** `sudo sima posture on` dik halini kaydeder, birkaç dakikada bir kısaca bakar.
- **Rastgele yöne baş çevirme ister.** Fotoğraf bunu yapamaz. Yanlış yöne dönülürse bir sonraki şifreye kadar yüz tanıma kapanır.
- **Şu durumlarda önce şifre ister:** yeniden başlatma, 72 saat, beş başarısız deneme.
- **Fotoğraf saklamaz.** Yalnızca şifreli yüz vektörleri tutulur. TPM varsa anahtarı o korur.
- **Çevrimdışı çalışır.**

> **Durum: alfa.** Normal kamera, Face ID gibi kızılötesi sistemlerin güvenliğine ulaşamaz. Şifrenden daha güçlü değil, daha pratiktir. Ayrıntılar: [docs/SECURITY.md](docs/SECURITY.md)

## Kurulum

```bash
git clone https://github.com/canyorg/sima && cd sima
sudo ./install.sh
sima-setup
sudo sima test
```

Simge için bir kez oturumu kapatıp aç.

Kurulum giriş ayarlarına dokunmaz. İkinci bir terminalde `sudo -i` açık dururken önce `sudo` için etkinleştir, çalışırsa kilit ekranına geç:

```bash
sudo sima pam enable sudo
sudo sima pam enable gdm-password
```

Bu dosyalardaki Howdy satırları kapatılır. Geri almak için: `sudo sima pam disable sudo gdm-password`
