import { ActivityIndicator, Pressable, Text, View } from 'react-native';

import { C, styles } from '../theme';

export function Button({ title, onPress, secondary, disabled }) {
  return (
    <Pressable onPress={onPress} disabled={disabled} accessibilityRole="button"
      style={({ pressed }) => [styles.btn, secondary && styles.btnSecondary, disabled && styles.disabled, pressed && styles.pressed]}>
      <Text style={[styles.btnText, secondary && styles.btnTextSecondary]}>{title}</Text>
    </Pressable>
  );
}

// Tam ekran mesaj: izin, bekleme, hata ve fotoğraf sonucu
export function Screen({ title, text, children, busy }) {
  return (
    <View style={styles.screen}>
      {busy && <ActivityIndicator size="large" color={C.accent} />}
      <Text style={styles.title}>{title}</Text>
      {text ? <Text style={styles.text}>{text}</Text> : null}
      {children}
    </View>
  );
}

// Kameranın altındaki panel: ipucu + çekim düğmesi
export function Shutter({ hint, label, onPress, shape, children }) {
  return (
    <View style={styles.panel}>
      <Text style={styles.hint}>{hint}</Text>
      <Pressable onPress={onPress} accessibilityRole="button" accessibilityLabel={label}
        style={({ pressed }) => [styles.shutter, pressed && styles.pressed]}>
        <View style={styles[shape]} />
      </Pressable>
      <Text style={styles.shutterLabel}>{label}</Text>
      {children}
    </View>
  );
}
