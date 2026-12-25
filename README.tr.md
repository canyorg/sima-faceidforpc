<p align="center"><img src="ui/io.github.canyorg.Sima.svg" width="96" alt=""></p>
<h1 align="center">Sima - faceidforlinux</h1>
<p align="center">Sıradan bir web kamerasıyla Linux için yüz tanıma.</p>

<div align="center">

[English](README.md) · **Türkçe** · [Deutsch](README.de.md) · [Русский](README.ru.md)

</div>

Kameraya bak, başını söylenen yöne çevir; `sudo`, kilit ekranı ya da giriş ekranı açılsın. Şifren her zaman çalışmaya devam eder. Sima tamamen kendi bilgisayarında çalışır.

> **Durum: alfa.** Sıradan bir kamera, Face ID ya da Windows Hello gibi kızılötesi sistemlerin güvenliğine ulaşamaz. Sima şifrenden daha güçlü değil, daha pratiktir. Güvenmeden önce [Güvenlik](docs/SECURITY.md) sayfasını oku (İngilizce).

## Ekran görüntüleri

| Ayarlar | Yüzü ayarlama | Gözlükle ikinci tarama |
|:---:|:---:|:---:|
| ![Ayarlar](docs/img/settings.tr.png) | ![Yüzü ayarlama](docs/img/scan.tr.png) | ![Gözlükle ikinci tarama](docs/img/glasses.tr.png) |

Ekranın üstündeki simgenin söyledikleri:

![Ekranın üstündeki simgenin söyledikleri](docs/img/indicator.tr.png)

<sub>Ayarlama ekranındaki yüz bir çizimdir.</sub>

## Özellikler

- **Değişen halini öğrenir.** Yeni gözlük, sakal ya da saç yüzünden emin olamazsa bir kez şifreni ister. Şifre doğruysa o halini hatırlar.
- **Rastgele yöne baş çevirme ister.** Basılı ya da telefondaki bir fotoğraf bunu yapamaz. Yanlış yöne dönersen şifreni girene kadar yüz tanıma kapanır.
- **Yönlendirmeli kurulum.** Sabit dur, sonra başını sağdan sola çevir. Çember doldukça ilerler. Gözlük için ikinci bir tarama yapılır.
- **Ekrandaki simge.** GNOME masaüstünün ve kilit ekranının üstündeki küçük yüz ne yapacağını söyler. İstersen giriş ekranına da eklenir.
- **Uzaklaşınca kilitler (isteğe bağlı).** 20 dakikada bir, ya da senin seçtiğin sıklıkta, ekranın başında biri var mı diye bakar. Kimse yoksa 10 saniye geri sayar ve ekranı kilitler. Fareyi oynatırsan vazgeçer.
- **Dik oturmanı hatırlatır (isteğe bağlı).** Dik oturduğun hali kaydeder; aşağı kayınca, ekrana yaklaşınca ya da başın yana yatınca uyarır.
- **Gizlidir.** Fotoğraf saklamaz, servisin internet erişimi yoktur. Yüzün şifrelenmiş sayılar olarak tutulur. TPM varsa anahtarı o korur.
- **Önce şifre.** Yeniden başlatınca, 72 saat sonra ve beş başarısız denemeden sonra şifre ister.
- **Dört dil.** Türkçe, İngilizce, Almanca ve Rusça. Sistem diline göre seçilir.

## Gerekenler

- Fedora 43 ve 44, Ubuntu 24.04, 26.04 ve 26.10 ya da Debian 13. Kurulum bunların hepsinde test edilir.
- Python 3.12 ya da yenisi ve systemd
- Bir web kamerası
- Pencere ve simge için GNOME 46–51. GNOME yoksa geri kalan her şey terminalde çalışır.

## Kurulum

**1.** Kur. Yaklaşık 200 MB indirir ve giriş ayarlarına dokunmaz:

```bash
git clone https://github.com/canyorg/sima-faceidforlinux sima
cd sima
sudo ./install.sh
```

**2.** Oturumu bir kez kapatıp aç. Uygulama menüsünden **Sima**'yı aç (ya da `sima-setup` yaz) ve yüzünü ayarla. Masaüstü yoksa `sudo sima enroll` kullan. Sonra değerlere bak:

```bash
sudo sima test
```

**3.** `match` 0,38'in, `live` 0,70'in üstünde olmalı. İkinci bir terminalde root oturumu açık dursun (`sudo -i`), sonra `sudo` için etkinleştir:

```bash
sudo sima pam enable sudo
sudo -k; sudo ls
sudo -k; sudo ls
```

**4.** Yeniden başlatmadan sonraki ilk `sudo` şifre ister, sonraki yüzünü. Çalışıyorsa kilit ve giriş ekranı için de aç:

```bash
sudo sima pam enable gdm-password
```

**5.** İsteğe bağlı: simge giriş ekranında da görünsün.

