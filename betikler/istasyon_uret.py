import numpy as np
import pandas as pd

SEHIR = "antakya"          # Kahramanmaraş eklenince sadece burası değişecek
KISI_BASINA_ISTASYON = 6000
np.random.seed(42)         # Her çalıştırmada aynı sonuç

mahalleler = pd.read_csv(f"data/mahalleler_{SEHIR}.csv")
satirlar = []
sayac = 1

for _, m in mahalleler.iterrows():
    # Her 6000 kişiye 1 istasyon, en az 1
    adet = max(1, round(m["nufus"] / KISI_BASINA_ISTASYON))

    for i in range(adet):
        # Merkezden rastgele kaydırma (0.004 derece ≈ 400 metre)
        lat = m["lat"] + np.random.normal(0, 0.004)
        lon = m["lon"] + np.random.normal(0, 0.004)

        satirlar.append({
            "istasyon_id": f"IST{sayac:03d}",      # IST001, IST002 ...
            "lat": round(lat, 4),
            "lon": round(lon, 4),
            "mahalle": m["mahalle"],
            "nufus": int(m["nufus"] / adet),       # Mahalle nüfusu istasyonlara eşit bölünür
            "batarya_saat": round(np.random.uniform(2, 8), 1),
        })
        sayac += 1

istasyonlar = pd.DataFrame(satirlar)
istasyonlar.to_csv("data/istasyonlar.csv", index=False)

print("Toplam istasyon:", len(istasyonlar))
print(istasyonlar.groupby("mahalle").size().sort_values(ascending=False))