"""
Gözlemci ajanın modelini eğitir ve test eder.

1) Farklı seed'lerle çok sayıda "çeşitli" deprem senaryosu üretir
   (imzaların şekli, gürültü ve çöken istasyon sayısı her senaryoda farklı).
2) Senaryoların bir kısmıyla modeli eğitir, modelin HİÇ GÖRMEDİĞİ diğer senaryolarla test eder.
3) Modeli modeller/gozlemci_model.joblib olarak kaydeder.

Demo senaryosu (seed 7) eğitimde KULLANILMAZ.
"""
import os
import sys

import joblib
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import classification_report

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from ajanlar.gozlemci import OZELLIKLER, MODEL_YOLU, kural_ile_neden, susmalari_bul  # noqa: E402
from betikler.trafik_uret import senaryo_uret  # noqa: E402

EGITIM_SEEDLERI = range(100, 180)   # 80 senaryo
TEST_SEEDLERI = range(500, 520)     # 20 senaryo (eğitimde hiç görülmedi)


def veri_seti(seedler, istasyonlar):
    """Her senaryoda Gözlemci'nin bulduğu susmaları gerçek nedenle eşleştirir."""
    parcalar = []
    for seed in seedler:
        trafik, etiket = senaryo_uret(istasyonlar, seed, cesitli=True)
        bulunan = susmalari_bul(trafik).merge(etiket[["istasyon_id", "neden"]], on="istasyon_id")
        bulunan = bulunan[bulunan["neden"] != "ayakta"]   # Yanlış alarmlar eğitime girmez
        bulunan["seed"] = seed
        parcalar.append(bulunan)
    return pd.concat(parcalar, ignore_index=True)


if __name__ == "__main__":
    istasyonlar = pd.read_csv("data/istasyonlar.csv")

    print("Eğitim senaryoları üretiliyor...")
    egitim = veri_seti(EGITIM_SEEDLERI, istasyonlar)
    print("Test senaryoları üretiliyor...")
    test = veri_seti(TEST_SEEDLERI, istasyonlar)
    print(f"Eğitim örneği: {len(egitim)}, test örneği: {len(test)}")

    model = RandomForestClassifier(n_estimators=200, max_depth=6, random_state=42)
    model.fit(egitim[OZELLIKLER], egitim["neden"])

    tahmin = model.predict(test[OZELLIKLER])
    dogruluk = (tahmin == test["neden"]).mean()
    kural = test.apply(kural_ile_neden, axis=1)
    kural_dogruluk = (kural == test["neden"]).mean()
    print(f"\nGörülmemiş {len(TEST_SEEDLERI)} senaryoda neden tahmini doğruluğu:")
    print(f"  v1 basit kurallar : %{kural_dogruluk * 100:.1f}")
    print(f"  v2 model          : %{dogruluk * 100:.1f}\n")
    print(classification_report(test["neden"], tahmin, zero_division=0))

    onem = pd.Series(model.feature_importances_, index=OZELLIKLER).sort_values(ascending=False)
    print("Modelin en çok baktığı özellikler:")
    print(onem.round(3).to_string())

    os.makedirs("modeller", exist_ok=True)
    joblib.dump(model, MODEL_YOLU)
    print(f"\nModel kaydedildi: {MODEL_YOLU}")
