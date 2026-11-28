import base64
from datetime import datetime, timedelta, timezone
import os
import re
import time
import xml.etree.ElementTree as ET
import requests

BOT_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
GATEWAY_URL = os.environ["GATEWAY_URL"]
GATEWAY_API_KEY = os.environ["GATEWAY_API_KEY"]
GATEWAY_MODEL = (
    os.environ.get("GATEWAY_MODEL") or "gpt-6.1-sol"
).strip() or "gpt-6.1-sol"

OILPRICE_API_KEY = (os.environ.get("OILPRICE_API_KEY") or "").strip()
NEWS_US_FEED_URL = (os.environ.get("NEWS_US_FEED_URL") or "").strip()

MAX_RUNTIME_MINUTES = int(os.environ.get("MAX_RUNTIME_MINUTES", "350"))
POLL_INTERVAL_SECONDS = int(os.environ.get("POLL_INTERVAL_SECONDS", "10"))
BATCH_WAIT_SECONDS = int(os.environ.get("BATCH_WAIT_SECONDS", "12"))
MAX_PHOTOS_PER_BATCH = int(os.environ.get("MAX_PHOTOS_PER_BATCH", "3"))

DEFAULT_NEWS_US_URL = (
    "https://nfs.faireconomy.media/ff_calendar_thisweek.json"
)
WIB_TZ = timezone(timedelta(hours=7))

ISTILAH_EN_ID = {
    "Non-Farm Employment Change": "Perubahan Pekerjaan Non-Pertanian (NFP)",
    "Unemployment Rate": "Tingkat Pengangguran",
    "CPI m/m": "Inflasi CPI Bulanan (m/m)",
    "CPI y/y": "Inflasi CPI Tahunan (y/y)",
    "Core CPI m/m": "Inflasi Inti CPI Bulanan",
    "Core PCE Price Index m/m": "Indeks Harga PCE Inti Bulanan",
    "Prelim GDP q/q": "PDB Awal Kuartalan (q/q)",
    "Advance GDP q/q": "PDB Lanjutan Kuartalan (q/q)",
    "FOMC Statement": "Pernyataan Suku Bunga The Fed (FOMC)",
    "Federal Funds Rate": "Keputusan Suku Bunga Acuan The Fed",
    "Fed Chair Powell Speaks": "Pidato Ketua The Fed (Powell)",
    "Initial Jobless Claims": "Klaim Tunjangan Pengangguran Awal",
    "Retail Sales m/m": "Penjualan Ritel Bulanan",
    "ISM Manufacturing PMI": "Indeks Manufaktur ISM",
    "ISM Services PMI": "Indeks Jasa ISM",
    "High": "Tinggi",
    "Medium": "Sedang",
    "Low": "Rendah",
}

TG_API = f"https://api.telegram.org/bot{BOT_TOKEN}"
TG_FILE_API = f"https://api.telegram.org/file/bot{BOT_TOKEN}"
OFFSET_FILE = "last_update_id.txt"

FOOTER_TEKS = (
    "*Bot Analysis By : Mas Asrin*\n"
    "_Supported By : Nur Susanti™_"
)

user_market = {}
user_photo_queue = {}


def menu_utama_kb():
  return {
      "inline_keyboard": [
          [
              {"text": "🥇 XAUUSD", "callback_data": "market_XAUUSD"},
              {"text": "₿ BTCUSD", "callback_data": "market_BTCUSD"},
          ],
          [
              {"text": "💵 DXY", "callback_data": "info_DXY"},
              {"text": "🛢️ USOIL", "callback_data": "info_USOIL"},
          ],
          [{"text": "📰 Berita Ekonomi US", "callback_data": "info_NEWS_US"}],
      ]
  }


def tunggu_foto_kb(pair):
  return {
      "inline_keyboard": [
          [
              {"text": "⬅️ Ganti Pair", "callback_data": "menu_utama"},
              {"text": f"📸 {pair}", "callback_data": f"market_{pair}"},
          ],
          [
              {"text": "💵 DXY", "callback_data": "info_DXY"},
              {"text": "🛢️ USOIL", "callback_data": "info_USOIL"},
              {"text": "📰 Berita US", "callback_data": "info_NEWS_US"},
          ],
      ]
  }


def antrean_foto_kb(pair, jumlah):
  return {
      "inline_keyboard": [
          [
              {
                  "text": f"✅ Analisa Sekarang ({jumlah} Foto)",
                  "callback_data": "analisa_sekarang",
              }
          ],
          [
              {"text": "🗑️ Reset Foto", "callback_data": "reset_foto"},
              {"text": "🔄 Ganti Pair", "callback_data": "menu_utama"},
          ],
      ]
  }


