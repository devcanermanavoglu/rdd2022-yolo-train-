"""Erişim testi: kullanıcı yalnızca kendi kayıtlarını, yönetici hepsini görür."""
import os
import tempfile

os.environ.setdefault("VLM_BASE_URL", "http://localhost")
os.environ.setdefault("VLM_API_KEY", "x")
os.environ["ADMIN_KEY"] = "test-admin"

from backend import server
from backend.db import insert, open_db

A, B = "device-aaaa", "device-bbbb"


def status(call):
    try:
        call()
    except server.HTTPException as e:
        return e.status_code


with tempfile.TemporaryDirectory() as d:
    server.DB = os.path.join(d, "t.db")
    get = server.detections
    assert get(A, None) == []  # boş veritabanı
    db = open_db(server.DB)
    for video, device, source, level in [("a1", A, "video", 2), ("a2", A, "video", 0), ("a3", A, "citizen", 0),
                                         ("b1", B, "video", None)]:
        insert(db, video=video, track_id=1, cls="pothole", area=.1, crop=f"runs/crops/{video}.jpg",
                         vlm_level=level, source=source, device=device)
    db.commit()
    db.close()

    names = lambda rows: {r["video"] for r in rows}
    assert names(get(A, None)) == {"a1", "a3"}
    assert names(get(B, None)) == {"b1"}
    assert names(get(A, "test-admin")) == {"a1", "a3", "b1"}
    assert all("device" not in r for r in get(None, "test-admin"))
    assert status(lambda: get(None, None)) == 400
    assert status(lambda: get(A, "yanlış")) == 403
    assert status(lambda: get(A, "")) == 403
    del os.environ["ADMIN_KEY"]
    assert status(lambda: get(A, "")) == 403  # anahtar tanımsızsa yönetici girişi kapalı
    assert server.video_status("a1", B)["detections"] == []
    assert names(server.video_status("a1", A)["detections"]) == {"a1"}

for bad in ["[[0, Infinity, 29]]", "[[0, NaN, 29]]", "[[0, 41, 181]]", "[[Infinity, 41, 29]]", "[[0, 41]]"]:
    try:
        server.parse_gps(bad, 0)
    except ValueError:
        continue
    raise AssertionError(bad)
assert server.parse_gps("[[3000, 41, 29], [1000, 40, 28]]", 1000) == [(0, 40, 28), (2, 41, 29)]


class Photo:
    filename = "a.JPG"


name = lambda device, upload_id: server.upload_path(Photo, {".jpg"}, device, upload_id).name
assert name(A, "upload-1") == name(A, "upload-1") != name(B, "upload-1")  # başka cihaz aynı dosyaya yazamaz
assert name(A, "") != name(A, "")
assert status(lambda: name(A, "../../x/y")) == 400
print("ok")
