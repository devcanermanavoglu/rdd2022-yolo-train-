"""Dashcam videosundaki yol hasarlarını bul, her hasarı tek kayıt olarak SQLite'a yaz.

Kullanım: .venv/bin/python process_video.py video.mp4 [--gpx iz.gpx]
"""
import argparse
import bisect
import sqlite3
import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path

import cv2
from ultralytics import YOLO

MODEL = "runs/v2/runs/rdd/weights/best.pt"
MIN_FRAMES = 3  # daha az karede görünen iz gürültü sayılır


def load_gpx(path):
    """GPX -> [(saniye, lat, lon)], saniye ilk noktaya göre."""
    pts = []
    for p in ET.parse(path).iter():
        if p.tag.endswith("trkpt"):
            t = next(c.text for c in p if c.tag.endswith("time"))
            t = datetime.fromisoformat(t.replace("Z", "+00:00")).timestamp()
            pts.append((t, float(p.get("lat")), float(p.get("lon"))))
    t0 = pts[0][0]
    return [(t - t0, lat, lon) for t, lat, lon in pts]


# ponytail: video başlangıcı = GPX ilk noktası varsayımı; kayma varsa --gps-offset eklenir
def gps_at(track, sec):
    """İz üzerinde sec anındaki konumu doğrusal ara değerle bul."""
    times = [p[0] for p in track]
    i = bisect.bisect_left(times, sec)
    if i == 0:
        return track[0][1:]
    if i == len(track):
        return track[-1][1:]
    (t1, a1, o1), (t2, a2, o2) = track[i - 1], track[i]
    k = (sec - t1) / (t2 - t1)
    return a1 + k * (a2 - a1), o1 + k * (o2 - o1)


def pad_crop(img, xyxy, pad=0.2):
    """Kutuyu her yönde %20 genişletip kırp; VLM çevreyi de görsün."""
    x1, y1, x2, y2 = xyxy
    dx, dy = int((x2 - x1) * pad), int((y2 - y1) * pad)
    h, w = img.shape[:2]
    return img[max(0, y1 - dy):min(h, y2 + dy), max(0, x1 - dx):min(w, x2 + dx)].copy()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("video")
    ap.add_argument("--gpx")
    ap.add_argument("--conf", type=float, default=0.15)
    ap.add_argument("--db", default="runs/detections.db")
    args = ap.parse_args()

    video = Path(args.video)
    fps = cv2.VideoCapture(str(video)).get(cv2.CAP_PROP_FPS) or 30
    gpx = load_gpx(args.gpx) if args.gpx else None
    crops = Path("runs/crops")
    crops.mkdir(parents=True, exist_ok=True)

    model = YOLO(MODEL)
    best = {}  # track_id -> en yüksek güvenli tespit
    for idx, r in enumerate(model.track(str(video), stream=True, conf=args.conf, device="mps",
                                        tracker="bytetrack.yaml", verbose=False)):
        if r.boxes.id is None:
            continue
        for tid, c, conf, xyxy in zip(r.boxes.id.int().tolist(), r.boxes.cls.int().tolist(),
                                      r.boxes.conf.tolist(), r.boxes.xyxy.int().tolist()):
            d = best.setdefault(tid, {"frames": 0, "conf": 0})
            d["frames"] += 1
            if conf > d["conf"]:
                d.update(cls=c, conf=conf, frame=idx, crop=pad_crop(r.orig_img, xyxy))

    db = sqlite3.connect(args.db)
    db.execute("""CREATE TABLE IF NOT EXISTS detections (
        video TEXT, track_id INT, cls TEXT, conf REAL, frames INT, t_sec REAL,
        lat REAL, lon REAL, crop TEXT, vlm_real INT, vlm_severity INT)""")
    db.execute("DELETE FROM detections WHERE video = ?", (video.name,))
    n = 0
    for tid, d in best.items():
        if d["frames"] < MIN_FRAMES:
            continue
        sec = d["frame"] / fps
        lat, lon = gps_at(gpx, sec) if gpx else (None, None)
        crop = crops / f"{video.stem}_{tid}.jpg"
        cv2.imwrite(str(crop), d["crop"])
        db.execute("INSERT INTO detections VALUES (?,?,?,?,?,?,?,?,?,NULL,NULL)",
                   (video.name, tid, model.names[d["cls"]], d["conf"], d["frames"], sec, lat, lon, str(crop)))
        n += 1
    db.commit()
    print(f"{video.name}: {n} hasar ({len(best) - n} kısa iz elendi) -> {args.db}")


if __name__ == "__main__":
    main()