def hasil_kb(pair):
  return {
      "inline_keyboard": [
          [
              {
                  "text": f"📸 Analisa {pair} Lagi",
                  "callback_data": f"market_{pair}",
              },
              {"text": "🔄 Ganti Pair", "callback_data": "menu_utama"},
          ],
          [
              {"text": "💵 DXY", "callback_data": "info_DXY"},
              {"text": "🛢️ USOIL", "callback_data": "info_USOIL"},
              {"text": "📰 Berita US", "callback_data": "info_NEWS_US"},
          ],
      ]
  }


def load_offset():
  if os.path.exists(OFFSET_FILE):
    with open(OFFSET_FILE, "r", encoding="utf-8") as f:
      raw = f.read().strip()
      if raw.isdigit():
        return int(raw)
  return 0


def save_offset(offset):
  with open(OFFSET_FILE, "w", encoding="utf-8") as f:
    f.write(str(offset))


def tempel_footer(teks):
  teks = (teks or "").strip()
  garis = "⚡━━━━━━━━━━━━━━━━━━━━━━⚡"
  if not teks.endswith(garis):
    teks = f"{teks}\n\n{garis}"
  if not teks.endswith(FOOTER_TEKS):
    teks = f"{teks}\n\n{FOOTER_TEKS}"
  return teks


def bersihkan_teks_akhir_vision(teks):
  teks = (teks or "").strip()
  teks = re.sub(
      r"(?:\n\s*Chart TF #\d+\s*:[^\n]*)+(?:\s*⚡━+⚡)?\s*$",
      "",
      teks,
      flags=re.IGNORECASE,
  ).strip()
  return tempel_footer(teks)


def analisa_vision_multi(img_bytes_list, pair):
  jumlah_tf = len(img_bytes_list)
  prompt = (
      f"Analisa chart {pair} pada {jumlah_tf} gambar multi-timeframe ini"
      " menggunakan SMC / SND / SNR / FVG / BOS. Identifikasi timeframe tiap"
      " gambar, selaraskan arah struktur dari TF besar ke TF kecil, baca"
      " level harga langsung dari chart secara alami sesuai presisi pair"
      f" {pair}, lalu tulis hasil yang rapi, ringkas, dan jelas PERSIS"
      " dengan format berikut. WAJIB berikan sinyal pasti berupa 🔴 SELL"
      " atau 🟢 BUY (DILARANG keras mengeluarkan WAIT; tentukan arah"
      " BUY atau SELL yang paling dominan dan logis dari struktur chart),"
      " sertakan Area Entry, SL, TP 1, TP 2, TP 3 yang tegas, isi"
      " Propabilitas dengan estimasi keakuratan pembacaan chart dalam"
      " persen, JANGAN meniru kalimat contoh statis pada Catatan Entry,"
      " dan JANGAN menulis daftar 'Chart TF #1: ...' di akhir pesan:\n"
      "⚡━━━━━━━━━━━━━━━━━━━━━━⚡\n"
      f"     📈 *{pair}* — *MULTI-TF ({jumlah_tf} CHART) ANALYSIS*\n"
      "⚡━━━━━━━━━━━━━━━━━━━━━━⚡\n\n"
      "🛜 *SINYAL* : 🔴 SELL\n"
      "🕒 *Timeframe* : [daftar TF terdeteksi, misal H1 & M15 & M5]\n"
      "🎯 *Area Entry* : [range atau level dari chart]\n"
      "🛑 *SL* : [range atau level dari chart]\n"
      "🏆 *TP 1* : [level dari chart]\n"
      "🏆 *TP 2* : [level dari chart]\n"
      "🏆 *TP 3* : [level dari chart]\n\n"
      "🔰 *Propabilitas* : [angka]%\n"
      "📌 *Reason Entry* :\n"
      "[1-2 kalimat singkat konfluensi struktur/level lintas TF yang"
      " terlihat di chart]\n\n"
      "⚠️ *Catatan Entry* :\n"
      "[1 kalimat analisa kondisi eksekusi spesifik dari multi-TF ini:"
      " konfirmasi TF kecil atau reaksi area supply/demand sesuai kondisi"
      " gambar]\n\n"
      "⚡━━━━━━━━━━━━━━━━━━━━━━⚡"
  )

  content = [{"type": "text", "text": prompt}]
  for idx, img_bytes in enumerate(img_bytes_list, start=1):
    b64_img = base64.b64encode(img_bytes).decode("utf-8")
    content.append({"type": "text", "text": f"Chart TF #{idx}:"})
    content.append({
        "type": "image_url",
        "image_url": {"url": f"data:image/jpeg;base64,{b64_img}"},
    })

  headers = {
      "Content-Type": "application/json",
      "Authorization": f"Bearer {GATEWAY_API_KEY}",
  }
  payload = {
      "model": GATEWAY_MODEL,
      "messages": [{"role": "user", "content": content}],
  }

  res = requests.post(GATEWAY_URL, headers=headers, json=payload, timeout=90)
  res.raise_for_status()
  data = res.json()

  choices = data.get("choices") or []
  if choices:
    msg = choices[0].get("message") or {}
    teks = msg.get("content")
    if isinstance(teks, str) and teks.strip():
      return bersihkan_teks_akhir_vision(teks)
    if isinstance(teks, list):
      gabung = "".join(
          part.get("text", "")
          for part in teks
          if isinstance(part, dict) and part.get("type") == "text"
      ).strip()
      if gabung:
        return bersihkan_teks_akhir_vision(gabung)

  return tempel_footer("Gagal membaca hasil analisa multi-TF dari model GPT.")


