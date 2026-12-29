<p align="center"><img src="ui/io.github.canyorg.Sima.svg" width="96" alt=""></p>
<h1 align="center">Sima - faceidforpc</h1>
<p align="center">Sıradan bir web kamerasıyla Linux için yüz tanıma. Linux ve Windows için otomatik kilit ve duruş uyarısı.</p>

<div align="center">

[English](README.md) · **Türkçe** · [Deutsch](README.de.md) · [Русский](README.ru.md)

</div>

Kameraya bak; `sudo`, kilit ekranı ya da giriş ekranı açılsın. Şifren her zaman çalışmaya devam eder. Sima tamamen kendi bilgisayarında çalışır.

> **Durum: alfa.** Sıradan bir kamera, Face ID ya da Windows Hello gibi kızılötesi sistemlerin güvenliğine ulaşamaz. Sima şifrenden daha güçlü değil, daha pratiktir. Güvenmeden önce [Güvenlik](docs/SECURITY.tr.md) sayfasını oku.

## Ekran görüntüleri

| Ayarlar | Yüzü ayarlama | Gözlükle ikinci tarama |
|:---:|:---:|:---:|
| ![Ayarlar](docs/img/settings.tr.png) | ![Yüzü ayarlama](docs/img/scan.tr.png) | ![Gözlükle ikinci tarama](docs/img/glasses.tr.png) |

Ekranın üstündeki simgenin söyledikleri:

![Ekranın üstündeki simgenin söyledikleri](docs/img/indicator.tr.png)

<sub>Ayarlama ekranındaki yüz bir çizimdir.</sub>

## Özellikler

- **Değişen halini öğrenir.** Yeni gözlük, sakal ya da saç yüzünden emin olamazsa bir kez şifreni ister. Şifre doğruysa o halini hatırlar.
- **İstersen ekstra güvenlik.** Yüzün tek başına yaklaşık bir saniyede açar. Ekstra güvenliği açarsan Sima rastgele yönlere iki baş dönüşü de ister; bunu hiçbir fotoğraf yapamaz. Yanlış döner, dönmez ya da iptal edersen şifreni girene kadar yüz tanıma kapanır.
- **Yalnızca senin kameranla çalışır.** Yüzün, kaydedildiği kameraya bağlıdır. Başkasının taktığı kamera ve uzaktan bağlantılar reddedilir.
- **Yönlendirmeli kurulum.** Sabit dur, sonra başını sağdan sola çevir. Çember doldukça ilerler. Gözlük için ikinci bir tarama yapılır.
- **Ekrandaki simge.** GNOME masaüstünün ve kilit ekranının üstündeki küçük yüz ne yapacağını söyler. İstersen giriş ekranına da eklenir.
- **Uzaklaşınca kilitler (isteğe bağlı).** 20 dakikada bir, ya da senin seçtiğin sıklıkta, ekranın başında mısın diye bakar. Önce fare ya da klavye en son ne zaman kullanılmış, ona bakar. 10 dakikadır kullanılmamışsa kamerayı açar. Kimse yoksa 10 saniye geri sayar ve ekranı kilitler.
- **Dik oturmanı hatırlatır (isteğe bağlı).** Dik oturduğun hali kaydeder; aşağı kayınca, ekrana yaklaşınca ya da başın yana yatınca uyarır.
- **Gizlidir.** Fotoğraf saklamaz, servisin internet erişimi yoktur. Yüzün şifrelenmiş sayılar olarak tutulur. TPM varsa anahtarı o korur.
- **Önce şifre.** Yeniden başlatınca, 72 saat sonra ve beş başarısız denemeden sonra şifre ister.
- **Dört dil.** Türkçe, İngilizce, Almanca ve Rusça. Sistem diline göre seçilir.

## Nasıl çalışır

### Yüzle açma

1. `sudo` çalıştırırsın ya da kilit ekranını uyandırırsın. Sima kamerayı açar ve ekranın üstünde küçük bir yüz gösterir.
2. Yüzünü kayıtlı olanla karşılaştırır, fotoğraf ya da ekran olmadığını kontrol eder.
3. Her şey uyuyorsa yaklaşık bir saniyede açılır. Uymuyorsa şifreni her zamanki gibi yazarsın.

