# Yol Hasarı Tespit Projesi: Durum Dosyası

Son güncelleme: 2026-12-13

## Amaç

Bu proje, RDD2022 veri seti üzerinde yol hasarı tespit eden bir sistem kuruyor. Sistemin akışı şöyle:

```
Fotoğraf/Video -> [1] YOLO tespit -> [2] qwen3-vl doğrulama + şiddet -> [3] SQLite + Folium harita -> [4] Rapor + Streamlit arayüz
```

Hedef kullanım (kullanıcı, 2026-12-13): Sistem araç kameralarına (dashcam) veya ayrı bir kameraya kurulacak ve videodan hasarı otomatik bulacak. Karar (2026-12-13): **A, kaydet sonra işle.** Kamera video + GPS kaydeder, video sunucuya yüklenir, işleme sunucuda yapılır. Araçta gerçek zamanlı (Jetson) sonra düşünülecek; YOLO modeli iki durumda da aynı.

## Yol haritası

| # | Adım | Durum |
|---|------|-------|
| 1 | Modeli Kaggle GPU'da eğitmek ve `best.pt` almak | **TAMAMLANDI** (test mAP50=0.629) |
| 2 | Mac'te (MPS) fotoğraf üzerinde inference yapmak ve skorları incelemek | **TAMAMLANDI** |
| 3 | VLM doğrulama katmanını kurmak (YOLO kutusunu kırp, qwen3-vl'e sor, JSON cevap al) | **SÜRÜYOR** (ilk sürüm var, iyileştirme gerekli) |
| 4 | Video için tracking (ByteTrack), GPS ve Folium haritası eklemek | Kısmen (`process_video.py` var, harita yok) |
| 5 | Rapor üretimini ve Streamlit arayüzünü eklemek | Bekliyor |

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
- `test_process_video.py`: GPS ara değer kontrolü (geçiyor). Çalıştır: `.venv/bin/python test_process_video.py`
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

## Kaldığımız yerden devam etmek için

### Yeni bilgisayarda kurulum
Git'te olmayanlar: `.env`, `.venv/`, `data/`, `runs/` (model dahil). Sırayla:
1. `python3.12 -m venv .venv && .venv/bin/pip install -r requirements.txt` (Python 3.12 kullan; macOS'un 3.9'u eski.)
2. `.env.example`'ı `.env` olarak kopyala, `KAGGLE_API_TOKEN` ve `VLM_API_KEY` değerlerini kullanıcıdan iste, sonra `chmod 600 .env`.
3. Ortam değişkenlerini yükle: `set -a; . ./.env; set +a`
4. Modeli indir: `.venv/bin/kaggle kernels output canermanavolu/rdd2022-yolo-train -p runs/v2`. `best.pt` dosyası `runs/v2/runs/rdd/weights/` altına iner.
5. Veri setini indir (~10 GB): `.venv/bin/kaggle datasets download aliabdelmenam/rdd-2022 -p data --unzip`. İndirme takılırsa süreci öldür ve aynı komutu tekrar çalıştır; kaldığı yerden devam eder.
6. Kontrol: `.venv/bin/python test_process_video.py` çalıştır, çıktı `ok` olmalı.

### Sıradaki işler
1. **VLM iyileştirme** (kullanıcı henüz onay vermedi, önce sor):
   - a) Kırpıntıya ek olarak kutusu çizilmiş tam kareyi de gönder.
   - b) Şiddeti doğrudan sorma. Gözlemleri sor (çatlak genişliği, alan, çukur derinliği), şiddeti kuralla hesapla.
   - c) Doğru ölçüm için ~40 kırpıntıyı kullanıcıya bir sayfada göster, "hasar / değil" diye kendisi etiketlesin. RDD etiketleri eksik, o yüzden ölçüm onlara göre yapılamaz.
   - Her değişiklikten sonra `eval_vlm.py` ile tekrar ölç.
2. Kullanıcıdan GPS'li gerçek dashcam videosu ve dashcam modelini iste (tercihen Türkiye'de çekilmiş). GPS ayrı GPX dosyası mı, videoya gömülü mü, ona göre ele al.
3. 4. adımın kalanı: `detections.db`'den Folium haritası çıkar. Sonra 5. adım: rapor ve Streamlit.

### Kullanıcı tercihleri
- Mac 24 GB RAM. Ağır yerel işi başlatmadan önce boyutunu ve bellek maliyetini söyle. Yerel işleri küçük tut (≤100 görüntü, batch ≤8, ≤2 paralel istek). Büyük işleri Kaggle'a yolla.
- Konuşma dili Türkçe.

## Bekleyen notlar
- Güvenlik: Kaggle token'ı ve VLM anahtarı sohbete yazıldı. Proje bitince ikisinin de yenilenmesi gerekiyor.
- `kaggle` CLI, Python 3.15'te `six` paketi olmadan çalışmıyor. Paket kuruldu.
