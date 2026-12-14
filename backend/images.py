"""Görüntü yardımcıları: kırpma, kutu çizme, kırpıntı dosyaları."""
import os
from pathlib import Path

import cv2

CROPS = Path("runs/crops")


def pad_crop(img, xyxy, pad=0.2):
    """Kutuyu her yönde %20 genişletip kırp; VLM çevreyi de görsün."""
    x1, y1, x2, y2 = xyxy
    dx, dy = int((x2 - x1) * pad), int((y2 - y1) * pad)
    h, w = img.shape[:2]
    return img[max(0, y1 - dy):min(h, y2 + dy), max(0, x1 - dx):min(w, x2 + dx)].copy()


def boxed_frame(img, xyxy, max_w=1280):
    """Kutusu kırmızı çizilmiş, en fazla max_w genişliğe küçültülmüş tam kare; VLM bağlamı görsün."""
    img = img.copy()
    cv2.rectangle(img, tuple(xyxy[:2]), tuple(xyxy[2:]), (0, 0, 255), max(2, img.shape[1] // 300))
    k = min(1, max_w / img.shape[1])
    return cv2.resize(img, None, fx=k, fy=k) if k < 1 else img


def box_area(img, xyxy):
    """Kutunun kareye oranı (0-1)."""
    h, w = img.shape[:2]
    return (xyxy[2] - xyxy[0]) * (xyxy[3] - xyxy[1]) / (w * h)


def full_path(crop_path):
    """Kutulu tam karenin yolu (kırpıntının yanında *_full.jpg); dosya yoksa None."""
    p = crop_path[:-4] + "_full.jpg"
    return p if os.path.exists(p) else None
