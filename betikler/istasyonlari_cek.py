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