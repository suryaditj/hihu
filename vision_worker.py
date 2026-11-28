import base64
from datetime import datetime, timedelta, timezone
import os
import re
import time
import xml.etree.ElementTree as ET
import requests

BOT_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
GATEWAY_URL = (
    os.environ.get("GATEWAY_URL")
    or "https://api.relayrouter.ai/v1/chat/completions"
).strip()
GATEWAY_API_KEY = os.environ["GATEWAY_API_KEY"].strip()

GATEWAY_FALLBACK_URL = (
    os.environ.get("GATEWAY_FALLBACK_URL") or ""
).strip()

GATEWAY_MODEL = (
    os.environ.get("GATEWAY_MODEL") or "claude-opus-5-5"
).strip() or "claude-opus-5-5"
FALLBACK_VISION_MODEL = (
    os.environ.get("FALLBACK_VISION_MODEL") or "gemini-3.5-flash-lite"
).strip() or "gemini-3.5-flash-lite"

OILPRICE_API_KEY = (os.environ.get("OILPRICE_API_KEY") or "").strip()
NEWS_US_FEED_URL = (os.environ.get("NEWS_US_FEED_URL") or "").strip()
ALERT_CHAT_IDS_RAW = (
    os.environ.get("TELEGRAM_ALERT_CHAT_IDS")
    or os.environ.get("TELEGRAM_CHAT_ID")
    or ""
).strip()

MAX_RUNTIME_MINUTES = int(os.environ.get("MAX_RUNTIME_MINUTES", "350"))
POLL_INTERVAL_SECONDS = int(os.environ.get("POLL_INTERVAL_SECONDS", "2"))
TG_POLL_TIMEOUT_SECONDS = int(os.environ.get("TG_POLL_TIMEOUT_SECONDS", "6"))
INFO_REQ_TIMEOUT_SECONDS = int(os.environ.get("INFO_REQ_TIMEOUT_SECONDS", "7"))
PRIMARY_VISION_TIMEOUT_SECONDS = int(
    os.environ.get("PRIMARY_VISION_TIMEOUT_SECONDS", "35")
)
FALLBACK_VISION_TIMEOUT_SECONDS = int(
    os.environ.get("FALLBACK_VISION_TIMEOUT_SECONDS", "30")
)

DEFAULT_NEWS_US_URL = (
    "https://nfs.faireconomy.media/ff_calendar_thisweek.json"
)
WIB_TZ = timezone(timedelta(hours=7))

JADWAL_NOTIF_WIB = {
    "07:58": (
        "08:00 WIB",
        "Pembukaan / Transisi Sesi Asia (XAUUSD & BTCUSD)",
        (
            "Pergerakan pada jam ini berpotensi membentuk ayunan pembukaan dan"
            " *fakeout* awal yang cukup agresif, hati-hati entry terlalu dini"
            " sebelum struktur arah dan konfirmasi level benar-benar"
            " terbentuk."
        ),
    ),
    "09:28": (
        "09:30 WIB",
        "Dinamika Lanjutan Sesi Asia (XAUUSD & BTCUSD)",
        (
            "Rawan terjadi *sweep* likuiditas dan hentakan mendadak di sekitar"
            " *high/low* awal sesi, jaga *stop loss* tetap masuk akal dan"
            " hindari mengejar candle impuls tanpa konfirmasi."
        ),
    ),
    "12:28": (
        "12:30 WIB",
        "Menjelang Pergantian Sesi Asia ke Eropa",
        (
            "Memasuki masa transisi menuju sesi Eropa, reaksi market bisa"
            " berubah agresif secara tiba-tiba dan mematahkan konsolidasi"
            " siang, waspada *breakout palsu* dan perhatikan area SNR/SND"
            " kunci."
        ),
    ),
    "19:58": (
        "20:00 WIB",
        "Overlap London–New York / Sesi AS",
        (
            "Likuiditas besar mulai masuk dan reaksi market berpotensi **sangat"
            " agresif** serta penuh volatilitas tinggi, wajib hati-hati,"
            " kurangi ukuran posisi bila perlu, dan tunggu konfirmasi jelas"
            " sebelum entry."
        ),
    ),
    "21:28": (
        "21:30 WIB",
        "Puncak Aktivitas Sesi New York",
        (
            "Jam rawan lonjakan impuls tajam, *spread* melebar, dan pembalikan"
            " arah mendadak pada XAUUSD maupun BTCUSD, ekstra hati-hati dan"
            " disiplin manajemen risiko ketat."
        ),
    ),
}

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
ACTIVE_CHATS_FILE = "active_chats.txt"
SEEN_USERS_FILE = "seen_users.txt"

