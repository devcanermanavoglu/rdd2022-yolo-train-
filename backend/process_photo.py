"""Vatandaş fotoğrafı: en güvenli hasarı bul, VLM seviyesini al, kaydet."""
import cv2
from ultralytics import YOLO

from backend.db import DB, insert, open_db
from backend.images import CROPS, box_area, boxed_frame, pad_crop
from backend.process_video import MODEL
from backend.verify_vlm import ask

photo_model = None


class UnreadableImage(ValueError):
    """Yüklenen dosya görüntü olarak açılamadı."""


def process_photo(path, lat, lon, device, db_path=DB):
    """Fotoğraftaki en güvenli tespiti VLM'e sor. YOLO bulamazsa tüm foto sorulur (pothole recall düşük)."""
    global photo_model
    img = cv2.imread(str(path))
    if img is None:
        raise UnreadableImage("görüntü okunamadı")
    photo_model = photo_model or YOLO(MODEL)
    b = photo_model.predict(img, conf=0.15, device="mps", verbose=False)[0].boxes
    crop, full = CROPS / f"{path.stem}.jpg", None
    if len(b):
        i = int(b.conf.argmax())
        xyxy, cls, conf = b.xyxy[i].int().tolist(), photo_model.names[int(b.cls[i])], float(b.conf[i])
        area = box_area(img, xyxy)
        cv2.imwrite(str(crop), pad_crop(img, xyxy))
        full = str(crop)[:-4] + "_full.jpg"
        cv2.imwrite(full, boxed_frame(img, xyxy))
    else:
        cls, conf, area = "unknown", 0.0, 1.0
        k = min(1, 1280 / img.shape[1])  # telefon fotoğrafı 12 MP; VLM'e küçültüp gönder
        cv2.imwrite(str(crop), cv2.resize(img, None, fx=k, fy=k))
    try:
        level = ask(str(crop), cls if cls != "unknown" else "yol hasarı", full)
    except Exception as e:  # VLM düşükse kayıt yine girer; verify_vlm sonra doldurur
        print(f"{crop}: VLM HATA {e}")
        level = None
    db = open_db(db_path)
    insert(db, video=path.name, track_id=0, cls=cls, conf=conf, frames=1, t_sec=0, lat=lat, lon=lon,
           area=area, crop=str(crop), vlm_level=level, source="citizen", device=device)
    db.commit()
    db.close()
