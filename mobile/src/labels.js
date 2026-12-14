export const LEVEL = { 0: 'Hasar yok', 1: 'Küçük', 2: 'Önemli' };
export const PIN = { 0: 'green', 1: 'orange', 2: 'red' };
export const CLS = {
  'longitudinal crack': 'Boyuna çatlak', 'transverse crack': 'Enine çatlak', 'alligator crack': 'Timsah sırtı çatlak',
  'other corruption': 'Diğer bozulma', pothole: 'Çukur', unknown: 'Yol hasarı',
};

export const clock = (sec) => `${String(Math.floor(sec / 60)).padStart(2, '0')}:${String(sec % 60).padStart(2, '0')}`;

export const when = (d) => new Date(d.created.replace(' ', 'T') + 'Z').toLocaleString('tr-TR', { dateStyle: 'medium', timeStyle: 'short' });
