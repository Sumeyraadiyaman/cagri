"""
Onarıcı ajan (v2)

Görevi: Susan istasyonlara öncelik puanı verir, sınırlı kaynakları (seyyar baz istasyonu,
jeneratör) nedene uygun türde ve en yüksek puanlı istasyonlara dağıtır, bataryası bitecek
istasyonları tahmin eder ve her kararın gerekçesini yazar.
Girdi:  data/istasyonlar.csv, data/gozlemci_cikti.csv, data/koordinator_cikti.csv
Çıktı:  data/onarici_cikti.csv  (kaynak, hedef_istasyon_id, puan, gerekce)

Puan = nüfus x neden katsayısı x güven x sessiz bölge bonusu
Neden -> kaynak türü:
    hasar     -> seyyar baz istasyonu (istasyon kullanılamaz durumda)
    elektrik  -> jeneratör (istasyon sağlam, sadece güç yok)
    asiri_yuk -> kaynak gönderilmez, kapasite önceliklendirilir (önce acil arama ve SMS)

Sessiz bölge bonusu: Koordinatör'ün "tamamen_sessiz" dediği istasyonların (komşularından
hiç yaşam izi alınamayan) puanı 2 ile çarpılır. Koordinatör çıktısı yoksa bonus uygulanmaz.

Güveni 0.6'nın altındaki kararların gerekçesine "[KONTROL GEREKLİ]" eklenir (insan kontrolü).

Batarya tahmini (önleyici jeneratör):
    Henüz susmamış istasyonlar için tahmini kapanma dakikası = deprem dakikası + batarya_saat x 60.
    Varsayım: bölgede şebeke elektriği kesik (en kötü senaryo).
    Elektrik istasyonlarından artan jeneratörler, önleyici puanı en yüksek ayakta istasyonlara gider.
    Önleyici puan = nüfus / batarya_saat (bataryası yarı sürede biten istasyon iki kat acil).

Kaynak almayan istasyonlar (aşırı yük ve kaynak yetmeyenler) de dosyaya kaynak = "yok" ile
yazılır; gerekçede neden kaynak gitmediği açıklanır. Bu satırlar dosyanın en altındadır.

Kullanım:
    python ajanlar/onarici.py          # Gerçek veriyle (data/)
    python ajanlar/onarici.py --sahte  # Test verisiyle (data/sahte/)
"""
import os
import sys
import pandas as pd

KAYNAK_SAYISI = {"seyyar": 3, "jenerator": 5}
NEDEN_KATSAYISI = {"hasar": 1.0, "elektrik": 1.0, "asiri_yuk": 0.0}
KAYNAK_TURU = {"hasar": "seyyar", "elektrik": "jenerator"}   # asiri_yuk yok: kaynak gönderilmez
TUR_ACIKLAMASI = {
    "seyyar": "İstasyon hasarlı ve kullanılamaz durumda, seyyar baz istasyonu gerekiyor.",
    "jenerator": "İstasyon sağlam, sadece güç yok, jeneratör yeterli.",
}
TUR_ADI = {"seyyar": "seyyar baz istasyonu", "jenerator": "jeneratör"}
SESSIZ_BOLGE_BONUSU = 2.0   # Koordinatör "tamamen_sessiz" derse puan bu sayıyla çarpılır
GUVEN_ESIGI = 0.6           # Bunun altındaki kararlar insan kontrolüne işaretlenir
DEPREM_DAKIKA = 60
KAYNAK_YOK = "yok"
SUTUNLAR = ["kaynak", "hedef_istasyon_id", "puan", "gerekce"]
VERI_KLASORU = "data/sahte" if "--sahte" in sys.argv else "data"


def koordinator_oku():
    """Koordinatör çıktısını okur. Dosya yoksa boş tablo döndürür (bonus uygulanmaz)."""
    yol = f"{VERI_KLASORU}/koordinator_cikti.csv"
    if not os.path.exists(yol):
        print("Koordinatör çıktısı bulunamadı, sessiz bölge bonusu uygulanmıyor.")
        return pd.DataFrame(columns=["istasyon_id", "durum"])
    return pd.read_csv(yol)


