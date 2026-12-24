# Sima

Sıradan web kameraları için Linux yüz tanıma: `sudo`, GDM giriş ve kilit ekranı.

- **Değişen halini öğrenir.** Gözlük, sakal ya da yeni saç yüzünden emin olamazsa şifreni ister. Şifre doğruysa o halini hatırlar.
- **Rastgele yöne baş çevirme ister.** Fotoğraf bunu yapamaz. Yanlış yöne dönülürse bir sonraki şifreye kadar yüz tanıma kapanır.
- **Şu durumlarda önce şifre ister:** yeniden başlatma, 72 saat, üç başarısız deneme.
- **Fotoğraf saklamaz.** Yalnızca şifreli yüz vektörleri tutulur. TPM varsa anahtarı o korur.
- **Çevrimdışı çalışır.**

> **Durum: alfa.** Normal kamera, Face ID gibi kızılötesi sistemlerin güvenliğine ulaşamaz. Şifrenden daha güçlü değil, daha pratiktir. Ayrıntılar: [docs/SECURITY.md](docs/SECURITY.md)

## Kurulum

```bash
git clone https://github.com/canyorg/sima && cd sima
sudo ./install.sh
sudo sima enroll
sudo sima test
```

Kurulum giriş ayarlarına dokunmaz. İkinci bir terminalde `sudo -i` açık dururken önce `sudo` için etkinleştir, çalışırsa kilit ekranına geç:

```bash
sudo sima pam enable sudo
sudo sima pam enable gdm-password
```

Bu dosyalardaki Howdy satırları kapatılır. Geri almak için: `sudo sima pam disable sudo gdm-password`
