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

TWELVE_DATA_API_KEY = (os.environ.get("TWELVE_DATA_API_KEY") or "").strip()
DXY_SYMBOL = (os.environ.get("TWELVE_DXY_SYMBOL") or "DXY").strip() or "DXY"
USOIL_SYMBOL = (
    os.environ.get("TWELVE_USOIL_SYMBOL") or "WTI/USD"
).strip() or "WTI/USD"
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


def analisa_vision_multi(img_bytes_list, pair):
  jumlah_tf = len(img_bytes_list)
  prompt = (
      f"Analisa chart {pair} pada {jumlah_tf} gambar multi-timeframe ini"
      " menggunakan SMC / SND / SNR / FVG / BOS. Identifikasi timeframe tiap"
      " gambar, selaraskan arah struktur dari TF besar ke TF kecil, lalu tulis"
      " hasil yang rapi, ringkas, dan jelas PERSIS dengan format berikut"
      " (WAJIB angka bulat tanpa desimal pada level harga, dan JANGAN meniru"
      " kalimat contoh statis pada Catatan Entry):\n"
      "⚡━━━━━━━━━━━━━━━━━━━━━━⚡\n"
      f"     📈 *{pair}* — *MULTI-TF ({jumlah_tf} CHART) ANALYSIS*\n"
      "⚡━━━━━━━━━━━━━━━━━━━━━━⚡\n\n"
      "🟢 *Status* : BUY / SELL / WAIT\n"
      "🕒 *Timeframe* : [daftar TF terdeteksi, misal H1 & M15 & M5]\n"
      "🎯 *Area Entry* : [range atau level angka bulat]\n"
      "🛑 *SL* : [range angka bulat, misal 59550 - 59500]\n"
      "🏆 *TP 1* : [angka bulat]\n"
      "🏆 *TP 2* : [angka bulat]\n"
      "🏆 *TP 3* : [angka bulat]\n\n"
      "📌 *Reason Entry* :\n"
      "[1-2 kalimat singkat konfluensi struktur/level lintas TF yang"
      " terlihat di chart]\n\n"
      "⚠️ *Catatan Entry* :\n"
      "[1 kalimat analisa kondisi eksekusi spesifik dari multi-TF ini:"
      " konfirmasi TF kecil, area pantulan/penolakan, atau alasan menahan"
      " entry sesuai kondisi gambar]\n\n"
      "⚡━━━━━━━━━━━━━━━━━━━━━━⚡"
  )

  parts = [{"text": prompt}]
  for idx, img_bytes in enumerate(img_bytes_list, start=1):
    parts.append({"text": f"Chart TF #{idx}:"})
    parts.append({
        "inline_data": {
            "mime_type": "image/jpeg",
            "data": base64.b64encode(img_bytes).decode("utf-8"),
        }
    })

  headers = {
      "Content-Type": "application/json",
      "Authorization": f"Bearer {GATEWAY_API_KEY}",
  }
  payload = {"contents": [{"parts": parts}]}

  res = requests.post(GATEWAY_URL, headers=headers, json=payload, timeout=90)
  res.raise_for_status()
  data = res.json()

  for part in data["candidates"][0]["content"]["parts"]:
    if "text" in part and part["text"].strip():
      return part["text"].strip()
  return "Gagal membaca hasil analisa multi-TF dari model."


def ambil_quote_twelve_data(symbols):
  if not TWELVE_DATA_API_KEY:
    return None, None, "TWELVE_DATA_API_KEY belum diatur di environment/secrets."

  kandidat = [s.strip() for s in symbols if s and s.strip()]
  if not kandidat:
    return None, None, "Simbol kosong."

  pesan_error_terakhir = None
  for sym in kandidat:
    res = requests.get(
        "https://api.twelvedata.com/quote",
        params={"symbol": sym, "apikey": TWELVE_DATA_API_KEY},
        timeout=20,
    )
    if res.status_code == 404:
      pesan_error_terakhir = f"Simbol {sym} tidak ditemukan (404)."
      continue
    res.raise_for_status()
    data = res.json()

    if isinstance(data, dict) and data.get("status") == "error":
      pesan_error_terakhir = data.get(
          "message", f"Gagal ambil data simbol {sym}."
      )
      continue

    return sym, data, None

  return None, None, pesan_error_terakhir or "Gagal mengambil data Twelve Data."


def format_quote_twelve_data(judul, symbol, data):
  harga = data.get("close") or data.get("price") or "-"
  perubahan = data.get("change") or "-"
  persen = data.get("percent_change") or "-"
  waktu = data.get("datetime") or "-"
  nama = data.get("name") or symbol

  arah = "➖"
  try:
    if float(perubahan) > 0:
      arah = "🟢"
    elif float(perubahan) < 0:
      arah = "🔴"
  except (TypeError, ValueError):
    pass

  return (
      "⚡━━━━━━━━━━━━━━━━━━━━━━⚡\n"
      f"     {judul}\n"
      "⚡━━━━━━━━━━━━━━━━━━━━━━⚡\n\n"
      f"{arah} *Simbol* : {nama} (`{symbol}`)\n"
      f"💰 *Harga* : {harga}\n"
      f"📊 *Perubahan* : {perubahan} ({persen}%)\n"
      f"🕒 *Update* : {waktu}\n\n"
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
    return (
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

      # Hanya ambil jadwal yang akan terjadi (>= waktu sekarang WIB)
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
      return (
          "⚡━━━━━━━━━━━━━━━━━━━━━━⚡\n"
          "     📰 *BERITA & KALENDER EKONOMI US*\n"
          "⚡━━━━━━━━━━━━━━━━━━━━━━⚡\n\n"
          f"{ringkasan}\n\n"
          "⚡━━━━━━━━━━━━━━━━━━━━━━⚡"
      )

    return (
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
      return (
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
  return (
      "⚡━━━━━━━━━━━━━━━━━━━━━━⚡\n"
      "     📰 *BERITA & KALENDER EKONOMI US*\n"
      "⚡━━━━━━━━━━━━━━━━━━━━━━⚡\n\n"
      f"{cuplikan}\n\n"
      "⚡━━━━━━━━━━━━━━━━━━━━━━⚡"
  )


def ambil_info_non_vision(topik):
  if topik in ("DXY", "USOIL"):
    judul = "💵 *INFO MARKET — DXY*" if topik == "DXY" else "🛢️ *INFO MARKET — USOIL*"
    kandidat_simbol = (
        [DXY_SYMBOL, "USDX", "DXY"]
        if topik == "DXY"
        else [USOIL_SYMBOL, "WTI/USD", "CL"]
    )
    try:
      sym_dipakai, data, err = ambil_quote_twelve_data(kandidat_simbol)
      if err or not data:
        return (
            "⚡━━━━━━━━━━━━━━━━━━━━━━⚡\n"
            f"     {judul}\n"
            "⚡━━━━━━━━━━━━━━━━━━━━━━⚡\n\n"
            f"ℹ️ {err}\n\n"
            "⚡━━━━━━━━━━━━━━━━━━━━━━⚡"
        )
      return format_quote_twelve_data(judul, sym_dipakai, data)
    except Exception as e:
      return (
          "⚡━━━━━━━━━━━━━━━━━━━━━━⚡\n"
          f"     {judul}\n"
          "⚡━━━━━━━━━━━━━━━━━━━━━━⚡\n\n"
          f"⚠️ Gagal mengambil data Twelve Data: {e}\n\n"
          "⚡━━━━━━━━━━━━━━━━━━━━━━⚡"
      )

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