def _to_float_aman(val):
  if val is None:
    return None
  try:
    cleaned = str(val).replace("%", "").replace(",", "").strip()
    if not cleaned:
      return None
    return float(cleaned)
  except (TypeError, ValueError):
    return None


def _ambil_referensi_wti_yahoo():
  headers = {
      "User-Agent": (
          "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
          " (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
      ),
      "Accept": "application/json",
  }
  endpoints = [
      "https://query1.finance.yahoo.com/v8/finance/chart/CL=F?interval=1d&range=5d",
      "https://query2.finance.yahoo.com/v8/finance/chart/CL=F?interval=1d&range=5d",
  ]
  for url in endpoints:
    try:
      res = requests.get(url, headers=headers, timeout=15)
      res.raise_for_status()
      payload = res.json()
      result_list = payload.get("chart", {}).get("result") or []
      if not result_list:
        continue
      meta = result_list[0].get("meta") or {}
      prev_f = _to_float_aman(
          meta.get("chartPreviousClose") or meta.get("previousClose")
      )
      quotes = (
          result_list[0].get("indicators", {}).get("quote", [{}])[0].get("close")
          or []
      )
      valid_closes = [float(c) for c in quotes if c is not None]
      if prev_f is None and len(valid_closes) >= 2:
        prev_f = valid_closes[-2]
      last_yahoo = _to_float_aman(meta.get("regularMarketPrice")) or (
          valid_closes[-1] if valid_closes else None
      )
      return prev_f, last_yahoo
    except Exception:
      continue
  return None, None


def dampak_dxy_ke_pairs(perubahan_float, persen_float):
  abs_pct = abs(persen_float) if persen_float is not None else 0.0
  arah = 0
  if perubahan_float is not None:
    if perubahan_float > 0:
      arah = 1
    elif perubahan_float < 0:
      arah = -1
  elif persen_float is not None:
    if persen_float > 0:
      arah = 1
    elif persen_float < 0:
      arah = -1

  if arah == 0 or abs_pct < 0.15:
    return (
        "Pergerakan DXY tergolong datar/tipis; tekanan makro ke XAUUSD dan"
        " BTCUSD relatif netral, utamakan struktur chart masing-masing pair."
    )

  if arah > 0 and abs_pct >= 0.50:
    return (
        "DXY menguat cukup kuat; XAUUSD berpotensi mendapat tekanan turun dan"
        " BTCUSD rawan tertahan atau terkoreksi bila likuiditas USD mengetat."
    )
  if arah > 0:
    return (
        "DXY menguat moderat; XAUUSD cenderung menghadapi hambatan naik dan"
        " BTCUSD perlu waspada pada area supply/resistance terdekat."
    )
  if arah < 0 and abs_pct >= 0.50:
    return (
        "DXY melemah cukup kuat; XAUUSD berpeluang mendapat dorongan naik dan"
        " BTCUSD sering diuntungkan oleh melemahnya dolar AS."
    )
  return (
      "DXY melemah moderat; XAUUSD berpeluang bertahan/memantul naik dan"
      " BTCUSD mendapat ruang gerak positif selama struktur tetap terjaga."
  )