**Ekstra güvenlik açıksa** Sima başını iki kez çevirmeni de ister, her seferinde rastgele bir yöne. Fotoğraf bunu yapamaz, hazır bir videonun da yönü tutturması gerekir. Sima penceresinden ya da `sudo sima extra on` ile açılır.

Bilgisayar yeniden başladıktan sonra, 72 saatte bir ve beş başarısız denemeden sonra önce şifre istenir. İstenen dönüş yanlış, eksik ya da iptal edilmişse şifre hemen istenir.

Görünümün değiştiyse, örneğin yeni gözlük taktıysan, Sima emin olamayıp şifre isteyebilir. Şifre doğruysa o halini de hatırlar.

### Uzaklaşınca kilitleme

```mermaid
flowchart TD
    A[Kontrol zamanı] --> B{Son 10 dakikada fare ya da<br>klavye kullanıldı mı?}
    B -- evet --> O[Ekran açık kalır,<br>kamera açılmaz]
    B -- hayır --> C{Kamera birini<br>görüyor mu?}
    C -- evet --> P[Ekran açık kalır]
    C -- "hayır, üst üste iki kez" --> D[10 saniye geri sayım]
    D -- "biri gelir ya da<br>fare oynar" --> P
    D -- kimse yok --> L[Ekran kilitlenir]
```

Yani hiçbir şeye dokunmadan okuyor ya da film izliyorsan kamera seni görür ve ekran açık kalır. Oda karanlıksa ya da kamera başka yere çevrilmişse de kilitlenmez. Sima bunu arkandaki görüntüden anlar.

### Dik oturma uyarısı

Bunu açtığında Sima yüzünün görüntüde ne kadar yüksekte ve ne kadar büyük olduğunu not eder. Sonra karşılaştırır; üst üste iki kez çökmüş, ekrana yaklaşmış ya da başını eğmişsen haber verir.

### Neler saklanır

| | |
|---|---|
| Yüzün | Şifrelenmiş sayılar olarak, yalnızca bu bilgisayarda |
| Dik oturuşun | Üç sayı |
| Arkandaki görüntü | Birkaç yüz nokta, yalnızca bellekte, yeniden başlatınca silinir |
| Fare ve klavye | Yalnızca en son ne zaman kullanıldıkları, ne yazdığın asla |
| Fotoğraf ve video | Hiçbir zaman |

## Gerekenler

- Fedora 43 ve 44, Ubuntu 24.04, 26.04 ve 26.10 ya da Debian 13. Kurulum bunların hepsinde test edilir.
- Python 3.12 ya da yenisi ve systemd
- Bir web kamerası
- Pencere ve simge için GNOME 46–51. GNOME yoksa geri kalan her şey terminalde çalışır.

## Kurulum

**1.** Kur. Yaklaşık 200 MB indirir ve giriş ayarlarına dokunmaz:

