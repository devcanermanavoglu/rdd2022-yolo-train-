import { ScrollView, Text, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import DamageMap from '../components/DamageMap';
import { Row } from '../components/records';
import { Button } from '../components/ui';
import { clock } from '../labels';
import { styles } from '../theme';

export default function DriveResult({ detections, onNew }) {
  const { top } = useSafeAreaInsets();
  const reported = detections.filter((d) => d.report);
  const hidden = detections.filter((d) => d.vlm_level > 0 && !d.report).length;
  const waiting = detections.filter((d) => d.vlm_level == null).length;
  const notes = [hidden && `${hidden} hasar rapora girmedi`, waiting && `${waiting} kayıt değerlendirme bekliyor`].filter(Boolean);
  return (
    <View style={[styles.fill, { paddingTop: top }]}>
      <DamageMap records={reported} />
      <ScrollView style={styles.fill} contentContainerStyle={styles.list}>
        <Text style={styles.title}>{reported.length ? `${reported.length} hasar rapora girdi` : 'Rapora giren hasar yok'}</Text>
        {notes.length > 0 && <Text style={styles.text}>{notes.join(', ')}.</Text>}
        {reported.map((d) => (
          <Row key={d.track_id} d={d} text={`Videoda ${clock(Math.floor(d.t_sec))}${d.lat == null ? ', konum yok' : ''}`} />
        ))}
      </ScrollView>
      <View style={styles.footer}><Button title="Yeni sürüş" onPress={onNew} /></View>
    </View>
  );
}