def dampak_usoil_ke_pairs(perubahan_float, persen_float):
  abs_pct = abs(persen_float) if persen_float is not None else 0.0
  arah = 0
  if perubahan_float is not None:
    if perubahan_float > 0:
      arah = 1
    elif perubahan_float < 0:
      arah = -1
  elif persen_float is not None:
    if persen_float > 0:
      arah = 1
    elif persen_float < 0:
      arah = -1

  if arah == 0 or abs_pct < 0.40:
    return (
        "Pergerakan WTI (USOIL) tergolong tenang; efek ke XAUUSD dan BTCUSD"
        " belum dominan, ikuti konfirmasi SNR/SND/BOS di chart utama."
    )

  if arah > 0 and abs_pct >= 1.50:
    return (
        "USOIL melonjak tajam; potensi kekhawatiran inflasi energi bisa"
        " memicu volatilitas tinggi pada XAUUSD dan pergerakan berhati-hati di"
        " BTCUSD."
    )
  if arah > 0:
    return (
        "USOIL naik moderat; perhatikan sentimen inflasi dan selera risiko"
        " pasar sebelum mengambil posisi agresif di XAUUSD maupun BTCUSD."
    )
  if arah < 0 and abs_pct >= 1.50:
    return (
        "USOIL turun cukup dalam; tekanan inflasi dari sisi energi cenderung"
        " mereda dan volatilitas makro dapat memicu ayunan pada XAUUSD serta"
        " BTCUSD."
    )
  return (
      "USOIL melemah moderat; dampak langsung ke XAUUSD dan BTCUSD bersifat"
      " terbatas, tetap pantau reaksi harga di level kunci."
  )


def ambil_info_dxy():
  headers = {
      "User-Agent": (
          "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
          " (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
      ),
      "Accept": "application/json",
  }
  endpoints = [
      "https://query1.finance.yahoo.com/v8/finance/chart/DX-Y.NYB?interval=1d&range=5d",
      "https://query2.finance.yahoo.com/v8/finance/chart/DX-Y.NYB?interval=1d&range=5d",
  ]

  last_err = None
  for url in endpoints:
    try:
      res = requests.get(url, headers=headers, timeout=20)
      res.raise_for_status()
      payload = res.json()
      result_list = payload.get("chart", {}).get("result") or []
      if not result_list:
        last_err = "Data DXY kosong dari server."
        continue

      meta = result_list[0].get("meta") or {}
      harga_f = _to_float_aman(meta.get("regularMarketPrice"))
      prev_f = _to_float_aman(
          meta.get("chartPreviousClose") or meta.get("previousClose")
      )

      if prev_f is None:
        quotes = (
            result_list[0].get("indicators", {}).get("quote", [{}])[0].get("close")
            or []
        )
        valid_closes = [c for c in quotes if c is not None]
        if len(valid_closes) >= 2:
          if harga_f is None:
            harga_f = float(valid_closes[-1])
          prev_f = float(valid_closes[-2])

      if harga_f is None:
        last_err = "Harga DXY tidak ditemukan di respons."
        continue

      ubah_f = None
      persen_f = None
      if prev_f is not None and prev_f != 0:
        ubah_f = round(harga_f - prev_f, 3)
        persen_f = round((ubah_f / prev_f) * 100.0, 2)

      arah = "➖"
      if ubah_f is not None:
        if ubah_f > 0:
          arah = "🟢"
        elif ubah_f < 0:
          arah = "🔴"

      ts = meta.get("regularMarketTime")
      if isinstance(ts, (int, float)):
        waktu_tampil = datetime.fromtimestamp(ts, tz=WIB_TZ).strftime(
            "%Y-%m-%d %H:%M WIB"
        )
      else:
        waktu_tampil = datetime.now(WIB_TZ).strftime("%Y-%m-%d %H:%M WIB")

      ubah_tampil = f"{ubah_f:+.3f}" if ubah_f is not None else "-"
      persen_tampil = f"{persen_f:+.2f}%" if persen_f is not None else "-"
      dampak = dampak_dxy_ke_pairs(ubah_f, persen_f)

      return tempel_footer(
          "⚡━━━━━━━━━━━━━━━━━━━━━━⚡\n"
          "     💵 *INFO MARKET — DXY*\n"
          "⚡━━━━━━━━━━━━━━━━━━━━━━⚡\n\n"
          f"{arah} *Simbol* : US Dollar Index (`DXY`)\n"
          f"💰 *Harga* : {harga_f:.2f}\n"
          f"📊 *Perubahan* : {ubah_tampil} ({persen_tampil})\n"
          f"🕒 *Update* : {waktu_tampil}\n\n"
          "📌 *Dampak ke XAUUSD & BTCUSD* :\n"
          f"• {dampak}\n\n"
          "⚡━━━━━━━━━━━━━━━━━━━━━━⚡"
      )
    except Exception as e:
      last_err = e

  return tempel_footer(
      "⚡━━━━━━━━━━━━━━━━━━━━━━⚡\n"
      "     💵 *INFO MARKET — DXY*\n"
      "⚡━━━━━━━━━━━━━━━━━━━━━━⚡\n\n"
      f"⚠️ Gagal mengambil data DXY: {last_err}\n\n"
      "⚡━━━━━━━━━━━━━━━━━━━━━━⚡"
  )


