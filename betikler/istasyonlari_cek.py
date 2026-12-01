import pandas as pd

# 1) Ham dosyada başlık satırı yok, bu yüzden sütun adlarını biz veriyoruz
SUTUNLAR = ["radio", "mcc", "net", "area", "cell", "unit", "lon", "lat",
            "range", "samples", "changeable", "created", "updated", "averageSignal"]

df = pd.read_csv("data/ham/286.csv.gz", header=None, names=SUTUNLAR)
print("Türkiye'deki tüm kayıtlar:", len(df))

# 2) Sadece Turkcell (net = 1)
df = df[df["net"] == 1]
print("Turkcell kayıtları:", len(df))

# 3) Sadece Elazığ bölgesi (şehir merkezi + Sivrice)
df = df[(df["lat"] >= 38.40) & (df["lat"] <= 38.75) &
        (df["lon"] >= 39.05) & (df["lon"] <= 39.40)]
print("Elazığ'daki Turkcell kayıtları:", len(df))

# 4) Sonucu göster
print(df[["radio", "lat", "lon", "range"]].head(10))

# --- TEŞHİS: Neden 0 çıktı? ---
tum = pd.read_csv("data/ham/286.csv.gz", header=None, names=SUTUNLAR)

print("\nEnlem aralığı :", tum["lat"].min(), "-", tum["lat"].max())
print("Boylam aralığı:", tum["lon"].min(), "-", tum["lon"].max())

# Elazığ çevresinde daha geniş bir alan (tüm operatörler)
genis = tum[(tum["lat"] >= 38.0) & (tum["lat"] <= 39.2) &
            (tum["lon"] >= 38.5) & (tum["lon"] <= 40.0)]
print("Elazığ çevresi (geniş alan, tüm operatörler):", len(genis))
print(genis["net"].value_counts())

# --- 2023 deprem bölgesi kontrolü ---
bolgeler = {
    "Antakya (Hatay)": (36.10, 36.30, 36.05, 36.25),
    "Kahramanmaraş merkez": (37.50, 37.65, 36.85, 37.00),
}
for ad, (lat1, lat2, lon1, lon2) in bolgeler.items():
    b = tum[(tum["lat"] >= lat1) & (tum["lat"] <= lat2) &
            (tum["lon"] >= lon1) & (tum["lon"] <= lon2)]
    print(f"\n{ad}: toplam {len(b)} kayıt, Turkcell {len(b[b['net'] == 1])}")