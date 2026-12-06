"""
Koordinatör ajan

Görevi: Susan istasyonların komşularına bakarak "yaşam izi" arar.
        Komşusunda trafik artışı olmayan bölgeleri "tamamen sessiz" (öncelikli kurtarma alanı) işaretler.
Girdi:  data/istasyonlar.csv, data/trafik.csv, data/gozlemci_cikti.csv
Çıktı:  data/koordinator_cikti.csv
"""
import math
import pandas as pd

KOMSU_KM = 1.5        # Bu mesafenin içindeki istasyonlar komşu sayılır
NORMAL_DAKIKA = 30    # İlk 30 dakika "normal gün" (Gözlemci ile aynı)


def mesafe_km(lat1, lon1, lat2, lon2):
    """İki koordinat arasındaki kuş uçuşu mesafe (km)."""
    R = 6371  # Dünya'nın yarıçapı (km)
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = (math.sin(dlat / 2) ** 2
         + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlon / 2) ** 2)
    return 2 * R * math.asin(math.sqrt(a))


def komsulari_bul(istasyon_id, istasyonlar, susan_idler):
    """Verilen istasyonun KOMSU_KM içindeki, AYAKTA KALAN komşularının id listesini döndürür."""
    merkez = istasyonlar[istasyonlar["istasyon_id"] == istasyon_id].iloc[0]
    komsular = []
    for _, diger in istasyonlar.iterrows():
        # 1) Kendisiyse atla
        if diger["istasyon_id"] == istasyon_id:
            continue
        # 2) Diğeri de susmuşsa atla (susan istasyon kimseye hizmet veremez)
        if diger["istasyon_id"] in susan_idler:
            continue
        # 3) Mesafeyi hesapla, KOMSU_KM'den küçükse listeye ekle
        uzaklik = mesafe_km(merkez["lat"], merkez["lon"], diger["lat"], diger["lon"])
        if uzaklik < KOMSU_KM:
            komsular.append(diger["istasyon_id"])
    return komsular


def main():
    istasyonlar = pd.read_csv("data/istasyonlar.csv")
    trafik = pd.read_csv("data/trafik.csv")
    susanlar = pd.read_csv("data/gozlemci_cikti.csv")

    print("İstasyon sayısı:", len(istasyonlar))
    print("Susan istasyon sayısı:", len(susanlar))
    print("Trafik satır sayısı:", len(trafik))

    # Adım 3 testi: her susan istasyonun ayakta kalan komşuları
    susan_idler = list(susanlar["istasyon_id"])
    for sid in susan_idler:
        komsular = komsulari_bul(sid, istasyonlar, susan_idler)
        print(sid, "→ komşular:", komsular)


if __name__ == "__main__":
    main()