def ambil_info_usoil_oilprice():
  if not OILPRICE_API_KEY:
    return tempel_footer(
        "⚡━━━━━━━━━━━━━━━━━━━━━━⚡\n"
        "     🛢️ *INFO MARKET — USOIL*\n"
        "⚡━━━━━━━━━━━━━━━━━━━━━━⚡\n\n"
        "ℹ️ `OILPRICE_API_KEY` belum diatur di environment/secrets.\n\n"
        "⚡━━━━━━━━━━━━━━━━━━━━━━⚡"
    )

  try:
    res = requests.get(
        "https://api.oilpriceapi.com/v1/prices/latest",
        params={"by_code": "WTI_USD"},
        headers={
            "Authorization": f"Token {OILPRICE_API_KEY}",
            "Content-Type": "application/json",
        },
        timeout=20,
    )
    res.raise_for_status()
    payload = res.json()

    if isinstance(payload, dict) and str(payload.get("status", "")).lower() == "error":
      msg = payload.get("message") or "Gagal ambil data WTI_USD dari OilPriceAPI."
      return tempel_footer(
          "⚡━━━━━━━━━━━━━━━━━━━━━━⚡\n"
          "     🛢️ *INFO MARKET — USOIL*\n"
          "⚡━━━━━━━━━━━━━━━━━━━━━━⚡\n\n"
          f"⚠️ {msg}\n\n"
          "⚡━━━━━━━━━━━━━━━━━━━━━━⚡"
      )

    data_obj = payload.get("data") if isinstance(payload, dict) else {}
    if not isinstance(data_obj, dict):
      data_obj = {}

    nama = data_obj.get("name") or "WTI Crude Oil"
    kode = data_obj.get("code") or "WTI_USD"
    harga_raw = data_obj.get("price")
    ubah_raw = data_obj.get("change_24h") or data_obj.get("change")
    persen_raw = (
        data_obj.get("change_24h_percent")
        or data_obj.get("percent_change")
        or data_obj.get("change_percent")
    )
    waktu_raw = (
        data_obj.get("created_at")
        or data_obj.get("updated_at")
        or data_obj.get("timestamp")
    )

    harga_f = _to_float_aman(harga_raw)
    ubah_f = _to_float_aman(ubah_raw)
    persen_f = _to_float_aman(persen_raw)

    if (ubah_f is None or persen_f is None) and harga_f is not None:
      prev_ref, _ = _ambil_referensi_wti_yahoo()
      if prev_ref is not None and prev_ref != 0:
        if ubah_f is None:
          ubah_f = round(harga_f - prev_ref, 2)
        if persen_f is None:
          persen_f = round(((harga_f - prev_ref) / prev_ref) * 100.0, 2)

    if persen_f is None and ubah_f is not None and harga_f is not None:
      dasar = harga_f - ubah_f
      if dasar != 0:
        persen_f = round((ubah_f / dasar) * 100.0, 2)

    arah = "➖"
    if ubah_f is not None:
      if ubah_f > 0:
        arah = "🟢"
      elif ubah_f < 0:
        arah = "🔴"
    elif persen_f is not None:
      if persen_f > 0:
        arah = "🟢"
      elif persen_f < 0:
        arah = "🔴"

    harga_tampil = (
        f"{harga_f:.2f}"
        if harga_f is not None
        else (str(harga_raw) if harga_raw is not None else "-")
    )
    ubah_tampil = (
        f"{ubah_f:+.2f}"
        if ubah_f is not None
        else (str(ubah_raw) if ubah_raw is not None else "-")
    )
    persen_tampil = (
        f"{persen_f:+.2f}%"
        if persen_f is not None
        else (str(persen_raw) if persen_raw is not None else "-")
    )

    dt_wib = parse_ke_wib_datetime(str(waktu_raw)) if waktu_raw else None
    waktu_tampil = (
        dt_wib.strftime("%Y-%m-%d %H:%M WIB")
        if dt_wib
        else (
            str(waktu_raw)
            if waktu_raw is not None
            else datetime.now(WIB_TZ).strftime("%Y-%m-%d %H:%M WIB")
        )
    )
    dampak = dampak_usoil_ke_pairs(ubah_f, persen_f)

    return tempel_footer(
        "⚡━━━━━━━━━━━━━━━━━━━━━━⚡\n"
        "     🛢️ *INFO MARKET — USOIL*\n"
        "⚡━━━━━━━━━━━━━━━━━━━━━━⚡\n\n"
        f"{arah} *Simbol* : {nama} (`{kode}`)\n"
        f"💰 *Harga* : {harga_tampil}\n"
        f"📊 *Perubahan* : {ubah_tampil} ({persen_tampil})\n"
        f"🕒 *Update* : {waktu_tampil}\n\n"
        "📌 *Dampak ke XAUUSD & BTCUSD* :\n"
        f"• {dampak}\n\n"
        "⚡━━━━━━━━━━━━━━━━━━━━━━⚡"
    )
  except Exception as e:
    return tempel_footer(
        "⚡━━━━━━━━━━━━━━━━━━━━━━⚡\n"
        "     🛢️ *INFO MARKET — USOIL*\n"
        "⚡━━━━━━━━━━━━━━━━━━━━━━⚡\n\n"
        f"⚠️ Gagal mengambil data OilPriceAPI WTI_USD: {e}\n\n"
        "⚡━━━━━━━━━━━━━━━━━━━━━━⚡"
    )


