"""VLM filtre testi: 100 test görüntüsü, 20 TP + 20 FP kırpıntıyı qwen3-vl'e sorar (RAM ~1 GB, ~1 dk).

Örnek eval/vlm_sample.json'a sabitlenir (git'te); her ölçüm aynı 40 kırpıntıyla yapılır. Kırpıntılar
runs/vlm_eval/'de yoksa veri setinden yeniden üretilir.
Doğru cevap: eval/vlm_labels.json (kullanıcının elle etiketi: 0 değil, 1 küçük/önemsiz, 2 önemli),
yoksa RDD etiketi (1 = hasar). Yeni etiket için runs/vlm_eval/label.html -> indirilen dosyayı --labels ile ver.

Kullanım: set -a; . ./.env; set +a; .venv/bin/python eval/eval_vlm.py [--labels ~/Downloads/labels.json]
"""
import sys, os, glob, random, json, argparse, cv2, torch
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, '.')
from backend.images import pad_crop, boxed_frame
from backend.rules import should_report
from backend.verify_vlm import ask, LEVELS
S = "runs/vlm_eval"; os.makedirs(S, exist_ok=True)
ap = argparse.ArgumentParser(); ap.add_argument('--labels', default='eval/vlm_labels.json'); args = ap.parse_args()


def build_sample():
    from ultralytics import YOLO
    from ultralytics.utils.metrics import box_iou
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
            (tp if hit else fp).append(dict(path=path, box=b.int().tolist(), cls=m.names[int(c)], conf=round(cf, 2)))
    print(f'YOLO conf>=0.15 (100 görüntü): {len(tp)} TP, {len(fp)} FP', flush=True)
    sample = [dict(x, rdd=1) for x in random.sample(tp, min(20, len(tp)))] + \
             [dict(x, rdd=0) for x in random.sample(fp, min(20, len(fp)))]
    for i, x in enumerate(sample):
        x['crop'], x['full'] = f'{S}/c{i}.jpg', f'{S}/f{i}.jpg'
    json.dump(sample, open('eval/vlm_sample.json', 'w'), indent=1)
    return sample


def write_crops(sample):
    for x in sample:
        if not os.path.exists(x['full']):
            img = cv2.imread(x['path'])
            cv2.imwrite(x['crop'], pad_crop(img, x['box'])); cv2.imwrite(x['full'], boxed_frame(img, x['box']))


def write_label_page(sample):
    """Elle etiketleme: Değil / Küçük / Önemli, labels.json indir veya metni kopyala. VLM ve RDD cevabı gizli."""
    cards = ''.join(f'''<div class=c id=k{i}><b>#{i} {x["cls"]}</b><br>
<img src="{os.path.basename(x["crop"])}" class=crop><img src="{os.path.basename(x["full"])}" class=full><br>
<button onclick="L({i},0)">Değil</button><button onclick="L({i},1)">Küçük</button><button onclick="L({i},2)">Önemli</button></div>''' for i, x in enumerate(sample))
    open(f'{S}/label.html', 'w').write(f'''<!doctype html><meta charset=utf-8><title>VLM etiketleme</title>
<style>body{{font-family:sans-serif;margin:16px}}.c{{display:inline-block;vertical-align:top;border:3px solid #ccc;margin:6px;padding:6px;width:560px}}
.crop{{max-height:260px;max-width:250px}}.full{{max-width:300px;margin-left:6px}}.c.v0{{border-color:#090}}.c.v1{{border-color:#e90}}.c.v2{{border-color:#c00}}
button{{font-size:16px;margin:4px 8px 0 0}}#bar{{position:sticky;top:0;background:#fff;padding:8px;border-bottom:1px solid #ccc}}</style>
<div id=bar>Kırmızı kutudaki bölgede gerçek yol hasarı var mı? <span id=n>0</span>/{len(sample)} etiketlendi
<button onclick="save()">labels.json indir</button><br>
<textarea id=t rows=2 cols=100 readonly placeholder="İndirme çalışmazsa bu metni kopyala"></textarea></div>{cards}
<script>let lab={{}};function L(i,v){{lab[i]=v;document.getElementById('k'+i).className='c v'+v;
document.getElementById('n').textContent=Object.keys(lab).length;document.getElementById('t').value=JSON.stringify(lab)}}
function save(){{let a=document.createElement('a');a.href=URL.createObjectURL(new Blob([JSON.stringify(lab)],{{type:'application/json'}}));
a.download='labels.json';a.click()}}</script>''')


sample = json.load(open('eval/vlm_sample.json')) if os.path.exists('eval/vlm_sample.json') else build_sample()
write_crops(sample)
write_label_page(sample)
labels = json.load(open(os.path.expanduser(args.labels))) if os.path.exists(os.path.expanduser(args.labels)) else {}
print(f'Doğru cevap: {"elle etiket (" + str(len(labels)) + ")" if labels else "RDD etiketi (labels.json yok, " + S + "/label.html ile etiketle)"}')


def run(i_x):
    i, x = i_x
    try: level, err = ask(x['crop'], x['cls'], x['full']), None
    except Exception as e: level, err = None, str(e)[:80]
    h, w = cv2.imread(x['path']).shape[:2]; b = x['box']
    area = (b[2] - b[0]) * (b[3] - b[1]) / (w * h)
    # truth: 0 değil, 1 küçük, 2 önemli (RDD etiketinde 1 = hasar)
    return dict(x, i=i, truth=labels.get(str(i), x['rdd']), level=level, area=round(area, 4), err=err)


with ThreadPoolExecutor(2) as ex: res = list(ex.map(run, enumerate(sample)))
json.dump(res, open(f'{S}/eval.json', 'w'), indent=1)
ok = [r for r in res if r['level'] is not None]
print('Satır = doğru cevap, sütun = VLM seviyesi', LEVELS)
for lab, name in [(0, 'Hasar değil'), (1, 'Küçük hasar' if labels else 'Hasar (RDD)'), (2, 'Önemli hasar')]:
    g = [r for r in ok if r['truth'] == lab]
    if g: print(f"{name:13} {len(g):3} örnek: VLM {[sum(r['level'] == l for r in g) for l in range(3)]}, "
                f"raporlanan (should_report): {sum(should_report(r['level'], r['area']) for r in g)}")
print('VLM hata:', len(res) - len(ok), [r['err'] for r in res if r['err']][:2])
