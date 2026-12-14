import { CameraView } from 'expo-camera';
import * as ImagePicker from 'expo-image-picker';
import * as Location from 'expo-location';
import { useEffect, useRef, useState } from 'react';
import { Image, StyleSheet, View } from 'react-native';

import { imageUrl, newUploadId, sendReport } from '../api';
import { Button, Screen, Shutter } from '../components/ui';
import { LEVEL } from '../labels';
import { photoLocation } from '../photoLocation';
import { styles } from '../theme';
import PickLocation from './PickLocation';

// Vatandaş: çukur fotoğrafını çek veya galeriden seç, konumla yükle, VLM seviyesini göster
export default function Report({ setLocked }) {
  const cam = useRef(null);
  const shot = useRef(null); // gönderilemeyen fotoğraf ve konumu, tekrar denemek için
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState(null);
  const [error, setError] = useState('');
  const [draft, setDraft] = useState(null); // galeriden seçilen, konumu onaylanacak fotoğraf

  useEffect(() => { setLocked(busy || !!error || !!draft); }, [busy, error, draft]);

  const send = async () => {
    setBusy(true);
    setError('');
    try {
      if (!shot.current) {
        const [photo, loc] = await Promise.all([
          cam.current.takePictureAsync({ quality: 0.7 }),
          Location.getCurrentPositionAsync({ accuracy: Location.Accuracy.High }),
        ]);
        shot.current = { uri: photo.uri, uploadId: newUploadId(), ...loc.coords };
      }
      setResult(await sendReport(shot.current));
      shot.current = null;
    } catch (e) {
      setError(String(e.message || e));
    }
    setBusy(false);
  };

  const pick = async () => {
    try {
      // quality < 1: HEIC gibi sunucunun açamadığı biçimler JPEG'e çevrilir
      const r = await ImagePicker.launchImageLibraryAsync({ mediaTypes: ['images'], quality: 0.7, exif: true });
      if (r.canceled) return;
      const { uri, exif } = r.assets[0];
      const fromPhoto = photoLocation(exif);
      const start = fromPhoto || (await Location.getLastKnownPositionAsync().catch(() => null))?.coords || null;
      setDraft({ uri, start, from: fromPhoto ? 'photo' : start ? 'device' : 'none' });
    } catch (e) {
      setError(String(e.message || e));
    }
  };

  if (result) {
    const level = result.vlm_level;
    return (
      <Screen title={level == null ? 'Bildiriminiz alındı' : level === 0 ? 'Hasar görülmedi' : `${LEVEL[level]} hasar`}
        text={level == null ? 'Değerlendirme sürüyor.' : result.report ? 'Yönetime iletildi. Teşekkürler!' : 'Kaydedildi, onarım listesine girmedi.'}>
        <Image source={{ uri: imageUrl(result.crop_url) }} style={styles.photo} resizeMode="contain" />
        <Button title="Yeni bildirim" onPress={() => setResult(null)} />
      </Screen>
    );
  }
  if (error) {
    return (
      <Screen title={shot.current ? 'Gönderilemedi' : 'Fotoğraf alınamadı'} text={error}>
        {shot.current && <Button title="Tekrar gönder" onPress={send} />}
        <Button secondary title={shot.current ? 'Bu fotoğrafı bırak' : 'Geri dön'}
          onPress={() => { shot.current = null; setError(''); }} />
      </Screen>
    );
  }
  if (draft) {
    return (
      <PickLocation {...draft} onCancel={() => setDraft(null)} onSend={(coords) => {
        shot.current = { uri: draft.uri, uploadId: newUploadId(), ...coords };
        setDraft(null);
        send();
      }} />
    );
  }
  return (
    <View style={styles.fill}>
      {/* Çekim sürerken kamera ekranda kalmalı; bekleme ekranı üstüne biner */}
      <CameraView ref={cam} style={styles.fill} mode="picture" />
      <Shutter shape="shot" label="Fotoğrafla ve gönder" hint="Çukuru ortalayın. Konum otomatik eklenir." onPress={send}>
        <View style={styles.gallery}><Button secondary title="Galeriden seç" onPress={pick} /></View>
      </Shutter>
      {busy && <View style={StyleSheet.absoluteFill}><Screen busy title="Gönderiliyor" text="Fotoğraf inceleniyor." /></View>}
    </View>
  );
}
