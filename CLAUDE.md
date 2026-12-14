# CLAUDE.md

Projenin güncel durumu, yapılanlar ve sonraki adımlar `PROGRESS.md` dosyasında. Her oturumun başında bu dosyayı oku. Her adım tamamlandığında dosyayı güncelle. Kavramlar, mimari, API ve kurulum `README.md`'de.

- Konuşma dili Türkçe.
- Python: `.venv/bin/python` (Python 3.12). Mobil: `mobile/` (Expo SDK 58; paket eklerken `npx expo install`, API'leri `mobile/AGENTS.md`'deki gibi sürüm belgesinden kontrol et).
- Gizli bilgiler `.env` dosyasında durur, kodun içine asla yazılmaz. VLM/Kaggle komutlarından önce: `set -a; . ./.env; set +a`.
- Git'te olmayanlar: `.env`, `.venv/`, `data/`, `runs/` (model dahil), `mobile/node_modules`, `mobile/.env.local`. Yeni bilgisayarda kurulum adımları `PROGRESS.md` > "Yeni bilgisayarda kurulum".
- Kullanıcının elle verdiği VLM etiketleri `eval/vlm_labels.json`'da (git'te). Silme, üzerine yazma.
- Mac 24 GB RAM: ağır yerel işten önce boyutunu ve bellek maliyetini söyle. Yerel işler küçük (≤100 görüntü, batch ≤8, ≤2 paralel VLM isteği); büyük işler Kaggle'a.
- Kontrol: `for t in gps panel server; do .venv/bin/python -m tests.test_$t; done` -> üç `ok`; mobil için `cd mobile && npx expo-doctor`.
