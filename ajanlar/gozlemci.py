"""
Gözlemci ajan (v2, makine öğrenmesi)

Görevi: Baz istasyonu trafiğini izler, susan istasyonları ve neden sustuklarını bulur.
Girdi:  data/trafik.csv  (+ eğitilmiş model: modeller/gozlemci_model.joblib)
Çıktı:  data/gozlemci_cikti.csv  (istasyon_id, susma_dakika, neden, guven)

Adım 1 (tespit): Trafik normalin %10'unun altına düşüp 5 dakika kalırsa istasyon "sustu".
Adım 2 (neden): Susmadan önceki trafiğin şeklinden özellikler çıkarılır, model nedeni tahmin eder.
                guven = modelin bu tahmine verdiği olasılık.
Model dosyası yoksa v1'deki basit kurallar kullanılır.

Not: Bu ajan senaryo_etiketleri.csv dosyasını OKUMAZ (o dosya sadece ölçüm için).
"""
import os
import pandas as pd

ESIK = 0.1           # Trafik normalin %10'unun altına düşerse "sustu" sayılır
KAC_DAKIKA = 5       # ...ve bu en az 5 dakika sürerse
NORMAL_DAKIKA = 30   # İlk 30 dakika "normal gün" kabul edilir (taban trafik buradan hesaplanır)
DEPREM_DAKIKA = 60
MODEL_YOLU = "modeller/gozlemci_model.joblib"
OZELLIKLER = ["once_max", "son3_ort", "son15_ort", "dusus_hizi", "sonra_ort", "deprem_sonrasi_dk"]


def susma_dakikasi_bul(oran):
    """Oranın ESIK altına düşüp KAC_DAKIKA boyunca orada kaldığı ilk dakikayı döndürür."""
    altinda = (oran < ESIK).astype(int)
    pencere = altinda.rolling(KAC_DAKIKA).sum()
    adaylar = pencere[pencere == KAC_DAKIKA].index
    if len(adaylar) == 0:
        return None
    return adaylar[0] - KAC_DAKIKA + 1   # Pencerenin başladığı dakika


def ozellik_cikar(oran, dk):
    """Susma anı etrafındaki trafik şeklini 6 sayıyla özetler (modelin girdisi)."""
    def ort(bas, son):
        parca = oran.loc[max(0, bas):son]
        return float(parca.mean()) if len(parca) else 0.0
    return {
        "once_max": float(oran.loc[max(0, dk - 30):dk - 1].max()),   # Susmadan önce patlama oldu mu?
        "son3_ort": ort(dk - 3, dk - 1),                              # Hemen önce normal miydi?
        "son15_ort": ort(dk - 15, dk - 1),
        "dusus_hizi": ort(dk - 20, dk - 16) - ort(dk - 5, dk - 1),    # Yavaş mı düştü, hızlı mı?
        "sonra_ort": ort(dk, dk + 9),                                 # Tamamen sıfır mı, biraz trafik var mı?
        "deprem_sonrasi_dk": dk - DEPREM_DAKIKA,                      # Depremden ne kadar sonra sustu?
    }


def kural_ile_neden(oz):
    """v1'in basit kuralları (model yoksa yedek olarak kullanılır)."""
    if oz["once_max"] > 3:
        return "asiri_yuk"
    if oz["son3_ort"] > 0.6:
        return "hasar"
    return "elektrik"


def susmalari_bul(trafik):
    """Her susan istasyon için (istasyon_id, susma_dakika, özellikler) listesi döndürür."""
    tablo = trafik.pivot(index="dakika", columns="istasyon_id", values="trafik")
    taban = tablo.loc[:NORMAL_DAKIKA - 1].median()
    bulunanlar = []
    for ist_id in tablo.columns:
        oran = tablo[ist_id] / taban[ist_id]
        dk = susma_dakikasi_bul(oran)
        if dk is not None:
            bulunanlar.append({"istasyon_id": ist_id, "susma_dakika": int(dk), **ozellik_cikar(oran, dk)})
    return pd.DataFrame(bulunanlar, columns=["istasyon_id", "susma_dakika"] + OZELLIKLER)


def gozlemle(trafik, model=None):
    bulunan = susmalari_bul(trafik)
    cikti = bulunan[["istasyon_id", "susma_dakika"]].copy()
    if len(bulunan) == 0:
        cikti["neden"], cikti["guven"] = [], []
        return cikti
    if model is not None:
        X = bulunan[OZELLIKLER]
        cikti["neden"] = model.predict(X)
        cikti["guven"] = model.predict_proba(X).max(axis=1).round(2)
    else:
        cikti["neden"] = [kural_ile_neden(r) for _, r in bulunan.iterrows()]
        cikti["guven"] = 0.5
    return cikti


if __name__ == "__main__":
    model = None
    if os.path.exists(MODEL_YOLU):
        import joblib
        model = joblib.load(MODEL_YOLU)
        print("Model yüklendi:", MODEL_YOLU)
    else:
        print("Model bulunamadı, basit kurallar kullanılıyor.")

    trafik = pd.read_csv("data/trafik.csv")
    cikti = gozlemle(trafik, model)
    cikti.to_csv("data/gozlemci_cikti.csv", index=False)
    print(f"Susan istasyon sayısı: {len(cikti)}")
    print(cikti.to_string(index=False))
