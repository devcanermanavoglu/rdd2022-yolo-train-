"""Mobil uygulama sunucusu: sürüş videosu ve vatandaş fotoğrafı alır, YOLO + VLM'den geçirip detections.db'ye yazar.

Kullanım: set -a; . ./.env; set +a; .venv/bin/uvicorn server:app --host 0.0.0.0 --port 8000
  POST /videos   video + gps ([[t_ms, lat, lon], ...]) + started_at (ms) + device -> {"id"}
  GET  /videos/{id}                                 -> {"status", "detections"}
  POST /reports  photo + lat + lon + device         -> vatandaş kaydı (seviye dahil)
"""
import asyncio
import json
import re
import sqlite3
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import cv2
from fastapi import FastAPI, Form, HTTPException, UploadFile
from fastapi.staticfiles import StaticFiles
from ultralytics import YOLO

import process_video as pv
import verify_vlm as vv

DB = "runs/detections.db"
UP = Path("runs/uploads")
UP.mkdir(parents=True, exist_ok=True)
Path("runs/crops").mkdir(parents=True, exist_ok=True)
MAX_VIDEO, MAX_PHOTO = 500 << 20, 15 << 20
# ponytail: tek işçi; YOLO/MPS ve 24 GB RAM için tüm ML işi sıraya girer. Çok kullanıcıda iş kuyruğu (RQ/Celery).
pool = ThreadPoolExecutor(1)
jobs = {}  # video id -> "processing" | "done" | "error: ..."; sunucu yeniden başlarsa DB'den okunur
photo_model = None

app = FastAPI()
app.mount("/crops", StaticFiles(directory="runs/crops"), name="crops")


def device_id(device):
    if not re.fullmatch(r"[A-Za-z0-9-]{8,64}", device):
        raise HTTPException(400, "geçersiz device")
    return device


async def save(upload, suffixes, limit):
    """Yüklenen dosyayı boyut sınırıyla diske yaz; uzantı beyaz listede değilse reddet."""
    suffix = Path(upload.filename or "").suffix.lower()
    if suffix not in suffixes:
        raise HTTPException(400, f"desteklenmeyen dosya: {suffix}")
    path = UP / f"{uuid.uuid4().hex}{suffix}"
    size = 0
    with open(path, "wb") as f:
        while chunk := await upload.read(1 << 20):
            size += len(chunk)
            if size > limit:
                f.close()
                path.unlink()
                raise HTTPException(413, "dosya çok büyük")
            f.write(chunk)
    return path


def reported(row):
    """Yönetime gidecek mi? Videoda küçük kutular elenir; vatandaş fotoğrafı yakın çekim olduğu için alan bakılmaz."""
    if row["vlm_level"] is None:
        return None
    if row["source"] == "citizen":
        return row["vlm_level"] > 0
    return vv.should_report(row["vlm_level"], row["area"])


def rows(where, args):
    db = sqlite3.connect(DB)
    db.row_factory = sqlite3.Row
    out = [dict(r) for r in db.execute(f"SELECT * FROM detections WHERE {where}", args)]
    for r in out:
        r["report"] = reported(r)
        r["crop_url"] = "/crops/" + Path(r["crop"]).name
    return out


def run_video(path, track, device):
    try:
        pv.process(path, track, db_path=DB, device=device)
        vv.verify(DB)
        jobs[path.name] = "done"
    except Exception as e:  # iş sessizce kaybolmasın; durum uygulamada görünür
        jobs[path.name] = f"error: {e}"


@app.post("/videos")
async def upload_video(video: UploadFile, gps: str = Form(...), started_at: float = Form(...),
                       device: str = Form(...)):
    device = device_id(device)
    try:
        track = sorted(((t - started_at) / 1000, float(lat), float(lon)) for t, lat, lon in json.loads(gps))
    except (ValueError, TypeError) as e:
        raise HTTPException(400, f"gps okunamadı: {e}")
    path = await save(video, {".mp4", ".mov"}, MAX_VIDEO)
    jobs[path.name] = "processing"
    pool.submit(run_video, path, track or None, device)
    return {"id": path.name}


@app.get("/videos/{vid}")
def video_status(vid):
    dets = rows("video = ?", (vid,))
    return {"status": jobs.get(vid, "done" if dets else "unknown"), "detections": dets}


def run_photo(path, lat, lon, device):
    """Fotoğraftaki en güvenli tespiti VLM'e sor. YOLO bulamazsa tüm foto sorulur (pothole recall düşük)."""
    global photo_model
    img = cv2.imread(str(path))
    if img is None:
        raise HTTPException(400, "görüntü okunamadı")
    photo_model = photo_model or YOLO(pv.MODEL)
    b = photo_model.predict(img, conf=0.15, device="mps", verbose=False)[0].boxes
    crop, full = Path("runs/crops") / f"{path.stem}.jpg", None
    if len(b):
        i = int(b.conf.argmax())
        xyxy, cls, conf = b.xyxy[i].int().tolist(), photo_model.names[int(b.cls[i])], float(b.conf[i])
        h, w = img.shape[:2]
        area = (xyxy[2] - xyxy[0]) * (xyxy[3] - xyxy[1]) / (w * h)
        cv2.imwrite(str(crop), pv.pad_crop(img, xyxy))
        full = str(crop)[:-4] + "_full.jpg"
        cv2.imwrite(full, pv.boxed_frame(img, xyxy))
    else:
        cls, conf, area = "unknown", 0.0, 1.0
        k = min(1, 1280 / img.shape[1])  # telefon fotoğrafı 12 MP; VLM'e küçültüp gönder
        cv2.imwrite(str(crop), cv2.resize(img, None, fx=k, fy=k))
    try:
        level = vv.ask(str(crop), cls if cls != "unknown" else "yol hasarı", full)
    except Exception as e:  # VLM düşükse kayıt yine girer; verify_vlm.py sonra doldurur
        print(f"{crop}: VLM HATA {e}")
        level = None
    db = pv.open_db(DB)
    pv.insert(db, video=path.name, track_id=0, cls=cls, conf=conf, frames=1, t_sec=0, lat=lat, lon=lon,
              area=area, crop=str(crop), vlm_level=level, source="citizen", device=device)
    db.commit()
    return rows("video = ?", (path.name,))[0]


@app.post("/reports")
async def report(photo: UploadFile, lat: float = Form(..., ge=-90, le=90), lon: float = Form(..., ge=-180, le=180),
                 device: str = Form(...)):
    device = device_id(device)
    path = await save(photo, {".jpg", ".jpeg", ".png"}, MAX_PHOTO)
    return await asyncio.wrap_future(pool.submit(run_photo, path, lat, lon, device))
