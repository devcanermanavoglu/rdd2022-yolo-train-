import { useEffect, useState } from 'react';
import { FlatList, Image, ScrollView, Text, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { adminLogout, fetchRecords, imageUrl } from '../api';
import DamageMap from '../components/DamageMap';
import { Level, Row } from '../components/records';
import { Button, Screen } from '../components/ui';
import { CLS, when } from '../labels';
import { styles } from '../theme';
import AdminLogin from './AdminLogin';

// Kayıtlarım: cihazın kendi kayıtları; yönetici anahtarı girilmişse herkesinki
export default function Records() {
  const { top } = useSafeAreaInsets();
  const [list, setList] = useState(null);
  const [error, setError] = useState('');
  const [admin, setAdmin] = useState(false);
  const [login, setLogin] = useState(false);
  const [selected, setSelected] = useState(null);

  const load = async (newKey) => {
    setError('');
    setList(null);
    setSelected(null);
    try {
      const r = await fetchRecords(newKey);
      setAdmin(r.admin);
      setList(r.list);
    } catch (e) {
      setError(String(e.message || e));
    }
  };
  useEffect(() => { load(); }, []);

  const logout = async () => { await adminLogout(); load(); };

  if (login) return <AdminLogin onSubmit={(key) => { setLogin(false); load(key); }} onCancel={() => setLogin(false)} />;
  if (error) return <Screen title="Kayıtlar açılamadı" text={error}><Button title="Tekrar dene" onPress={() => load()} /></Screen>;
  if (!list) return <Screen busy title="Kayıtlar yükleniyor" />;

  return (
    <View style={[styles.fill, { paddingTop: top }]}>
      <DamageMap records={list} selected={selected} onSelect={setSelected} />
      {selected ? (
        <ScrollView style={styles.fill} contentContainerStyle={styles.list}>
          <View style={styles.head}>
            <Text style={[styles.title, styles.fill]}>{CLS[selected.cls] || selected.cls}</Text>
            <Level level={selected.vlm_level} />
          </View>
          <Text style={styles.text}>
            {when(selected)}{'\n'}
            {selected.lat == null ? 'Konum kaydedilmemiş' : `${selected.lat.toFixed(6)}, ${selected.lon.toFixed(6)}`}
          </Text>
          <Image source={{ uri: imageUrl(selected.photo_url) }} style={styles.photo} resizeMode="contain" />
          <Button title="Listeye dön" onPress={() => setSelected(null)} />
        </ScrollView>
      ) : (
        <FlatList style={styles.fill} contentContainerStyle={styles.list} data={list} keyExtractor={(d) => String(d.id)}
          onRefresh={() => load()} refreshing={false}
          ListHeaderComponent={<Text style={styles.title}>{admin ? 'Tüm kayıtlar' : 'Kayıtlarım'} ({list.length})</Text>}
          ListEmptyComponent={<Text style={styles.text}>Henüz kayıt yok. Sürüş kaydı yapın veya çukur bildirin.</Text>}
          renderItem={({ item }) => <Row d={item} text={when(item) + (item.lat == null ? ', konum yok' : '')} onPress={() => setSelected(item)} />}
          ListFooterComponent={<Button secondary title={admin ? 'Yönetici çıkışı' : 'Yönetici girişi'} onPress={admin ? logout : () => setLogin(true)} />} />
      )}
    </View>
  );
}