TEKS_MENU_STANDAR = (
    "📊 *PRIME CALL ANALYSIS*\n"
    "Pilih menu di tombol bawah:"
)

FOOTER_TEKS = "_prime call_ v1™"

user_market = {}
user_tf_target = {}
user_photo_queue = {}
terkirim_slot_notif = set()


def bersihkan_nama_tg(raw_name):
  bersih = re.sub(r"[*_`\[\]()~>#+=|{}.!-]", "", raw_name or "").strip()
  return bersih or "Trader"


def load_seen_users():
  seen = set()
  if os.path.exists(SEEN_USERS_FILE):
    with open(SEEN_USERS_FILE, "r", encoding="utf-8") as f:
      for baris in f:
        uid = baris.strip()
        if uid:
          seen.add(uid)
  return seen


def mark_user_seen(user_id):
  uid = str(user_id).strip()
  if not uid:
    return
  seen = load_seen_users()
  if uid not in seen:
    seen.add(uid)
    with open(SEEN_USERS_FILE, "w", encoding="utf-8") as f:
      for item in sorted(seen):
        f.write(f"{item}\n")


def ambil_teks_start_user(user_id, from_user):
  uid = str(user_id).strip()
  seen = load_seen_users()
  if uid and uid not in seen:
    mark_user_seen(uid)
    nama = bersihkan_nama_tg(
        (from_user or {}).get("first_name")
        or (from_user or {}).get("username")
        or "Trader"
    )
    return (
        f"Halo {nama}, selamat datang di PRIME CALL ANALYSIS.\n"
        "Pilih menu di tombol bawah:"
    )
  return TEKS_MENU_STANDAR


def menu_utama_kb():
  return {
      "inline_keyboard": [
          [
              {"text": "🥇 XAUUSD", "callback_data": "market_XAUUSD"},
              {"text": "₿ BTCUSD", "callback_data": "market_BTCUSD"},
          ],
          [
              {"text": "📊 XAU 24 Jam", "callback_data": "info_XAU_24H"},
              {"text": "🕒 Sesi XAUUSD", "callback_data": "info_SESI_XAU"},
          ],
          [
              {"text": "💵 Cek DXY", "callback_data": "info_DXY"},
              {"text": "🛢️ Cek USOIL", "callback_data": "info_USOIL"},
          ],
          [{"text": "📰 Berita Ekonomi US", "callback_data": "info_NEWS_US"}],
      ]
  }


def pilih_tf_kb(pair):
  return {
      "inline_keyboard": [
          [
              {"text": "1TF", "callback_data": f"tf_1_{pair}"},
              {"text": "2TF", "callback_data": f"tf_2_{pair}"},
              {"text": "3TF", "callback_data": f"tf_3_{pair}"},
          ],
          [
              {"text": "⬅️ Ganti Pair", "callback_data": "menu_utama"},
              {"text": "🏠 Menu Utama", "callback_data": "menu_utama"},
          ],
      ]
  }


def antrean_tf_kb(pair, target_tf):
  return {
      "inline_keyboard": [
          [
              {
                  "text": "🗑️ Reset",
                  "callback_data": f"reset_tf_{target_tf}_{pair}",
              },
              {"text": "🔄 Ubah TF", "callback_data": f"market_{pair}"},
          ],
          [
              {"text": "⬅️ Ganti Pair", "callback_data": "menu_utama"},
              {"text": "🏠 Menu Utama", "callback_data": "menu_utama"},
          ],
      ]
  }


