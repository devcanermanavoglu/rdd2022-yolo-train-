import { useState } from 'react';
import { Image, Text, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import LeafletView from '../components/LeafletView';
import { Button } from '../components/ui';
import { styles } from '../theme';

const TURKEY = { latitude: 39, longitude: 35 };
// Sokak seçilebilecek yakınlık; daha uzaktan seçilen konum işe yaramaz
const MIN_ZOOM = 15;
const SCRIPT = `
  map.on('moveend', () => { const c = map.getCenter().wrap(); send({ latitude: c.lat, longitude: c.lng, zoom: map.getZoom() }); });
  map.setView([data.latitude, data.longitude], data.zoom);`;

const HINT = {
  photo: 'Konum fotoğraftan alındı. Yanlışsa haritayı kaydırın.',
  device: 'Fotoğrafın konumu okunamadı, harita şu anki yerinizi gösteriyor. Çukur başka yerdeyse haritayı oraya kaydırın.',
  none: 'Fotoğrafın konumu okunamadı. Haritayı yakınlaştırıp çukurun yerini işaretin altına getirin.',
};

// Galeriden seçilen fotoğrafın yerini onaylatır. start: { latitude, longitude } | null, from: photo | device | none
export default function PickLocation({ uri, start, from, onSend, onCancel }) {
  const { top } = useSafeAreaInsets();
  const [center, setCenter] = useState(null);
  const ready = center?.zoom >= MIN_ZOOM;
  return (
    <View style={[styles.fill, { paddingTop: top }]}>
      <LeafletView data={{ ...(start || TURKEY), zoom: start ? 17 : 6 }} script={SCRIPT} style={styles.fill} onMessage={setCenter}>
        <View style={styles.target} pointerEvents="none"><View style={styles.targetDot} /></View>
      </LeafletView>
      <View style={styles.pick}>
        <View style={styles.head}>
          <Image source={{ uri }} style={styles.thumb} />
          <View style={styles.fill}>
            <Text style={styles.rowTitle}>Çukur nerede?</Text>
            <Text style={styles.rowText}>{HINT[from]}</Text>
          </View>
        </View>
        <Button title={center && !ready ? 'Haritayı yakınlaştırın' : 'Bu konumla gönder'} disabled={!ready}
          onPress={() => onSend({ latitude: center.latitude, longitude: center.longitude })} />
        <Button secondary title="Vazgeç" onPress={onCancel} />
      </View>
    </View>
  );
}
