# Güvenlik raporu

[English](SECURITY.md) · **Türkçe** · [Deutsch](SECURITY.de.md) · [Русский](SECURITY.ru.md)

Sima 0.9.0 · Aralık 2026

## Özet

0.8.0 için bütün kod saldırgan gözüyle okundu. **2 yüksek, 3 orta ve 5 düşük** önemde bulgu çıktı. Onu da düzeltildi. Otomatikleştirilebilen saldırılar artık her değişiklikte test olarak çalışıyor.

Bu inceleme projenin kendi içinde, bir yapay zekânın (Claude) yardımıyla yapıldı. **Bağımsız bir denetim değildir.** Sima hâlâ alfa aşamasındadır.

**Hiçbir kodun kaldıramayacağı sınır:** Sıradan bir kamera düz, renkli bir görüntü görür. Verilen yönlere uyabilen birinin oynattığı çok iyi bir video ya da deepfake onu kandırabilir. Face ID ve Windows Hello gibi kızılötesi sistemler daha güçlüdür. Kolaylık önemliyse Sima'yı, güvenlik önemliyse şifreni ya da bir FIDO2 anahtarını kullan.

## Hızlı mı, ekstra güvenli mi

0.9.0'dan beri varsayılan olarak yüzün tek başına yeterli. Bu hızlıdır, ama eskisinden daha az güvenlidir. **Ekstra güvenliği** açarsan Sima, 0.8.0'ın her zaman yaptığı gibi rastgele iki baş dönüşü de ister.

| | Hızlı (varsayılan) | Ekstra güvenlik |
|---|---|---|
| Kâğıtta ya da telefonda fotoğraf | Ekran ve kâğıt kontrolü | Aynı kontrol, ayrıca fotoğraf başını çeviremez |
| İyi hazırlanmış video | **Yalnızca ekran ve kâğıt kontrolü** | İki yönü de tutturması gerekir |
| Sen ekran başındayken `sudo` çağıran zararlı yazılım | **Sen hiçbir şey yapmadan başarabilir** | Başını çevirmen gerekir |

Sima penceresinden ya da `sudo sima extra on` ile açılır. Bilgisayarına başkaları da erişebiliyorsa ya da Sima'yı `sudo` için kullanıp tam güvenmediğin programlar çalıştırıyorsan açman iyi olur.

## Hangi sürüm güvenli

| Sürüm | |
|---|---|
| 0.8.0 ve sonrası | Destekleniyor |
| 0.7.0 ve öncesi | **Lütfen güncelle.** S-01 ve S-02 Linux'taki yüzle açmayı etkiler |

Windows programı kimsenin oturumunu açmaz. Bu yüzden S-01 ile S-09 arası onu ilgilendirmez.

## Ne, kime karşı korunuyor

Sima oturumunu, `sudo`yu ve kayıtlı yüz verini korur. root'a ve çekirdeğe güvenir: Onları ele geçiren zaten kazanmıştır.

| Saldırgan | Hesaba katıldı mı |
|---|---|
| Bilgisayarının başına geçen, elinde fotoğrafın ya da hazır videon olan yabancı | Evet |
| Aynı kişi, yanında kendi USB cihazıyla | Evet, sınırları aşağıda |
| Uzaktan bağlanan biri, örneğin SSH ile | Evet |
| Aynı bilgisayarın başka bir kullanıcısı | Evet |
| Diskini kopyalayan biri | Kısmen, disk şifrelemesi kullan |
| Senin hesabında zaten çalışan zararlı yazılım | Yalnızca daha görünür hale getirildi |
| root, değiştirilmiş çekirdek, şifreni bilen biri | Hayır |

## Bulgular

Önem dereceleri projenin kendi değerlendirmesidir.

