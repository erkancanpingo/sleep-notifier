# sleep-notifier

MacOS Sonoma (Intel) için: webcam görüntüsünden kişinin bilgisayar başında
**uykuya daldığını** (gözler uzun süre kapalı / EAR düşük) ya da **masadan
ayrıldığını** (kamerada yüz algılanamıyor) tespit edip Telegram'dan bildiren
arka plan servisi. İzleme yalnızca Telegram'dan gönderilen komutla açılıp
kapatılır; birden fazla Telegram hesabı ile ortak kontrol edilebilir.

## 1. Genel çalışma mantığı

- **Ana process (`main.py`)**: launchd tarafından `KeepAlive=true` ile her
  zaman ayakta tutulur. Telegram komutlarını dinler ama **webcam'i
  `/start_watch` gelmeden açmaz**.
- **İzleme (kamera + tespit)**: yalnızca `/start_watch` sonrası ayrı bir
  thread'de çalışır, `/stop_watch` ile durur (ana process kapanmaz).
- **Watchdog (`watchdog.py`)**: launchd tarafından ayrı, `KeepAlive` OLMAYAN
  bir ajan olarak periyodik (varsayılan 5 dakikada bir) çalıştırılır; ana
  process'in heartbeat'i bayatlamışsa (çökmüş/durmuş olabilir) Telegram'a
  uyarı gönderir.
- **Çoklu hesap kontrolü**: `config.yaml` içinde birden fazla
  `authorized_chat_ids` tanımlanabilir. Bu hesapların **hepsi**
  `/start_watch`, `/stop_watch`, `/status` komutlarını kullanabilir ve
  **hepsi** tüm bildirimleri (uyku, ayrılma, start/stop onayı, beklenmedik
  kapanma, watchdog uyarısı) alır — böylece izlemeyi paylaşan hesaplar
  birbirinin yaptığı değişikliklerden haberdar olur.

## 2. Dosya yapısı

```
main.py               ana process: komut dinleyiciyi, heartbeat'i başlatır
telegram_listener.py  getUpdates ile komut dinleme + yetki kontrolü
telegram_notifier.py  sendMessage / sendPhoto (çoklu chat_id'ye broadcast)
face_tracker.py       mediapipe face_mesh ile EAR hesaplama
presence_tracker.py   uyku / ayrılma state machine + cooldown
watchdog.py           ayrı script: heartbeat bayatlamışsa uyarı gönderir
uninstall_confirm.py  kaldırma için Telegram'dan onay kodu bekler
state.py              state.json okuma/yazma (thread-safe)
config.py             config.yaml + .env yükleme
config.yaml           yapılandırma (install.sh tarafından doldurulur)
requirements.txt      bağımlılıklar
install.sh            kurulum (interaktif: token + chat_id'ler sorulur)
uninstall.sh          telefon onaylı kaldırma
```

## 3. Kurulum

### 3.1 Gereksinimler

- Python 3 yüklü olmalı.
- Telegram bot token ve yetkili `chat_id` değerleri hazır olmalı.
- Proje dizininin bilgisayarda bulunması gerekir.

### 3.2 Projeyi hazırlama

Terminalde proje dizinine gidin:

```bash
cd /Users/erkan.yasa/sleep-notifier
```

Betikleri çalıştırılabilir hale getirin:

```bash
chmod +x install.sh uninstall.sh
```

### 3.3 Telegram bot ve yetkili chat_id

#### Bot token alma

1. Telegram'da `@BotFather` ile sohbet açın.
2. `/newbot` yazın ve bir isim/kullanıcı adı verin.
3. Size verilen token'ı not edin.

#### chat_id bulma

1. Yetkili olacak her Telegram hesabıyla `@userinfobot` sohbeti açın.
2. Botun size verdiği `Id` değerini not edin.
3. Her yetkili hesabın bota `/start` yazdığından emin olun.

### 3.4 install.sh çalıştırma

```bash
./install.sh
```

Script sizden şunları isteyecektir:

- `Telegram Bot Token`
- `1. chat_id` (zorunlu)
- `2. chat_id` (opsiyonel)
- `3. chat_id` (opsiyonel)

Script şu adımları uygular:

1. `pip install -r requirements.txt` ile bağımlılıkları yükler.
2. `config.yaml` dosyasına bot token ve yetkili chat_id'leri yazar.
3. `~/Library/LaunchAgents/com.sleepnotifier.main.plist` ve
   `~/Library/LaunchAgents/com.sleepnotifier.watchdog.plist` dosyalarını
   oluşturur.
4. Bu servisleri `launchctl load` ile başlatır.

Kurulum tamamlandığında Telegram'dan bota `/status` göndererek bağlantıyı test edin.

### 3.5 Python bağımlılıkları elle yükleme

Eğer `install.sh` yerine manuel kurulum yapmak isterseniz:

```bash
python3 -m pip install --upgrade pip
python3 -m pip install -r requirements.txt
```

> `requirements.txt` dosyası `numpy`, `opencv-python`, `mediapipe`,
> `requests`, `pyyaml` paketlerini içerir.

