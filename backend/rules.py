"""Raporlama kuralı: hangi kayıt yönetime gider? Sunucu, panel ve VLM ölçümü aynı kuralı kullanır."""
# Kullanıcı etiketli 40 örnekte (6 önemli) VLM "major"u az diyor (2/6); "none" değilse + alan>=%2 kuralı
# önemlilerin 5/6'sını yakaladı, "değil"lerin hiçbiri sızmadı, 20 küçükten 5'i sızdı.
# ponytail: alan eşiği 6 önemli örnekle seçildi ve kamera uzaklığına bağlı; gerçek dashcam verisiyle yeniden ayarla
MIN_AREA = 0.02  # kutu alanı / kare alanı


def should_report(level, area):
    return level > 0 and area >= MIN_AREA


def reported(row):
    """Yönetime gidecek mi? Videoda küçük kutular elenir; vatandaş fotoğrafı yakın çekim olduğu için alan bakılmaz."""
    if row["vlm_level"] is None:
        return None
    if row["source"] == "citizen":
        return row["vlm_level"] > 0
    return should_report(row["vlm_level"], row["area"])
