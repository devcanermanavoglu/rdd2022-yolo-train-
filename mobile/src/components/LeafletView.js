import { useState } from 'react';
import { Linking, View } from 'react-native';
import { WebView } from 'react-native-webview';

import { C, styles } from '../theme';

// Google Maps bileşeni bazı Android telefonlarda Expo Go içinde boş kaldı; OpenStreetMap + Leaflet onu kullanmaz.
// Sayfanın adresi OpenStreetMap'in zorunlu tuttuğu Referer başlığı için gerekli.
const PAGE = 'http://localhost/';

const html = (data, script) => `<!doctype html><html lang="tr"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=1">
<link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css" integrity="sha256-p4NxAoJBhIIN+hmNHrzRCf9tD/miZyoHS5obTRR9BMY=" crossorigin="">
<style>html,body,#map{height:100%;margin:0;background:${C.raised}}
#msg{position:absolute;inset:0;display:flex;align-items:center;justify-content:center;padding:24px;text-align:center;color:${C.text};font:16px sans-serif}</style>
</head><body><div id="map"></div><div id="msg">Harita yükleniyor…</div>
<script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js" integrity="sha256-20nQCchB9co0qIjJZRGuk2/Z9VM+kNiyxNV1lvTlZBo=" crossorigin=""></script>
<script>
const data = ${JSON.stringify(data).replace(/</g, '\\u003c')};
const msg = document.getElementById('msg');
const failed = () => { msg.hidden = false; msg.style.display = 'flex'; msg.textContent = 'Harita yüklenemedi. Telefonun internet bağlantısını kontrol edin.'; };
if (!window.L) failed(); else {
  const map = L.map('map', { zoomControl: false });
  const send = (value) => window.ReactNativeWebView.postMessage(JSON.stringify(value));
  let loaded = false;
  L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', { maxZoom: 19, attribution: '&copy; OpenStreetMap' })
    .on('tileload', () => { loaded = true; msg.style.display = 'none'; })
    .on('tileerror', () => { if (!loaded) failed(); }).addTo(map);
${script}
}
</script></body></html>`;

// Haritayı açar ve script'i çalıştırır; script içinde L, map, data ve send(değer) hazırdır. data yalnızca ilk açılışta okunur
export default function LeafletView({ ref, data, script, onMessage, onReady, style, children }) {
  // Kaynak sabit tutulur; her çizimde yeni nesne verilirse harita baştan yüklenir
  const [source] = useState(() => ({ baseUrl: PAGE, html: html(data, script) }));
  return (
    <View style={style}>
      <WebView ref={ref} source={source} originWhitelist={['*']} style={styles.web} onLoadEnd={onReady}
        onMessage={(e) => onMessage?.(JSON.parse(e.nativeEvent.data))}
        onShouldStartLoadWithRequest={({ url }) => {
          if (url === PAGE || url.startsWith('about:')) return true;
          Linking.openURL(url); // harita altındaki kaynak bağlantıları tarayıcıda açılır
          return false;
        }} />
      {children}
    </View>
  );
}
