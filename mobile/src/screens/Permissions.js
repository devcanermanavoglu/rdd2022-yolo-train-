import { useCameraPermissions, useMicrophonePermissions } from 'expo-camera';
import * as Location from 'expo-location';
import { useEffect, useState } from 'react';
import { Linking } from 'react-native';

import { Button, Screen } from '../components/ui';

export default function Permissions({ children }) {
  const [cam, askCam] = useCameraPermissions();
  const [mic, askMic] = useMicrophonePermissions();
  const [loc, setLoc] = useState(null);
  useEffect(() => { Location.getForegroundPermissionsAsync().then(setLoc); }, []);
  if (!cam || !mic || !loc) return <Screen title="Açılıyor" busy />;
  if (cam.granted && mic.granted && loc.granted) return children;
  const blocked = [cam, mic, loc].some((p) => !p.granted && !p.canAskAgain);
  const ask = async () => {
    const [c, m] = [await askCam(), await askMic()];
    const l = await Location.requestForegroundPermissionsAsync();
    setLoc(l);
    // Kalıcı reddedilen izni sistem bir daha sormaz; tek yol ayarlar
    if (blocked && ![c, m, l].every((p) => p.granted)) Linking.openSettings();
  };
  return (
    <Screen title="İzin gerekiyor" text="Hasarı çekmek için kamera ve mikrofon, haritada göstermek için konum izni gerekli. Ses kaydedilmez.">
      <Button title={blocked ? 'Ayarları aç' : 'İzin ver'} onPress={ask} />
    </Screen>
  );
}
