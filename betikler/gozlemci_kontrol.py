"""
Gözlemci ajanın çıktısını cevap anahtarıyla karşılaştırır.
Bu betik ajan DEĞİL, sadece ölçüm aracıdır. Bu yüzden etiketleri okuyabilir.
"""
import pandas as pd

tahmin = pd.read_csv("data/gozlemci_cikti.csv")
gercek = pd.read_csv("data/senaryo_etiketleri.csv")
gercek_cokenler = gercek[gercek["neden"] != "ayakta"]

birlesik = gercek_cokenler.merge(tahmin, on="istasyon_id", how="outer",
                                 suffixes=("_gercek", "_tahmin"))

bulunan = birlesik["neden_tahmin"].notna() & birlesik["neden_gercek"].notna()
yanlis_alarm = birlesik["neden_gercek"].isna()
dogru_neden = bulunan & (birlesik["neden_gercek"] == birlesik["neden_tahmin"])
gecikme = (birlesik.loc[bulunan, "susma_dakika_tahmin"]
           - birlesik.loc[bulunan, "susma_dakika_gercek"]).abs()

print(birlesik.to_string(index=False))
print()
print(f"Çöken istasyonlardan bulunan : {bulunan.sum()} / {len(gercek_cokenler)}")
print(f"Yanlış alarm                 : {yanlis_alarm.sum()}")
print(f"Nedeni doğru bilinen         : {dogru_neden.sum()} / {bulunan.sum()}")
print(f"Ortalama tespit farkı        : {gecikme.mean():.1f} dakika")