### 3.6 Kamera izni

macOS, ilk `/start_watch` komutunda kamera erişim izni isteyebilir. Bu izin
arka planda çalışırken görünmeyebilir; bu durumda:

1. `Sistem Ayarları > Gizlilik ve Güvenlik > Kamera` bölümüne gidin.
2. `Terminal` veya `python3` için izin verin.
3. Gerekirse `main` servisini yeniden yükleyin:

```bash
launchctl unload ~/Library/LaunchAgents/com.sleepnotifier.main.plist
launchctl load ~/Library/LaunchAgents/com.sleepnotifier.main.plist
```

### 3.7 .env ile gizli bilgi yönetimi

Token/chat_id bilgilerini `config.yaml` yerine `.env` dosyasından okumak
isterseniz proje dizinine aşağıdaki içeriği ekleyin:

```
SLEEP_NOTIFIER_BOT_TOKEN=123456789:AAExxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
SLEEP_NOTIFIER_CHAT_IDS=111111111,222222222
```

Bu değerler `config.yaml` içindeki aynı ayarların önüne geçer.

## 4. Telegram komutları

| Komut          | Açıklama                                                    |
|----------------|--------------------------------------------------------------|
| `/start_watch` | Webcam izlemesini başlatır → "İzleme başlatıldı."           |
| `/stop_watch`  | Webcam izlemesini durdurur (ana process **kapanmaz**)        |
| `/status`      | Aktif/pasif durumu, son başlatma/durdurma/heartbeat zamanı   |

Yalnızca `config.yaml > telegram.authorized_chat_ids` içindeki chat_id'lerden
gelen komutlar işlenir; diğer tüm mesajlar sessizce yok sayılır (sadece log'a
yazılır). Tüm komut yanıtları ve olay bildirimleri **tüm yetkili hesaplara**
birden gönderilir.

## 5. Tespit mantığı

- **Uyku**: mediapipe face_mesh ile göz landmark'larından Eye Aspect Ratio
  (EAR) hesaplanır. EAR, `detection.ear_threshold` altında kesintisiz
  `detection.eyes_closed_duration_sec` saniye kalırsa "😴 uyuya kalmış
  olabilirsiniz" bildirimi gider.
- **Ayrılma**: kamerada kesintisiz `detection.absence_duration_sec` saniye
  hiç yüz algılanamazsa "🚶 kimse görünmüyor" bildirimi gider.
- Her iki olay da `notifications.cooldown_sec` süresince tekrar tetiklenmez;
  durum hâlâ devam ediyorsa cooldown sonunda yeniden hatırlatma gönderilir.
- `notifications.send_photo_on_sleep: true` yapılırsa uyku tespitinde
  webcam karesi de `sendPhoto` ile eklenir (varsayılan kapalı).

## 6. Beklenmedik kapanma ve watchdog

- `/stop_watch` **sadece izlemeyi** durdurur; ana process ve komut
  dinleyici açık kalır — bu normal bir olaydır ve "İzleme durduruldu"
  bildirimi gider.
- Ana process'in **tamamı** (Ctrl+C, `kill`, Activity Monitor'den
  sonlandırma, `launchctl unload`, sistem kapanışı/restart) durursa, bu daha
  kritik bir olaydır: `main.py` SIGINT/SIGTERM sinyallerini ve
  `atexit`'i yakalayıp kapanmadan hemen önce (kısa timeout'lu, bloklayıcı
  bir istekle) "⚠️ Uygulamanın tamamı kapatıldı, artık komut dinlenmiyor."
  bildirimini göndermeye çalışır.
- **Sınırlama**: `kill -9` (SIGKILL) Python tarafından yakalanamaz; bu
  durumda hiçbir kapanış bildirimi gönderilemez. Bunu telafi etmek için:
  - `main.py`, `heartbeat.interval_sec` (varsayılan 300s) sıklıkla
    `state.json`'a zaman damgası yazar.
  - Ayrı, hafif bir **watchdog script'i** (`watchdog.py`) launchd ile
    `StartInterval` (varsayılan 300s) ile periyodik çalışır (KeepAlive
    kullanmaz, sadece kontrol edip çıkar); son heartbeat
    `watchdog.stale_after_sec` (varsayılan 900s) saniyeden eskiyse ana
    process'in çökmüş olabileceğini varsayıp Telegram'a
    "🚨 [Watchdog] ana process çalışmıyor gibi görünüyor" uyarısı gönderir,
    heartbeat düzelince de "✅ tekrar çalışıyor" bilgisini verir.

## 7. Kaldırma (uninstall) — Telegram'dan telefon onayı ile

Kazara ya da izinsiz kaldırmayı önlemek için `uninstall.sh` doğrudan
silmez; önce Telegram'a rastgele 6 haneli bir onay kodu gönderir ve
yetkili hesaplardan birinin bunu geri yazmasını bekler:

```bash
cd ~/sleep-notifier
./uninstall.sh          # varsayılan 300 sn onay bekler
./uninstall.sh 120      # 120 sn onay bekler
```

Akış:

