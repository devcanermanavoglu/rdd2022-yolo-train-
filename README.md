# Yol Hasarı Tespiti (RDD2022 + YOLO + VLM)

Bu proje, yol fotoğraflarındaki ve videolarındaki çatlakları ve çukurları bulup önem derecesine göre ayırır, konumuyla kaydeder ve hasar haritası ile rapor üretir. İki veri kaynağı var: araçtaki telefonla çekilen sürüş videosu ve vatandaşların mobil uygulamadan yüklediği çukur fotoğrafları. Projenin güncel durumu ve sıradaki adımlar [`PROGRESS.md`](PROGRESS.md) dosyasında yazıyor.

---

## 1. Sistem nasıl çalışıyor

Sistem bir boru hattı (pipeline) gibi çalışıyor. Her adımın çıktısı bir sonraki adımın girdisi oluyor.

```
Mobil uygulama (Expo)
  ├─ Sürüş kaydı: video + GPS izi ──┐
  └─ Çukur bildir: foto + konum ────┤
                                    ▼
                         server.py (FastAPI, Mac)
                                    │
                                    ▼
[1] YOLO tespit ─────────> "şu koordinatta çukur var, %82 eminim" (videoda ByteTrack ile her hasar bir kez)
   │
   ▼
[2] VLM seviyesi ────────> kırpıntı + kutulu tam kare qwen3-vl'e: none / minor / major
   │
   ▼
[3] Raporlama kuralı ────> video: seviye > none VE kutu karenin ≥%2'si; vatandaş: seviye > none
   │
   ▼
[4] Kayıt ───────────────> SQLite (runs/detections.db), kaynak: video | citizen
   │
   ▼
[5] Harita + Rapor ──────> uygulamada harita; yönetim paneli (backend/panel.py)
```

Neden iki model kullanıyoruz?
- **YOLO** hızlıdır ve hasarın nerede olduğunu kesin bulur, ama hasarı yorumlayamaz.
- **VLM** (Vision-Language Model) görüntüyü yorumlar ve şiddet hakkında konuşabilir, ama yavaştır ve kutuyu kesin konumlandıramaz.
- İkisini birleştirince her biri güçlü olduğu işi yapıyor. Bir testte VLM'e fotoğrafın tamamını gönderdik ve çukuru "çatlak" sandı. Bu yüzden VLM'e YOLO'nun bulduğu kutunun kırpılmış halini, bağlam için de kutusu çizilmiş tam kareyi gönderiyoruz.

Neden "küçük hasar" ayrımı? Türkiye'de kılcal, kısa çatlaklar onarım listesine girmiyor. Bunlar veritabanında kalıyor ama yönetime raporlanmıyor. Ayrım VLM seviyesi + kutu alanı ile yapılıyor; kural kullanıcının elle etiketlediği 40 örnekle (`eval/`) seçildi. VLM'e 1-5 şiddet sormak ve genişlik/derinlikten şiddet hesaplamak denendi, ikisi de küçüğü önemliden ayıramadı.

---

## 2. Teknoloji yığını

