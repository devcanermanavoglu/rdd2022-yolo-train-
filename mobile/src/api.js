import AsyncStorage from '@react-native-async-storage/async-storage';
import { randomUUID } from 'expo-crypto';

// Mac'teki sunucunun adresi: mobile/.env.local -> EXPO_PUBLIC_API_URL=http://<mac-ip>:8000
const API = process.env.EXPO_PUBLIC_API_URL;

// Anonim cihaz kimliği: ilk açılışta üretilir, giriş yok. Kendi kayıtlarını görmenin anahtarı, tahmin edilememeli
async function deviceId() {
  let id = await AsyncStorage.getItem('device');
  if (!id) {
    id = randomUUID();
    await AsyncStorage.setItem('device', id);
  }
  return id;
}

// Expo'nun fetch'i FormData içinde { uri } dosyasını desteklemiyor; XMLHttpRequest dosyayı yerel tarafta yoldan okur
function post(path, form) {
  return new Promise((resolve, reject) => {
    const x = new XMLHttpRequest();
    x.open('POST', API + path);
    x.onload = () => {
      let body;
      try { body = JSON.parse(x.responseText); } catch { body = {}; }
      if (x.status >= 200 && x.status < 300) resolve(body);
      else reject(new Error(typeof body.detail === 'string' ? body.detail : `Sunucu hatası (${x.status})`));
    };
    x.onerror = () => reject(new Error('Sunucuya bağlanılamadı'));
    x.send(form);
  });
}

export const imageUrl = (path) => API + path;

// Çekim başına bir kez üretilir; tekrar gönderimde aynı kalır, sunucu ikinci kayıt açmaz
export const newUploadId = () => randomUUID();

// drive: { uri, points, start, uploadId } -> video kimliği
export async function uploadDrive({ uri, points, start, uploadId }) {
  const ext = uri.split('.').pop().toLowerCase();
  const form = new FormData();
  form.append('video', { uri, name: `drive.${ext}`, type: ext === 'mov' ? 'video/quicktime' : 'video/mp4' });
  form.append('gps', JSON.stringify(points));
  form.append('started_at', String(start));
  form.append('device', await deviceId());
  form.append('upload_id', uploadId);
  return (await post('/videos', form)).id;
}

export async function driveStatus(id) {
  const r = await fetch(`${API}/videos/${id}`, { headers: { 'X-Device': await deviceId() } });
  return r.json();
}

export async function sendReport({ uri, latitude, longitude, uploadId }) {
  const form = new FormData();
  form.append('photo', { uri, name: 'report.jpg', type: 'image/jpeg' });
  form.append('lat', String(latitude));
  form.append('lon', String(longitude));
  form.append('device', await deviceId());
  form.append('upload_id', uploadId);
  return post('/reports', form);
}

// Cihazın kendi kayıtları; yönetici anahtarı varsa herkesinki. newKey yalnızca sunucu kabul ederse saklanır
export async function fetchRecords(newKey) {
  const key = newKey || await AsyncStorage.getItem('adminKey');
  const r = await fetch(`${API}/detections`, { headers: key ? { 'X-Admin-Key': key } : { 'X-Device': await deviceId() } });
  if (r.status === 403) {
    await adminLogout();
    throw new Error('Yönetici anahtarı geçersiz.');
  }
  if (!r.ok) throw new Error(`Sunucu hatası (${r.status})`);
  const list = await r.json();
  if (newKey) await AsyncStorage.setItem('adminKey', newKey);
  return { list, admin: !!key };
}

export const adminLogout = () => AsyncStorage.removeItem('adminKey');
