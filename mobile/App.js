import AsyncStorage from '@react-native-async-storage/async-storage';
import { CameraView, useCameraPermissions, useMicrophonePermissions } from 'expo-camera';
import * as Location from 'expo-location';
import { StatusBar } from 'expo-status-bar';
import { useEffect, useRef, useState } from 'react';
import { ActivityIndicator, Image, Pressable, SafeAreaView, StyleSheet, Text, View } from 'react-native';
import MapView, { Marker } from 'react-native-maps';

// Mac'teki server.py adresi: mobile/.env.local -> EXPO_PUBLIC_API_URL=http://<mac-ip>:8000
const API = process.env.EXPO_PUBLIC_API_URL;
const LEVEL = { 0: 'Hasar yok', 1: 'Küçük (önemsiz)', 2: 'Önemli, onarılmalı' };
const PIN = { 1: 'orange', 2: 'red' };

// Anonim cihaz kimliği: ilk açılışta üretilir, giriş yok
async function deviceId() {
  let id = await AsyncStorage.getItem('device');
  if (!id) {
    id = Date.now().toString(36) + Math.random().toString(36).slice(2, 12);
    await AsyncStorage.setItem('device', id);
  }
  return id;
}

async function post(path, form) {
  const r = await fetch(API + path, { method: 'POST', body: form });
  const body = await r.json();
  if (!r.ok) throw new Error(body.detail || r.status);
  return body;
}

function Permissions({ children }) {
  const [cam, askCam] = useCameraPermissions();
  const [mic, askMic] = useMicrophonePermissions();
  const [loc, setLoc] = useState(null);
  useEffect(() => { Location.getForegroundPermissionsAsync().then((p) => setLoc(p.granted)); }, []);
  if (!cam || !mic || loc === null) return <ActivityIndicator style={styles.center} />;
  if (cam.granted && mic.granted && loc) return children;
  const ask = async () => {
    await askCam(); await askMic();
    setLoc((await Location.requestForegroundPermissionsAsync()).granted);
  };
  return (
    <View style={styles.center}>
      <Text style={styles.msg}>Kamera, mikrofon ve konum izni gerekli.</Text>
      <Button title="İzin ver" onPress={ask} />
    </View>
  );
}

function Button({ title, onPress, color = '#1565c0', disabled }) {
  return (
    <Pressable onPress={onPress} disabled={disabled}
      style={[styles.btn, { backgroundColor: disabled ? '#999' : color }]}>
      <Text style={styles.btnText}>{title}</Text>
    </Pressable>
  );
}

// Sürüş: video + GPS izi kaydı, durunca sunucuya yükle, sonucu haritada göster
function Drive() {
  const cam = useRef(null);
  const gps = useRef({ points: [], sub: null, start: 0 });
  const [state, setState] = useState('idle'); // idle | recording | uploading | processing | done | error
  const [result, setResult] = useState(null);
  const [error, setError] = useState('');

  const start = async () => {
    const g = gps.current;
    g.points = [];
    g.start = Date.now();
    g.sub = await Location.watchPositionAsync(
      { accuracy: Location.Accuracy.BestForNavigation, timeInterval: 1000, distanceInterval: 0 },
      (l) => g.points.push([l.timestamp, l.coords.latitude, l.coords.longitude]),
    );
    setState('recording');
    let video;
    try {
      video = await cam.current.recordAsync(); // stopRecording() çağrılınca döner
    } catch (e) {
      setError(String(e.message || e));
      setState('error');
      return;
    } finally {
      g.sub.remove();
    }
    upload(video.uri);
  };

  const upload = async (uri) => {
    try {
      setState('uploading');
      const ext = uri.split('.').pop().toLowerCase();
      const form = new FormData();
      form.append('video', { uri, name: `drive.${ext}`, type: ext === 'mov' ? 'video/quicktime' : 'video/mp4' });
      form.append('gps', JSON.stringify(gps.current.points));
      form.append('started_at', String(gps.current.start));
      form.append('device', await deviceId());
      const { id } = await post('/videos', form);
      setState('processing');
      let r;
      do {
        await new Promise((ok) => setTimeout(ok, 3000));
        r = await (await fetch(`${API}/videos/${id}`)).json();
      } while (r.status === 'processing');
      if (r.status.startsWith('error')) throw new Error(r.status);
      setResult(r.detections);
      setState('done');
    } catch (e) {
      setError(String(e.message || e));
      setState('error');
    }
  };

  if (state === 'done') {
    const shown = result.filter((d) => d.report && d.lat != null);
    const minor = result.filter((d) => d.vlm_level === 1).length;
    return (
      <View style={styles.fill}>
        <Text style={styles.msg}>{shown.length} önemli hasar · {minor} küçük hasar (gizli)</Text>
        {shown.length > 0 && (
          <MapView style={styles.fill} initialRegion={{
            latitude: shown[0].lat, longitude: shown[0].lon, latitudeDelta: 0.01, longitudeDelta: 0.01 }}>
            {shown.map((d) => (
              <Marker key={d.track_id} coordinate={{ latitude: d.lat, longitude: d.lon }}
                pinColor={PIN[d.vlm_level]} title={d.cls} description={LEVEL[d.vlm_level]} />
            ))}
          </MapView>
        )}
        <Button title="Yeni sürüş" onPress={() => setState('idle')} />
      </View>
    );
  }
  if (state === 'uploading' || state === 'processing') {
    return (
      <View style={styles.center}>
        <ActivityIndicator size="large" />
        <Text style={styles.msg}>{state === 'uploading' ? 'Video yükleniyor…' : 'Analiz ediliyor…'}</Text>
      </View>
    );
  }
  return (
    <View style={styles.fill}>
      <CameraView ref={cam} style={styles.fill} mode="video" mute />
      {state === 'error' && <Text style={styles.err}>{error}</Text>}
      {state === 'recording'
        ? <Button title="Kaydı bitir" color="#c62828" onPress={() => cam.current.stopRecording()} />
        : <Button title="Kayda başla" onPress={start} />}
    </View>
  );
}

