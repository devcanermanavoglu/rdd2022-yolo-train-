"""detections.db'deki doğrulanmamış kayıtları qwen3-vl'e sor: hasar yok / küçük / onarılmalı?
Raporlanacak kayıt: should_report(vlm_level, area). Küçük hasarlar DB'de kalır, raporda gizlenir.

Kullanım: set -a; . ./.env; set +a; .venv/bin/python verify_vlm.py [--db runs/detections.db]
"""
import argparse
import base64
import json
import os
import re
import sqlite3

from openai import OpenAI

PROMPT = """İlk görüntü yoldan kırpılmış bir bölge.{frame_note} Bir tespit modeli burada "{cls}" olduğunu söylüyor.
Bu bölgeyi bir belediye yol bakım ekibi gibi değerlendir:
- "none": hasar yok (gölge, yansıma, yama, rögar kapağı, yol çizgisi, derz, ıslaklık, leke)
- "minor": gerçek ama küçük hasar: kısa/ince tek çatlak, kılcal çatlak, küçük yüzey aşınması. Şu an onarım gerektirmez.
- "major": onarım listesine girmeli: uzun veya açık çatlak, geniş timsah sırtı alan, çukur, belirgin malzeme kaybı.
Sadece şu JSON'u döndür: {{"level": "none" | "minor" | "major"}}"""
FRAME_NOTE = " İkinci görüntü tam kare; aynı bölge kırmızı kutuyla işaretli, bağlam için bak."

client = OpenAI(base_url=os.environ["VLM_BASE_URL"], api_key=os.environ["VLM_API_KEY"])


def img(path):
    b64 = base64.b64encode(open(path, "rb").read()).decode()
    return {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{b64}"}}


def full_path(crop_path):
    """process_video.py kutulu tam kareyi kırpıntının yanına *_full.jpg olarak yazar."""
    p = crop_path[:-4] + "_full.jpg"
    return p if os.path.exists(p) else None


def ask(crop_path, cls, frame_path=None):
    """Kırpıntıyı (varsa kutulu tam kareyle) VLM'e sor -> seviye 0 none / 1 minor / 2 major. Parse edilemezse hata."""
    content = [img(crop_path)] + ([img(frame_path)] if frame_path else [])
    content.append({"type": "text", "text": PROMPT.format(cls=cls, frame_note=FRAME_NOTE if frame_path else "")})
    msg = client.chat.completions.create(
        model="qwen3-vl-30b",
        temperature=0,
        messages=[{"role": "user", "content": content}],
    ).choices[0].message.content
    return parse(msg)


def parse(text):
    m = re.search(r"\{[^{}]*\}", text)
    if not m:
        raise ValueError(f"JSON yok: {text[:200]}")
    return LEVELS.index(json.loads(m.group())["level"])


LEVELS = ["none", "minor", "major"]
# Kullanıcı etiketli 40 örnekte (6 önemli) VLM "major"u az diyor (2/6); "none" değilse + alan>=%2 kuralı
# önemlilerin 5/6'sını yakaladı, "değil"lerin hiçbiri sızmadı, 20 küçükten 5'i sızdı.
# ponytail: alan eşiği 6 önemli örnekle seçildi ve kamera uzaklığına bağlı; gerçek dashcam verisiyle yeniden ayarla
MIN_AREA = 0.02  # kutu alanı / kare alanı


def should_report(level, area):
    return level > 0 and area >= MIN_AREA


def verify(db_path="runs/detections.db"):
    """vlm_level'i boş tüm kayıtları VLM'e sor."""
    db = sqlite3.connect(db_path)
    rows = db.execute("SELECT rowid, crop, cls FROM detections WHERE vlm_level IS NULL").fetchall()
    for rowid, crop, cls in rows:
        try:
            level = ask(crop, cls, full_path(crop))
        except Exception as e:  # tek kayıt hatası tüm işi durdurmasın; NULL kalır, sonra tekrar denenir
            print(f"{crop}: HATA {e}")
            continue
        db.execute("UPDATE detections SET vlm_level=? WHERE rowid=?", (level, rowid))
        db.commit()
        print(f"{crop}: {cls} -> {LEVELS[level]}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default="runs/detections.db")
    verify(ap.parse_args().db)
