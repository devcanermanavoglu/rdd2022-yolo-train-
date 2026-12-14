# Yol Hasarı Tespit Projesi: Durum Dosyası

Son güncelleme: 2026-12-14

## Amaç

Bu proje, RDD2022 veri seti üzerinde yol hasarı tespit eden bir sistem kuruyor. Sistemin akışı şöyle:

```
Mobil (sürüş videosu + GPS | vatandaş fotosu + konum) -> server.py -> [1] YOLO (+ByteTrack) -> [2] qwen3-vl seviyesi none/minor/major
  -> [3] raporlama kuralı (küçükler gizli) -> [4] SQLite -> [5] uygulamada harita + yönetim paneli (`panel.py`)
```

Ek hedef (kullanıcı, 2026-12-13): Mobil uygulama. Sürücü kayıt başlatır/bitirir, hasarlar konum ve önem derecesiyle işaretlenir. Vatandaşlar çukur fotoğrafı yükler, kayıt önem derecesiyle yönetim verisine girer.

Hedef kullanım (kullanıcı, 2026-12-13): Sistem araç kameralarına (dashcam) veya ayrı bir kameraya kurulacak ve videodan hasarı otomatik bulacak. Karar (2026-12-13): **A, kaydet sonra işle.** Kamera video + GPS kaydeder, video sunucuya yüklenir, işleme sunucuda yapılır. Araçta gerçek zamanlı (Jetson) sonra düşünülecek; YOLO modeli iki durumda da aynı.

## Yol haritası

