"""Yönetim paneli: detections.db'deki hasarları filtrele, haritada ve listede göster.

Kullanım: .venv/bin/python -m streamlit run backend/panel.py --server.address localhost
"""
from html import escape
from pathlib import Path
import os

import folium
import pandas as pd
import streamlit as st

from backend import db
from backend.rules import reported

DB = os.environ.get("DETECTIONS_DB", db.DB)
LEVEL = {1: "Küçük", 2: "Önemli"}
COLOR = {1: "orange", 2: "red"}
SOURCE = {"video": "Sürüş videosu", "citizen": "Vatandaş"}
CLS = {"longitudinal crack": "Boyuna çatlak", "transverse crack": "Enine çatlak",
       "alligator crack": "Timsah sırtı çatlak", "other corruption": "Diğer bozulma",
       "pothole": "Çukur", "unknown": "Sınıf belirsiz"}


def load():
    """Kayıtları raporlama kararıyla oku. Veritabanı yoksa boş liste; panel dosya oluşturmaz."""
    if not Path(DB).exists():
        return []
    rows = db.fetch("1 ORDER BY created DESC, rowid DESC", path=DB)
    for r in rows:
        r["report"] = reported(r)
    return rows


def build_map(rows):
    m = folium.Map()
    for r in rows:
        text = f"#{r['id']} {CLS.get(r['cls'], r['cls'])} · {LEVEL[r['vlm_level']]} · {SOURCE[r['source']]}"
        folium.Marker([r["lat"], r["lon"]], tooltip=escape(text),
                      icon=folium.Icon(color=COLOR[r["vlm_level"]])).add_to(m)
    pts = [(r["lat"], r["lon"]) for r in rows]
    m.fit_bounds([[min(p[i] for p in pts) for i in (0, 1)], [max(p[i] for p in pts) for i in (0, 1)]], padding=(45, 45), max_zoom=17)
    return m


st.set_page_config(page_title="Yol hasarı paneli", layout="wide")
st.title("Yol hasarı paneli")

everything = load()
if not everything:
    st.info("Henüz kayıt yok. Mobil uygulamadan video veya fotoğraf gönderin.")
    st.stop()

sources = st.sidebar.multiselect("Kaynak", list(SOURCE), default=list(SOURCE), format_func=SOURCE.get)
show_minor = st.sidebar.toggle("Rapora girmeyen hasarları da göster")

selected = [r for r in everything if r["source"] in sources]
damage = [r for r in selected if r["vlm_level"]]  # 0 = hasar yok, None = değerlendirme bekliyor
rows = damage if show_minor else [r for r in damage if r["report"]]

a, b, c = st.columns(3)
a.metric("Raporlanan", sum(bool(r["report"]) for r in damage))
b.metric("Rapora girmeyen", sum(not r["report"] for r in damage))
c.metric("Değerlendirme bekleyen", sum(r["vlm_level"] is None for r in selected))

if not rows:
    st.info("Bu filtrede hasar yok.")
    st.stop()

located = [r for r in rows if r["lat"] is not None and r["lon"] is not None]
if located:
    st.iframe(build_map(located).get_root().render(), height=500)
if len(located) < len(rows):
    st.caption(f"{len(rows) - len(located)} kaydın konumu yok, yalnızca listede görünüyor.")

st.subheader("Kayıtlar")
st.caption("Fotoğrafı görmek için satır seçin. Listeyi CSV olarak indirme düğmesi tablonun sağ üstünde.")
table = pd.DataFrame([{
    "No": r["id"], "Hasar": CLS.get(r["cls"], r["cls"]), "Önem": LEVEL[r["vlm_level"]],
    "Raporda": bool(r["report"]), "Kaynak": SOURCE[r["source"]], "Enlem": r["lat"], "Boylam": r["lon"],
    "Tarih (UTC)": r["created"]} for r in rows])
picked = st.dataframe(table, hide_index=True, on_select="rerun", selection_mode="single-row").selection.rows
if picked and picked[0] < len(rows):
    crop = Path(rows[picked[0]]["crop"])
    full = crop.with_name(crop.stem + "_full.jpg")
    photo = full if full.exists() else crop
    if photo.exists():
        st.image(str(photo), caption=f"Kayıt #{rows[picked[0]]['id']}", width=800)
    else:
        st.warning("Fotoğraf dosyası bulunamadı.")