def hasil_kb(pair):
  pair_lain = "BTCUSD" if pair.upper() == "XAUUSD" else "XAUUSD"
  label_pair_lain = "₿ BTCUSD" if pair_lain == "BTCUSD" else "🥇 XAUUSD"
  return {
      "inline_keyboard": [
          [
              {
                  "text": f"📸 Analisa {pair} Lagi",
                  "callback_data": f"market_{pair}",
              },
              {
                  "text": label_pair_lain,
                  "callback_data": f"market_{pair_lain}",
              },
          ],
          [
              {"text": "📊 XAU 24 Jam", "callback_data": "info_XAU_24H"},
              {"text": "💵 Cek DXY", "callback_data": "info_DXY"},
              {"text": "🛢️ Cek USOIL", "callback_data": "info_USOIL"},
          ],
          [
              {"text": "📰 Berita US", "callback_data": "info_NEWS_US"},
              {"text": "🕒 Sesi XAUUSD", "callback_data": "info_SESI_XAU"},
              {"text": "🏠 Menu Utama", "callback_data": "menu_utama"},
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


def load_active_chats():
  chats = set()
  if ALERT_CHAT_IDS_RAW:
    for bagian in ALERT_CHAT_IDS_RAW.split(","):
      bersih = bagian.strip()
      if bersih:
        chats.add(bersih)
  if os.path.exists(ACTIVE_CHATS_FILE):
    with open(ACTIVE_CHATS_FILE, "r", encoding="utf-8") as f:
      for baris in f:
        bersih = baris.strip()
        if bersih:
          chats.add(bersih)
  return chats


def save_active_chat(chat_id):
  cid = str(chat_id).strip()
  if not cid:
    return
  chats = load_active_chats()
  if cid not in chats:
    chats.add(cid)
    with open(ACTIVE_CHATS_FILE, "w", encoding="utf-8") as f:
      for item in sorted(chats):
        f.write(f"{item}\n")


def tempel_footer(teks):
  teks = (teks or "").strip()
  garis = "⚡━━━━━━━━━━━━━━━━━━━━━━⚡"
  if not teks.endswith(garis):
    teks = f"{teks}\n\n{garis}"
  if not teks.endswith(FOOTER_TEKS):
    teks = f"{teks}\n\n{FOOTER_TEKS}"
  return teks


def sisipkan_update_header(teks):
  teks = (teks or "").strip()
  waktu_wib = datetime.now(WIB_TZ).strftime("%H:%M WIB")
  baris_update = f"        Update {waktu_wib}"

  if f"Update {waktu_wib}" in teks or re.search(
      r"\n\s*Update\s+\d{2}:\d{2}\s+WIB\s*\n", teks
  ):
    return teks

  garis = "⚡━━━━━━━━━━━━━━━━━━━━━━⚡"
  idx_garis_1 = teks.find(garis)
  if idx_garis_1 != -1:
    idx_garis_2 = teks.find(garis, idx_garis_1 + len(garis))
    if idx_garis_2 != -1:
      bagian_atas = teks[:idx_garis_2].rstrip()
      bagian_bawah = teks[idx_garis_2:]
      return f"{bagian_atas}\n{baris_update}\n{bagian_bawah}"

  return f"{baris_update}\n\n{teks}"


def bersihkan_teks_akhir_vision(teks):
  teks = (teks or "").strip()
  idx_kartu = teks.find("⚡━━━━━━━━━━━━━━━━━━━━━━⚡")
  if idx_kartu != -1:
    teks = teks[idx_kartu:].strip()
  teks = re.sub(
      r"(?:\n\s*Chart TF #\d+\s*:[^\n]*)+(?:\s*⚡━+⚡)?\s*$",
      "",
      teks,
      flags=re.IGNORECASE,
  ).strip()
  teks = re.sub(
      r"(\*SINYAL\*\s*:\s*[^\n]+)\n(\*Timeframe\*)",
      r"\1\n\n\2",
      teks,
  )
  teks = sisipkan_update_header(teks)
  return tempel_footer(teks)


def _ekstrak_teks_dari_respons(data):
  choices = data.get("choices") or []
  if choices:
    msg = choices[0].get("message") or {}
    teks = msg.get("content")
    if isinstance(teks, str) and teks.strip():
      return teks.strip()
    if isinstance(teks, list):
      gabung = "".join(
          part.get("text", "")
          for part in teks
          if isinstance(part, dict)
          and part.get("type") == "text"
          and not part.get("thought")
      ).strip()
      if gabung:
        return gabung

  candidates = data.get("candidates") or []
  if candidates:
    parts = ((candidates[0].get("content") or {}).get("parts")) or []
    non_thought_parts = [
        part.get("text", "")
        for part in parts
        if isinstance(part, dict)
        and isinstance(part.get("text"), str)
        and not part.get("thought")
    ]
    gabung_final = "".join(non_thought_parts).strip()
    if gabung_final:
      return gabung_final

    gabung_semua = "".join(
        part.get("text", "")
        for part in parts
        if isinstance(part, dict) and isinstance(part.get("text"), str)
    ).strip()
    if gabung_semua:
      return gabung_semua

  return ""


def _panggil_endpoint_vision(
    endpoint_url, model_name, prompt, img_bytes_list, timeout_sec
):
  if not endpoint_url:
    raise ValueError("Endpoint URL kosong")

  if ":generateContent" in endpoint_url:
    parts = [{"text": prompt}]
    for idx, img_bytes in enumerate(img_bytes_list, start=1):
      b64_img = base64.b64encode(img_bytes).decode("utf-8")
      parts.append({"text": f"Chart TF #{idx}:"})
      parts.append({
          "inline_data": {
              "mime_type": "image/jpeg",
              "data": b64_img,
          }
      })

    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {GATEWAY_API_KEY}",
        "x-goog-api-key": GATEWAY_API_KEY,
    }
    payload = {
        "contents": [{"role": "user", "parts": parts}],
    }
  else:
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
        "model": model_name,
        "messages": [{"role": "user", "content": content}],
    }

  res = requests.post(
      endpoint_url, headers=headers, json=payload, timeout=timeout_sec
  )
  res.raise_for_status()
  teks = _ekstrak_teks_dari_respons(res.json())
  if not teks:
    raise ValueError(f"Respons kosong dari {endpoint_url}")
  return bersihkan_teks_akhir_vision(teks)


def analisa_vision_multi(img_bytes_list, pair):
  jumlah_tf = len(img_bytes_list)
  label_mode = (
      f"MULTI-TF ({jumlah_tf} CHART) ANALYSIS"
      if jumlah_tf > 1
      else "1TF CHART ANALYSIS"
  )
  waktu_wib = datetime.now(WIB_TZ).strftime("%H:%M WIB")
  prompt = (
      f"Analisa chart {pair} pada {jumlah_tf} gambar timeframe ini"
      " menggunakan SMC / SND / SNR / FVG / BOS. Identifikasi timeframe tiap"
      " gambar, selaraskan arah struktur dari TF besar ke TF kecil, baca"
      " angka desimal harga PERSIS seperti yang tertulis pada sumbu harga atau"
      " label di gambar chart tanpa membulatkan ke angka genap/desimal .00"
      f" secara sembarangan sesuai presisi pair {pair}, lalu tulis hasil yang"
      " rapi, ringkas, dan jelas PERSIS dengan format berikut. WAJIB berikan"
      " sinyal pasti berupa 🔴 SELL atau 🟢 BUY (DILARANG keras mengeluarkan"
      " WAIT, tentukan arah BUY atau SELL yang paling dominan dan logis dari"
      " struktur chart), sertakan Area Entry, SL, TP 1, TP 2, TP 3 yang"
      " tegas, isi Propabilitas dengan estimasi keakuratan pembacaan chart"
      " dalam persen, gunakan tanda koma ',' secara wajar di kalimat"
      " penjelasan, JANGAN meniru kalimat contoh statis pada Catatan Entry,"
      " dan JANGAN menulis daftar 'Chart TF #1: ...' di akhir pesan:\n"
      "⚡━━━━━━━━━━━━━━━━━━━━━━⚡\n"
      f"     📈 *{pair}* — *{label_mode}*\n"
      f"        Update {waktu_wib}\n"
      "⚡━━━━━━━━━━━━━━━━━━━━━━⚡\n\n"
      "🛜 *SINYAL* : 🔴 SELL\n\n"
      "🕒 *Timeframe* : [daftar TF terdeteksi, misal H1 & M15 & M5]\n"
      "🎯 *Area Entry* : [range atau level dari chart]\n"
      "🛑 *SL* : [range atau level dari chart]\n"
      "🏆 *TP 1* : [level dari chart]\n"
      "🏆 *TP 2* : [level dari chart]\n"
      "🏆 *TP 3* : [level dari chart]\n\n"
      "🔰 *Propabilitas* : [angka]%\n"
      "📌 *Reason Entry* :\n"
      "[1-2 kalimat singkat konfluensi struktur/level lintas TF yang"
      " terlihat di chart, gunakan koma sebelum klausa lanjutan]\n\n"
      "⚠️ *Catatan Entry* :\n"
      "[1 kalimat analisa kondisi eksekusi spesifik dari analisa ini,"
      " konfirmasi TF kecil atau reaksi area supply/demand sesuai kondisi"
      " gambar]\n\n"
      "⚡━━━━━━━━━━━━━━━━━━━━━━⚡"
  )

  url_cadangan = GATEWAY_FALLBACK_URL or GATEWAY_URL

  try:
    return _panggil_endpoint_vision(
        GATEWAY_URL,
        GATEWAY_MODEL,
        prompt,
        img_bytes_list,
        PRIMARY_VISION_TIMEOUT_SECONDS,
    )
  except Exception as err_utama:
    print(f"Fallback dari model utama ({GATEWAY_MODEL}) karena:", err_utama)
    try:
      return _panggil_endpoint_vision(
          url_cadangan,
          FALLBACK_VISION_MODEL,
          prompt,
          img_bytes_list,
          FALLBACK_VISION_TIMEOUT_SECONDS,
      )
    except Exception as err_cadangan:
      print(
          f"Gagal juga di model fallback ({FALLBACK_VISION_MODEL}):",
          err_cadangan,
      )

  return tempel_footer("Gagal membaca hasil analisa dari model AI Vision.")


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
      res = requests.get(
          url, headers=headers, timeout=INFO_REQ_TIMEOUT_SECONDS
      )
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


def ambil_ringkasan_xauusd_24jam():
  headers = {
      "User-Agent": (
          "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
          " (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
      ),
      "Accept": "application/json",
  }
  simbol_list = ["XAUUSD=X", "GC=F"]
  endpoints_tmpl = [
      "https://query1.finance.yahoo.com/v8/finance/chart/{sym}?interval=1h&range=2d",
      "https://query2.finance.yahoo.com/v8/finance/chart/{sym}?interval=1h&range=2d",
  ]

  last_err = None
  for sym in simbol_list:
    for tmpl in endpoints_tmpl:
      url = tmpl.format(sym=sym)
      try:
        res = requests.get(
            url, headers=headers, timeout=INFO_REQ_TIMEOUT_SECONDS
        )
        res.raise_for_status()
        payload = res.json()
        result_list = payload.get("chart", {}).get("result") or []
        if not result_list:
          last_err = f"Data {sym} kosong."
          continue

        meta = result_list[0].get("meta") or {}
        quotes = (
            result_list[0].get("indicators", {}).get("quote", [{}])[0] or {}
        )
        closes = [
            float(c) for c in (quotes.get("close") or []) if c is not None
        ]

        harga_kini = _to_float_aman(meta.get("regularMarketPrice"))
        if harga_kini is None and closes:
          harga_kini = closes[-1]

        harga_24j_lalu = None
        if len(closes) >= 25:
          harga_24j_lalu = closes[-25]
        elif len(closes) >= 2:
          harga_24j_lalu = closes[0]
        else:
          harga_24j_lalu = _to_float_aman(
              meta.get("chartPreviousClose") or meta.get("previousClose")
          )

        if harga_kini is None:
          last_err = f"Harga {sym} tidak ditemukan."
          continue

        arah_teks = "Datar"
        badge = "➖"
        ubah_teks = "-"
        catatan = (
            "Pergerakan 24 jam XAUUSD relatif datar, pantau batas range dan"
            " konfirmasi struktur sebelum entry."
        )

        if harga_24j_lalu is not None and harga_24j_lalu != 0:
          selisih = harga_kini - harga_24j_lalu
          persen = (selisih / harga_24j_lalu) * 100.0
          ubah_teks = f"{selisih:+.2f} ({persen:+.2f}%)"
          if selisih > 0:
            arah_teks = "Naik"
            badge = "🟢"
            catatan = (
                "XAUUSD mencatatkan kenaikan dalam 24 jam terakhir, perhatikan"
                " reaksi harga pada area resistance/supply terdekat dan"
                " likuiditas pasar saat ini."
            )
          elif selisih < 0:
            arah_teks = "Turun"
            badge = "🔴"
            catatan = (
                "XAUUSD mencatatkan penurunan dalam 24 jam terakhir, perhatikan"
                " reaksi harga pada area support/demand terdekat dan potensi"
                " pantulan/kelanjutan tren."
            )

        ts = meta.get("regularMarketTime")
        if isinstance(ts, (int, float)):
          waktu_tampil = datetime.fromtimestamp(ts, tz=WIB_TZ).strftime(
              "%Y-%m-%d %H:%M WIB"
          )
        else:
          waktu_tampil = datetime.now(WIB_TZ).strftime("%Y-%m-%d %H:%M WIB")

        return tempel_footer(
            "⚡━━━━━━━━━━━━━━━━━━━━━━⚡\n"
            "     📊 *RINGKASAN 24 JAM — XAUUSD*\n"
            "⚡━━━━━━━━━━━━━━━━━━━━━━⚡\n\n"
            f"{badge} *Arah 24 Jam* : {arah_teks}\n"
            f"💰 *Harga Terkini* : {harga_kini:.2f}\n"
            f"📈 *Perubahan 24 Jam* : {ubah_teks}\n"
            f"🕒 *Update* : {waktu_tampil}\n\n"
            "📌 *Catatan Kondisi* :\n"
            f"• {catatan}\n\n"
            "⚡━━━━━━━━━━━━━━━━━━━━━━⚡"
        )
      except Exception as e:
        last_err = e

  return tempel_footer(
      "⚡━━━━━━━━━━━━━━━━━━━━━━⚡\n"
      "     📊 *RINGKASAN 24 JAM — XAUUSD*\n"
      "⚡━━━━━━━━━━━━━━━━━━━━━━⚡\n\n"
      f"⚠️ Gagal mengambil ringkasan 24 jam XAUUSD: {last_err}\n\n"
      "⚡━━━━━━━━━━━━━━━━━━━━━━⚡"
  )


def ambil_sesi_zona_waktu_xauusd():
  sekarang_wib = datetime.now(WIB_TZ)
  jam_menit = sekarang_wib.strftime("%H:%M")
  hari_inggris = sekarang_wib.strftime("%A")

  if hari_inggris == "Saturday":
    status_sesi = (
        f"Sesi Asia Aktif ({jam_menit} WIB — Sabtu / Penutupan Akhir Pekan)"
    )
  elif hari_inggris == "Sunday":
    if jam_menit < "06:00":
      status_sesi = "Penutupan Akhir Pekan (Minggu Pagi)"
    else:
      status_sesi = "Sesi Asia / Awal Pembukaan Mingguan (Minggu)"
  else:
    if "19:00" <= jam_menit <= "23:00":
      status_sesi = "Overlap London–New York Aktif (Likuiditas Puncak)"
    elif "06:00" <= jam_menit < "14:00":
      status_sesi = "Sesi Asia Aktif"
    elif "14:00" <= jam_menit < "19:00":
      status_sesi = "Sesi London Aktif"
    elif "23:00" < jam_menit <= "23:59" or "00:00" <= jam_menit < "04:00":
      status_sesi = "Sesi New York Aktif"
    else:
      status_sesi = "Transisi Sesi Asia–London Aktif"

  return tempel_footer(
      "⚡━━━━━━━━━━━━━━━━━━━━━━⚡\n"
      "     🕒 *SESI ZONA WAKTU — XAUUSD*\n"
      "⚡━━━━━━━━━━━━━━━━━━━━━━⚡\n\n"
      f"🕒 *Waktu Saat Ini* : {sekarang_wib.strftime('%Y-%m-%d %H:%M WIB')}\n"
      f"📍 *Status Sesi* : {status_sesi}\n\n"
      "📌 *Jadwal Sesi (WIB)* :\n"
      "• *Sesi Asia* : 06.00 – 15.00 WIB (range awal / rawan fakeout tipis)\n"
      "• *Sesi London* : 14.00 – 23.00 WIB (volatilitas mulai naik / breakout"
      " awal)\n"
      "• *Overlap London–NY* : 19.00 – 23.00 WIB (likuiditas puncak &"
      " pergerakan paling agresif)\n"
      "• *Sesi New York* : 19.00 – 04.00 WIB (momentum lanjutan / reaksi data"
      " & DXY AS)\n\n"
      "⚡━━━━━━━━━━━━━━━━━━━━━━⚡"
  )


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
        "Pergerakan DXY tergolong datar/tipis, tekanan makro ke XAUUSD dan"
        " BTCUSD relatif netral, utamakan struktur chart masing-masing pair."
    )

  if arah > 0 and abs_pct >= 0.50:
    return (
        "DXY menguat cukup kuat, XAUUSD berpotensi mendapat tekanan turun dan"
        " BTCUSD rawan tertahan atau terkoreksi bila likuiditas USD mengetat."
    )
  if arah > 0:
    return (
        "DXY menguat moderat, XAUUSD cenderung menghadapi hambatan naik dan"
        " BTCUSD perlu waspada pada area supply/resistance terdekat."
    )
  if arah < 0 and abs_pct >= 0.50:
    return (
        "DXY melemah cukup kuat, XAUUSD berpeluang mendapat dorongan naik dan"
        " BTCUSD sering diuntungkan oleh melemahnya dolar AS."
    )
  return (
      "DXY melemah moderat, XAUUSD berpeluang bertahan/memantul naik dan"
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
        "Pergerakan WTI (USOIL) tergolong tenang, efek ke XAUUSD dan BTCUSD"
        " belum dominan, ikuti konfirmasi SNR/SND/BOS di chart utama."
    )

  if arah > 0 and abs_pct >= 1.50:
    return (
        "USOIL melonjak tajam, potensi kekhawatiran inflasi energi bisa"
        " memicu volatilitas tinggi pada XAUUSD dan pergerakan berhati-hati di"
        " BTCUSD."
    )
  if arah > 0:
    return (
        "USOIL naik moderat, perhatikan sentimen inflasi dan selera risiko"
        " pasar sebelum mengambil posisi agresif di XAUUSD maupun BTCUSD."
    )
  if arah < 0 and abs_pct >= 1.50:
    return (
        "USOIL turun cukup dalam, tekanan inflasi dari sisi energi cenderung"
        " mereda dan volatilitas makro dapat memicu ayunan pada XAUUSD serta"
        " BTCUSD."
    )
  return (
      "USOIL melemah moderat, dampak langsung ke XAUUSD dan BTCUSD bersifat"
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
      res = requests.get(
          url, headers=headers, timeout=INFO_REQ_TIMEOUT_SECONDS
      )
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
        timeout=INFO_REQ_TIMEOUT_SECONDS,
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
    res = requests.get(
        url, headers=headers, timeout=INFO_REQ_TIMEOUT_SECONDS
    )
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
  if topik == "XAU_24H":
    return ambil_ringkasan_xauusd_24jam()
  if topik == "SESI_XAU":
    return ambil_sesi_zona_waktu_xauusd()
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
  resp = requests.post(f"{TG_API}/sendMessage", json=body, timeout=15)
  if resp.status_code == 400 and parse_mode:
    body.pop("parse_mode", None)
    resp = requests.post(f"{TG_API}/sendMessage", json=body, timeout=15)
  resp.raise_for_status()
  try:
    return (resp.json().get("result") or {}).get("message_id")
  except Exception:
    return None


def hapus_pesan(chat_id, message_id):
  if not chat_id or not message_id:
    return
  try:
    requests.post(
        f"{TG_API}/deleteMessage",
        json={"chat_id": chat_id, "message_id": message_id},
        timeout=8,
    )
  except Exception:
    pass


def cek_notifikasi_otomatis_wib():
  sekarang_wib = datetime.now(WIB_TZ)
  if sekarang_wib.weekday() >= 5:
    return

  slot_jam = sekarang_wib.strftime("%H:%M")
  if slot_jam not in JADWAL_NOTIF_WIB:
    return

  kunci_slot = f"{sekarang_wib.strftime('%Y-%m-%d')} {slot_jam}"
  if kunci_slot in terkirim_slot_notif:
    return

  tujuan_chats = sorted(load_active_chats())
  if not tujuan_chats:
    return

  jadwal_acuan, fase_market, warning_teks = JADWAL_NOTIF_WIB[slot_jam]
  pesan_notif = tempel_footer(
      "⚡━━━━━━━━━━━━━━━━━━━━━━⚡\n"
      f"     🚨 *WARNING MARKET — {jadwal_acuan}*\n"
      "⚡━━━━━━━━━━━━━━━━━━━━━━⚡\n\n"
      f"🕒 *Jadwal Acuan* : {jadwal_acuan}\n"
      f"📍 *Fase Market* : {fase_market}\n\n"
      "⚠️ *Peringatan Reaksi Market* :\n"
      f"• {warning_teks}\n\n"
      "⚡━━━━━━━━━━━━━━━━━━━━━━⚡"
  )

  terkirim_ada = False
  for cid in tujuan_chats:
    try:
      kirim_pesan(cid, pesan_notif, parse_mode="Markdown")
      terkirim_ada = True
    except Exception as e:
      print(f"Error kirim notif otomatis ke {cid}:", e)

  if terkirim_ada:
    terkirim_slot_notif.add(kunci_slot)


def jalankan_analisa_antrean(user_id):
  antrean = user_photo_queue.pop(user_id, None)
  if not antrean or not antrean["photos"]:
    return

  chat_id = antrean["chat_id"]
  pair = antrean["pair"]
  photos = antrean["photos"]

  msg_tunggu_id = kirim_pesan(chat_id, "🔎 Mohon Tunggu, sedang menganalisa.....")
  hasil = analisa_vision_multi(photos, pair)
  kirim_pesan(chat_id, hasil, hasil_kb(pair), parse_mode="Markdown")
  hapus_pesan(chat_id, msg_tunggu_id)


def proses_sekali(offset):
  updates = requests.get(
      f"{TG_API}/getUpdates",
      params={"offset": offset, "timeout": TG_POLL_TIMEOUT_SECONDS},
      timeout=TG_POLL_TIMEOUT_SECONDS + 6,
  ).json()

  for item in updates.get("result", []):
    offset = item["update_id"] + 1

    if "message" in item:
      msg = item["message"]
      chat_id = msg["chat"]["id"]
      from_user = msg.get("from") or {}
      user_id = from_user.get("id", chat_id)
      save_active_chat(chat_id)

      if msg.get("text") == "/start":
        user_photo_queue.pop(user_id, None)
        user_tf_target.pop(user_id, None)
        kirim_pesan(
            chat_id,
            ambil_teks_start_user(user_id, from_user),
            menu_utama_kb(),
            parse_mode="Markdown",
        )

      elif "photo" in msg:
        target_tf = user_tf_target.get(user_id)
        if not target_tf:
          pair_tebak = user_market.get(user_id)
          if not pair_tebak:
            caption_pair = (msg.get("caption") or "").strip().upper()
            pair_tebak = "XAUUSD" if "XAU" in caption_pair else "BTCUSD"
          kirim_pesan(
              chat_id,
              "Silahkan pilih TF.",
              pilih_tf_kb(pair_tebak),
          )
          continue

        pair = user_market.get(user_id)
        if not pair:
          caption_pair = (msg.get("caption") or "").strip().upper()
          pair = "XAUUSD" if "XAU" in caption_pair else "BTCUSD"
          user_market[user_id] = pair

        file_id = msg["photo"][-1]["file_id"]
        file_info = requests.get(
            f"{TG_API}/getFile", params={"file_id": file_id}, timeout=12
        ).json()
        file_path = file_info["result"]["file_path"]
        img_bytes = requests.get(f"{TG_FILE_API}/{file_path}", timeout=15).content

        antrean = user_photo_queue.setdefault(
            user_id,
            {
                "chat_id": chat_id,
                "pair": pair,
                "target_tf": target_tf,
                "photos": [],
            },
        )
        antrean["chat_id"] = chat_id
        antrean["pair"] = pair
        antrean["target_tf"] = target_tf
        antrean["photos"].append(img_bytes)

        if len(antrean["photos"]) >= target_tf:
          jalankan_analisa_antrean(user_id)

    elif "callback_query" in item:
      cb = item["callback_query"]
      cb_id = cb["id"]
      cb_msg = cb.get("message") or {}
      chat_id = cb_msg.get("chat", {}).get("id")
      cb_msg_id = cb_msg.get("message_id")
      from_user = cb.get("from") or {}
      user_id = from_user.get("id", chat_id)
      data_cb = cb["data"]
      save_active_chat(chat_id)

      try:
        requests.post(
            f"{TG_API}/answerCallbackQuery",
            json={"callback_query_id": cb_id},
            timeout=6,
        )
      except Exception:
        pass

      if data_cb == "menu_utama":
        user_market.pop(user_id, None)
        user_tf_target.pop(user_id, None)
        user_photo_queue.pop(user_id, None)
        kirim_pesan(
            chat_id,
            TEKS_MENU_STANDAR,
            menu_utama_kb(),
            parse_mode="Markdown",
        )

      elif data_cb.startswith("market_"):
        pair = data_cb.split("_")[1]
        user_market[user_id] = pair
        user_tf_target.pop(user_id, None)
        user_photo_queue.pop(user_id, None)
        kirim_pesan(
            chat_id,
            f"✅ Pair *{pair}* dipilih.\nSilahkan pilih TF:",
            pilih_tf_kb(pair),
            parse_mode="Markdown",
        )

      elif data_cb.startswith("tf_"):
        hapus_pesan(chat_id, cb_msg_id)
        bagian = data_cb.split("_", 2)
        target_tf = int(bagian[1])
        pair = bagian[2] if len(bagian) > 2 else user_market.get(user_id, "BTCUSD")
        user_market[user_id] = pair
        user_tf_target[user_id] = target_tf
        user_photo_queue[user_id] = {
            "chat_id": chat_id,
            "pair": pair,
            "target_tf": target_tf,
            "photos": [],
        }
        kirim_pesan(
            chat_id,
            f"Silahkan kirim {target_tf} foto TimeFrime",
            antrean_tf_kb(pair, target_tf),
        )

      elif data_cb.startswith("reset_tf_"):
        hapus_pesan(chat_id, cb_msg_id)
        bagian = data_cb.split("_", 3)
        target_tf = int(bagian[2]) if len(bagian) > 2 else user_tf_target.get(user_id, 1)
        pair = bagian[3] if len(bagian) > 3 else user_market.get(user_id, "BTCUSD")
        user_market[user_id] = pair
        user_tf_target[user_id] = target_tf
        user_photo_queue[user_id] = {
            "chat_id": chat_id,
            "pair": pair,
            "target_tf": target_tf,
            "photos": [],
        }
        kirim_pesan(
            chat_id,
            f"Silahkan kirim {target_tf} foto TimeFrime",
            antrean_tf_kb(pair, target_tf),
        )

      elif data_cb.startswith("info_"):
        topik = data_cb.replace("info_", "", 1)
        info_teks = ambil_info_non_vision(topik)
        kirim_pesan(chat_id, info_teks, menu_utama_kb(), parse_mode="Markdown")

  cek_notifikasi_otomatis_wib()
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
