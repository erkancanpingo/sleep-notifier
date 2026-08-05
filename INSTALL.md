# sleep-notifier Kurulum Rehberi

Bu belgede macOS üzerinde `sleep-notifier` uygulamasını çalışır hale getirmek için gereken adımlar yer almaktadır.

## 1. Gereksinimler

- Python 3 yüklü olmalı.
- Telegram bot token ve bir veya daha fazla yetkili `chat_id` sahibi olmalısınız.
- Projeyi bir dizine kopyalamış veya klonlamış olmalısınız.

## 2. Projeyi Hazırlama

Terminali açın ve proje dizinine gidin:

```bash
cd /Users/erkan.yasa/sleep-notifier
```

Betikleri çalıştırılabilir hale getirin:

```bash
chmod +x install.sh uninstall.sh
```

## 3. Python Bağımlılıklarını Yükleme

Aşağıdaki komutları kullanarak gerekli paketleri yükleyin:

```bash
python3 -m pip install --upgrade pip
python3 -m pip install -r requirements.txt
```

> Not: `requirements.txt` dosyası `numpy`, `opencv-python`, `mediapipe`, `requests`, `pyyaml` paketlerini içerir.

## 4. Telegram Bot ve Yetkili Chat ID

### Bot token alma
1. Telegram'da `@BotFather` ile sohbet açın.
2. `/newbot` komutunu kullanarak yeni bir bot oluşturun.
3. Botunuz için bir isim ve kullanıcı adı verin.
4. BotFather size verdiği token'ı kaydedin.

### chat_id alma
1. Yetkili olacak her Telegram hesabıyla `@userinfobot` sohbeti açın.
2. Botun verdiği `Id` değerini not edin.
3. Her hesabın bota `/start` yazmış olması gerekir.

## 5. install.sh ile Kurulum

Kurulumu başlatmak için:

```bash
./install.sh
```

Script sizden şu bilgileri isteyecektir:
- `Telegram Bot Token`
- `1. chat_id` (zorunlu)
- `2. chat_id` (opsiyonel)
- `3. chat_id` (opsiyonel)

Script şu işleri yapar:
- `requirements.txt` içindeki bağımlılıkları yükler.
- `config.yaml` dosyasına bot ve chat_id bilgilerini yazar.
- `~/Library/LaunchAgents/com.sleepnotifier.main.plist` ve `~/Library/LaunchAgents/com.sleepnotifier.watchdog.plist` dosyalarını oluşturur.
- `launchctl` ile bu servisleri yükler.

## 6. Kamera İzni

macOS kamera izni gerektirebilir. Eğer ilk `/start_watch` çağrısında izin penceresi gelmezse:

1. `Sistem Ayarları > Gizlilik ve Güvenlik > Kamera` bölümüne gidin.
2. `Terminal` veya `python3` için izin verin.
3. Gerekirse `main` servisini yeniden yükleyin:

```bash
launchctl unload ~/Library/LaunchAgents/com.sleepnotifier.main.plist
launchctl load ~/Library/LaunchAgents/com.sleepnotifier.main.plist
```

## 7. Çalıştırma ve Test

Telegram üzerinden bot ile iletişim kurun:

- `/status` — izleme durumunu gösterir.
- `/start_watch` — webcam izlemeyi başlatır.
- `/stop_watch` — webcam izlemeyi durdurur.

Beklenen kullanım:

1. Önce `/status` gönderin.
2. Eğer bot yanıt veriyorsa `/start_watch` gönderin.
3. İzleme başladıktan sonra kamera ışığı yanmalı ve göz/uzaklık tespitini yapmalıdır.
4. Sonra `/stop_watch` göndererek izlemeyi durdurun.

## 8. Servis Kontrolü

LaunchAgents servislerinin yüklü olup olmadığını kontrol etmek için:

```bash
launchctl list | grep sleepnotifier
```

Log dosyaları:

- `~/Library/Logs/sleep-notifier.log`
- `~/Library/Logs/sleep-notifier.out.log`
- `~/Library/Logs/sleep-notifier.err.log`
- `~/Library/Logs/sleep-notifier-watchdog.out.log`
- `~/Library/Logs/sleep-notifier-watchdog.err.log`

## 9. Kaldırma

Projeyi sistemden kaldırmak için:

```bash
./uninstall.sh
```

`uninstall.sh` şu adımları yapar:
- Telegram üzerinden onay kodu isteği gönderir.
- Yetkili hesaplardan onay alınırsa `launchd` servislerini durdurur.
- Plist dosyalarını siler.
- İsterseniz log ve state dosyalarını da siler.

## 10. Sık Karşılaşılan Sorunlar

- `python3` bulunamıyorsa: `brew install python3`
- Telegram mesajına cevap gelmiyorsa:
  - Botun `chat_id` listesini kontrol edin.
  - Yetkili hesapların bota `/start` yazdığından emin olun.
- Kamera çalışmıyorsa:
  - macOS kamera izinlerini kontrol edin.
  - Başka bir uygulamanın kamerayı kullanmadığından emin olun.

---

Bu doküman, `sleep-notifier` uygulamasını bir macOS bilgisayara kurup test etmek için gereken adımları sıralamaktadır. Eğer istersen, bu içereri README'ye de ekleyebilirim.