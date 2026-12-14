import { CameraView } from 'expo-camera';
import * as Location from 'expo-location';
import { useEffect, useRef, useState } from 'react';
import { Text, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { driveStatus, newUploadId, uploadDrive } from '../api';
import { Button, Screen, Shutter } from '../components/ui';
import { clock } from '../labels';
import { styles } from '../theme';
import DriveResult from './DriveResult';

// Sürüş: video + GPS izi kaydı, durunca sunucuya yükle, sonucu haritada göster
export default function Drive({ setLocked }) {
  const { top } = useSafeAreaInsets();
  const cam = useRef(null);
  const gps = useRef({ points: [], start: 0, uri: null, id: null });
  const [state, setState] = useState('idle'); // idle | recording | uploading | processing | done | error
  const [result, setResult] = useState(null);
  const [error, setError] = useState('');
  const [live, setLive] = useState({ sec: 0, gps: false });

  // Sekme değişirse kayıt kaybolur; iş sürerken sekmeler kilitlenir
  useEffect(() => { setLocked(!['idle', 'done'].includes(state)); }, [state]);

  const fail = (e) => { setError(String(e.message || e)); setState('error'); };

  const start = async () => {
    const g = gps.current;
    Object.assign(g, { points: [], start: Date.now(), uri: null, id: null, uploadId: newUploadId() });
    setLive({ sec: 0, gps: false });
    setState('recording');
    let sub, timer;
    try {
      sub = await Location.watchPositionAsync(
        { accuracy: Location.Accuracy.BestForNavigation, timeInterval: 1000, distanceInterval: 0 },
        (l) => g.points.push([l.timestamp, l.coords.latitude, l.coords.longitude]),
      );
      g.start = Date.now();
      timer = setInterval(() => setLive({
        sec: Math.floor((Date.now() - g.start) / 1000), gps: g.points.length > 0 }), 500);
      g.uri = (await cam.current.recordAsync()).uri; // stopRecording() çağrılınca döner
    } catch (e) {
      fail(e);
      return;
    } finally {
      clearInterval(timer);
      sub?.remove();
    }
    send();
  };

  // Tekrar denemede çağrılabilir: video yüklendiyse yalnızca sonucu bekler
  const send = async () => {
    const g = gps.current;
    try {
      if (!g.id) {
        setState('uploading');
        g.id = await uploadDrive(g);
      }
      setState('processing');
      let r;
      do {
        await new Promise((ok) => setTimeout(ok, 3000));
        r = await driveStatus(g.id);
      } while (r.status === 'processing');
      if (r.status.startsWith('error')) {
        g.id = null;
        throw new Error(r.status);
      }
      setResult(r.detections);
      setState('done');
    } catch (e) {
      fail(e);
    }
  };

  if (state === 'done') return <DriveResult detections={result} onNew={() => setState('idle')} />;
  if (state === 'uploading') return <Screen busy title="Video yükleniyor" text="Uygulamayı açık tutun." />;
  if (state === 'processing') return <Screen busy title="Yol inceleniyor" text="Video uzunluğuna göre birkaç dakika sürebilir." />;
  if (state === 'error') {
    return (
      <Screen title={gps.current.uri ? 'Gönderilemedi' : 'Kayıt yapılamadı'} text={error}>
        {gps.current.uri && <Button title="Tekrar gönder" onPress={send} />}
        <Button secondary title={gps.current.uri ? 'Bu kaydı bırak' : 'Geri dön'} onPress={() => setState('idle')} />
      </Screen>
    );
  }
  const recording = state === 'recording';
  return (
    <View style={styles.fill}>
      <CameraView ref={cam} style={styles.fill} mode="video" mute />
      {recording && (
        <View style={[styles.badge, { top: top + 12 }]}>
          <View style={styles.dot} />
          <Text style={styles.time}>{clock(live.sec)}</Text>
          <Text style={styles.badgeText}>{live.gps ? 'Konum alınıyor' : 'Konum aranıyor…'}</Text>
        </View>
      )}
      {recording
        ? <Shutter shape="stop" label="Kaydı bitir" hint="Telefonu sabit tutun, yol görünsün." onPress={() => cam.current.stopRecording()} />
        : <Shutter shape="record" label="Kayda başla" hint="Telefonu yolu görecek şekilde sabitleyin." onPress={start} />}
    </View>
  );
}