def terjemahkan_istilah_us(teks):
  hasil = teks or "-"
  for en, id_str in ISTILAH_EN_ID.items():
    hasil = hasil.replace(en, id_str)
  return hasil


def parse_ke_wib_datetime(raw_waktu):
  teks = (raw_waktu or "").strip()
  if not teks or teks == "-":
    return None

  iso_candidate = teks.replace("Z", "+00:00")
  try:
    dt = datetime.fromisoformat(iso_candidate)
    if dt.tzinfo is None:
      dt = dt.replace(tzinfo=timezone(timedelta(hours=-5)))
    return dt.astimezone(WIB_TZ)
  except ValueError:
    pass

  for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%m-%d-%Y %I:%M%p"):
    try:
      dt = datetime.strptime(teks, fmt).replace(
          tzinfo=timezone(timedelta(hours=-5))
      )
      return dt.astimezone(WIB_TZ)
    except ValueError:
      continue

  return None


def format_dampak_badge(dampak_raw):
  low = (dampak_raw or "").strip().lower()
  if low in ("high", "tinggi"):
    return "Tinggi 🔴"
  if low in ("medium", "sedang"):
    return "Sedang 🟡"
  if low in ("low", "rendah"):
    return "Rendah ⚪"
  label = terjemahkan_istilah_us(dampak_raw) if dampak_raw else "-"
  return f"{label} ⚪"