| # | Adım | Durum |
|---|------|-------|
| 1 | Modeli Kaggle GPU'da eğitmek ve `best.pt` almak | **TAMAMLANDI** (test mAP50=0.629) |
| 2 | Mac'te (MPS) fotoğraf üzerinde inference yapmak ve skorları incelemek | **TAMAMLANDI** |
| 3 | VLM doğrulama katmanını kurmak (YOLO kutusunu kırp, qwen3-vl'e sor, JSON cevap al) | **ÇALIŞIYOR** (seviye + alan kuralı; eşik gerçek veriyle yeniden ayarlanacak) |
| 4 | Video için tracking (ByteTrack), GPS ve Folium haritası eklemek | **İLK SÜRÜM** (gerçek sürüş videosuyla denenmedi) |
| 5 | Rapor üretimini ve Streamlit arayüzünü eklemek | **İLK SÜRÜM** (panel + CSV; ayrı rapor belgesi yok) |
| 6 | Mobil uygulama (Expo) + sunucu (FastAPI): sürüş videosu ve vatandaş fotoğraf bildirimi | **İLK SÜRÜM** (sunucu curl ile test edildi, telefonda denenmedi) |

## Yapılanlar

### Ortam
- Proje klasörü: `/Users/canermanavoglu/Desktop/rdd2022-yolo-train-` (eski makinede `/Users/caner/Desktop/road-damage-detection`).
- Sanal ortam (venv) `.venv/` klasöründe, Python 3.12 (Homebrew). Kurulu paketler: `requirements.txt` (`kaggle`, `six`, `openai`).
- Veri seti `data/RDD_SPLIT/` içinde (10 GB, sayılar eşleşiyor). Yerel yaml: `data/rdd.yaml`.
- `.gitignore` dosyası şunları dışarıda tutuyor: `.env`, `.venv/`, `data/`, `runs/`.
- Diskte yer açmak için silinenler: uv önbelleği (11.8 GB), Homebrew önbelleği, pip önbelleği, çöp kutusu ve kullanılmayan Android imajı `android-33`. Veri seti indirildikten sonra diskte yaklaşık 13 GB boş yer kaldı.

### Veri seti
- Kaggle kaynağı: `aliabdelmenam/rdd-2022`. Yerel kopya `data/RDD_SPLIT/` klasöründe, yaklaşık 10 GB.
- Klasör yapısı: `train/`, `val/` ve `test/` klasörlerinin her birinde `images/` ve `labels/` alt klasörleri var. Etiketler YOLO txt formatında.
- Görüntü sayıları: train 26.869, val 5.758, test 5.758. Her görüntünün bir etiket dosyası var, sayılar birebir eşleşiyor.
- Sınıflar: `0 longitudinal crack` (boyuna çatlak), `1 transverse crack` (enine çatlak), `2 alligator crack` (timsah sırtı çatlak), `3 other corruption` (diğer bozulmalar), `4 pothole` (çukur).

### Kaggle eğitimi
- Eğitim dosyaları: `kaggle/train.py` ve `kaggle/kernel-metadata.json`.
- Kernel adresi: https://www.kaggle.com/code/canermanavolu/rdd2022-yolo-train (özel, GPU ve internet açık)
- Script şu sırayla çalışıyor:
  1. `pip install ultralytics` ile paketi kuruyor.
  2. `/kaggle/input` altında `RDD_SPLIT` klasörünü buluyor.
  3. `/kaggle/working/rdd.yaml` dosyasını yazıyor.
  4. `yolo11s.pt` modelini şu ayarlarla eğitiyor: imgsz=640, epochs=100, time=11 saat, batch=16, patience=20, save_period=5.
  5. `best.pt` ile test setinde ölçüm yapıyor ve `TEST mAP50=...` satırını log'a yazıyor.
- Versiyon 1 başarısız oldu. Hesap telefonla doğrulanmadığı için internet kapalıydı ve pip, pypi.org'a ulaşamadı. Kullanıcı telefon doğrulamasını yaptı.
- Versiyon 2 tamamlandı (`COMPLETE`). 89 epoch, 11.0 saat; `time=11` sınırı durdurdu (mAP son epochlarda ~0.63'te düzleşmişti).
- Çıktılar `runs/v2/` altında: ağırlıklar `runs/v2/runs/rdd/weights/best.pt` (19 MB), eğitim grafikleri `runs/v2/runs/rdd/`, test grafikleri `runs/v2/runs/test/`, log `runs/v2/rdd2022-yolo-train.log`.
- Test seti sonuçları (5.758 görüntü, 9.675 nesne):

  | Sınıf | P | R | mAP50 | mAP50-95 |
  |---|---|---|---|---|
  | all | 0.664 | 0.594 | **0.629** | **0.345** |
  | longitudinal crack | 0.645 | 0.565 | 0.594 | 0.338 |
  | transverse crack | 0.620 | 0.558 | 0.575 | 0.295 |
  | alligator crack | 0.698 | 0.636 | 0.690 | 0.369 |
  | other corruption | 0.702 | 0.749 | 0.761 | 0.480 |
  | pothole | 0.653 | 0.461 | 0.526 | 0.245 |

- Zayıf nokta: pothole recall 0.46. VLM katmanında ve eşik seçiminde dikkate alınmalı.
- Kaggle GPU'da hız: 11 ms/görüntü.
- Eşik analizi (`runs/v2/runs/test/BoxF1_curve.png`, `confusion_matrix_normalized.png`):
  - En iyi F1 = 0.62, conf = 0.22'de. Sınıf tepeleri 0.2–0.3 arası, 0.4 üstünde F1 hızla düşüyor.
  - Sınıflar arası karışma düşük (≤ %7). Asıl hata arka plana karşı: yanlış alarmların %45'i "longitudinal crack". Kaçırılanlar: pothole %11, longitudinal %10.
  - Karar: YOLO conf ≈ 0.15 (recall için). VLM sınıfı değiştirmez, sadece "gerçek hasar mı?" + şiddet verir. Sınıfı YOLO belirler.

### VLM (qwen3-vl-30b)
- Erişim OpenAI uyumlu bir API ile yapılıyor. Base URL: `https://evren-llmapi.ssyz.org.tr/v1`. Model adı: `qwen3-vl-30b` (hesaptaki tek model).
- Bağlantı bilgileri `.env` dosyasında duruyor (izin `600`): `VLM_BASE_URL`, `VLM_API_KEY`. İlk verilen anahtar 401 hatası verdi. İkinci anahtar çalışıyor.
- Metin ve görüntü (base64 `image_url`) istekleri test edildi, ikisi de çalışıyor.
- Gözlem: Tüm fotoğrafı gönderince VLM çukuru "çatlak, şiddet 2" olarak tanımladı (`val/China_Drone_000061.jpg`). Bu yüzden VLM'e tüm fotoğraf değil, YOLO'nun bulduğu kutunun kırpılmış hali gönderilecek.

### Video işleme (4. adımın çekirdeği, test edilmedi)
- `process_video.py video.mp4 [--gpx iz.gpx] [--conf 0.15]`: YOLO + ByteTrack (`model.track`), her iz için en yüksek güvenli kareyi seçer, `MIN_FRAMES=3`'ten kısa izleri eler, kırpıntıyı `runs/crops/`'a, kaydı `runs/detections.db` (`detections` tablosu) içine yazar. GPS: GPX'ten zaman ara değeri (varsayım: video başı = GPX ilk noktası). `vlm_real`, `vlm_severity` kolonları 3. adım için boş.
- `test_process_video.py`: GPS ara değer kontrolü (geçiyor). Çalıştır: `.venv/bin/python -m tests.test_gps`
- Yapay video testi geçti: `China_Drone_002189.jpg`'den 60 karelik yakınlaşan video + 2 noktalı GPX -> 2 pothole izi (60 kare, conf 0.82/0.79), GPS doğru ara değerlendi. ByteTrack `lap` paketi istiyor (requirements'a eklendi).
- Gerçek dashcam videosu henüz yok; kullanıcıdan GPS'li örnek video istenecek.

### Mac doğrulaması (2. adım)
- `yolo val ... data=data/rdd.yaml split=test device=mps`: mAP50 0.629, mAP50-95 0.346. Kaggle ile birebir aynı. MPS'te 0.6 ms/görüntü inference (batch 16).

### VLM doğrulama (3. adım, ilk deneme)
- `.env`'de `VLM_BASE_URL`, `VLM_API_KEY` (yeni anahtar, çalışıyor).
- `verify_vlm.py`: `detections.db`'de `vlm_real IS NULL` olan kayıtların kırpıntısını qwen3-vl'e sorar (`temperature=0`), `{"real", "severity"}` JSON'unu yazar. Hata olursa kayıt NULL kalır.
- `eval_vlm.py`: aşağıdaki ölçümü tekrarlar, kırpıntılar ve `eval.json` `runs/vlm_eval/`'e.
- `process_video.py` kırpıntıyı artık kutudan %20 geniş alıyor (`pad_crop`).
- Ölçüm (100 test görüntüsü, YOLO conf 0.15 -> 104 TP / 40 FP; 20 TP + 20 FP VLM'e soruldu; RAM 870 MB, 20 sn):
  - TP'lerin 16/20'sini kabul etti, FP'lerin sadece 7/20'sini eledi. Ayırt etme gücü zayıf görünüyor.
  - Ama VLM'in "gerçek" dediği FP'lere gözle bakınca yarısında gerçekten çatlak var (RDD etiketleri eksik). Etiketle ölçmek VLM'i olduğundan kötü gösteriyor.
  - Gerçek hatalar: gölge/yansıma, bulanık düşük çözünürlüklü kırpıntı, rögar kapağı (prompt'ta yasaklı olmasına rağmen).
  - Şiddet işe yaramıyor: 29 cevabın 19'u "3". Prompt veya girdi değişmeli.

### VLM iyileştirme (3. adım, 2026-12-13, kullanıcı a+b+c'yi onayladı)
- a) `ask(crop, cls, frame_path)`: kırpıntı + kutusu kırmızı çizilmiş tam kare (≤1280 px, `boxed_frame`). `process_video.py` tam kareyi `runs/crops/<video>_<iz>_full.jpg` olarak yazar; `verify_vlm.py` bunu `full_path()` ile bulur.
- b) Şiddet doğrudan sorulmaz. VLM `width`, `extent`, `depth` değerlerini (0-2) döndürür, `severity()` = min(5, 1 + toplam). Ağırlıklar elle seçildi, etiketle kalibre edilecek.
- c) `eval_vlm.py` 40 örneği `eval/vlm_sample.json`'a (git'te) sabitler (aynı 104 TP / 40 FP havuzu) ve `runs/vlm_eval/label.html` etiketleme sayfasını yazar. Sayfa "labels.json indir" butonuyla dosya verir. Varsayılan doğru cevap `eval/vlm_labels.json` (kullanıcı etiketi, git'te); yoksa RDD etiketi. Kırpıntılar `runs/vlm_eval/`'de yoksa veri setinden yeniden üretilir (yeni bilgisayarda doğrulandı, sonuç aynı).
- Kullanıcı etiketi (2026-12-13, `eval/vlm_labels.json`): 14 değil, 20 küçük/önemsiz, 6 önemli. Kullanıcı: "Türkiye'de çok küçük hasarlar göz ardı edilebilir." RDD "FP"lerinin çoğu aslında küçük hasar.
- Width/extent/depth şiddeti işe yaramadı (önemli ve küçük ayrılmıyordu), kaldırıldı. Yerine VLM'e doğrudan seviye soruluyor: `none` / `minor` / `major` → DB'de `vlm_level` 0/1/2. `process_video.py` artık `area` (kutu alanı / kare alanı) da yazıyor; şema: `video, track_id, cls, conf, frames, t_sec, lat, lon, area, crop, vlm_level`.
- Raporlama kuralı `should_report(level, area)`: `level > 0 and area >= 0.02`. Kullanıcı etiketinde: önemli 5/6 raporlandı, değil 0/14, küçük 5/20 sızdı. VLM seviyesi tek başına önemliyi zayıf ayırıyor (çalıştırmadan çalıştırmaya 2/6 - 4/6 major), alan şartı kararı stabilize ediyor. Kaçan önemli: `United_States_003559.jpg` (alan %1.4).
- Yapay videoyla uçtan uca deneme (`process_video` → `verify_vlm`) yeni şemayla geçti.
- Eski sonuç (a+b, RDD etiketine göre): TP 18/20 kabul (önce 16), FP 7/20 elendi (aynı), doğruluk 25/40. Şiddet {2:1, 3:19, 4:2, 5:9}: VLM kararsız kalınca `1,1,0` diyor, kümelenme sürüyor.

### Mobil uygulama + sunucu (6. adım, 2026-12-13)
- Kullanıcı isteği: Mobil uygulamadan sürüş videosu kaydı başlat/bitir, sonra hasarlar konumlarıyla ve önem derecesiyle işaretlensin. Vatandaşlar da çukur fotoğrafı yükleyebilsin, bunlar yönetim verisine "puanlanmış" (önem dereceli) eklensin.
- Kararlar: Expo (React Native), anonim cihaz kimliği (giriş yok), sunucu şimdilik Mac'te yerel. "Ratelenmiş" = puanlanmış (VLM seviyesi); rate limit (spam engeli) seçilmedi.
- `server.py` (FastAPI, `.venv/bin/uvicorn backend.server:app --host 0.0.0.0 --port 8000`, önce `.env` yükle):
  - `POST /videos`: video (.mp4/.mov, ≤500 MB) + `gps` ([[t_ms, lat, lon], ...]) + `started_at` (ms) + `device`. GPS zamanı video başına göre hesaplanır (GPX'teki "ilk nokta = video başı" varsayımı burada yok). Arka planda `process_video.process()` + `verify_vlm.verify()`.
  - `GET /videos/{id}`: `status` (processing/done/error) + tespitler (`report`, `crop_url` dahil).
  - `POST /reports`: foto (.jpg/.png, ≤15 MB) + lat/lon + device. YOLO en güvenli kutuyu bulur, yoksa tüm foto VLM'e gider (pothole recall düşük). Kayıt `source='citizen'`.
  - Tek işçi (`ThreadPoolExecutor(1)`): tüm ML işi sıraya girer (RAM).
  - Raporlama: video için `should_report(level, area)`, vatandaş için `level > 0` (yakın çekimde alan anlamsız).
- DB şeması: `video, track_id, cls, conf, frames, t_sec, lat, lon, area, crop, vlm_level, source, device, created`. `process_video.open_db()` / `insert()`. Eski şemalı `detections.db` varsa silinmeli (göç yok).
- `mobile/` (Expo SDK 58, `App.js` tek dosya, iki sekme: "Sürüş kaydı", "Çukur bildir"). Paketler: expo-camera, expo-location, react-native-maps, async-storage (hepsi Expo Go'da var). Sunucu adresi `mobile/.env.local` → `EXPO_PUBLIC_API_URL=http://<mac-ip>:8000` (git'e girmez). `npx expo export` derlendi, `expo-doctor` 20/20.
- Sunucu curl ile test edildi: video (GPS ara değer doğru), vatandaş fotoğrafı (major), geçersiz device ve yanlış dosya türü reddedildi. Telefonda henüz denenmedi.
- Çalıştırma: Mac'te sunucu, `cd mobile && npx expo start`, telefonda Expo Go ile QR. Telefon ve Mac aynı Wi-Fi'da olmalı.

### Yönetim paneli (4-5. adım, 2026-12-14)
- `panel.py`: `.venv/bin/python -m streamlit run backend/panel.py --server.address localhost`. Kaynak filtresi, sayaçlar, Folium haritası (kırmızı önemli, turuncu küçük), liste (CSV indirilebilir), satır seçilince fotoğraf. Varsayılan sadece rapora giren kayıtlar; küçükler anahtarla açılır. Konumsuz kayıt yalnızca listede.
- Raporlama kuralı `rules.py`'ye taşındı (`should_report`, `reported`); sunucu, panel ve `eval_vlm.py` aynısını kullanır. Panel bu sayede VLM anahtarı istemez.
- `test_panel.py` geçti, tarayıcıda sahte veriyle bakıldı. Gerçek kayıtla denenmedi. Sunucu uçtan uca denendi (1 foto, 60 karelik yapay video): YOLO, takip, GPS ve kayıt çalıştı; VLM seviyeleri (ilk anahtar 401 verdi, yenisiyle `verify_vlm.py` doldurdu) minor/minor/major.
- Açık soru: videodaki `major` çukur alanı %0.8 olduğu için (`MIN_AREA` %2) rapora girmedi. `major` ise alan şartını kaldırmak düşünülebilir; kullanıcı kararı bekliyor.
- Girişi yok; ağa açmadan önce kimlik doğrulama gerekir.
- 2026-12-14'te `/Users/caner/...` bilgisayarında `.venv` (Python 3.12) ve `mobile/node_modules` kuruldu; testler ve `expo-doctor` (20/20) geçti. Model indirildi. `KAGGLE_API_TOKEN` ve `VLM_API_KEY` yenilendi, ikisi de çalışıyor. Bu bilgisayarda ağ arayüzü `en0` değil `en1`; `mobile/.env.local` ona göre yazıldı, IP değişirse yenile.

### Telefonda ilk deneme (2026-12-14)
- Android'de iki yükleme de `Unsupported FormDataPart implementation` verdi: Expo SDK 58'in `fetch`'i FormData içinde `{ uri, name, type }` kabul etmiyor. `App.js` > `post()` artık `XMLHttpRequest` kullanıyor. Derleme geçti, telefonda tekrar denenmesi bekleniyor.
- Arayüz yenilendi (`App.js`): koyu tema, büyük çekim düğmesi, altta mod seçici, süre + GPS göstergesi, fotoğraflı sonuç listesi, gönderim hatasında "Tekrar gönder" (kayıt yalnızca uygulama açıkken saklanır). Yeni paket: `react-native-safe-area-context`. Akışlar tarayıcıda sahte kamera/GPS/sunucuyla denendi, telefonda denenmedi.

### Kayıtlarım sekmesi (2026-12-14)
- Kullanıcı isteği: kaydedilen çukurlar konumuyla haritada açılsın; kullanıcı yalnızca kendininkini, yönetici hepsini görsün.
- Uygulamada "Kayıtlarım": harita + liste; kayda dokununca harita oraya gider, koordinat ve hasarı kutuyla işaretli fotoğraf (`photo_url`) açılır.
- `GET /detections`: `X-Device` ile cihazın kayıtları, `X-Admin-Key` (`.env` > `ADMIN_KEY`) ile tümü. Videodaki seviye 0 kayıtlar gösterilmez. Yanıtlardan `device` çıkarıldı. `GET /videos/{id}` artık `X-Device` istiyor.
- Kimlik cihaza bağlı (yeni kurulumda `expo-crypto` UUID): uygulama silinirse veya telefon değişirse eski kayıtlar görünmez. Hesap sistemi yok. Kırpıntı adresleri (`/crops/...`) tahmin edilemez adla korunur, ayrıca yetki sormaz.
- `test_server.py` geçti; arayüz tarayıcıda sahte veriyle denendi, telefonda denenmedi.

### Klasör düzeni (2026-12-14)
- Kullanıcı isteği: tek dosya/klasör yerine temiz ayrım. Python kodu `backend/`, testler `tests/`, VLM ölçümü `eval/eval_vlm.py`; mobil `App.js` -> `mobile/src/` (screens, components, api, theme, labels, map). Davranış değişmedi. Yukarıdaki eski notlarda geçen dosya adları artık bu klasörlerde; güncel liste README.md > 3.
- Komutlar proje kökünden `-m` ile çalışır: `python -m backend.process_video`, `python -m tests.test_gps`.
- Telefondan ilk yüklemeler sunucuya ulaştı (`runs/uploads`).

### Mobil harita ve kod incelemesi (2026-12-14)
- Kullanıcının Android telefonunda (Expo Go) Google haritası boş kaldı, işaretler de çizilmedi. Emülatörde (Android 16, açık/koyu tema) aynı kod çalıştı; kesin neden bulunamadı. `react-native-maps` kaldırıldı, yerine `src/components/DamageMap.js` (WebView + Leaflet + OpenStreetMap). Emülatörde liste, yakınlaşma, işarete dokunma ve kaynak bağlantısı çalıştı; kullanıcının telefonunda denenmesi bekleniyor.
- OpenStreetMap'in herkese açık karo sunucusu yoğun kullanım için değil; yayına açmadan önce karo sağlayıcısı seçilmeli.
- İnceleme bulguları düzeltildi: `upload_id` ile tekrar gönderimde çift kayıt açılmaz; videodaki GPS değerleri aralık/sonsuzluk denetiminden geçer.

### Galeriden fotoğraf (2026-12-14)
- "Çukur bildir" ekranına "Galeriden seç" eklendi (`expo-image-picker`). Seçilen fotoğrafın yeri `PickLocation.js` haritasında onaylatılır: önce EXIF konumu, yoksa cihazın son konumu, o da yoksa Türkiye görünümü (yakınlaştırmadan gönderilmez).
- Android fotoğraf seçicisi EXIF konumunu siliyor (emülatörde konumlu fotoğrafla doğrulandı); Android'de kullanıcı yeri elle ayarlar. Kayıt tarihi fotoğrafın değil yüklemenin tarihi.
- Ortak harita: `LeafletView.js` (DamageMap ve PickLocation kullanır). EXIF testi: `cd mobile && node tests/photoLocation.test.mjs`.
- Emülatörde uçtan uca denendi (seç, haritayı kaydır, gönder, kayıt). iOS denenmedi.

## Kaldığımız yerden devam etmek için

### Yeni bilgisayarda kurulum
Git'te olmayanlar: `.env`, `.venv/`, `data/`, `runs/` (model dahil), `mobile/node_modules`, `mobile/.env.local`. Önce `git pull`. Sırayla:
1. `python3.12 -m venv .venv && .venv/bin/pip install -r requirements.txt` (Python 3.12 kullan; macOS'un 3.9'u eski.)
2. `.env.example`'ı `.env` olarak kopyala, `KAGGLE_API_TOKEN` ve `VLM_API_KEY` değerlerini kullanıcıdan iste, sonra `chmod 600 .env`.
3. Ortam değişkenlerini yükle: `set -a; . ./.env; set +a`
4. Modeli indir: `.venv/bin/kaggle kernels output canermanavolu/rdd2022-yolo-train -p runs/v2`. `best.pt` dosyası `runs/v2/runs/rdd/weights/` altına iner.
5. Veri setini indir (~10 GB): `.venv/bin/kaggle datasets download aliabdelmenam/rdd-2022 -p data --unzip`. İndirme takılırsa süreci öldür ve aynı komutu tekrar çalıştır; kaldığı yerden devam eder.
6. Kontrol: `.venv/bin/python -m tests.test_gps` çalıştır, çıktı `ok` olmalı.
7. Mobil: `cd mobile && npm install && echo "EXPO_PUBLIC_API_URL=http://$(ipconfig getifaddr en0):8000" > .env.local`, sonra `npx expo-doctor`.
8. Çalıştırma: README.md > "8. Sunucu ve mobil uygulamayı çalıştırmak".

### Sıradaki işler
**Bekleme (2026-12-14):** Kullanıcı gerçek sürüş videoları ve fotoğraflarla gelecek, testler o zaman yapılacak. Aşağıdaki doğruluk işlerine kullanıcı söylemeden başlama:
- a) `major` hasar, alanı küçük olsa da rapora girsin. b) VLM seviyesini videoda 3 kareden sorup çoğunluğu al (aynı çukur bir denemede major, diğerinde minor çıktı). c) Yol olmayan fotoğrafları ele. d) Aynı çukurun bildirimlerini birleştir.
- e) Türkiye test seti: 100-150 etiketli hasar, en az 30'u önemli, modelin kaçırdıkları dahil. f) Sonra Kaggle'da yeniden eğitim (imgsz 960, yolo11m, Türkiye görüntüleri). Eğitim ve test farklı yollardan olmalı.

