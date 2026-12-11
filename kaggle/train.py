# RDD2022 YOLO training on Kaggle GPU.
# Progress: Kaggle > Your Work > rdd2022-yolo-train > running version > Logs (one line per epoch).
# Results land in /kaggle/working/runs/rdd/ (best.pt, results.csv, results.png, confusion_matrix.png).
import glob
import subprocess
import sys

subprocess.run([sys.executable, "-m", "pip", "install", "-q", "ultralytics"], check=True)

from ultralytics import YOLO

# Mount path differs between Kaggle versions, so find the split folder.
roots = glob.glob("/kaggle/input/**/RDD_SPLIT", recursive=True)
assert roots, "RDD_SPLIT not found: attach dataset aliabdelmenam/rdd-2022"
root = roots[0]
print("dataset root:", root, flush=True)

with open("/kaggle/working/rdd.yaml", "w") as f:
    f.write(f"""path: {root}
train: train/images
val: val/images
test: test/images
names:
  0: longitudinal crack
  1: transverse crack
  2: alligator crack
  3: other corruption
  4: pothole
""")

model = YOLO("yolo11s.pt")  # COCO-pretrained weights (transfer learning)
model.train(
    data="/kaggle/working/rdd.yaml",
    imgsz=640,
    epochs=100,
    time=11,          # hours; stops before Kaggle's 12h limit kills the session
    batch=16,
    patience=20,      # stop early if val mAP does not improve for 20 epochs
    project="/kaggle/working/runs",
    name="rdd",
    exist_ok=True,
    save_period=5,    # checkpoint every 5 epochs
    device=0,
    workers=4,
    plots=True,
)

# Final score on the untouched test split.
best = YOLO("/kaggle/working/runs/rdd/weights/best.pt")
m = best.val(data="/kaggle/working/rdd.yaml", split="test", project="/kaggle/working/runs", name="test", exist_ok=True)
print(f"TEST mAP50={m.box.map50:.3f} mAP50-95={m.box.map:.3f}", flush=True)
