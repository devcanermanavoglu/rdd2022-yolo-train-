import os
import sqlite3
import tempfile

from streamlit.testing.v1 import AppTest

with tempfile.TemporaryDirectory() as d:
    os.environ["DETECTIONS_DB"] = path = os.path.join(d, "t.db")

    def run():
        at = AppTest.from_file("../backend/panel.py", default_timeout=30).run()
        assert not at.exception, at.exception
        return at

    assert run().info  # veritabanı yok
    assert not os.path.exists(path)

    db = sqlite3.connect(path)
    db.execute("""CREATE TABLE detections (video, track_id, cls, conf, frames, t_sec, lat, lon, area, crop,
                  vlm_level, source, device, created)""")
    for level, area, source, lat in [(2, .1, "video", 41.0), (1, .01, "video", 41.1), (1, .01, "citizen", None),
                                     (0, .5, "video", 41.2), (None, .5, "citizen", 41.3)]:
        db.execute("INSERT INTO detections VALUES ('v',1,'pothole',.5,5,1,?,29.0,?,'yok.jpg',?,?,'d','2026-01-01')",
                   (lat, area, level, source))
    db.commit()
    db.close()

    at = run()
    assert [m.value for m in at.metric] == ["2", "1", "1"]
    assert sorted(at.dataframe[0].value["No"]) == [1, 3]
    at.sidebar.toggle[0].set_value(True).run()
    assert sorted(at.dataframe[0].value["No"]) == [1, 2, 3]
    at.sidebar.multiselect[0].set_value(["citizen"]).run()  # tek kayıt, konumsuz: harita çizilmez
    assert not at.exception and list(at.dataframe[0].value["No"]) == [3]
print("ok")
