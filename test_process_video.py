from process_video import gps_at

track = [(0, 40.0, 29.0), (10, 41.0, 30.0)]
assert gps_at(track, 5) == (40.5, 29.5)
assert gps_at(track, -1) == (40.0, 29.0)
assert gps_at(track, 99) == (41.0, 30.0)
print("ok")