```bash
git clone https://github.com/canyorg/sima-faceidforpc sima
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

Windows sürümü 10 dakikada bir bakar, kimse yoksa ekranı Windows+L gibi kilitler. 5 dakikada bir de duruşuna bakıp dik oturmanı hatırlatır. İkisi de ilk açılışta **açık** gelir; pencereden kapatabilir ya da süresini değiştirebilirsin. Her kontrolde ve kilitlemeden önceki geri sayım boyunca kameranın ışığı yanar. Bir kontrol yaklaşık iki saniye sürer. Hiçbir şey kaydedilmez.

[Sima.exe dosyasını indir](https://github.com/canyorg/sima-faceidforpc/releases/latest) ve çalıştır. Kurulum gerekmez. Dosya imzalı olmadığı için Windows ilk seferde uyarır.

**Yüzle Windows oturumu açmaz.** Bunun için şifrenin saklanıp Windows giriş ekranına verilmesi gerekir; sıradan bir kamerayla bu güvenli değildir. Onun yerine Windows Hello kullan. Ayrıntılar: [windows/README.md](windows/README.md) (İngilizce).

<img src="docs/img/windows.tr.png" width="420" alt="Windows'ta Sima">

## Otomatik kilit ve duruş uyarısı

Linux'ta ikisi de sen açana kadar **kapalıdır**. Sima penceresinden ya da terminalden açılır:

```bash
sudo sima away on 20
sudo sima posture on 5
sudo sima away off
sudo sima posture off
```

- Her kontrolde ve kilitlemeden önceki geri sayım boyunca kameranın ışığı yanar. Bir kontrol yaklaşık iki saniye sürer. Hiçbir şey kaydedilmez.
- Son 10 dakikada fare ya da klavye kullanıldıysa kamera hiç açılmaz ve ekran açık kalır. 10 dakikadan sık kontrol seçtiysen o süre geçerlidir. Sima yalnızca en son ne zaman kullanıldıklarını bilir, ne yazdığını değil.
- Dik oturma uyarısı da açıksa, onun kontrolü de kimseyi bulamazsa kilitler. Bunun için fare ve klavyenin o kontrolün süresi kadar kullanılmamış olması gerekir. Varsayılan 5 dakikayla bu, kalktıktan yaklaşık 5 dakika sonra demektir. Bu kontrol, nasıl oturduğunu görmesi gerektiği için sen yazarken de kamerayı açar.
- Oda karanlıksa, kamera başka yere bakıyorsa ya da kamerayı başka bir program kullanıyorsa ekran kilitlenmez.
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
| `sima camera show` / `sima camera trust` | Sima'nın kabul ettiği kamerayı göster / şu ankini kabul et |
| `sima extra on` / `off` | Ekstra güvenlik: baş çevirmeyi de iste, varsayılan kapalı |

`sima-setup` dışındaki bütün komutlar `sudo` ister. Ayarlar `/etc/sima/config.toml` dosyasındadır.

## Sorun giderme

- **"Bu, yüzünün kaydedildiği kamera değil":** Kameran yeni ya da başka bir USB girişine takılı. `sudo sima camera trust` çalıştır.
- **Beni tanımıyor:** `sudo sima doctor` son denemeleri ve nedenlerini gösterir. En çok işe yarayan, o anki ışıkta yeniden kayıt yapmaktır: `sudo sima enroll aksam`.
- **Simge çıkmıyor:** Oturumu bir kez kapatıp aç, sonra `sudo sima doctor` çıktısındaki `indicator` satırına bak.
- **Giriş ekranı bozuldu:** Ctrl+Alt+F3'e bas, şifrenle gir ve sırayla çalıştır: `sudo sima login-indicator disable`, `sudo sima pam disable gdm-password`, `sudo reboot`.
- **Chrome ya da Wi-Fi parola soruyor:** Yüz tanıma GNOME anahtarlığını açamaz. Bir kez şifreyle giriş yapınca açılır.

## Değişiklikler

**0.9.0**

- **Artık yüzün tek başına, yaklaşık bir saniyede açıyor.** Baş çevirme, ekstra güvenlik adında bir seçeneğe dönüştü ve güncellemeden sonra kapalı gelir. 0.8'deki korumayı istersen Sima penceresinden ya da `sudo sima extra on` ile aç. Güvenlik açısından anlamı: [güvenlik raporu](docs/SECURITY.tr.md).
- Karşılığında hızlı mod daha çok kareye bakıyor ve tek bir kare bile ekrana benziyorsa reddediyor.

**0.8.4**

- Yeni: dik oturma kontrolü boş koltuk görürse, otomatik kilit gibi 10 saniye geri sayıp ekranı kilitliyor. Bunun için otomatik kilit açık olmalı, fare ve klavye de dik oturma kontrolünün süresi kadar (normalde 5 dakika) kullanılmamış olmalı.

<details>
<summary>Önceki sürümler</summary>

**0.8.3**

- Yeni: otomatik kilit önce fareye ve klavyeye bakıyor. Son 10 dakikada kullanıldılarsa kamera hiç açılmıyor. Kullanılmadılarsa kamera bakıyor, kimse yoksa ekran kilitleniyor.
- Sen kalktıktan sonra ekran artık son tuştan yaklaşık 10 dakika sonra kilitleniyor, bir sonraki tam aralığı beklemiyor.

**0.8.2**

- Yeni: geri sayım boyunca kamera bakmaya devam ediyor. Biri gelirse ekran açık kalıyor.
- Yeni: kamera başka yere çevrilmişse Sima bunu anlıyor ve kilitlemiyor. Bunun için arkandaki görüntüyü birkaç yüz nokta olarak, yalnızca bellekte tutuyor. Arkanda düz bir duvar varsa anlayamaz.

**0.8.1**

- Düzeltildi: otomatik kilit. `sudo sima away now` kilitleyeceğini söylüyor ama kilitlemiyordu. Artık 10 saniye geri sayıp kilitliyor.
- Düzeltildi: kontrolden hemen önce kalktıysan ekran bir sonraki kontrole kadar açık kalıyordu. Sima artık fare ve klavyeye 30 saniye dokunulmamasını bekleyip geri sayıyor.
- Geri sayarken fareyi oynatırsan ya da GNOME kilitlemeyi reddederse gösterge bunu yazıyor.

**0.8.0**

- **Güvenlik güncellemesi, lütfen kur.** Bütün kod incelendi, on zayıflık bulundu ve hepsi düzeltildi. Ayrıntılar: [güvenlik raporu](docs/SECURITY.tr.md).
- Bir yerine rastgele iki baş dönüşü. Yanlış, eksik ya da iptal edilen dönüşten sonra şifre istenir.
- Yüzün kamerana bağlandı. Güncellemeden sonra şifreni bir kez gir. Yeni kamera ya da USB girişi için: `sudo sima camera trust`.
- Artık şifre olmadan hiçbir şey öğrenilmiyor, yavaşça uzayan sakal bile.
- Gösterge kimin sorduğunu yazıyor, örneğin sudo.

**0.7.0**

- Projenin yeni adı sima-faceidforpc, çünkü artık yalnızca Linux'ta çalışmıyor.
- Windows: iki yardımcı da ilk açılışta açık gelir; otomatik kilit 10, duruş uyarısı 5 dakikada bir. İkisi de pencereden kapatılabilir.
- Windows: ilk açılışta Sima dik oturmanı ister ve o halini kaydeder. Seni göremezse sonra tekrar dener.

**0.6.0**

- Yeni: Windows için Sima. Kurulum istemeyen tek dosya; otomatik kilit ve duruş uyarısı var.
- Ubuntu 24.04, 26.04, 26.10 ve Debian 13 desteği geldi. Her değişiklik bunlarda ve Fedora 43 ile 44'te kurulup test edilir.
- GNOME 51 desteği geldi, GNOME 50'deki bir hata düzeltildi.
- Giriş ekranında yüz tanıma artık sistemin kendi kontrollerinden sonra çalışır, örneğin root girişinin engellenmesi.

**0.5.0**

- Yeni: ekranın başında kimse yoksa kilitler. Önce 10 saniye geri sayar, fareyi oynatınca vazgeçer.
- Yeni: bütün ayarların bir arada olduğu Sima penceresi.
- Rusça eklendi. Bu sayfa da kendi ekran görüntüleriyle dört dilde.

**0.4.0**

- Yeni: duruş uyarısı. Dik oturduğun hali kaydeder; aşağı kayınca, ekrana yaklaşınca ya da başın yana yatınca uyarır.

**0.3.0**

- Seni daha kolay tanır: eşik düştü (0,42 yerine 0,38), süre uzadı (4 yerine 6 saniye), başını daha az çevirmen yeter.
- Üç yerine beş başarısız denemeden sonra duraklar.
- Uzayan sakal gibi yavaş değişimleri kendiliğinden takip eder.
- `sima doctor` artık simgenin durumunu ve son denemeleri nedenleriyle gösterir.

**0.2.0**

- Yönlendirmeli kurulum: sabit dur, sonra çember dolarken başını sağdan sola çevir.
- Yeşil yüzlü ekran simgesi: masaüstünde, kilit ekranında ve istersen giriş ekranında.
- Tarama sırasında yönlendirme: hareket etme, yaklaş, gözlüğünü çıkar gibi.

**0.1.0**

- İlk sürüm: Howdy'nin yerine `sudo`, kilit ekranı ve giriş ekranı için yüz tanıma.
- Doğru şifreden sonra değişen halini öğrenir, fotoğrafa karşı rastgele yöne baş çevirme ister.
- Şifreli yüz verisi, ayrı ve korumalı servis, yeniden başlatınca önce şifre.

</details>

## Kaldırma

```bash
sudo ./uninstall.sh
```

Yüz verilerin dahil her şeyi siler.

## Güvenlik

Hangi saldırıya karşı ne yapıldığı, bulunan ve düzeltilen açıklar ve Sima'nın nelere karşı **koruyamadığı** [güvenlik raporunda](docs/SECURITY.tr.md).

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