| Katman | Teknoloji | Ne için |
|---|---|---|
| Dil | **Python 3** | Projenin tamamı Python ile yazılıyor. |
| Ortam | `venv` + `requirements.txt` | Her bilgisayarda aynı paket sürümlerini kurmak için |
| Tespit modeli | **YOLO11** (`ultralytics`), arka planda **PyTorch** | Hasarın yerini ve sınıfını bulmak |
| Eğitim ortamı | **Kaggle Notebook** (ücretsiz GPU) + `kaggle` CLI | Modeli eğitmek; eğitimi terminalden başlatmak ve izlemek |
| Yerel inference | Apple **MPS** (Mac GPU) | Eğitilmiş modeli Mac'te çalıştırmak |
| Görüntü ve video işleme | **OpenCV** (`cv2`) | Video karelerini okumak, kutuyu kırpmak, çizim yapmak |
| Takip | **ByteTrack** (ultralytics içinde) | Videoda aynı hasarı bir kez saymak |
| VLM | **qwen3-vl-30b**, OpenAI uyumlu API (`openai` paketi) | Tespiti doğrulamak, önem derecesi (none/minor/major) vermek |
| Sunucu | **FastAPI** + `uvicorn` | Mobil uygulamadan video ve fotoğraf almak, analizi sıraya koymak |
| Mobil | **Expo** (React Native, SDK 58) + `expo-camera`, `expo-location`, `react-native-webview` (Leaflet + OpenStreetMap) | Sürüş kaydı, vatandaş bildirimi, sonuç haritası |
| Veri saklama | **SQLite** (`sqlite3`, Python'da hazır geliyor) | Tespit kayıtlarını tutmak: konum, sınıf, şiddet, tarih |
| Harita | **Folium** (Leaflet tabanlı) | Hasarları harita üzerinde göstermek |
| Arayüz | **Streamlit** | Python ile yazılan tek sayfalık web demo |
| Gizli bilgiler | `.env` dosyası | API anahtarlarını kodun dışında tutmak |
| Sürüm kontrolü | **Git** + GitHub | Kodu saklamak ve farklı bilgisayarlardan çalışmak |

Python paketleri `requirements.txt`'te, mobil paketler `mobile/package.json`'da.

---

## 3. Klasör yapısı

```
rdd2022-yolo-train-/
├── README.md              # bu dosya: projenin ve kavramların anlatımı
├── PROGRESS.md            # nerede kaldık, sıradaki adımlar
├── CLAUDE.md              # Claude Code için talimat (PROGRESS.md'yi okumasını söyler)
├── requirements.txt       # yerelde gereken Python paketleri
├── .env.example           # gizli anahtarlar için şablon (.env'e kopyalanır)
├── backend/
│   ├── server.py          # FastAPI uçları: yükleme, kayıt listeleme, yetki
│   ├── process_video.py   # video -> YOLO + ByteTrack -> kayıt
│   ├── process_photo.py   # vatandaş fotoğrafı -> YOLO + VLM -> kayıt
│   ├── verify_vlm.py      # VLM seviyesi: ask(), verify()
│   ├── rules.py           # raporlama kuralı: reported(), should_report()
│   ├── db.py              # SQLite: şema, ekleme, okuma
│   ├── gps.py             # GPX okuma, video anına göre konum
│   ├── images.py          # kırpma, kutu çizme
│   └── panel.py           # yönetim paneli (Streamlit + Folium)
├── tests/                 # test_gps, test_panel, test_server
├── eval/                  # eval_vlm.py (VLM ölçümü) + vlm_sample.json (40 örnek) + vlm_labels.json (kullanıcı etiketi)
├── mobile/                # Expo: App.js (sekmeler), src/screens, src/components, src/api.js, src/theme.js
├── kaggle/
│   ├── train.py           # Kaggle GPU'sunda çalışan eğitim scripti
│   └── kernel-metadata.json  # Kaggle notebook ayarları (GPU, internet, veri seti)
├── data/                  # (git'e girmez) RDD2022 veri seti, ~10 GB
└── runs/                  # (git'e girmez) model, detections.db, kırpıntılar, yüklenen dosyalar
```

`.env`, `.venv/`, `data/` ve `runs/` git'e eklenmiyor. Bunlar ya gizli, ya çok büyük ya da yeniden üretilebilir dosyalar.

---

## 4. Veri seti: RDD2022

Veri seti Japonya, Hindistan, Çekya, Norveç, ABD ve Çin'de çekilmiş yol fotoğraflarından oluşuyor. Kaggle kaynağı: `aliabdelmenam/rdd-2022`.

| Bölüm | Görüntü sayısı | Ne için kullanılıyor |
|---|---|---|
| train | 26.869 | Model bunlara bakarak öğrenir. |
| val | 5.758 | Eğitim sırasında modelin ne kadar iyi gittiğini kontrol etmek için. Model bunlardan öğrenmez. |
| test | 5.758 | En sonda bir kez kullanılır. Modelin gerçek başarısını ölçer. |

Veriyi neden üçe bölüyoruz? Model gördüğü fotoğrafta zaten başarılıdır. Bizim bilmek istediğimiz, hiç görmediği bir yolda nasıl çalıştığı.

**Sınıflar:**

| No | Ad | Türkçe |
|---|---|---|
| 0 | longitudinal crack | Boyuna çatlak (yol boyunca uzanan) |
| 1 | transverse crack | Enine çatlak (yolu karşıdan karşıya kesen) |
| 2 | alligator crack | Timsah sırtı çatlak (ağ şeklinde) |
| 3 | other corruption | Diğer bozulmalar |
| 4 | pothole | Çukur |

**Etiket formatı (YOLO):** Her görüntünün aynı adla bir `.txt` dosyası var. Dosyadaki her satır bir hasarı anlatıyor:

```
4 0.52 0.61 0.10 0.08
│  │    │    │    └─ kutunun yüksekliği
│  │    │    └────── kutunun genişliği
│  │    └─────────── kutu merkezinin y'si
│  └──────────────── kutu merkezinin x'i
└─────────────────── sınıf numarası (4 = çukur)
```

Sayılar 0–1 arasında, yani görüntü boyutuna oranla verilmiş. Bu sayede görüntü büyütülse ya da küçültülse de kutu doğru yerde kalıyor.

---

## 5. Model nasıl eğitiliyor

### Temel kavramlar

- **Object detection (nesne tespiti):** Görüntüde *ne* olduğunu ve *nerede* olduğunu birlikte bulan görev. Sadece "fotoğrafta çukur var" demek *sınıflandırma* olur.
- **Bounding box:** Hasarın etrafına çizilen dikdörtgen kutu.
- **YOLO (You Only Look Once):** Görüntüye tek seferde bakıp bütün kutuları aynı anda tahmin eden hızlı bir model. Gerçek zamanlı video için uygun. Kütüphane olarak `ultralytics` kullanıyoruz.
- **Transfer learning:** Modeli sıfırdan eğitmiyoruz. Milyonlarca genel fotoğrafla (COCO veri seti) önceden eğitilmiş `yolo11s.pt` modelini alıyoruz. Bu model kenarı, dokuyu ve şekli zaten tanıyor. Biz ona sadece çatlağın ve çukurun neye benzediğini öğretiyoruz. Böylece hem daha az veri hem daha az süre yetiyor.
- **GPU:** Binlerce basit işlemi paralel yapan işlemci. Eğitimi CPU'ya göre 10–50 kat hızlandırıyor. Bu yüzden eğitimi Kaggle'ın ücretsiz GPU'sunda yapıyoruz.

### Eğitim sırasında karşılaşılan terimler

- **Epoch:** Modelin bütün eğitim verisini bir kez baştan sona görmesi.
- **Batch:** Model görüntüleri tek tek değil, gruplar halinde işliyor. Örneğin 16 görüntüden oluşan bir grup bir batch.
- **Loss (kayıp):** Modelin tahmini ile doğru cevap arasındaki fark. Eğitimin amacı bu değeri düşürmek.
- **Augmentation (veri çoğaltma):** Görüntüleri rastgele çevirmek, parlaklığını değiştirmek, mozaiklemek gibi işlemler. Model böylece "çatlak sadece güneşli havada olur" gibi yanlış bir şey ezberlemiyor.
- **Overfitting (ezberleme):** Train skoru yükselirken val skoru düşüyorsa model öğrenmiyor, ezberliyor demektir. Bunu val setine bakarak yakalıyoruz.
- **best.pt / last.pt:** Eğitimin çıktısı olan ağırlık dosyaları. `best.pt` val skorunun en iyi olduğu epoch'un, `last.pt` son epoch'un ağırlıklarını tutar.

### `kaggle/train.py` adım adım

1. **`pip install ultralytics`:** YOLO kütüphanesini kurar. Bu adım için Kaggle'da internetin açık olması gerekir, internet de ancak telefonla doğrulanmış hesaplarda açılabiliyor.
2. **Veri setini bulur:** Kaggle, bağlanan veri setlerini `/kaggle/input/...` altına koyar. Script burada `RDD_SPLIT` klasörünü arar.
3. **`rdd.yaml` dosyasını yazar:** Bu dosya YOLO'ya görüntülerin nerede durduğunu ve sınıf adlarını söyler. Etiket klasörünü ayrıca yazmaya gerek yok. YOLO, görüntü yolundaki `images` kelimesini `labels` ile değiştirip etiketleri kendisi buluyor.
4. **Eğitir:**

   | Ayar | Değer | Anlamı |
   |---|---|---|
   | `imgsz` | 640 | Görüntüler 640 piksele ölçekleniyor. |
   | `epochs` | 100 | En fazla 100 tur |
   | `time` | 11 | En fazla 11 saat. Kaggle oturumu 12. saatte kapatıyor. |
   | `batch` | 16 | Her adımda 16 görüntü işleniyor. |
   | `patience` | 20 | Val skoru 20 epoch boyunca iyileşmezse eğitim duruyor. |
   | `save_period` | 5 | Her 5 epoch'ta bir ara kayıt alınıyor. |

5. **Test eder:** `best.pt` modelini, eğitimde hiç kullanılmamış test setinde ölçer ve sonucu `TEST mAP50=...` satırıyla log'a yazar.

### Başarı nasıl ölçülüyor

- **IoU (Intersection over Union):** Tahmin edilen kutu ile gerçek kutunun örtüşme oranı. 0.5'in üzerindeyse tespit doğru sayılıyor.
- **Precision (kesinlik):** Modelin "çukur" dediklerinin yüzde kaçı gerçekten çukur? Precision düşükse model çok yalancı alarm veriyor.
- **Recall (duyarlılık):** Gerçek çukurların yüzde kaçı bulundu? Recall düşükse model çok hasarı kaçırıyor.
- **mAP50:** Precision ile recall'u tek bir sayıda birleştiren ve bütün sınıfların ortalamasını alan ana skor. RDD2022'de 0.6 civarı iyi bir sonuç sayılıyor.
- **mAP50-95:** IoU eşiği 0.5'ten 0.95'e kadar değişirken hesaplanan ortalama mAP. Kutuların ne kadar tam oturduğunu ölçen, daha katı bir skor.
- **Confusion matrix:** Hangi sınıfın hangisiyle karıştırıldığını gösteren tablo.

---

## 6. Inference: eğitilmiş modeli kullanmak

**Inference**, eğitilmiş modele yeni bir fotoğraf verip tahmin almak demek. Eğitim bir kez yapılır, inference her fotoğrafta tekrar çalışır. Inference'ı Mac'te Apple GPU'su (**MPS**) üzerinde yapacağız.

- **Confidence:** Modelin her tespit için verdiği 0 ile 1 arası "ne kadar eminim" değeri. Bir eşik seçip (örneğin 0.25) altındaki tespitleri atıyoruz. Eşiği yükseltirsek yalancı alarm azalır ama kaçırılan hasar artar.
- **NMS (Non-Maximum Suppression):** Model aynı hasara üst üste birden fazla kutu çizebilir. NMS bunlardan en güvenli olanı bırakıp gerisini siliyor.
- **Tracking (ByteTrack):** Videoda aynı çukur art arda birçok karede görünür. Takipçi her hasara bir ID verir, böylece aynı hasar bir kez sayılır.

---

## 7. Kurulum: başka bir bilgisayarda çalışmak

```bash
git clone <repo-url>
cd rdd2022-yolo-train-
python3.12 -m venv .venv
.venv/bin/pip install -r requirements.txt
cp .env.example .env        # sonra .env'e anahtarları yaz
```

Veri setini indirmek için yaklaşık 21 GB boş yer gerekiyor. Zip açıldıktan sonra silindiği için kalıcı olarak yaklaşık 10 GB yer kaplıyor.

```bash
set -a; . ./.env; set +a
.venv/bin/kaggle datasets download aliabdelmenam/rdd-2022 -p data
cd data && unzip -q rdd-2022.zip && rm rdd-2022.zip
```

Eğitimi Kaggle'da başlatmak ve durumunu izlemek için:

```bash
.venv/bin/kaggle kernels push -p kaggle
.venv/bin/kaggle kernels status canermanavolu/rdd2022-yolo-train
.venv/bin/kaggle kernels output canermanavolu/rdd2022-yolo-train -p runs/v2   # eğitim bitince
```

Eğitim sürerken canlı ilerleme sadece Kaggle web sayfasındaki **Logs** sekmesinde görünüyor.

---

## 8. Sunucu ve mobil uygulamayı çalıştırmak

Telefon ve Mac aynı Wi‑Fi'da olmalı. Telefona **Expo Go** kurulur.

```bash
# Terminal 1: sunucu (Mac'te, model runs/v2/... altında olmalı)
set -a; . ./.env; set +a
.venv/bin/uvicorn backend.server:app --host 0.0.0.0 --port 8000

# Terminal 2: mobil uygulama
cd mobile
npm install                                                   # ilk seferde
echo "EXPO_PUBLIC_API_URL=http://$(ipconfig getifaddr en0):8000" > .env.local
npx expo start                                                # QR'ı Expo Go ile okut
```

Yönetim paneli (`.env` gerekmez, giriş ekranı yok, bu yüzden yalnızca bu bilgisayara açılır):

```bash
.venv/bin/python -m streamlit run backend/panel.py --server.address localhost
```

API:

| Uç | Girdi | Çıktı |
|---|---|---|
| `POST /videos` | `video` (.mp4/.mov ≤500 MB), `gps` (`[[t_ms, lat, lon], ...]`), `started_at` (ms), `device`, isteğe bağlı `upload_id` (tekrar gönderimde çift kaydı önler) | `{"id"}`; analiz arka planda |
| `GET /videos/{id}` | `X-Device` başlığı | `status` (processing/done/error) + tespitler |
| `POST /reports` | `photo` (.jpg/.png ≤15 MB), `lat`, `lon`, `device`, isteğe bağlı `upload_id` | vatandaş kaydı, `vlm_level` ve `report` dahil |
| `GET /detections` | `X-Device` veya `X-Admin-Key` başlığı | cihazın kendi kayıtları; yönetici anahtarıyla herkesinki (en yeni 500) |
| `GET /crops/...` | | kırpıntı görüntüleri |

Veritabanı (`runs/detections.db`, tablo `detections`): `video, track_id, cls, conf, frames, t_sec, lat, lon, area, crop, vlm_level, source, device, created`. `vlm_level`: 0 none, 1 minor, 2 major. `source`: `video` veya `citizen`.

Komut satırından (proje kökünde): `.venv/bin/python -m backend.process_video video.mp4 --gpx iz.gpx`, sonra `.venv/bin/python -m backend.verify_vlm`. VLM ölçümü: `.venv/bin/python eval/eval_vlm.py`. Testler: `for t in gps panel server; do .venv/bin/python -m tests.test_$t; done`.