def puanla(istasyonlar, gozlemci, koordinator):
    """Susan istasyonlara nüfus ve Koordinatör durumunu ekler, puan verir, büyükten küçüğe sıralar."""
    susanlar = gozlemci.merge(istasyonlar[["istasyon_id", "mahalle", "nufus"]], on="istasyon_id", how="left")
    susanlar = susanlar.merge(koordinator[["istasyon_id", "durum"]], on="istasyon_id", how="left")
    katsayi = susanlar["neden"].map(NEDEN_KATSAYISI)
    bonus = (susanlar["durum"] == "tamamen_sessiz").map({True: SESSIZ_BOLGE_BONUSU, False: 1.0})
    susanlar["puan"] = susanlar["nufus"] * katsayi * susanlar["guven"] * bonus
    return susanlar.sort_values("puan", ascending=False, kind="stable").reset_index(drop=True)


def guven_etiketi(metin, ist):
    """Gözlemci'nin güveni eşiğin altındaysa gerekçenin başına [KONTROL GEREKLİ] ekler."""
    if ist["guven"] < GUVEN_ESIGI:
        return "[KONTROL GEREKLİ] " + metin
    return metin


def gerekce_yaz(ist, tur, sira, toplam):
    """Bir kararın nedenini insanın okuyabileceği bir cümleyle yazar."""
    metin = (f"{ist['mahalle']} mahallesi, {ist['susma_dakika']}. dakikada sustu "
             f"(neden: {ist['neden']}, güven: {ist['guven']}). {TUR_ACIKLAMASI[tur]} "
             f"Etkilenen nüfus: {ist['nufus']}. Puan: {ist['puan']:.0f}, "
             f"bu kaynak türünde öncelik sırası {sira}/{toplam}.")
    if ist["durum"] == "tamamen_sessiz":
        metin += f" Koordinatör: tamamen sessiz bölge, yaşam izi yok, puan x{SESSIZ_BOLGE_BONUSU:g}."
    return metin


def kaynak_dagit(susanlar):
    """Her kaynak türünü, o türe ihtiyacı olan istasyonlar arasında puan sırasıyla dağıtır.
    Kaynak yetmeyen istasyonlar kaynak = "yok" satırıyla yazılır."""
    kararlar = []
    bekleyenler = []
    for neden, tur in KAYNAK_TURU.items():
        adaylar = susanlar[susanlar["neden"] == neden]   # puanla() zaten sıraladı
        for i in range(len(adaylar)):
            ist = adaylar.iloc[i]
            gerekce = gerekce_yaz(ist, tur, i + 1, len(adaylar))
            if i < KAYNAK_SAYISI[tur]:
                kaynak = f"{tur}_{i + 1}"
            else:
                kaynak = KAYNAK_YOK
                gerekce += (f" Kaynak yetmedi (toplam {TUR_ADI[tur]}: {KAYNAK_SAYISI[tur]}, "
                            f"hepsi öncelik sırasında önde olan istasyonlara verildi). Bu istasyon sırada bekliyor.")
                bekleyenler.append(ist["istasyon_id"])
            kararlar.append({
                "kaynak": kaynak,
                "hedef_istasyon_id": ist["istasyon_id"],
                "puan": round(ist["puan"], 1),
                "gerekce": guven_etiketi(gerekce, ist),
            })
    return kararlar, bekleyenler


def asiri_yuk_kararlari(susanlar):
    """Aşırı yükteki istasyonlar için kaynak = "yok" satırları üretir."""
    kararlar = []
    for _, ist in susanlar[susanlar["neden"] == "asiri_yuk"].iterrows():
        metin = (f"{ist['mahalle']} mahallesi, {ist['susma_dakika']}. dakikada sustu "
                 f"(neden: asiri_yuk, güven: {ist['guven']}). İstasyon sağlam ama aşırı yük altında. "
                 f"Kaynak gönderilmez, kalan kapasite önceliklendirilir (önce acil arama ve SMS). "
                 f"Etkilenen nüfus: {ist['nufus']}.")
        kararlar.append({
            "kaynak": KAYNAK_YOK,
            "hedef_istasyon_id": ist["istasyon_id"],
            "puan": round(ist["puan"], 1),
            "gerekce": guven_etiketi(metin, ist),
        })
    return kararlar