// Vatandaş: çukur fotoğrafı + konum yükle, VLM seviyesini göster
function Report() {
  const cam = useRef(null);
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState(null);
  const [error, setError] = useState('');

  const shoot = async () => {
    setBusy(true);
    setError('');
    try {
      const [photo, loc] = await Promise.all([
        cam.current.takePictureAsync({ quality: 0.7 }),
        Location.getCurrentPositionAsync({ accuracy: Location.Accuracy.High }),
      ]);
      const form = new FormData();
      form.append('photo', { uri: photo.uri, name: 'report.jpg', type: 'image/jpeg' });
      form.append('lat', String(loc.coords.latitude));
      form.append('lon', String(loc.coords.longitude));
      form.append('device', await deviceId());
      setResult(await post('/reports', form));
    } catch (e) {
      setError(String(e.message || e));
    }
    setBusy(false);
  };

  if (result) {
    return (
      <View style={styles.center}>
        <Image source={{ uri: API + result.crop_url }} style={styles.photo} resizeMode="contain" />
        <Text style={styles.msg}>
          {result.vlm_level == null ? 'Alındı, değerlendirme sürüyor' : LEVEL[result.vlm_level]}
        </Text>
        <Text style={styles.msg}>
          {result.report ? 'Yönetime iletildi. Teşekkürler!' : 'Kaydedildi, öncelikli listede değil.'}
        </Text>
        <Button title="Yeni bildirim" onPress={() => setResult(null)} />
      </View>
    );
  }
  return (
    <View style={styles.fill}>
      <CameraView ref={cam} style={styles.fill} mode="picture" />
      {error ? <Text style={styles.err}>{error}</Text> : null}
      {busy ? <ActivityIndicator size="large" style={styles.btn} />
        : <Button title="Çukuru fotoğrafla ve gönder" onPress={shoot} />}
    </View>
  );
}

export default function App() {
  const [tab, setTab] = useState('drive');
  return (
    <SafeAreaView style={styles.fill}>
      <View style={styles.tabs}>
        {[['drive', 'Sürüş kaydı'], ['report', 'Çukur bildir']].map(([k, t]) => (
          <Pressable key={k} onPress={() => setTab(k)} style={[styles.tab, tab === k && styles.tabOn]}>
            <Text style={tab === k ? styles.tabTextOn : null}>{t}</Text>
          </Pressable>
        ))}
      </View>
      <Permissions>{tab === 'drive' ? <Drive /> : <Report />}</Permissions>
      <StatusBar style="auto" />
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  fill: { flex: 1 },
  center: { flex: 1, alignItems: 'center', justifyContent: 'center', padding: 16 },
  msg: { fontSize: 16, textAlign: 'center', margin: 12 },
  err: { color: '#c62828', textAlign: 'center', margin: 8 },
  btn: { margin: 16, padding: 16, borderRadius: 10, alignItems: 'center' },
  btnText: { color: '#fff', fontSize: 17, fontWeight: '600' },
  tabs: { flexDirection: 'row' },
  tab: { flex: 1, padding: 14, alignItems: 'center', borderBottomWidth: 2, borderColor: '#ddd' },
  tabOn: { borderColor: '#1565c0' },
  tabTextOn: { color: '#1565c0', fontWeight: '600' },
  photo: { width: '100%', height: 300 },
});