1. Script tüm yetkili chat_id'lere şu mesajı gönderir:
   `Onaylamak için: /confirm_uninstall <kod>` / `İptal: /cancel_uninstall`
2. Telegram'dan (herhangi bir yetkili hesaptan) `/confirm_uninstall <kod>`
   gelirse: launchd servisleri durdurulur (`launchctl unload`), plist
   dosyaları silinir; log/state dosyalarını silmek isteyip istemediğiniz
   ayrıca sorulur.
3. `/cancel_uninstall` gelirse ya da süre dolarsa: **hiçbir şey silinmez**.
4. Proje klasörünün kendisi silinmez (script kendi kendini silmeye
   çalışmaz) — isterseniz kaldırma bittikten sonra elle
   `rm -rf ~/sleep-notifier` çalıştırın.

Not: bu onay akışı ana process'in offset takibiyle çakışmaması için kendi
`getUpdates` çağrılarında hiçbir zaman `offset` göndermez; bu yüzden ana
process çalışırken de, durdurulmuşken de güvenle kullanılabilir.

## 8. Loglama

Tüm olaylar (komutlar, uyku/ayrılma tespiti, beklenmedik kapanma, watchdog
tetiklenmesi, hatalar) şuraya yazılır:

```
~/Library/Logs/sleep-notifier.log
```

launchd'nin kendi stdout/stderr yakalaması ayrıca şuraya gider:

```
~/Library/Logs/sleep-notifier.out.log / .err.log
~/Library/Logs/sleep-notifier-watchdog.out.log / .err.log
```

## 9. Performans notları

- Görüntü işleme varsayılan `320x240` çözünürlükte, `5 FPS` yapılır —
  Intel i5'i zorlamamak için bilinçli olarak düşük tutulmuştur.
- `dlib` **kullanılmamıştır**; Intel Mac'te kurulum sorunu çıkarabildiği
  için tüm yüz/göz tespiti `mediapipe` ile yapılır.
- Tüm Telegram istekleri `try/except` ile sarılmıştır; ağ hatası uygulamayı
  çökertmez, loglanır ve bir sonraki döngüde tekrar denenir.

## 10. Test adımları (kurulumdan sonra)

1. **Bağlantı testi**: Telegram'dan bota `/status` gönderin →
   "İzleme durumu: PASİF" yanıtını almalısınız.
2. **Yetkisiz hesap testi**: yetkili olmayan bir hesaptan `/status`
   gönderin → hiçbir yanıt gelmemeli (log'da "yetkisiz chat_id" görülür).
3. **İzleme başlatma**: `/start_watch` gönderin → "İzleme başlatıldı."
   yanıtı ve kamera ışığının yanması beklenir (varsa).
4. **Uyku tespiti**: Kameraya bakarken gözlerinizi ~8-10 saniye kapalı
   tutun → "😴 uyuya kalmış olabilirsiniz" bildirimi gelmeli.
5. **Ayrılma tespiti**: Kameranın görüş alanından çıkıp ~1 dakika bekleyin
   → "🚶 kimse görünmüyor" bildirimi gelmeli.
6. **Durdurma**: `/stop_watch` gönderin → "İzleme durduruldu." yanıtı,
   kamera ışığı sönmeli.
7. **Beklenmedik kapanma**: Terminalden
   `pkill -f "python3 .*main.py"` (SIGTERM) çalıştırın → "⚠️ Uygulamanın
   tamamı kapatıldı" bildirimi gelmeli. (Not: `pkill -9` ile test ederseniz
   hiçbir bildirim gelmeyecektir — bu beklenen bir durumdur, madde 6'ya
   bakın; bunun yerine watchdog'un devreye girmesini görmek için
   `watchdog.stale_after_sec` değerini test amaçlı geçici olarak düşürüp
   `python3 watchdog.py` çalıştırabilirsiniz.)
8. **Yeniden başlatma**: `launchctl load` ile tekrar başlatın →
   "🟢 komut dinleyicisi başlatıldı" bildirimi gelmeli, `/status` PASİF
   döner (izleme otomatik açılmaz, güvenlik gereği).
9. **Kaldırma testi**: `./uninstall.sh 60` çalıştırıp Telegram'dan
   `/confirm_uninstall <kod>` yazarak onaylayın, ardından
   `launchctl list | grep sleepnotifier` ile servislerin kalktığını
   doğrulayın.

## 11. Sorun giderme

- **mediapipe kurulum hatası**: `python3 --version` ile Python 3.9-3.11
  arasında olduğundan emin olun; mediapipe çok yeni Python sürümlerinde
  wheel bulamayabilir. Gerekirse `brew install python@3.11` ile ayrı bir
  Python kurup `install.sh`'ı o Python ile çalıştırın.
- **Webcam açılmıyor**: madde 3.4'teki kamera izinlerini kontrol edin;
  `~/Library/Logs/sleep-notifier.log` içinde "Webcam açılamadı" hatası
  arayın.
- **Telegram'dan yanıt gelmiyor**: bot token'ın doğru olduğundan ve
  kullandığınız hesabın bota daha önce `/start` yazdığından emin olun.