def ambil_berita_ekonomi_us_tanpa_ai():
  url = NEWS_US_FEED_URL or DEFAULT_NEWS_US_URL
  headers = {"User-Agent": "Mozilla/5.0"}
  sekarang_wib = datetime.now(WIB_TZ)

  try:
    res = requests.get(url, headers=headers, timeout=20)
    res.raise_for_status()
    konten = res.text.strip()
  except Exception as e:
    return tempel_footer(
        "⚡━━━━━━━━━━━━━━━━━━━━━━⚡\n"
        "     📰 *BERITA & KALENDER EKONOMI US*\n"
        "⚡━━━━━━━━━━━━━━━━━━━━━━⚡\n\n"
        f"⚠️ Gagal mengambil feed berita US: {e}\n\n"
        "⚡━━━━━━━━━━━━━━━━━━━━━━⚡"
    )

  try:
    data = res.json()
    items = (
        data
        if isinstance(data, list)
        else data.get("events") or data.get("data") or []
    )

    event_mendatang = []
    for ev in items:
      if not isinstance(ev, dict):
        continue
      negara = str(ev.get("country") or ev.get("currency") or "").upper()
      if negara and negara not in ("USD", "US", "UNITED STATES"):
        continue

      dampak = str(ev.get("impact") or "").strip()
      if dampak.lower() not in ("high", "medium", "low", ""):
        continue

      judul_raw = str(ev.get("title") or ev.get("event") or "").strip()
      if not judul_raw:
        continue

      waktu_raw = str(ev.get("date") or ev.get("time") or "").strip()
      dt_wib = parse_ke_wib_datetime(waktu_raw)

      if dt_wib is None or dt_wib < sekarang_wib:
        continue

      judul_id = terjemahkan_istilah_us(judul_raw)
      dampak_badge = format_dampak_badge(dampak)
      prediksi = str(ev.get("forecast") or "").strip() or "-"
      lalu = str(ev.get("previous") or "").strip() or "-"

      blok = (
          f"  🕒 {dt_wib.strftime('%Y-%m-%d %H:%M')} WIB\n"
          f"• {judul_id} | Dampak: {dampak_badge}\n"
          f"Prediksi: {prediksi}, Lalu: {lalu}"
      )
      event_mendatang.append((dt_wib, blok))

    event_mendatang.sort(key=lambda x: x[0])

    if event_mendatang:
      ringkasan = "\n\n".join(b for _, b in event_mendatang[:8])
      return tempel_footer(
          "⚡━━━━━━━━━━━━━━━━━━━━━━⚡\n"
          "     📰 *BERITA & KALENDER EKONOMI US*\n"
          "⚡━━━━━━━━━━━━━━━━━━━━━━⚡\n\n"
          f"{ringkasan}\n\n"
          "⚡━━━━━━━━━━━━━━━━━━━━━━⚡"
      )

    return tempel_footer(
        "⚡━━━━━━━━━━━━━━━━━━━━━━⚡\n"
        "     📰 *BERITA & KALENDER EKONOMI US*\n"
        "⚡━━━━━━━━━━━━━━━━━━━━━━⚡\n\n"
        "ℹ️ Belum ada jadwal rilis ekonomi US mendatang yang tersedia di"
        f" feed (acuan: {sekarang_wib.strftime('%Y-%m-%d %H:%M')} WIB).\n\n"
        "⚡━━━━━━━━━━━━━━━━━━━━━━⚡"
    )
  except ValueError:
    pass

  try:
    root = ET.fromstring(konten)
    baris_rss = []
    for item in root.findall(".//item")[:8]:
      judul = (item.findtext("title") or "").strip()
      if judul:
        baris_rss.append(f"• {terjemahkan_istilah_us(judul)}")
    if baris_rss:
      return tempel_footer(
          "⚡━━━━━━━━━━━━━━━━━━━━━━⚡\n"
          "     📰 *BERITA & KALENDER EKONOMI US*\n"
          "⚡━━━━━━━━━━━━━━━━━━━━━━⚡\n\n"
          + "\n\n".join(baris_rss)
          + "\n\n⚡━━━━━━━━━━━━━━━━━━━━━━⚡"
      )
  except ET.ParseError:
    pass

  cuplikan = re.sub(r"\s+", " ", konten).strip()
  if len(cuplikan) > 1000:
    cuplikan = cuplikan[:1000] + "..."
  return tempel_footer(
      "⚡━━━━━━━━━━━━━━━━━━━━━━⚡\n"
      "     📰 *BERITA & KALENDER EKONOMI US*\n"
      "⚡━━━━━━━━━━━━━━━━━━━━━━⚡\n\n"
      f"{cuplikan}\n\n"
      "⚡━━━━━━━━━━━━━━━━━━━━━━⚡"
  )


def ambil_info_non_vision(topik):
  if topik == "DXY":
    return ambil_info_dxy()
  if topik == "USOIL":
    return ambil_info_usoil_oilprice()
  return ambil_berita_ekonomi_us_tanpa_ai()


def kirim_pesan(chat_id, text, reply_markup=None, parse_mode=None):
  body = {"chat_id": chat_id, "text": text[:4000]}
  if parse_mode:
    body["parse_mode"] = parse_mode
  if reply_markup:
    body["reply_markup"] = reply_markup
  resp = requests.post(f"{TG_API}/sendMessage", json=body, timeout=30)
  if resp.status_code == 400 and parse_mode:
    body.pop("parse_mode", None)
    resp = requests.post(f"{TG_API}/sendMessage", json=body, timeout=30)
  resp.raise_for_status()


def jalankan_analisa_antrean(user_id):
  antrean = user_photo_queue.pop(user_id, None)
  if not antrean or not antrean["photos"]:
    return

  chat_id = antrean["chat_id"]
  pair = antrean["pair"]
  photos = antrean["photos"]

  kirim_pesan(
      chat_id,
      f"⏳ Sedang menganalisa {len(photos)} gambar chart {pair} (Multi-TF)...",
  )
  hasil = analisa_vision_multi(photos, pair)
  kirim_pesan(chat_id, hasil, hasil_kb(pair), parse_mode="Markdown")


def cek_antrean_otomatis():
  now = time.monotonic()
  siap_proses = [
      uid
      for uid, q in user_photo_queue.items()
      if q["photos"] and (now - q["last_added"]) >= BATCH_WAIT_SECONDS
  ]
  for uid in siap_proses:
    try:
      jalankan_analisa_antrean(uid)
    except Exception as e:
      print("Error proses antrean otomatis:", e)


