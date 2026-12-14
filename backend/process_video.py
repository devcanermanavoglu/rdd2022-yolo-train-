"""Dashcam videosundaki yol hasarlarını bul, her hasarı tek kayıt olarak SQLite'a yaz.

Kullanım: .venv/bin/python -m backend.process_video video.mp4 [--gpx iz.gpx]
"""
import argparse
from pathlib import Path

import cv2
from ultralytics import YOLO

from backend.db import DB, insert, open_db
from backend.gps import gps_at, load_gpx
from backend.images import CROPS, box_area, boxed_frame, pad_crop

MODEL = "runs/v2/runs/rdd/weights/best.pt"
MIN_FRAMES = 3  # daha az karede görünen iz gürültü sayılır


def process(video, track=None, conf=0.15, db_path=DB, device=None):
    """Videodaki hasarları bul, her iz için bir kayıt yaz. track: [(saniye, lat, lon)] video başına göre."""
    video = Path(video)
    cap = cv2.VideoCapture(str(video))
    if not cap.isOpened():
        raise ValueError(f"video açılamadı: {video}")
    fps = cap.get(cv2.CAP_PROP_FPS) or 30
    CROPS.mkdir(parents=True, exist_ok=True)

    model = YOLO(MODEL)
    best = {}  # track_id -> en yüksek güvenli tespit
    for idx, r in enumerate(model.track(str(video), stream=True, conf=conf, device="mps",
                                        tracker="bytetrack.yaml", verbose=False)):
        if r.boxes.id is None:
            continue
        for tid, c, cf, xyxy in zip(r.boxes.id.int().tolist(), r.boxes.cls.int().tolist(),
                                    r.boxes.conf.tolist(), r.boxes.xyxy.int().tolist()):
            d = best.setdefault(tid, {"frames": 0, "conf": 0})
            d["frames"] += 1
            if cf > d["conf"]:
                # tam kare JPEG olarak tutulur (~100 KB); ham kare izlerle çarpılınca RAM şişer
                full = cv2.imencode(".jpg", boxed_frame(r.orig_img, xyxy))[1]
                d.update(cls=c, conf=cf, frame=idx, area=box_area(r.orig_img, xyxy), crop=pad_crop(r.orig_img, xyxy), full=full)

    db = open_db(db_path)
    db.execute("DELETE FROM detections WHERE video = ?", (video.name,))
    n = 0
    for tid, d in best.items():
        if d["frames"] < MIN_FRAMES:
            continue
        sec = d["frame"] / fps
        lat, lon = gps_at(track, sec) if track else (None, None)
        crop = CROPS / f"{video.stem}_{tid}.jpg"
        cv2.imwrite(str(crop), d["crop"])
        (CROPS / f"{video.stem}_{tid}_full.jpg").write_bytes(d["full"].tobytes())
        insert(db, video=video.name, track_id=tid, cls=model.names[d["cls"]], conf=d["conf"], frames=d["frames"],
               t_sec=sec, lat=lat, lon=lon, area=d["area"], crop=str(crop), source="video", device=device)
        n += 1
    db.commit()
    print(f"{video.name}: {n} hasar ({len(best) - n} kısa iz elendi) -> {db_path}")
    return n


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("video")
    ap.add_argument("--gpx")
    ap.add_argument("--conf", type=float, default=0.15)
    ap.add_argument("--db", default=DB)
    args = ap.parse_args()
    process(args.video, load_gpx(args.gpx) if args.gpx else None, args.conf, args.db)


if __name__ == "__main__":
    main()
