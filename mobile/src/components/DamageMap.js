import { useEffect, useRef, useState } from 'react';

import { CLS, LEVEL, PIN } from '../labels';
import { styles } from '../theme';
import LeafletView from './LeafletView';

const SCRIPT = `
  const markers = {};
  data.forEach((p) => {
    markers[p.id] = L.circleMarker([p.lat, p.lon], { radius: 10, color: '#fff', weight: 3, fillColor: p.color, fillOpacity: 1 })
      .bindTooltip(document.createTextNode(p.title))
      .on('click', () => send(p.id)).addTo(map);
  });
  // id verilirse o kayda yakınlaşır ve işareti büyütür, null ise tümünü gösterir
  window.focusPoint = (id) => {
    data.forEach((p) => markers[p.id].setRadius(p.id === id ? 16 : 10));
    const m = markers[id];
    if (m) { m.bringToFront(); map.setView(m.getLatLng(), 18); }
    else if (id === null) map.fitBounds(data.map((p) => [p.lat, p.lon]), { padding: [30, 30], maxZoom: 17 });
  };
  window.focusPoint(null);`;

// Konumu olan kayıtları haritada işaretler. selected: yakınlaşılacak kayıt
export default function DamageMap({ records, selected, onSelect }) {
  const web = useRef(null);
  const [ready, setReady] = useState(false);
  const id = selected?.id ?? null;
  useEffect(() => {
    if (ready) web.current?.injectJavaScript(`window.focusPoint?.(${JSON.stringify(id)}); true;`);
  }, [ready, id]);
  const located = records.filter((d) => d.lat != null && d.lon != null);
  if (!located.length) return null;
  const points = located.map((d) => ({
    id: d.id, lat: d.lat, lon: d.lon, color: PIN[d.vlm_level] || 'blue',
    title: `${CLS[d.cls] || d.cls}, ${LEVEL[d.vlm_level] ?? 'Bekliyor'}` }));
  return (
    <LeafletView ref={web} data={points} script={SCRIPT} style={styles.map} onReady={() => setReady(true)}
      onMessage={(picked) => onSelect?.(records.find((d) => d.id === picked))} />
  );
}
