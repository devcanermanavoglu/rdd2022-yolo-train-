"""detections.db'deki doğrulanmamış kayıtları qwen3-vl'e sor: gerçek hasar mı, şiddeti ne?

Kullanım: set -a; . ./.env; set +a; .venv/bin/python verify_vlm.py [--db runs/detections.db]
"""
import argparse
import base64
import json
import os
import re
import sqlite3

from openai import OpenAI

PROMPT = """Bu görüntü yoldan kırpılmış bir bölge. Bir tespit modeli burada "{cls}" olduğunu söylüyor.
Görevin: Bu bölgede gerçekten bir yol yüzeyi hasarı var mı? Gölge, yama, rögar kapağı, yol çizgisi,
derz, ıslaklık veya leke hasar DEĞİLDİR.
Hasar varsa şiddetini 1-5 arası puanla:
1 = çok hafif, kılcal; 2 = hafif; 3 = orta, bakım planlanmalı; 4 = ciddi, yakında onarılmalı;
5 = tehlikeli, acil müdahale.
Sadece şu JSON'u döndür: {{"real": true/false, "severity": 0-5}}  (real=false ise severity=0)"""

client = OpenAI(base_url=os.environ["VLM_BASE_URL"], api_key=os.environ["VLM_API_KEY"])


def ask(crop_path, cls):
    """Kırpıntıyı VLM'e sor -> (real: bool, severity: int). Parse edilemezse ValueError."""
    b64 = base64.b64encode(open(crop_path, "rb").read()).decode()
    msg = client.chat.completions.create(
        model="qwen3-vl-30b",
        temperature=0,
        messages=[{"role": "user", "content": [
            {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{b64}"}},
            {"type": "text", "text": PROMPT.format(cls=cls)},
        ]}],
    ).choices[0].message.content
    return parse(msg)


def parse(text):
    m = re.search(r"\{[^{}]*\}", text)
    if not m:
        raise ValueError(f"JSON yok: {text[:200]}")
    d = json.loads(m.group())
    real = bool(d["real"])
    return real, int(d["severity"]) if real else 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default="runs/detections.db")
    args = ap.parse_args()

    db = sqlite3.connect(args.db)
    rows = db.execute("SELECT rowid, crop, cls FROM detections WHERE vlm_real IS NULL").fetchall()
    for rowid, crop, cls in rows:
        try:
            real, sev = ask(crop, cls)
        except Exception as e:  # tek kayıt hatası tüm işi durdurmasın; NULL kalır, sonra tekrar denenir
            print(f"{crop}: HATA {e}")
            continue
        db.execute("UPDATE detections SET vlm_real=?, vlm_severity=? WHERE rowid=?", (int(real), sev, rowid))
        db.commit()
        print(f"{crop}: {cls} -> real={real} severity={sev}")


if __name__ == "__main__":
    main()