| No | Önem | Saldırgan ne yapabilirdi | Şimdi |
|---|---|---|---|
| S-01 | Yüksek | İstenen yön elindeki videoya uymayınca iptal edip (Ctrl+C) ya da kamerayı çekip sınırsız deneyebilirdi | Cevapsız kalan bir yön, şifre girilene kadar yüzle açmayı kilitler; servis çökse bile. Bir yerine iki dönüş isteniyor. Ekstra güvenlik açıkken geçerlidir. Hızlı modda ise resim gösterirken iptal etmek hata sayılır |
| S-02 | Yüksek | Videoyu doğrudan veren sahte bir kamera takabilirdi | Profil tek bir kameraya bağlı: model, seri numarası ve USB girişi. Sanal kameralar her zaman reddedilir |
| S-03 | Orta | SSH ile bağlanıp isteği yerelmiş gibi gösterir, başını çevirmeni bekleyebilirdi | O kullanıcının uzak oturumu varken ve kaynak belirsizken reddedilir |
| S-04 | Orta | Ekran kontrolünü düz yüzle geçip dönüşte başka bir şey gösterebilirdi | Dönen yüz de kontrol ediliyor. Yön söylendiğinde zaten dönmekte olan baş, kayıt sayılıyor. Ekstra güvenlik açıkken geçerlidir |
| S-05 | Orta | Bir kez girebilen, sana benzeyen biri Sima'nın hatırladığı yüzü yavaşça kaydırabilirdi | Artık şifre olmadan hiçbir şey öğrenilmiyor |
| S-06 | Düşük | Hesabındaki bir program `sudo sima` komutunun terminaline ulaşabilirdi | Yardımcı komutlar terminalsiz ve sabit yollarla çalışıyor |
| S-07 | Düşük | Ayar penceresi açık kaldığı sürece yönetici yetkisi de açık kalıyordu | 5 dakika kullanılmazsa yetki bitiyor |
| S-08 | Düşük | Ayar dosyasıyla ekran kontrolü kapatılabiliyordu | Böyle değerler reddediliyor. Baş çevirme 0.9.0'dan beri görünür bir seçenek |
| S-09 | Düşük | Gizli bir program, kim olduğunu belli etmeden yüzünü isteyebilirdi | Gösterge soran servisi yazıyor, örneğin "sudo: ..." |
| S-10 | Düşük | Değiştirilmiş bir derleme aracı programın içine girebilirdi | Bütün derleme adımları ve paketler sağlama toplamıyla sabitlendi |

### S-01, sayılarla

Bu bölüm ekstra güvenlikle ilgilidir. Baş dönüşü istenmiyorsa ekran kontrolünü geçen bir video içeri girer.

Test, elinde tek bir hazır video olan ve videosu ekran olarak fark edilmeyen bir saldırganı canlandırır. Yani en kötü durumu.

| | Girebildi |
|---|---|
| 0.7.0 | 20 denemenin 20'sinde |
| 0.8.0 ya da ekstra güvenlikle 0.9.0 | 300 denemenin 87'sinde (%29, beklenen %25), sonrasında şifre gerekir |

Her doğru şifre bir yeni deneme hakkı doğurur. `/etc/sima/config.toml` içinde `challenge_steps = 3` bu ihtimali bir kez daha yarıya indirir. İstenen yöne göre video değiştirebilen birini dönüşler **durdurmaz**, onu yalnızca ekran kontrolü durdurabilir.

## Hangi saldırıyı ne durdurur

| Deneme | Koruma |
|---|---|
| Başka biri | Kesintisiz takip edilen tek bir yüzün 5 karesinde eşleşme, ekstra güvenlikte 3 |
| Kâğıtta ya da telefonda fotoğraf | Ekran ve kâğıt kontrolü. Ekstra güvenlikte ayrıca rastgele iki baş dönüşü |
| Fotoğrafı sağa sola çevirmek | Ekstra güvenlikte: dönüş yüzün kendi içinde ölçülür, düz bir resimde bu değer neredeyse değişmez |
| Arada yüz değiştirmek | Kesintisiz takip. Ekstra güvenlikte dönen yüz karşıdan görünenle eşleşmeli |
| Tekrar tekrar denemek | 5 hatadan sonra, uyulmayan bir yönde ise hemen durur |
| Kopyalanan yüz verisi | AES-256-GCM, kullanıcı adına bağlı, varsa anahtarı TPM korur |
| Değiştirilen modeller | Her açılışta SHA-256 ile kontrol |
| Servisin kendisindeki bir açık | Ağ yok, ev klasörlerine erişim yok, kısa bir sistem çağrısı listesi, tek özel yetki (chown). `systemd-analyze security` puanı 1.5 (0 en iyi, 10 en kötü) |

## Geriye kalan riskler

