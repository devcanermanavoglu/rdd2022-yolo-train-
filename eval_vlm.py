"""VLM filtre testi: 100 test görüntüsü, 20 TP + 20 FP kırpıntıyı qwen3-vl'e sorar (RAM ~1 GB, ~20 sn).

Kullanım: set -a; . ./.env; set +a; .venv/bin/python eval_vlm.py
"""
import sys, glob, random, json, cv2, torch
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, '.')
from ultralytics import YOLO
from ultralytics.utils.metrics import box_iou
from process_video import pad_crop
from verify_vlm import ask
S = "runs/vlm_eval"; __import__("os").makedirs(S, exist_ok=True)
random.seed(0)
imgs = random.sample(sorted(glob.glob('data/RDD_SPLIT/test/images/*.jpg')), 100)
m = YOLO('runs/v2/runs/rdd/weights/best.pt')
tp, fp = [], []
for path in imgs:
    r = m.predict(path, conf=0.15, device='mps', verbose=False)[0]
    h, w = r.orig_shape
    gt = [list(map(float, l.split()))[1:] for l in open(path.replace('images', 'labels')[:-4] + '.txt') if l.strip()]
    gt = torch.tensor([[(x-bw/2)*w, (y-bh/2)*h, (x+bw/2)*w, (y+bh/2)*h] for x, y, bw, bh in gt]).reshape(-1, 4)
    for b, c, cf in zip(r.boxes.xyxy.cpu(), r.boxes.cls.tolist(), r.boxes.conf.tolist()):
        hit = len(gt) and box_iou(b[None], gt).max() >= 0.3
        (tp if hit else fp).append((path, b.int().tolist(), m.names[int(c)], cf))
print(f'YOLO conf>=0.15 (100 görüntü): {len(tp)} TP, {len(fp)} FP', flush=True)
sample = [(x, 1) for x in random.sample(tp, min(20, len(tp)))] + [(x, 0) for x in random.sample(fp, min(20, len(fp)))]
def run(i_item):
    i, ((path, b, cls, conf), label) = i_item
    p = f'{S}/c{i}.jpg'; cv2.imwrite(p, pad_crop(cv2.imread(path), b))
    try: real, sev = ask(p, cls)
    except Exception as e: real, sev = None, str(e)[:80]
    return dict(path=path, cls=cls, conf=round(conf, 2), label=label, real=real, sev=sev, crop=p)
with ThreadPoolExecutor(2) as ex: res = list(ex.map(run, enumerate(sample)))
json.dump(res, open(f'{S}/eval.json', 'w'), indent=1)
ok = [r for r in res if r['real'] is not None]
for lab, name in [(1, 'TP (gerçek hasar)'), (0, 'FP (yanlış alarm)')]:
    g = [r for r in ok if r['label'] == lab]
    print(f"{name}: {len(g)} örnek, VLM 'gerçek' dedi: {sum(r['real'] for r in g)}")
print('VLM hata:', len(res) - len(ok), [r['sev'] for r in res if r['real'] is None][:2])
