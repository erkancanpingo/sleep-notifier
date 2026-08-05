Güncelleme: hareket algılama ve çözünürlük değişiklikleri

Kısa özet
- Hareket tabanlı uyku koşulu eklendi: `sleep` bildirimi gönderilmeden önce kareler arası hareket izlenir; hareket yoksa (varsayılan 10 s) ve gözler kapalıysa bildirim gider.
- Varsayılan çözünürlük 320x240 → 640x480 olarak yükseltildi.
- `presence_tracker` artık kare farkına dayalı basit hareket algılama kullanıyor.

Hızlı adımlar — başka bir makinede güncellemeleri almak için

1) Repoyu güncelleyin (pull)
```bash
cd ~/sleep-notifier
git fetch origin
# local değişiklik varsa commit veya stash yapın
git status
git add .
git commit -m "WIP: save local changes" || true
# güncellemeleri çekin
git pull origin main
```

2) Bağımlılıkları güncelleyin
```bash
# (tercihen venv içinde)
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```
Eğer zaten bir venv kullanıyorsanız sadece `pip install -r requirements.txt` çalıştırın.

3) Konfigürasyon kontrolü
- `config.yaml` içindeki `telegram.bot_token` ve `telegram.authorized_chat_ids` değerlerinin doğru olduğundan emin olun.
- Yeni hareket ayarları (isteğe bağlı test değerleri):
  - `detection.movement_inactivity_sec: 10`
  - `detection.movement_threshold_fraction: 0.01`
  - Test sırasında daha duyarlı olmak için `detection.eyes_closed_duration_sec: 2` ve `detection.ear_threshold: 0.28` deneyin.

4) Servisi yeniden yükleme (launchd kullanıyorsanız)
```bash
launchctl unload ~/Library/LaunchAgents/com.sleepnotifier.main.plist
launchctl load ~/Library/LaunchAgents/com.sleepnotifier.main.plist
```
Alternatif: servisi durdurup manuel başlatın (hata ve logları doğrudan görmek için):
```bash
launchctl unload ~/Library/LaunchAgents/com.sleepnotifier.main.plist
python3 main.py
```

5) Loglar ve state kontrolü
```bash
tail -n 200 ~/Library/Logs/sleep-notifier.log
cat ~/Library/Application\ Support/sleep-notifier/state.json
```

6) Hızlı test akışı
- `python3 main.py` ile uygulamayı manuel başlatın.
- Telegram'dan `/start_watch` gönderin (botu zaten başlatmış yetkili bir hesap olmalı).
- Kamerada kapalı göz ve hareketsiz durumları deneyin; bildirim gelip gelmediğini doğrulayın.

7) Canlı debug (öneri)
- Eğer EAR ve hareket davranışını görmek isterseniz, `face_debug.py` scripti ekleyebilirim; bu script kameradan `face_detected`, `EAR` ve kare değişim oranını sürekli yazdırır — eşikleri ayarlamak için faydalı.

Notlar
- `config.yaml` ve `requirements.txt`'de yapılan değişiklikleri çekmeyi unutmayın.
- Python sürümü ve mediapipe gibi paketler nedeniyle farklı makinelerde ek kurulum/uyumluluk sorunları olabilir; sorun yaşarsanız bana hata çıktısını gönderin, yardımcı olurum.

