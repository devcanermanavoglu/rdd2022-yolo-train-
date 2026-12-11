# Yol Hasarı Tespit Projesi: Durum Dosyası

Son güncelleme: 2026-12-11

## Amaç

Bu proje, RDD2022 veri seti üzerinde yol hasarı tespit eden bir sistem kuruyor. Sistemin akışı şöyle:

```
Fotoğraf/Video -> [1] YOLO tespit -> [2] qwen3-vl doğrulama + şiddet -> [3] SQLite + Folium harita -> [4] Rapor + Streamlit arayüz
```

## Yol haritası

| # | Adım | Durum |
|---|------|-------|
| 1 | Modeli Kaggle GPU'da eğitmek ve `best.pt` almak | **SÜRÜYOR** (kernel v2) |
| 2 | Mac'te (MPS) fotoğraf üzerinde inference yapmak ve skorları incelemek | Bekliyor |
| 3 | VLM doğrulama katmanını kurmak (YOLO kutusunu kırp, qwen3-vl'e sor, JSON cevap al) | Bekliyor |
| 4 | Video için tracking (ByteTrack), GPS ve Folium haritası eklemek | Bekliyor |
| 5 | Rapor üretimini ve Streamlit arayüzünü eklemek | Bekliyor |

## Yapılanlar

### Ortam
- Proje klasörü: `/Users/caner/Desktop/road-damage-detection`
- Sanal ortam (venv) `.venv/` klasöründe, Python 3.15. Kurulu paketler: `kaggle`, `six`, `openai`.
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
- Versiyon 2, 2026-12-11'de başlatıldı ve son kontrolde durumu `RUNNING` idi. Tahmini süre yaklaşık 11 saat 15 dakika, çünkü eğitimi büyük ihtimalle `time=11` sınırı durduracak.
- Kaggle API eğitim sürerken log vermiyor. Canlı ilerleme sadece web sayfasındaki Logs sekmesinde görülebiliyor.

### VLM (qwen3-vl-30b)
- Erişim OpenAI uyumlu bir API ile yapılıyor. Base URL: `https://evren-llmapi.ssyz.org.tr/v1`. Model adı: `qwen3-vl-30b` (hesaptaki tek model).
- Bağlantı bilgileri `.env` dosyasında duruyor (izin `600`): `VLM_BASE_URL`, `VLM_API_KEY`. İlk verilen anahtar 401 hatası verdi. İkinci anahtar çalışıyor.
- Metin ve görüntü (base64 `image_url`) istekleri test edildi, ikisi de çalışıyor.
- Gözlem: Tüm fotoğrafı gönderince VLM çukuru "çatlak, şiddet 2" olarak tanımladı (`val/China_Drone_000061.jpg`). Bu yüzden VLM'e tüm fotoğraf değil, YOLO'nun bulduğu kutunun kırpılmış hali gönderilecek.

## Kaldığımız yerden devam etmek için

1. Kaggle token'ı `.env` dosyasında **yok**. Kullanıcıdan token'ı isteyip komutları `KAGGLE_API_TOKEN=... .venv/bin/kaggle ...` şeklinde çalıştır.
2. Eğitimin durumunu kontrol et:
   `.venv/bin/kaggle kernels status canermanavolu/rdd2022-yolo-train`
3. Durum `COMPLETE` ise sonuçları indir:
   `.venv/bin/kaggle kernels output canermanavolu/rdd2022-yolo-train -p runs/v2`
   Sonra `runs/v2/` klasöründeki `best.pt`, `results.csv`, `results.png`, `confusion_matrix.png` dosyalarına ve log'daki `TEST mAP50` satırına bak.
4. Durum `ERROR` ise yine `kernels output` komutuyla log'u indir. `.log` dosyası JSON formatında, `data` alanlarını birleştirip hatayı oku.
5. Sonra 2. adıma geç: `ultralytics` paketini `.venv`'e kur ve `best.pt` ile `data/RDD_SPLIT/test` üzerinde `device="mps"` kullanarak inference çalıştır.

## Bekleyen notlar
- Güvenlik: Kaggle token'ı ve VLM anahtarı sohbete yazıldı. Proje bitince ikisinin de yenilenmesi gerekiyor.
- `kaggle` CLI, Python 3.15'te `six` paketi olmadan çalışmıyor. Paket kuruldu.
