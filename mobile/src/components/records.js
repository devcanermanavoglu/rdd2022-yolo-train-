import { Image, Pressable, Text, View } from 'react-native';

import { imageUrl } from '../api';
import { CLS, LEVEL } from '../labels';
import { styles } from '../theme';

export function Row({ d, text, onPress }) {
  return (
    <Pressable onPress={onPress} disabled={!onPress} accessibilityRole={onPress ? 'button' : undefined}
      style={({ pressed }) => [styles.row, pressed && styles.pressed]}>
      <Image source={{ uri: imageUrl(d.crop_url) }} style={styles.thumb} />
      <View style={styles.fill}>
        <Text style={styles.rowTitle}>{CLS[d.cls] || d.cls}</Text>
        <Text style={styles.rowText}>{text}</Text>
      </View>
      <Level level={d.vlm_level} />
    </Pressable>
  );
}

export function Level({ level }) {
  return (
    <View style={[styles.level, level === 2 && styles.levelMajor, !level && styles.levelNone]}>
      <Text style={[styles.levelText, level !== 1 && styles.levelTextMajor]}>{LEVEL[level] ?? 'Bekliyor'}</Text>
    </View>
  );
}