0. **Mobil uygulamayı telefonda dene** (Expo Go). Kısa bir sürüş videosu ve bir çukur fotoğrafı. Bu aynı zamanda ilk gerçek GPS'li video verisi olur. Bilinen riskler: iOS Expo Go'da http (LAN) bağlantısı, ekran kapanınca kayıt durması, büyük video yükleme süresi.
1. **Daha fazla "önemli" örnek.** 40 örnekte sadece 6 önemli var; MIN_AREA=%2 bunlarla seçildi. Gerçek dashcam videosu gelince oradan ~40 tespit etiketlet (label.html aynı), eşiği yeniden ayarla. Sızan 5 küçük hasarın çoğu %3-10 alanlı timsah sırtı.
2. Kullanıcıdan GPS'li gerçek dashcam videosu ve dashcam modelini iste (tercihen Türkiye'de çekilmiş). GPS ayrı GPX dosyası mı, videoya gömülü mü, ona göre ele al.
3. Yönetim panelini gerçek kayıtlarla dene.
4. Yayına açmadan önce: vatandaş yüklemesine rate limit (cihaz + IP başına), panele giriş, sunucuyu buluta taşıma, HTTPS. Kullanıcı rate limit'i şimdilik seçmedi.

### Kullanıcı tercihleri
- Mac 24 GB RAM. Ağır yerel işi başlatmadan önce boyutunu ve bellek maliyetini söyle. Yerel işleri küçük tut (≤100 görüntü, batch ≤8, ≤2 paralel istek). Büyük işleri Kaggle'a yolla.
- Konuşma dili Türkçe.

## Bekleyen notlar
- Güvenlik: Kaggle token'ı ve VLM anahtarı sohbete yazıldı. Proje bitince ikisinin de yenilenmesi gerekiyor.
- `kaggle` CLI, Python 3.15'te `six` paketi olmadan çalışmıyor. Paket kuruldu.
