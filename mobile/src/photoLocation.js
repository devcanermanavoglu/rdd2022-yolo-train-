// Fotoğrafın EXIF bilgisindeki konum; yoksa veya geçersizse null
export function photoLocation(exif) {
  const read = (key, negative, limit) => {
    const raw = exif?.[key];
    const value = raw == null || raw === '' ? NaN : Number(raw);
    if (!(Math.abs(value) <= limit)) return null;
    // iOS değeri işaretsiz, yönü ayrı alanda (S/W) verir
    return String(exif[`${key}Ref`] || '').toUpperCase().startsWith(negative) ? -Math.abs(value) : value;
  };
  const latitude = read('GPSLatitude', 'S', 90), longitude = read('GPSLongitude', 'W', 180);
  if (latitude == null || longitude == null || (latitude === 0 && longitude === 0)) return null;
  return { latitude, longitude };
}