- **İyi videolar, deepfake'ler ve 3B maskeler.** Hızlı modda yalnızca ekran kontrolünü geçmeleri yeter. Ekstra güvenlikte söylenen yönlere de uymaları gerekir.
- **Tek yumurta ikizi** ya da çok benzeyen biri.
- **Zorla kameraya baktırılmak.**
- **Hesabında çalışan zararlı yazılım.** Sen ekran başındayken `sudo` çağırabilir. Hızlı modda bu yeterlidir, ekstra güvenlikte başını çevirmen gerekir. Sen bir şey başlatmadan gösterge çıkarsa başka yere bak ve Ctrl+C'ye bas.
- **Özel bir USB cihazı**: Kameranın seri numarasını taklit edip aynı girişe takılırsa.
- **Kopyalanan şifresiz disk.** TPM yoksa anahtar aynı disktedir. TPM varsa da bilgisayarını kendi sistemiyle açan biri ona ulaşabilir. LUKS ve Secure Boot kullan.
- **Geri yüklenen eski veri.** root yetkisi olan biri eski bir profili geri koyabilir.
- **SELinux (Fedora).** Giriş ekranının Sima ile konuşmasını sağlayan kural gerekenden geniş, çünkü Sima'nın kendine ait bir SELinux türü yok.
- **Otomatik kilit bir kolaylıktır.** Kamera kapatılmış, çevrilmiş ya da meşgulse, oda karanlıksa veya herhangi bir yüz görünüyorsa kilitlemez.
- **Sima.exe imzalı değil.** Her sürüme sağlama toplamı eklenir, 0.8.0'dan itibaren GitHub'ın nerede derlendiğini gösteren belgesi de.
- **Pillow (Windows)** için yayımlanmış, düzeltmesi olmayan bir açık var (CVE-2026-137940). Bozuk hazırlanmış resim dosyalarıyla ilgili. Sima resim dosyası açmıyor.

## Nasıl test edildi

- 91 otomatik test. Servise saldırılar, giriş modülüne karşı kötü niyetli bir servis (bellek hatası denetimiyle) ve rastgele veri dahil.
- Test videolarında gerçek modellerle, iki modda da gerçek giriş: sahibi, sahibinin benzetim bir telefondaki videosu, başka biri, donmuş görüntü, sallanan resim, değişen görünüm.
- Fedora 43 ve 44, Ubuntu 24.04, 26.04 ve 26.10, Debian 13 üzerinde kurulum, `sudo` ve kaldırma.
- CodeQL: 0 bulgu. Paket kontrolü: yukarıdaki Pillow açığı dışında bilinen bir şey yok.

**Test edilmeyen:** Gerçek kamera karşısında, hata oranı verebilecek sayıda gerçek baskı, telefon, maske ve deepfake. Aşağıdaki sayılar kaba bir kontroldür, kıyaslama testi değildir.

| Benzerlik (25 resimden 300 çift) | ArcFace R50 | SFace |
|---|---|---|
| Aynı kişi, en düşük | 0.52 | 0.60 |
| Aynı kişi, çizilmiş gözlük ve sakalla, en düşük | 0.40 | 0.41 |
| Farklı kişiler, en yüksek | 0.20 | 0.34 |
| **Açmak için gereken** | **0.38** | **0.50** |
| **Şifreyle birlikte öğrenmek için gereken** | **0.30** | **0.42** |

50 dereceye kadar eğilen bir fotoğraf dönüş değerini en fazla 0.09 oynattı. Gereken değer 0.18.

## Önerilen ayarlar

1. Diski şifrele (LUKS), Secure Boot açık kalsın.
2. Sima'yı kilit ekranında kullan. Tanımadığın programları sık çalıştırıyorsan `sudo` için kapat: `sudo sima pam disable sudo`.
3. Ekstra güvenliği aç: `sudo sima extra on`. Daha da fazlası için `challenge_steps = 3` yap.
4. Yeni kamera ya da başka USB girişi: `sudo sima camera trust`.
5. Arada bir `sudo sima doctor` çıktısına bak. Son denemeleri gösterir.

## Şifrenin doğru olduğu nasıl anlaşılıyor

Yüz reddedilince servis, giriş modülüne tek kullanımlık bir kod verir. Programlar sonraki giriş adımına ancak doğru şifreyle geçer. Kod oradan gelirse şifre doğru demektir. Bir kez ve üç dakika geçerlidir. Kod gelmezse hiçbir şey öğrenilmez, kilit de kalkmaz.

## Açık bildirmek

Lütfen herkese açık bir issue açma. [Özel olarak bildir](https://github.com/canyorg/sima-faceidforpc/security/advisories/new) ve nasıl tekrarlanacağını yaz.
