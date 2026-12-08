import datetime
import os
import time
import pandas as pd
import requests

BASE_URL = "https://openapi.izmir.bel.tr/api/ibb/halfiyatlari/sebzemeyve"
HEDEF_KAYIT = 1000
GERIYE_GUN = 180
CIKT_YOLU = os.path.join("veri_madenciligi", "data", "hal_fiyatlari_1000.csv")


def temiz_metin(val):
  if not isinstance(val, str):
    return val
  return " ".join(val.strip().split())


def veri_cek(gun_sayisi):
  bugun = datetime.date.today()
  kayitlar = []

  for gun in range(gun_sayisi):
    tarih_str = (bugun - datetime.timedelta(days=gun)).strftime("%Y-%m-%d")
    url = f"{BASE_URL}/{tarih_str}"

    try:
      resp = requests.get(url, timeout=20)
      if resp.status_code == 200:
        veri = resp.json()
        liste = veri.get("HalFiyatListesi") or []
        bulten_tarihi = veri.get("BultenTarihi") or tarih_str

        for item in liste:
          satir = dict(item)
          satir["BultenTarihi"] = bulten_tarihi
          satir["MalAdi"] = temiz_metin(satir.get("MalAdi"))
          satir["Birim"] = temiz_metin(satir.get("Birim"))
          kayitlar.append(satir)
    except Exception as e:
      print(f"[{tarih_str}] Hata: {e}")

    time.sleep(0.15)

  return pd.DataFrame(kayitlar)


def main():
  print("Veriler çekiliyor, lütfen bekle...")
  df = veri_cek(GERIYE_GUN)
  if df.empty:
    print("Hiç kayıt toplanamadı.")
    return

  df["tarih_dt"] = pd.to_datetime(df["BultenTarihi"], errors="coerce")
  df["OrtalamaUcret"] = pd.to_numeric(df["OrtalamaUcret"], errors="coerce")
  df = df.dropna(subset=["tarih_dt", "OrtalamaUcret", "MalAdi", "Birim"])

  # Tek birimde (genelde KG) kal ki fiyatlar birbirine karışmasın
  ana_birim = df["Birim"].mode()[0]
  df = df[df["Birim"] == ana_birim].copy()

  # Bültende en sık yer alan 9 ürünü seç
  secili_urunler = df["MalAdi"].value_counts().head(9).index.tolist()
  df = df[df["MalAdi"].isin(secili_urunler)].copy()

  # En güncel kayıtlardan başlayıp 1.000 satır al, sonra tarihe göre sırala
  df = df.sort_values(
      by=["tarih_dt", "MalAdi"], ascending=[False, True]
  ).head(HEDEF_KAYIT)
  df = df.sort_values(by=["tarih_dt", "MalAdi"], ascending=[True, True]).copy()

  cikacak_sutunlar = [
      c for c in ["Gorsel", "tarih", "tarih_dt"] if c in df.columns
  ]
  df_temiz = df.drop(columns=cikacak_sutunlar)

  os.makedirs(os.path.dirname(CIKT_YOLU), exist_ok=True)
  df_temiz.to_csv(CIKT_YOLU, index=False, encoding="utf-8-sig")

  print(f"Tamamlandı -> {CIKT_YOLU}")
  print(f"Toplam satır: {len(df_temiz)} | Birim: {ana_birim}")
  print(df_temiz["MalAdi"].value_counts().to_string())


if __name__ == "__main__":
  main()