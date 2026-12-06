"""
Koordinatör ajan

Görevi: Susan istasyonların komşularına bakarak "yaşam izi" arar.
        Komşusunda trafik artışı olmayan bölgeleri "tamamen sessiz" (öncelikli kurtarma alanı) işaretler.
Girdi:  data/istasyonlar.csv, data/trafik.csv, data/gozlemci_cikti.csv
Çıktı:  data/koordinator_cikti.csv
"""
import pandas as pd

KOMSU_KM = 1.5        # Bu mesafenin içindeki istasyonlar komşu sayılır
NORMAL_DAKIKA = 30    # İlk 30 dakika "normal gün" (Gözlemci ile aynı)


def main():
    istasyonlar = pd.read_csv("data/istasyonlar.csv")
    trafik = pd.read_csv("data/trafik.csv")
    susanlar = pd.read_csv("data/gozlemci_cikti.csv")

    print("İstasyon sayısı:", len(istasyonlar))
    print("Susan istasyon sayısı:", len(susanlar))
    print("Trafik satır sayısı:", len(trafik))


if __name__ == "__main__":
    main()