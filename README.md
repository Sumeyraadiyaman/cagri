# ÇAĞRI

Afet anında kendini onaran ağ ve çoklu ajan sistemi.
Turkcell Yarının Teknoloji Liderleri 2027 – Yapay Zekâ, Veri Bilimi ve Akıllı Sistemler.

Senaryo: Elazığ, 2020 Sivrice depremi.

## Ekip ve görevler
- **Sümeyra:** Veri, Gözlemci ajan, Onarıcı ajan
- **Hatice:** Koordinatör ajan (yaşam izi + LLM raporu), Streamlit arayüzü, araştırma, form metni

## Klasör yapısı
- `data/` – CSV dosyaları
- `betikler/` – Veri üreten betikler
- `ajanlar/` – Gözlemci, Onarıcı, Koordinatör ajanları
- `arayuz/` – Streamlit ekranı
- `docs/` – Form metinleri ve notlar

## Veri sözleşmesi
Sütun adları değiştirilmez. Değişiklik gerekirse önce ekip olarak konuşulur.

### data/istasyonlar.csv
| Sütun | Açıklama |
|---|---|
| istasyon_id | İstasyonun benzersiz kimliği |
| lat | Enlem |
| lon | Boylam |
| mahalle | Bulunduğu mahalle |
| nufus | Kapsadığı tahmini nüfus |
| batarya_saat | Elektrik kesilince bataryanın dayanma süresi (saat) |

### data/trafik.csv
| Sütun | Açıklama |
|---|---|
| dakika | Senaryonun başından itibaren geçen dakika |
| istasyon_id | İstasyon kimliği |
| trafik | O dakikadaki trafik miktarı |

### data/gozlemci_cikti.csv
| Sütun | Açıklama |
|---|---|
| istasyon_id | Susan istasyon |
| susma_dakika | Susmanın tespit edildiği dakika |
| neden | hasar / elektrik / asiri_yuk |
| guven | Tahminin güven skoru (0–1) |

### data/onarici_cikti.csv
| Sütun | Açıklama |
|---|---|
| kaynak | Gönderilen kaynak (seyyar_1, jenerator_2 ...) |
| hedef_istasyon_id | Kaynağın gönderildiği istasyon |
| puan | Kararın öncelik puanı |
| gerekce | Kararın nedeni (açıklanabilirlik için) |

## Çalışma kuralları
- Her hafta ikimiz de en az bir commit atarız.
- Commit mesajları Türkçe ve açıklayıcı olur.
- Repo private kalır (patent hedefi).
