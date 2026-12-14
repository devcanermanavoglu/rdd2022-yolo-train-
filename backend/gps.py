"""GPS izi: GPX okuma ve video anına göre konum bulma."""
import bisect
import xml.etree.ElementTree as ET
from datetime import datetime


def load_gpx(path):
    """GPX -> [(saniye, lat, lon)], saniye ilk noktaya göre."""
    pts = []
    for p in ET.parse(path).iter():
        if p.tag.endswith("trkpt"):
            t = next(c.text for c in p if c.tag.endswith("time"))
            t = datetime.fromisoformat(t.replace("Z", "+00:00")).timestamp()
            pts.append((t, float(p.get("lat")), float(p.get("lon"))))
    t0 = pts[0][0]
    return [(t - t0, lat, lon) for t, lat, lon in pts]


# ponytail: video başlangıcı = GPX ilk noktası varsayımı; kayma varsa --gps-offset eklenir
def gps_at(track, sec):
    """İz üzerinde sec anındaki konumu doğrusal ara değerle bul."""
    times = [p[0] for p in track]
    i = bisect.bisect_left(times, sec)
    if i == 0:
        return track[0][1:]
    if i == len(track):
        return track[-1][1:]
    (t1, a1, o1), (t2, a2, o2) = track[i - 1], track[i]
    k = (sec - t1) / (t2 - t1)
    return a1 + k * (a2 - a1), o1 + k * (o2 - o1)