def batarya_tahmini(istasyonlar, gozlemci):
    """Henüz susmamış istasyonların bataryasının ne zaman biteceğini tahmin eder."""
    ayakta = istasyonlar[~istasyonlar["istasyon_id"].isin(gozlemci["istasyon_id"])].copy()
    ayakta["tahmini_kapanma"] = (DEPREM_DAKIKA + ayakta["batarya_saat"] * 60).round().astype(int)
    ayakta["puan"] = ayakta["nufus"] / ayakta["batarya_saat"]
    return ayakta.sort_values("puan", ascending=False, kind="stable").reset_index(drop=True)


def onleyici_gerekce(ist):
    """Önleyici jeneratör kararının gerekçesini yazar."""
    return (f"{ist['mahalle']} mahallesi, istasyon henüz ayakta. Batarya {ist['batarya_saat']} saat; "
            f"şebeke elektriği gelmezse tahminen {ist['tahmini_kapanma']}. dakikada kapanacak. "
            f"Önleyici jeneratör. Risk altındaki nüfus: {ist['nufus']}. "
            f"Puan (nüfus / batarya saati): {ist['puan']:.0f}.")


def onleyici_dagit(ayakta, kullanilan):
    """Elektrik istasyonlarından artan jeneratörleri bataryası en acil ayakta istasyonlara gönderir."""
    bos = KAYNAK_SAYISI["jenerator"] - kullanilan
    kararlar = []
    for i in range(min(bos, len(ayakta))):
        ist = ayakta.iloc[i]
        kararlar.append({
            "kaynak": f"jenerator_{kullanilan + i + 1}",
            "hedef_istasyon_id": ist["istasyon_id"],
            "puan": round(ist["puan"], 1),
            "gerekce": onleyici_gerekce(ist),
        })
    return kararlar


if __name__ == "__main__":
    print("Veri klasörü:", VERI_KLASORU)
    istasyonlar = pd.read_csv(f"{VERI_KLASORU}/istasyonlar.csv")
    gozlemci = pd.read_csv(f"{VERI_KLASORU}/gozlemci_cikti.csv")
    koordinator = koordinator_oku()

    susanlar = puanla(istasyonlar, gozlemci, koordinator)
    kararlar, bekleyenler = kaynak_dagit(susanlar)

    kullanilan = sum(k["kaynak"].startswith("jenerator") for k in kararlar)
    ayakta = batarya_tahmini(istasyonlar, gozlemci)
    kararlar += onleyici_dagit(ayakta, kullanilan)
    kararlar += asiri_yuk_kararlari(susanlar)

    cikti = pd.DataFrame(kararlar, columns=SUTUNLAR)
    cikti["_yok"] = cikti["kaynak"] == KAYNAK_YOK   # "yok" satırları en alta
    cikti = (cikti.sort_values(["_yok", "puan"], ascending=[True, False], kind="stable")
                  .drop(columns="_yok").reset_index(drop=True))
    cikti.to_csv(f"{VERI_KLASORU}/onarici_cikti.csv", index=False)

    dagitilan = (cikti["kaynak"] != KAYNAK_YOK).sum()
    toplam_kaynak = sum(KAYNAK_SAYISI.values())
    print(f"Susan istasyon: {len(susanlar)}, dağıtılan kaynak: {dagitilan} / {toplam_kaynak}")
    print(cikti[["kaynak", "hedef_istasyon_id", "puan"]].to_string(index=False))
    if bekleyenler:
        print("Kaynak yetmediği için bekleyen:", ", ".join(bekleyenler))
    asiri_yuk = susanlar.loc[susanlar["neden"] == "asiri_yuk", "istasyon_id"]
    if len(asiri_yuk) > 0:
        print("Aşırı yük (kaynak gönderilmez, kapasite önceliklendirilir):", ", ".join(asiri_yuk))
    sessiz = susanlar.loc[susanlar["durum"] == "tamamen_sessiz", "istasyon_id"]
    if len(sessiz) > 0:
        print(f"Tamamen sessiz bölge (puan x{SESSIZ_BOLGE_BONUSU:g}):", ", ".join(sessiz))

    print("\nBataryası en erken bitecek ayakta istasyonlar (şebeke elektriği gelmezse):")
    erken = ayakta.sort_values("tahmini_kapanma", kind="stable").head(3)
    print(erken[["istasyon_id", "mahalle", "batarya_saat", "tahmini_kapanma"]].to_string(index=False))