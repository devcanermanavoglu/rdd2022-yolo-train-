import { useState } from 'react';
import { Text, TextInput, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { Button } from '../components/ui';
import { C, styles } from '../theme';

export default function AdminLogin({ onSubmit, onCancel }) {
  const { top } = useSafeAreaInsets();
  const [key, setKey] = useState('');
  const submit = () => { if (key.trim()) onSubmit(key.trim()); };
  return (
    <View style={[styles.login, { paddingTop: top + 40 }]}>
      <Text style={styles.title}>Yönetici girişi</Text>
      <Text style={styles.text}>Anahtarı girince tüm kullanıcıların kayıtları görünür.</Text>
      <TextInput value={key} onChangeText={setKey} onSubmitEditing={submit} autoFocus secureTextEntry autoCapitalize="none"
        autoCorrect={false} placeholder="Yönetici anahtarı" placeholderTextColor={C.muted} accessibilityLabel="Yönetici anahtarı" style={styles.input} />
      <Button title="Giriş yap" onPress={submit} />
      <Button secondary title="Vazgeç" onPress={onCancel} />
    </View>
  );
}
