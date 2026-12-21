"""
ÇAĞRI – Tüm sistemi tek komutla çalıştırır.

Kullanım:
    python calistir.py              # Eksik olanları üretir, ajanları sırayla çalıştırır
    python calistir.py --sifirdan   # Veriyi ve modeli baştan üretir

Akış:
    veri (istasyonlar, trafik) -> model -> Gözlemci -> Koordinatör -> Onarıcı -> ölçüm
Henüz yazılmamış bir ajan varsa atlanır, akış devam eder.
"""
import os
import subprocess
import sys
import time

SIFIRDAN = "--sifirdan" in sys.argv

ADIMLAR = [
    # (başlık, çalıştırılacak dosya, bu dosya varsa adım atlanır)
    ("İstasyonlar üretiliyor", "betikler/istasyon_uret.py", "data/istasyonlar.csv"),
    ("Trafik senaryosu üretiliyor", "betikler/trafik_uret.py", "data/trafik.csv"),
    ("Gözlemci modeli eğitiliyor", "betikler/model_egit.py", "modeller/gozlemci_model.joblib"),
    ("Gözlemci ajan", "ajanlar/gozlemci.py", None),
    ("Koordinatör ajan", "ajanlar/koordinator.py", None),   # Önce sessiz bölgeleri bulur...
    ("Onarıcı ajan", "ajanlar/onarici.py", None),           # ...Onarıcı bu bilgiyi kullanır
    ("Gözlemci ölçümü", "betikler/gozlemci_kontrol.py", None),
    ("Onarıcı ölçümü", "betikler/onarici_kontrol.py", None),
]


def calistir(baslik, dosya, varsa_atla):
    print(f"\n{'=' * 60}\n> {baslik}  ({dosya})\n{'=' * 60}")
    if not os.path.exists(dosya):
        print("  -- Henüz hazır değil, atlanıyor.")
        return "atlandi"
    if varsa_atla and os.path.exists(varsa_atla) and not SIFIRDAN:
        print(f"  OK {varsa_atla} zaten var, atlanıyor. (Baştan üretmek için: --sifirdan)")
        return "hazir"
    bas = time.time()
    sonuc = subprocess.run([sys.executable, dosya])
    if sonuc.returncode != 0:
        print(f"\n  HATA: {dosya} hata verdi. Akış durduruldu.")
        sys.exit(1)
    print(f"  OK Bitti ({time.time() - bas:.1f} sn)")
    return "calisti"


if __name__ == "__main__":
    # Hangi klasörden çağrılırsa çağrılsın, proje klasöründe çalış
    os.chdir(os.path.dirname(os.path.abspath(__file__)))
    durumlar = [(b, calistir(b, d, v)) for b, d, v in ADIMLAR]

    print(f"\n{'=' * 60}\nÖZET\n{'=' * 60}")
    isaret = {"calisti": "OK çalıştı", "hazir": "OK hazırdı", "atlandi": "-- henüz yok"}
    for baslik, durum in durumlar:
        print(f"  {isaret[durum]:<12} {baslik}")
