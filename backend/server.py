"""Mobil uygulama sunucusu: sürüş videosu ve vatandaş fotoğrafı alır, YOLO + VLM'den geçirip detections.db'ye yazar.

Kullanım: set -a; . ./.env; set +a; .venv/bin/uvicorn backend.server:app --host 0.0.0.0 --port 8000
  POST /videos   video + gps ([[t_ms, lat, lon], ...]) + started_at (ms) + device -> {"id"}
  GET  /videos/{id}  X-Device                       -> {"status", "detections"}
  GET  /detections   X-Device | X-Admin-Key         -> cihazın kendi kayıtları | tüm kayıtlar
  POST /reports  photo + lat + lon + device         -> vatandaş kaydı (seviye dahil)
"""
import asyncio
import json
import math
import os
import re
import secrets
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from fastapi import FastAPI, Form, Header, HTTPException, UploadFile
from fastapi.staticfiles import StaticFiles

from backend.db import DB, fetch
from backend.images import CROPS, full_path
from backend.process_photo import UnreadableImage, process_photo
from backend.process_video import process
from backend.rules import reported
from backend.verify_vlm import verify

UP = Path("runs/uploads")
UP.mkdir(parents=True, exist_ok=True)
CROPS.mkdir(parents=True, exist_ok=True)
MAX_VIDEO, MAX_PHOTO = 500 << 20, 15 << 20
# ponytail: tek işçi; YOLO/MPS ve 24 GB RAM için tüm ML işi sıraya girer. Çok kullanıcıda iş kuyruğu (RQ/Celery).
pool = ThreadPoolExecutor(1)
jobs = {}  # video id -> "processing" | "done" | "error: ..."; sunucu yeniden başlarsa DB'den okunur

app = FastAPI()
app.mount("/crops", StaticFiles(directory=CROPS), name="crops")


def device_id(device):
    if not re.fullmatch(r"[A-Za-z0-9-]{8,64}", device):
        raise HTTPException(400, "geçersiz device")
    return device


def upload_path(upload, suffixes, device, upload_id):
    """Dosyanın yeri; uzantı beyaz listede değilse reddet. Aynı cihazın aynı upload_id'si hep aynı adı verir."""
    suffix = Path(upload.filename or "").suffix.lower()
    if suffix not in suffixes:
        raise HTTPException(400, f"desteklenmeyen dosya: {suffix}")
    if upload_id and not re.fullmatch(r"[A-Za-z0-9-]{8,64}", upload_id):
        raise HTTPException(400, "geçersiz upload_id")
    name = uuid.uuid5(uuid.NAMESPACE_OID, f"{device}/{upload_id}") if upload_id else uuid.uuid4()
    return UP / f"{name.hex}{suffix}"


async def save(upload, path, limit):
    """Yüklenen dosyayı boyut sınırıyla diske yaz. Geçici ada yazılır; yarım dosya okunmaz."""
    part = UP / f"{uuid.uuid4().hex}.part"
    size = 0
    with open(part, "wb") as f:
        while chunk := await upload.read(1 << 20):
            size += len(chunk)
            if size > limit:
                f.close()
                part.unlink()
                raise HTTPException(413, "dosya çok büyük")
            f.write(chunk)
    part.replace(path)


def parse_gps(gps, started_at):
    """[[t_ms, lat, lon], ...] -> [(saniye, lat, lon)], video başına göre. Geçersiz veya sonsuz değer ValueError."""
    track = sorted(((t - started_at) / 1000, float(lat), float(lon)) for t, lat, lon in json.loads(gps))
    if not all(math.isfinite(t) and -90 <= lat <= 90 and -180 <= lon <= 180 for t, lat, lon in track):
        raise ValueError("değer aralık dışında")
    return track


def rows(where, args):
    """Kayıtları API yanıtına çevir."""
    out = fetch(where, args, DB)
    for r in out:
        del r["device"]  # kayıtlara erişim anahtarı; yanıtta başkasına sızmasın
        r["report"] = reported(r)
        r["crop_url"] = "/crops/" + Path(r["crop"]).name
        r["photo_url"] = "/crops/" + Path(full_path(r["crop"]) or r["crop"]).name  # hasarı kutuyla işaretli tam kare
    return out


def run_video(path, track, device):
    try:
        process(path, track, db_path=DB, device=device)
        verify(DB)
        jobs[path.name] = "done"
    except Exception as e:  # iş sessizce kaybolmasın; durum uygulamada görünür
        jobs[path.name] = f"error: {e}"


def run_photo(path, lat, lon, device):
    # Tek işçide çalışır: tekrar gönderim ilkinin bitmesini bekler ve kaydı bulur
    if not fetch("video = ?", (path.name,), DB):
        process_photo(path, lat, lon, device, DB)


@app.post("/videos")
async def upload_video(video: UploadFile, gps: str = Form(...), started_at: float = Form(...),
                       device: str = Form(...), upload_id: str = Form("")):
    device = device_id(device)
    try:
        track = parse_gps(gps, started_at)
    except (ValueError, TypeError, OverflowError) as e:
        raise HTTPException(400, f"gps okunamadı: {e}")
    path = upload_path(video, {".mp4", ".mov"}, device, upload_id)
    if jobs.get(path.name) in ("processing", "done") or path.name not in jobs and rows("video = ?", (path.name,)):
        return {"id": path.name}  # tekrar gönderim: iş zaten sırada veya bitmiş
    await save(video, path, MAX_VIDEO)
    if jobs.get(path.name) == "processing":  # kayıt sürerken aynı video ikinci kez gelmiş
        return {"id": path.name}
    jobs[path.name] = "processing"
    pool.submit(run_video, path, track or None, device)
    return {"id": path.name}


@app.get("/videos/{vid}")
def video_status(vid, x_device: str = Header(...)):
    dets = rows("video = ? AND device = ?", (vid, device_id(x_device)))
    return {"status": jobs.get(vid, "done" if dets else "unknown"), "detections": dets}


@app.get("/detections")
def detections(x_device: str | None = Header(None), x_admin_key: str | None = Header(None)):
    """Yönetici anahtarıyla tüm kayıtlar, yoksa yalnızca isteği yapan cihazınkiler."""
    if x_admin_key is not None:
        expected = os.environ.get("ADMIN_KEY", "")
        if not expected or not secrets.compare_digest(x_admin_key.encode(), expected.encode()):
            raise HTTPException(403, "yönetici anahtarı geçersiz")
        owner, args = "1", ()
    else:
        owner, args = "device = ?", (device_id(x_device or ""),)
    # Videodaki yanlış alarmlar (seviye 0) gösterilmez; vatandaşın kendi bildirimi her sonuçta görünür
    # shortcut: en yeni 500 kayıt, fazlası gerekince sayfalama ekle
    return rows(f"{owner} AND (source = 'citizen' OR vlm_level IS NOT 0) ORDER BY created DESC, rowid DESC LIMIT 500", args)


@app.post("/reports")
async def report(photo: UploadFile, lat: float = Form(..., ge=-90, le=90), lon: float = Form(..., ge=-180, le=180),
                 device: str = Form(...), upload_id: str = Form("")):
    device = device_id(device)
    path = upload_path(photo, {".jpg", ".jpeg", ".png"}, device, upload_id)
    await save(photo, path, MAX_PHOTO)
    try:
        await asyncio.wrap_future(pool.submit(run_photo, path, lat, lon, device))
    except UnreadableImage as e:
        raise HTTPException(400, str(e))
    return rows("video = ?", (path.name,))[0]