def proses_sekali(offset):
  updates = requests.get(
      f"{TG_API}/getUpdates", params={"offset": offset, "timeout": 10}, timeout=20
  ).json()

  for item in updates.get("result", []):
    offset = item["update_id"] + 1

    if "message" in item:
      msg = item["message"]
      chat_id = msg["chat"]["id"]
      user_id = msg["from"]["id"]

      if msg.get("text") == "/start":
        user_photo_queue.pop(user_id, None)
        kirim_pesan(
            chat_id,
            "📊 *ANALISA CHART AI VISION (MULTI-TF)*\nPilih menu di tombol"
            " bawah:",
            menu_utama_kb(),
            parse_mode="Markdown",
        )

      elif "photo" in msg:
        pair = user_market.get(user_id)
        if not pair:
          caption_pair = (msg.get("caption") or "").strip().upper()
          pair = "XAUUSD" if "XAU" in caption_pair else "BTCUSD"

        file_id = msg["photo"][-1]["file_id"]
        file_info = requests.get(
            f"{TG_API}/getFile", params={"file_id": file_id}, timeout=20
        ).json()
        file_path = file_info["result"]["file_path"]
        img_bytes = requests.get(f"{TG_FILE_API}/{file_path}", timeout=30).content

        antrean = user_photo_queue.setdefault(
            user_id,
            {
                "chat_id": chat_id,
                "pair": pair,
                "photos": [],
                "last_added": time.monotonic(),
            },
        )
        antrean["chat_id"] = chat_id
        antrean["pair"] = pair
        antrean["photos"].append(img_bytes)
        antrean["last_added"] = time.monotonic()

        jumlah = len(antrean["photos"])
        if jumlah >= MAX_PHOTOS_PER_BATCH:
          jalankan_analisa_antrean(user_id)
        else:
          kirim_pesan(
              chat_id,
              f"📥 Foto ke-{jumlah} ({pair}) diterima.\nKirim foto TF lain"
              f" (maks {MAX_PHOTOS_PER_BATCH} foto) atau klik *Analisa"
              " Sekarang*.",
              antrean_foto_kb(pair, jumlah),
              parse_mode="Markdown",
          )

    elif "callback_query" in item:
      cb = item["callback_query"]
      cb_id = cb["id"]
      chat_id = cb["message"]["chat"]["id"]
      user_id = cb["from"]["id"]
      data_cb = cb["data"]

      requests.post(
          f"{TG_API}/answerCallbackQuery",
          json={"callback_query_id": cb_id},
          timeout=15,
      )

      if data_cb == "menu_utama":
        user_market.pop(user_id, None)
        user_photo_queue.pop(user_id, None)
        kirim_pesan(
            chat_id,
            "📊 *ANALISA CHART AI VISION (MULTI-TF)*\nPilih menu di tombol"
            " bawah:",
            menu_utama_kb(),
            parse_mode="Markdown",
        )

      elif data_cb.startswith("market_"):
        pair = data_cb.split("_")[1]
        user_market[user_id] = pair
        user_photo_queue[user_id] = {
            "chat_id": chat_id,
            "pair": pair,
            "photos": [],
            "last_added": time.monotonic(),
        }
        kirim_pesan(
            chat_id,
            f"✅ Pair *{pair}* dipilih.\n\n📸 Kirim 1–3 gambar chart"
            " multi-TF sekarang.",
            tunggu_foto_kb(pair),
            parse_mode="Markdown",
        )

      elif data_cb == "reset_foto":
        pair = user_market.get(user_id, "BTCUSD")
        user_photo_queue[user_id] = {
            "chat_id": chat_id,
            "pair": pair,
            "photos": [],
            "last_added": time.monotonic(),
        }
        kirim_pesan(
            chat_id,
            f"🗑️ Antrean foto *{pair}* direset.\n\n📸 Kirim ulang gambar"
            " chart.",
            tunggu_foto_kb(pair),
            parse_mode="Markdown",
        )

      elif data_cb == "analisa_sekarang":
        if user_id in user_photo_queue and user_photo_queue[user_id]["photos"]:
          jalankan_analisa_antrean(user_id)
        else:
          kirim_pesan(chat_id, "Belum ada foto chart di antrean.")

      elif data_cb.startswith("info_"):
        topik = data_cb.replace("info_", "", 1)
        info_teks = ambil_info_non_vision(topik)
        kirim_pesan(chat_id, info_teks, menu_utama_kb(), parse_mode="Markdown")

  cek_antrean_otomatis()
  save_offset(offset)
  return offset


def main():
  offset = load_offset()
  deadline = time.monotonic() + (MAX_RUNTIME_MINUTES * 60)

  while time.monotonic() < deadline:
    try:
      offset = proses_sekali(offset)
    except Exception as e:
      print("Error loop:", e)

    sisa_detik = deadline - time.monotonic()
    if sisa_detik <= 0:
      break
    time.sleep(min(POLL_INTERVAL_SECONDS, sisa_detik))

  print("Selesai sesuai batas durasi workflow.")


if __name__ == "__main__":
  main()
