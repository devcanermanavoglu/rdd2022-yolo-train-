import { StatusBar } from 'expo-status-bar';
import { useState } from 'react';
import { Pressable, Text, View } from 'react-native';
import { SafeAreaProvider, useSafeAreaInsets } from 'react-native-safe-area-context';

import Drive from './src/screens/Drive';
import Permissions from './src/screens/Permissions';
import Records from './src/screens/Records';
import Report from './src/screens/Report';
import { styles } from './src/theme';

function Main() {
  const { bottom } = useSafeAreaInsets();
  const [tab, setTab] = useState('drive');
  const [locked, setLocked] = useState(false);
  return (
    <View style={[styles.root, { paddingBottom: bottom }]}>
      <StatusBar style="light" />
      <Permissions>
        <View style={styles.fill}>
          {tab === 'drive' ? <Drive setLocked={setLocked} /> : tab === 'report' ? <Report setLocked={setLocked} /> : <Records />}
        </View>
        {/* Kilitliyken yeri korunur: kayıt sırasında kamera yeniden boyutlanmasın */}
        <View style={[styles.tabs, locked && styles.hidden]} pointerEvents={locked ? 'none' : 'auto'}
          accessibilityElementsHidden={locked} importantForAccessibility={locked ? 'no-hide-descendants' : 'auto'}>
          {[['drive', 'Sürüş kaydı'], ['report', 'Çukur bildir'], ['records', 'Kayıtlarım']].map(([k, t]) => (
            <Pressable key={k} onPress={() => setTab(k)} accessibilityRole="tab" accessibilityState={{ selected: tab === k }}
              style={[styles.tab, tab === k && styles.tabOn]}>
              <Text style={[styles.tabText, tab === k && styles.tabTextOn]}>{t}</Text>
            </Pressable>
          ))}
        </View>
      </Permissions>
    </View>
  );
}

export default function App() {
  return <SafeAreaProvider><Main /></SafeAreaProvider>;
}