```bash
sudo sima login-indicator enable
```

## Windows

Windows sürümü sen uzaklaşınca ekranı kilitler ve dik oturmanı hatırlatır. İkisi de kapalı gelir.

[Sima.exe dosyasını indir](https://github.com/canyorg/sima-faceidforlinux/releases/latest) ve çalıştır. Kurulum gerekmez. Dosya imzalı olmadığı için Windows ilk seferde uyarır.

**Yüzle Windows oturumu açmaz.** Bunun için şifrenin saklanıp Windows giriş ekranına verilmesi gerekir; sıradan bir kamerayla bu güvenli değildir. Onun yerine Windows Hello kullan. Ayrıntılar: [windows/README.md](windows/README.md) (İngilizce).

<img src="docs/img/windows.tr.png" width="420" alt="Windows'ta Sima">

## Otomatik kilit ve duruş uyarısı

İkisi de sen açana kadar **kapalıdır**. Sima penceresinden ya da terminalden açılır:

```bash
sudo sima away on 20
sudo sima posture on 5
sudo sima away off
sudo sima posture off
```

- Her kontrolde kameranın ışığı yaklaşık iki saniye yanar. Hiçbir şey kaydedilmez.
- Son 30 saniyede fare ya da klavye kullandıysan, oda karanlıksa ya da kamerayı başka bir program kullanıyorsa ekran kilitlenmez.
- Otomatik kilit GNOME simgesine ihtiyaç duyar. GNOME'un kendi ekran kilidini de açık bırak.
- Kamerayı oynattıktan ya da sandalyeni değiştirdikten sonra `sima posture on` komutunu tekrar çalıştır. Bu bir hatırlatmadır, tıbbi tavsiye değildir.

## Komutlar

| | |
|---|---|
| `sima-setup` | Sima penceresi (`sudo` olmadan) |
| `sima enroll [NAME]` | Terminalden görünüm kaydet, örneğin `sudo sima enroll glasses` |
| `sima test` | 15 saniye boyunca eşleşme, canlılık ve ışık değerleri |
| `sima list` / `sima remove NAME` | Kayıtlı görünümleri göster ya da sil |
| `sima forget` / `sima wipe` | Kendiliğinden öğrenilenleri / bütün yüz verisini sil |
| `sima doctor` | Kurulumu denetle, son denemeleri göster |
| `sima away on [MIN]` / `off` / `now` | Kimse yoksa kilitle, varsayılan 20 dakika |
| `sima posture on [MIN]` / `off` / `now` | Duruş uyarısı, varsayılan 5 dakika |
| `sima pam enable\|disable SERVICE` | `sudo`, `gdm-password`, `sddm` ya da `lightdm` için aç veya kapat |
| `sima indicator enable\|disable` / `sima login-indicator enable\|disable` | Simge: masaüstü ve kilit ekranı / giriş ekranı |

`sima-setup` dışındaki bütün komutlar `sudo` ister. Ayarlar `/etc/sima/config.toml` dosyasındadır.

## Sorun giderme

- **Beni tanımıyor:** `sudo sima doctor` son denemeleri ve nedenlerini gösterir. En çok işe yarayan, o anki ışıkta yeniden kayıt yapmaktır: `sudo sima enroll aksam`.
- **Simge çıkmıyor:** Oturumu bir kez kapatıp aç, sonra `sudo sima doctor` çıktısındaki `indicator` satırına bak.
- **Giriş ekranı bozuldu:** Ctrl+Alt+F3'e bas, şifrenle gir ve sırayla çalıştır: `sudo sima login-indicator disable`, `sudo sima pam disable gdm-password`, `sudo reboot`.
- **Chrome ya da Wi-Fi parola soruyor:** Yüz tanıma GNOME anahtarlığını açamaz. Bir kez şifreyle giriş yapınca açılır.

## Kaldırma

```bash
sudo ./uninstall.sh
```

Yüz verilerin dahil her şeyi siler.

## Güvenlik

Hangi saldırıya karşı ne yapıldığı, Sima'nın nelere karşı **koruyamadığı** ve ölçülen değerler [docs/SECURITY.md](docs/SECURITY.md) dosyasında (İngilizce).

## Lisanslar

Kod MIT lisanslıdır. Modeller kurulum sırasında indirilir ve kendi lisansları vardır:

| | | |
|---|---|---|
| YuNet | Yüzü bulur | MIT |
| MiniFASNet | Baskı ve ekranı ayırt eder | Apache-2.0 |
| ArcFace R50 | Yüzü tanır (varsayılan) | InsightFace, **yalnızca ticari olmayan araştırma** |
| SFace (`./install.sh --sface`) | Yüzü tanır | Apache-2.0 |

---

<sub>Sima bağımsız bir projedir. Apple ile bir bağlantısı yoktur ve Apple tarafından onaylanmamıştır. Face ID, Apple Inc. şirketinin ticari markasıdır.</sub>
