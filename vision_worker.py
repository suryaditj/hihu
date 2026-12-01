import base64
from datetime import datetime, timedelta, timezone
import io
import json
import os
import re
import time
import xml.etree.ElementTree as ET
from PIL import Image, ImageStat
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

PHOTO_COOLDOWN_SECONDS = float(
    os.environ.get("PHOTO_COOLDOWN_SECONDS", "1.5")
)
MAX_PHOTO_BYTES = int(os.environ.get("MAX_PHOTO_BYTES", str(12 * 1024 * 1024)))

DEFAULT_NEWS_US_URL = (
    "https://nfs.faireconomy.media/ff_calendar_thisweek.json"
)
WIB_TZ = timezone(timedelta(hours=7))

PESAN_PILIH_TF = "Silahkan pilih TF "
PESAN_PAIR_BERBEDA = "Pair berbeda, cocokan pair anda"

PAIR_ALIASES = {
    "XAUUSD": (
        "XAUUSD",
        "XAUUSDM",
        "XAU/USD",
        "GOLD",
        "GOLD / US DOLLAR",
        "GOLD VS US DOLLAR",
    ),
    "BTCUSD": (
        "BTCUSD",
        "BTCUSDM",
        "BTC/USD",
        "BITCOIN",
        "BTC / USD",
    ),
}

HARI_ID = {
    0: "Senin",
    1: "Selasa",
    2: "Rabu",
    3: "Kamis",
    4: "Jumat",
    5: "Sabtu",
    6: "Minggu",
}

BULAN_SINGKAT_ID = {
    1: "Jan",
    2: "Feb",
    3: "Mar",
    4: "Apr",
    5: "Mei",
    6: "Jun",
    7: "Jul",
    8: "Agu",
    9: "Sep",
    10: "Okt",
    11: "Nov",
    12: "Des",
}

JADWAL_BANK_HOLIDAY_US = {
    2026: [
        ("2026-01-01", "New Year's Day"),
        ("2026-01-19", "Martin Luther King Jr. Day"),
        ("2026-02-16", "Presidents' Day"),
        ("2026-05-25", "Memorial Day"),
        ("2026-06-19", "Juneteenth National Independence Day"),
        ("2026-07-04", "Independence Day"),
        ("2026-09-07", "Labor Day"),
        ("2026-10-12", "Columbus Day"),
        ("2026-11-11", "Veterans Day"),
        ("2026-11-26", "Thanksgiving Day"),
        ("2026-12-25", "Christmas Day"),
    ],
    2027: [
        ("2027-01-01", "New Year's Day"),
        ("2027-01-18", "Martin Luther King Jr. Day"),
        ("2027-02-15", "Presidents' Day"),
        ("2027-05-31", "Memorial Day"),
        ("2027-06-18", "Juneteenth National Independence Day (Observed)"),
        ("2027-07-05", "Independence Day (Observed)"),
        ("2027-09-06", "Labor Day"),
        ("2027-10-11", "Columbus Day"),
        ("2027-11-11", "Veterans Day"),
        ("2027-11-25", "Thanksgiving Day"),
        ("2027-12-24", "Christmas Day (Observed)"),
    ],
}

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
WINRATE_LEDGER_FILE = "winrate_ledger.json"

TEKS_MENU_STANDAR = (
    "📊 *PRIME CALL*\n"
    "Pilih menu di tombol bawah:"
)

DISCLAIMER_TEKS = "📛 _Disclaimer: Ini hanya analisa, bukan akurasi pasti._"
FOOTER_TEKS = "_prime call_ v1™"
TEKS_SIMPAN_RIWAYAT = (
    "Riwayat berhasil disimpan, cek di winrate untuk melihat riwayat"
)

user_market = {}
user_tf_target = {}
user_photo_queue = {}
user_last_photo_ts = {}
user_step_msgs = {}
terkirim_slot_notif = set()


def catat_pesan_langkah(user_id, chat_id, msg_id):
  if not user_id or not chat_id or not msg_id:
    return
  bucket = user_step_msgs.setdefault(user_id, {})
  ids = bucket.setdefault(chat_id, [])
  if msg_id not in ids:
    ids.append(msg_id)


def bersihkan_pesan_langkah(user_id, chat_id=None):
  bucket = user_step_msgs.get(user_id)
  if not bucket:
    return
  if chat_id is not None:
    ids = bucket.pop(chat_id, [])
    for mid in ids:
      hapus_pesan(chat_id, mid)
    if not bucket:
      user_step_msgs.pop(user_id, None)
  else:
    for cid, ids in list(bucket.items()):
      for mid in ids:
        hapus_pesan(cid, mid)
    user_step_msgs.pop(user_id, None)


def reset_sesi_user(user_id, bersihkan_chat=False):
  if bersihkan_chat:
    bersihkan_pesan_langkah(user_id)
  else:
    user_step_msgs.pop(user_id, None)
  user_market.pop(user_id, None)
  user_tf_target.pop(user_id, None)
  user_photo_queue.pop(user_id, None)


def deteksi_pair_dari_teks(teks):
  if not teks:
    return None
  upper_teks = str(teks).upper()
  compact = re.sub(r"[^A-Z0-9]+", "", upper_teks)
  for canonical, aliases in PAIR_ALIASES.items():
    for alias in aliases:
      alias_compact = re.sub(r"[^A-Z0-9]+", "", alias.upper())
      if alias_compact and alias_compact in compact:
        return canonical
  if re.search(r"\bXAU\b", upper_teks):
    return "XAUUSD"
  if re.search(r"\bBTC\b", upper_teks):
    return "BTCUSD"
  return None


def cek_gambar_chart_valid(img_bytes):
  if not img_bytes or len(img_bytes) < 512 or len(img_bytes) > MAX_PHOTO_BYTES:
    return False
  try:
    with Image.open(io.BytesIO(img_bytes)) as im:
      im.load()
      w, h = im.size
      if w < 150 or h < 150:
        return False
      rgb = im.convert("RGB").resize((160, 160))
      stat = ImageStat.Stat(rgb)
      avg_stddev = sum(stat.stddev) / 3.0
      if avg_stddev < 8.0:
        return False
    return True
  except Exception:
    return False


def format_tanggal_id(dt_obj):
  hari = HARI_ID.get(dt_obj.weekday(), "")
  bulan = BULAN_SINGKAT_ID.get(dt_obj.month, "")
  return f"{hari}, {dt_obj.day} {bulan} {dt_obj.year}"


def format_tanggal_jam_wib(dt_obj):
  return f"{format_tanggal_id(dt_obj)} pukul {dt_obj.strftime('%H:%M')} WIB"


def format_pesan_antrean_tf(target_tf):
  return (
      "💡 *Panduan:* Sebelum kirim foto chart, sebaiknya tunggu"
      " *pergantian menit timeframe* terlebih dahulu agar hasil analisa"
      " lebih bagus karena arah market bisa lebih jelas.\n\n"
      f"Silahkan kirim {target_tf} foto TimeFrime"
  )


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
              {"text": "💵 Cek DXY", "callback_data": "info_DXY"},
              {"text": "🛢️ Cek USOIL", "callback_data": "info_USOIL"},
          ],
          [
              {"text": "📊 XAU 24 Jam", "callback_data": "info_XAU_24H"},
              {"text": "🕒 Sesi XAUUSD", "callback_data": "info_SESI_XAU"},
          ],
          [
              {"text": "📰 Berita US", "callback_data": "info_NEWS_US"},
              {"text": "🏦 Bank Holiday", "callback_data": "info_BANK_HOLIDAY"},
          ],
          [
              {"text": "🏆 Cek Winrate", "callback_data": "info_WINRATE"},
          ],
      ]
  }


def kembali_ke_menu_kb():
  return {
      "inline_keyboard": [
          [{"text": "🏠 Kembali ke menu", "callback_data": "menu_utama"}],
      ]
  }


def pilih_tf_kb(pair):
  target_pair = pair or "XAUUSD"
  return {
      "inline_keyboard": [
          [
              {"text": "1TF", "callback_data": f"tf_1_{target_pair}"},
              {"text": "2TF", "callback_data": f"tf_2_{target_pair}"},
              {"text": "3TF", "callback_data": f"tf_3_{target_pair}"},
          ],
          [
              {"text": "⬅️ Ganti Pair", "callback_data": "ganti_pair"},
              {"text": "🏠 Kembali ke menu", "callback_data": "menu_utama"},
          ],
      ]
  }


def antrean_tf_kb(pair, target_tf):
  return {
      "inline_keyboard": [
          [
              {
                  "text": "❌ Batalkan",
                  "callback_data": f"batal_tf_{target_tf}_{pair}",
              },
              {"text": "🔄 Ganti TF", "callback_data": f"ganti_tf_{pair}"},
          ],
          [
              {"text": "⬅️ Ganti Pair", "callback_data": "ganti_pair"},
              {"text": "🏠 Kembali ke menu", "callback_data": "menu_utama"},
          ],
      ]
  }


def baris_tp_sl_kb(signal_id):
  return [
      {"text": "🏆 TP 1", "callback_data": f"wr_TP1_{signal_id}"},
      {"text": "🏆 TP 2", "callback_data": f"wr_TP2_{signal_id}"},
      {"text": "🏆 TP 3", "callback_data": f"wr_TP3_{signal_id}"},
      {"text": "🛑 SL", "callback_data": f"wr_SL_{signal_id}"},
  ]


def hasil_sinyal_kb(signal_id, pair):
  target_pair = pair or "XAUUSD"
  return {
      "inline_keyboard": [
          baris_tp_sl_kb(signal_id),
          [
              {"text": "⬅️ Ganti Pair", "callback_data": "ganti_pair"},
              {"text": "🔄 Ganti TF", "callback_data": f"ganti_tf_{target_pair}"},
              {"text": "🏠 Kembali ke menu", "callback_data": "menu_utama"},
          ],
      ]
  }


def pasca_winrate_kb(pair):
  target_pair = pair or "XAUUSD"
  return {
      "inline_keyboard": [
          [
              {"text": "⬅️ Ganti Pair", "callback_data": "ganti_pair"},
              {"text": "🔄 Ganti TF", "callback_data": f"ganti_tf_{target_pair}"},
              {"text": "🏠 Kembali ke menu", "callback_data": "menu_utama"},
          ],
      ]
  }


def _ekstrak_signal_id_dari_markup(reply_markup):
  if not isinstance(reply_markup, dict):
    return None
  for baris in reply_markup.get("inline_keyboard") or []:
    if not isinstance(baris, list):
      continue
    for tombol in baris:
      if not isinstance(tombol, dict):
        continue
      cb_data = str(tombol.get("callback_data") or "")
      m = re.match(r"^wr_(?:TP1|TP2|TP3|SL)_(.+)$", cb_data)
      if m:
        return m.group(1)
  return None


def _adalah_kartu_analisa(cb_msg):
  if not isinstance(cb_msg, dict):
    return False
  teks = str(cb_msg.get("text") or "")
  if "SINYAL" in teks and "Timeframe" in teks:
    return True
  return _ekstrak_signal_id_dari_markup(cb_msg.get("reply_markup")) is not None


def _adalah_pesan_info(cb_msg):
  if not isinstance(cb_msg, dict):
    return False
  teks = str(cb_msg.get("text") or "")
  penanda_info = (
      "INFO MARKET",
      "RINGKASAN 24 JAM",
      "SESI ZONA WAKTU",
      "BERITA & KALENDER EKONOMI US",
      "JADWAL US BANK HOLIDAY",
      "RINGKASAN WINRATE",
  )
  return any(penanda in teks for penanda in penanda_info)


def _markup_setelah_klik_navigasi_kartu(cb_msg):
  sig_id = _ekstrak_signal_id_dari_markup((cb_msg or {}).get("reply_markup"))
  if sig_id:
    return {"inline_keyboard": [baris_tp_sl_kb(sig_id)]}
  return {"inline_keyboard": []}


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


def load_winrate_ledger():
  if os.path.exists(WINRATE_LEDGER_FILE):
    try:
      with open(WINRATE_LEDGER_FILE, "r", encoding="utf-8") as f:
        data = json.load(f)
        if isinstance(data, dict) and isinstance(data.get("signals"), list):
          return data
    except Exception:
      pass
  return {"signals": []}


def save_winrate_ledger(ledger):
  with open(WINRATE_LEDGER_FILE, "w", encoding="utf-8") as f:
    json.dump(ledger, f, ensure_ascii=False, indent=2)


def catat_sinyal_winrate(chat_id, user_id, pair, arah_sinyal):
  sekarang_wib = datetime.now(WIB_TZ)
  sig_id = f"{int(sekarang_wib.timestamp())}_{user_id}_{len(load_winrate_ledger()['signals']) + 1}"
  ledger = load_winrate_ledger()
  ledger["signals"].append({
      "id": sig_id,
      "chat_id": str(chat_id),
      "user_id": str(user_id),
      "pair": pair.upper(),
      "direction": arah_sinyal.upper(),
      "created_ts": int(sekarang_wib.timestamp()),
      "created_wib": sekarang_wib.strftime("%Y-%m-%d %H:%M WIB"),
      "outcome": None,
      "updated_wib": None,
  })
  save_winrate_ledger(ledger)
  return sig_id


def cari_pair_sinyal_winrate(signal_id):
  ledger = load_winrate_ledger()
  for item in ledger.get("signals") or []:
    if item.get("id") == signal_id:
      return str(item.get("pair") or "XAUUSD").upper()
  return "XAUUSD"


def tandai_hasil_winrate(signal_id, outcome):
  outcome_bersih = outcome.upper()
  if outcome_bersih not in ("TP1", "TP2", "TP3", "SL"):
    return False
  ledger = load_winrate_ledger()
  sekarang_wib = datetime.now(WIB_TZ).strftime("%Y-%m-%d %H:%M WIB")
  for item in ledger["signals"]:
    if item.get("id") == signal_id:
      if item.get("outcome") is not None:
        return True
      item["outcome"] = outcome_bersih
      item["updated_wib"] = sekarang_wib
      save_winrate_ledger(ledger)
      return True
  return False


def ekstrak_arah_sinyal(teks_hasil):
  m = re.search(r"\b(BUY|SELL)\b", teks_hasil or "", flags=re.IGNORECASE)
  return m.group(1).upper() if m else "SIGNAL"


def tempel_footer_dengan_update(teks):
  teks = (teks or "").strip()
  waktu_wib = datetime.now(WIB_TZ).strftime("%H:%M WIB")
  garis = "⚡━━━━━━━━━━━━━━━━━━━━━━⚡"
  teks = re.sub(r"\n*\s*Update\s+\d{2}:\d{2}\s+WIB\s*\n*", "\n\n", teks).strip()
  if teks.endswith(garis):
    teks = teks[: -len(garis)].rstrip()
  return f"{teks}\n\nUpdate {waktu_wib}\n{garis}\n\n{FOOTER_TEKS}"


def bersihkan_teks_akhir_vision(teks):
  teks = (teks or "").strip()
  if teks == PESAN_PAIR_BERBEDA:
    return PESAN_PAIR_BERBEDA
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
      r"\s*(?:-|\u2014|\u2013)?\s*ANALYSIS\b",
      "",
      teks,
      count=1,
      flags=re.IGNORECASE,
  )
  teks = re.sub(
      r"(\*SINYAL\*\s*:\s*[^\n]+)\n(\*Timeframe\*)",
      r"\1\n\n\2",
      teks,
  )
  garis = "⚡━━━━━━━━━━━━━━━━━━━━━━⚡"
  if teks.endswith(garis):
    teks = teks[: -len(garis)].rstrip()
  teks = re.sub(
      r"\n*\s*(?:📛\s*)?_?\*?Disclaimer\*?\s*:[^\n]*",
      "",
      teks,
      flags=re.IGNORECASE,
  ).strip()
  teks = f"{teks}\n\n{DISCLAIMER_TEKS}"
  return tempel_footer_dengan_update(teks)


def _ekstrak_teks_dari_respons(data):
  if not isinstance(data, dict):
    return ""

  choices = data.get("choices") or []
  if choices and isinstance(choices[0], dict):
    msg = choices[0].get("message") or {}
    if isinstance(msg, dict):
      teks = msg.get("content")
      if isinstance(teks, str) and teks.strip():
        return teks.strip()
      if isinstance(teks, list):
        gabung = "".join(
            part.get("text", "")
            for part in teks
            if isinstance(part, dict)
            and part.get("type") in ("text", "output_text", None)
            and not part.get("thought")
        ).strip()
        if gabung:
          return gabung
        gabung_semua_list = "".join(
            part.get("text", "")
            for part in teks
            if isinstance(part, dict) and isinstance(part.get("text"), str)
        ).strip()
        if gabung_semua_list:
          return gabung_semua_list

    delta_teks = ((choices[0].get("delta") or {}).get("content"))
    if isinstance(delta_teks, str) and delta_teks.strip():
      return delta_teks.strip()

  output_items = data.get("output") or []
  if isinstance(output_items, list):
    out_parts = []
    for item in output_items:
      if not isinstance(item, dict):
        continue
      if isinstance(item.get("text"), str) and item.get("text").strip():
        out_parts.append(item["text"].strip())
      for c in item.get("content") or []:
        if isinstance(c, dict) and isinstance(c.get("text"), str):
          out_parts.append(c["text"])
    gabung_out = "".join(out_parts).strip()
    if gabung_out:
      return gabung_out

  candidates = data.get("candidates") or []
  if candidates and isinstance(candidates[0], dict):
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
  if res.status_code >= 400:
    detail_body = re.sub(r"\s+", " ", res.text or "").strip()[:180]
    raise requests.HTTPError(
        f"HTTP {res.status_code} ({model_name}): {detail_body}",
        response=res,
    )
  teks = _ekstrak_teks_dari_respons(res.json())
  if not teks:
    raise ValueError(f"Respons kosong dari {endpoint_url} ({model_name})")
  return bersihkan_teks_akhir_vision(teks)


def analisa_vision_multi(img_bytes_list, pair):
  jumlah_tf = len(img_bytes_list)
  label_mode = (
      f"MULTI-TF ({jumlah_tf} CHART)"
      if jumlah_tf > 1
      else "1TF CHART"
  )
  catatan_tp_sl = (
      " Untuk SL serta TP 1, TP 2, dan TP 3, tentukan sendiri secara alami"
      " sesuai struktur market, level SNR/SND/FVG/BOS, dan kondisi chart yang"
      " terlihat tanpa aturan patokan jarak atau batas pip tertentu."
  )
  catatan_trend_tf = (
      " Baik di TF kecil maupun TF besar, saat market mengalami trend"
      " (naik atau turun), tetap baca peluang BUY atau SELL yang selaras"
      " struktur beserta TP 1-3 sesuai pembacaan chart dan syarat batal"
      " jelas di TF terkecil."
  )
  catatan_variasi_konfirmasi = (
      " Pada '⚠️ *Catatan entry* :', sesuaikan tanda konfirmasi visual dengan"
      " kondisi candle dan struktur chart yang benar-benar terlihat saat"
      " itu—misalnya candle bearish/bullish penegas, pullback yang mulai"
      " melemah/tertahan, penolakan/gagal menembus level, atau penutupan"
      " body candle—dan jangan selalu memakai rejection wick apabila tidak"
      " dominan atau tidak sesuai kondisi chart; variasikan secara alami"
      " antar-analisa sesuai fakta chart."
  )
  prompt = (
      f"Analisa {jumlah_tf} chart {pair} memakai SMC/SND/SNR/FVG/BOS secara"
      " alami sesuai pembacaan chart. Pastikan label/pair pada chart cocok"
      f" dengan {pair}; jika ada chart yang jelas milik pair lain, balas tepat"
      f" '{PESAN_PAIR_BERBEDA}'. Biarkan angka harga apa adanya sesuai"
      " pembacaan alami pada chart tanpa memaksa desimal tertentu atau"
      " pembulatan buatan, baik pada Entry, SL, TP 1-3, maupun saat"
      " disebut pada Catatan entry dan Reason entry. Utamakan pembacaan"
      " zona/area Entry secara cermat sesuai struktur/zona yang memang ada"
      " di chart: berikan HANYA satu pilihan entry utama (tanpa Low"
      " Risk/High Risk) dengan zona entry alami sesuai kondisi market"
      " (rentang zona bila di chart memang ada zona/area yang relevan,"
      " atau satu level spesifik bila struktur di chart memang satu titik"
      " tanpa memaksa kaku). Selaraskan arah dari TF besar ke TF kecil"
      " (jika multi-TF), utamakan arah searah tren bila tersedia,"
      " hindari memaksakan BUY di pucuk yang tertahan/melemah, baca koreksi"
      " turun untuk SELL terukur sampai tanda turun berhenti, bedakan koreksi"
      " sementara vs pembalikan kuat."
      f"{catatan_tp_sl}{catatan_trend_tf}{catatan_variasi_konfirmasi} Wajib"
      " pilih arah tegas 🔴 SELL atau 🟢 BUY (dilarang WAIT). Label '⚠️"
      " *Catatan entry* :' wajib simpel dan berisi tepat 2 kalimat memakai"
      " titik (.) saja tanpa titik koma (;): Kalimat 1 mengikuti pola"
      " 'Tunggu [tanda konfirmasi spesifik yang sesuai kondisi chart saat"
      " ini] di area [Entry] pada zona [TF paling kecil & zona/level"
      " acuan]. Kalimat 2 mengikuti pola 'Batal jika [TF paling kecil] candle"
      " [bearish/bullish] close di [atas/bawah] [level invalidasi/struktur"
      " spesifik yang logis sesuai arah sinyal dan berbeda dari SL].' Pada"
      " '📌 *Reason Entry* :', jelaskan secara simpel dan singkat kondisi"
      f" market dari {jumlah_tf} TF secara berurutan dari TF terbesar ke TF"
      " terkecil (1 kalimat ringkas per TF). Tanpa bertele-tele, tanpa"
      " kalimat contoh statis, dan tanpa daftar 'Chart TF #...' di akhir."
      " Ikuti persis format:\n"
      "⚡━━━━━━━━━━━━━━━━━━━━━━⚡\n"
      f"📈 *{pair}* — *{label_mode}*\n"
      "⚡━━━━━━━━━━━━━━━━━━━━━━⚡\n"
      "🛜 *SINYAL* : 🔴 SELL\n"
      "🕒 *Timeframe* : [TF terdeteksi dipisah ' • ']\n\n"
      "🎯 *Entry* : [zona atau level alami dari chart]\n"
      "🛑 *SL* : [level alami dari chart]\n"
      "🏆 *TP 1* : [level alami dari chart]\n"
      "🏆 *TP 2* : [level alami dari chart]\n"
      "🏆 *TP 3* : [level alami dari chart]\n\n"
      "⚠️ *Catatan entry* : Tunggu [tanda konfirmasi sesuai kondisi chart] di area [Entry] pada zona [TF paling kecil & zona/level acuan]. Batal jika [TF paling kecil] candle [bearish/bullish] close di [atas/bawah] [level batal spesifik selain SL].\n"
      "┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄\n"
      "🔰 *Propabilitas* : [angka]%\n"
      "📌 *Reason Entry* :\n"
      "[penjelasan simpel kondisi market dari masing-masing TF secara berurutan dari TF besar ke TF kecil]\n\n"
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
      ringkasan_err = re.sub(
          r"\s+", " ", f"Utama: {err_utama} | Fallback: {err_cadangan}"
      ).strip()[:240]

  return tempel_footer_dengan_update(
      f"Gagal membaca hasil analisa dari model AI Vision.\n({ringkasan_err})"
  )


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

        return tempel_footer_dengan_update(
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

  return tempel_footer_dengan_update(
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

  return tempel_footer_dengan_update(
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

      return tempel_footer_dengan_update(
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

  return tempel_footer_dengan_update(
      "⚡━━━━━━━━━━━━━━━━━━━━━━⚡\n"
      "     💵 *INFO MARKET — DXY*\n"
      "⚡━━━━━━━━━━━━━━━━━━━━━━⚡\n\n"
      f"⚠️ Gagal mengambil data DXY: {last_err}\n\n"
      "⚡━━━━━━━━━━━━━━━━━━━━━━⚡"
  )


def ambil_info_usoil_oilprice():
  if not OILPRICE_API_KEY:
    return tempel_footer_dengan_update(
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
      return tempel_footer_dengan_update(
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

    return tempel_footer_dengan_update(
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
    return tempel_footer_dengan_update(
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
    return tempel_footer_dengan_update(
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
      return tempel_footer_dengan_update(
          "⚡━━━━━━━━━━━━━━━━━━━━━━⚡\n"
          "     📰 *BERITA & KALENDER EKONOMI US*\n"
          "⚡━━━━━━━━━━━━━━━━━━━━━━⚡\n\n"
          f"{ringkasan}\n\n"
          "⚡━━━━━━━━━━━━━━━━━━━━━━⚡"
      )

    return tempel_footer_dengan_update(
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
      return tempel_footer_dengan_update(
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
  return tempel_footer_dengan_update(
      "⚡━━━━━━━━━━━━━━━━━━━━━━⚡\n"
      "     📰 *BERITA & KALENDER EKONOMI US*\n"
      "⚡━━━━━━━━━━━━━━━━━━━━━━⚡\n\n"
      f"{cuplikan}\n\n"
      "⚡━━━━━━━━━━━━━━━━━━━━━━⚡"
  )


def ambil_info_bank_holiday_us():
  sekarang_wib = datetime.now(WIB_TZ)
  tahun_ini = sekarang_wib.year
  tgl_iso = sekarang_wib.strftime("%Y-%m-%d")

  daftar_tahun = JADWAL_BANK_HOLIDAY_US.get(tahun_ini) or (
      JADWAL_BANK_HOLIDAY_US.get(2026) or []
  )
  daftar_gabung = list(daftar_tahun)
  if tahun_ini + 1 in JADWAL_BANK_HOLIDAY_US:
    daftar_gabung.extend(JADWAL_BANK_HOLIDAY_US[tahun_ini + 1])

  libur_hari_ini = [
      nama for tgl, nama in daftar_tahun if tgl == tgl_iso
  ]
  if libur_hari_ini:
    status_hari_ini = f"Libur Bank US ({', '.join(libur_hari_ini)})"
  else:
    status_hari_ini = "Normal (Bukan Libur Bank US)"

  libur_terdekat = None
  for tgl_str, nama_libur in daftar_gabung:
    try:
      dt_libur = datetime.strptime(tgl_str, "%Y-%m-%d").replace(tzinfo=WIB_TZ)
      if dt_libur.date() >= sekarang_wib.date():
        libur_terdekat = f"{format_tanggal_id(dt_libur)} — {nama_libur}"
        break
    except ValueError:
      continue

  teks_terdekat = libur_terdekat or "Belum ada jadwal lanjutan terdaftar"

  baris_kalender = []
  for tgl_str, nama_libur in daftar_tahun:
    try:
      dt_libur = datetime.strptime(tgl_str, "%Y-%m-%d").replace(tzinfo=WIB_TZ)
      baris_kalender.append(f"• {format_tanggal_id(dt_libur)} — {nama_libur}")
    except ValueError:
      baris_kalender.append(f"• {tgl_str} — {nama_libur}")

  kalender_teks = "\n".join(baris_kalender)

  return tempel_footer_dengan_update(
      "⚡━━━━━━━━━━━━━━━━━━━━━━⚡\n"
      f"     🏦 *JADWAL US BANK HOLIDAY {tahun_ini}*\n"
      "⚡━━━━━━━━━━━━━━━━━━━━━━⚡\n\n"
      f"📅 *Status Hari Ini* : {status_hari_ini}\n"
      f"📌 *Libur Terdekat* : {teks_terdekat}\n\n"
      f"🗓️ *Kalender Libur Bank US {tahun_ini}* :\n"
      f"{kalender_teks}\n\n"
      "💡 *Dampak ke XAUUSD & BTCUSD* :\n"
      "• 🥇 *XAUUSD* : Likuiditas sesi AS & overlap London–NY cenderung"
      " menipis, pergerakan rawan lebih lambat/terkotak atau lonjakan tipis"
      " akibat order kecil, *spread* bisa melebar, dan tren sering tertahan"
      " hingga hari kerja penuh berikutnya.\n"
      "• ₿ *BTCUSD* : Tetap jalan 24/7 saat bank AS libur, sering kali jadi"
      " pelampiasan likuiditas atau ayunan mendadak saat pasar tradisional"
      " sepi—waspada *liquidity sweep* dan *fake breakout* di sekitar area"
      " SNR/SND/FVG.\n\n"
      "⚡━━━━━━━━━━━━━━━━━━━━━━⚡"
  )


def _ambil_dt_sinyal_wib(item, sekarang_wib):
  ts_val = item.get("created_ts")
  if isinstance(ts_val, (int, float)):
    return datetime.fromtimestamp(ts_val, tz=WIB_TZ)
  raw_wib = str(item.get("created_wib") or "").strip()
  if raw_wib:
    bersih = raw_wib.replace(" WIB", "").strip()
    for fmt in ("%Y-%m-%d %H:%M", "%Y-%m-%d %H:%M:%S"):
      try:
        return datetime.strptime(bersih, fmt).replace(tzinfo=WIB_TZ)
      except ValueError:
        continue
  return sekarang_wib


def ambil_ringkasan_winrate():
  sekarang_wib = datetime.now(WIB_TZ)
  ledger = load_winrate_ledger()
  sinyal_list = ledger.get("signals") or []

  total_tercatat = len(sinyal_list)
  tp1_count = 0
  tp2_count = 0
  tp3_count = 0
  sl_count = 0
  pending_count = 0

  per_pair = {
      "XAUUSD": {"total": 0, "tp": 0, "sl": 0, "pending": 0},
      "BTCUSD": {"total": 0, "tp": 0, "sl": 0, "pending": 0},
  }
  per_hari = {}
  dt_list = []

  for item in sinyal_list:
    dt_wib = _ambil_dt_sinyal_wib(item, sekarang_wib)
    dt_list.append(dt_wib)

    pair = str(item.get("pair") or "").upper()
    outcome = str(item.get("outcome") or "").upper()

    is_tp = outcome in ("TP1", "TP2", "TP3")
    is_sl = outcome == "SL"

    if outcome == "TP1":
      tp1_count += 1
    elif outcome == "TP2":
      tp2_count += 1
    elif outcome == "TP3":
      tp3_count += 1
    elif is_sl:
      sl_count += 1
    else:
      pending_count += 1

    if pair in per_pair:
      per_pair[pair]["total"] += 1
      if is_tp:
        per_pair[pair]["tp"] += 1
      elif is_sl:
        per_pair[pair]["sl"] += 1
      else:
        per_pair[pair]["pending"] += 1

    tgl_key = dt_wib.strftime("%Y-%m-%d")
    if tgl_key not in per_hari:
      per_hari[tgl_key] = {
          "dt": dt_wib,
          "total": 0,
          "XAUUSD": 0,
          "BTCUSD": 0,
          "tp": 0,
          "sl": 0,
          "pending": 0,
      }
    per_hari[tgl_key]["total"] += 1
    if pair in ("XAUUSD", "BTCUSD"):
      per_hari[tgl_key][pair] += 1
    if is_tp:
      per_hari[tgl_key]["tp"] += 1
    elif is_sl:
      per_hari[tgl_key]["sl"] += 1
    else:
      per_hari[tgl_key]["pending"] += 1

  total_tp = tp1_count + tp2_count + tp3_count
  total_selesai = total_tp + sl_count
  winrate_pct = (total_tp / total_selesai * 100.0) if total_selesai > 0 else 0.0

  update_rekap_teks = (
      f"{format_tanggal_id(sekarang_wib)} | {sekarang_wib.strftime('%H:%M WIB')}"
  )

  baris_pair = []
  for kode_pair, emoji_pair in [("XAUUSD", "🥇"), ("BTCUSD", "₿")]:
    p_data = per_pair[kode_pair]
    p_tot = p_data["total"]
    p_tp = p_data["tp"]
    p_sl = p_data["sl"]
    p_pending = p_data["pending"]
    p_selesai = p_tp + p_sl
    p_wr = (p_tp / p_selesai * 100.0) if p_selesai > 0 else 0.0
    baris_pair.append(
        f"• {emoji_pair} *{kode_pair}* : {p_wr:.1f}% | Total {p_tot} Entry •"
        f" {p_tp} TP • {p_sl} SL • {p_pending} Belum Ditandai"
    )

  if per_hari:
    baris_harian = []
    for tgl_key in sorted(per_hari.keys()):
      h_data = per_hari[tgl_key]
      tgl_label = format_tanggal_id(h_data["dt"])
      baris_harian.append(
          f"• {tgl_label} : {h_data['total']} entry (XAUUSD:"
          f" {h_data['XAUUSD']} • BTCUSD: {h_data['BTCUSD']}) •"
          f" {h_data['tp']} TP • {h_data['sl']} SL • {h_data['pending']} Belum"
          " Ditandai"
      )
    harian_teks = "\n".join(baris_harian)
  else:
    harian_teks = "• Belum ada rincian entry harian tercatat"

  if dt_list:
    dt_mulai = min(dt_list)
    ringkasan_total_teks = (
        f"Total {total_tercatat} entry tercatat dari"
        f" {format_tanggal_jam_wib(dt_mulai)} hingga"
        f" {format_tanggal_jam_wib(sekarang_wib)}."
    )
  else:
    ringkasan_total_teks = (
        f"Total {total_tercatat} entry tercatat hingga"
        f" {format_tanggal_jam_wib(sekarang_wib)}."
    )

  return tempel_footer_dengan_update(
      "⚡━━━━━━━━━━━━━━━━━━━━━━⚡\n"
      "  🏆  *RINGKASAN WINRATE*  🏆\n"
      "⚡━━━━━━━━━━━━━━━━━━━━━━⚡\n\n"
      f"🕒 *Update Rekap* : {update_rekap_teks}\n\n"
      f"📈 *Winrate Total* : {winrate_pct:.1f}%\n"
      f"• *Total Tercatat* : {total_tercatat} sinyal\n"
      f"• *Profit TP 1–3* : {total_tp} • TP1: {tp1_count} | TP2:"
      f" {tp2_count} | TP3: {tp3_count}\n"
      f"• *Lose (SL)* : {sl_count}\n"
      f"• *Belum Ditandai* : {pending_count} sinyal\n\n"
      "📊 *Rincian Per Pair* :\n"
      f"{baris_pair[0]}\n"
      f"{baris_pair[1]}\n\n"
      "🗓️ *Rincian Per Hari & Tanggal* :\n"
      f"{harian_teks}\n\n"
      "📌 *Ringkasan Total Entry* :\n"
      f"{ringkasan_total_teks}\n\n"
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
  if topik == "BANK_HOLIDAY":
    return ambil_info_bank_holiday_us()
  if topik == "WINRATE":
    return ambil_ringkasan_winrate()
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


def edit_pesan_teks(chat_id, message_id, text, reply_markup=None, parse_mode=None):
  if not chat_id or not message_id:
    return
  body = {
      "chat_id": chat_id,
      "message_id": message_id,
      "text": text[:4000],
      "reply_markup": reply_markup or {"inline_keyboard": []},
  }
  if parse_mode:
    body["parse_mode"] = parse_mode
  try:
    resp = requests.post(f"{TG_API}/editMessageText", json=body, timeout=10)
    if resp.status_code == 400 and parse_mode:
      body.pop("parse_mode", None)
      requests.post(f"{TG_API}/editMessageText", json=body, timeout=10)
  except Exception:
    pass


def edit_reply_markup(chat_id, message_id, reply_markup=None):
  if not chat_id or not message_id:
    return
  try:
    requests.post(
        f"{TG_API}/editMessageReplyMarkup",
        json={
            "chat_id": chat_id,
            "message_id": message_id,
            "reply_markup": reply_markup or {"inline_keyboard": []},
        },
        timeout=8,
    )
  except Exception:
    pass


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
  pesan_notif = tempel_footer_dengan_update(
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
    reset_sesi_user(user_id, bersihkan_chat=True)
    return

  chat_id = antrean["chat_id"]
  pair = antrean["pair"]
  photos = antrean["photos"]

  bersihkan_pesan_langkah(user_id, chat_id)
  msg_tunggu_id = kirim_pesan(chat_id, "🔎 Mohon Tunggu, sedang menganalisa.....")
  try:
    hasil = analisa_vision_multi(photos, pair)
    if hasil.strip() == PESAN_PAIR_BERBEDA:
      kirim_pesan(chat_id, PESAN_PAIR_BERBEDA, kembali_ke_menu_kb())
      return
    arah_sinyal = ekstrak_arah_sinyal(hasil)
    signal_id = catat_sinyal_winrate(chat_id, user_id, pair, arah_sinyal)
    kirim_pesan(
        chat_id,
        hasil,
        hasil_sinyal_kb(signal_id, pair),
        parse_mode="Markdown",
    )
  finally:
    hapus_pesan(chat_id, msg_tunggu_id)
    reset_sesi_user(user_id)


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
        bersihkan_pesan_langkah(user_id, chat_id)
        reset_sesi_user(user_id)
        mid = kirim_pesan(
            chat_id,
            ambil_teks_start_user(user_id, from_user),
            menu_utama_kb(),
            parse_mode="Markdown",
        )
        catat_pesan_langkah(user_id, chat_id, mid)

      elif "photo" in msg:
        pair = user_market.get(user_id)
        target_tf = user_tf_target.get(user_id)

        if not pair or not target_tf:
          now_ts = time.monotonic()
          last_ts = user_last_photo_ts.get(user_id, 0.0)
          if PHOTO_COOLDOWN_SECONDS > 0 and last_ts > 0 and (now_ts - last_ts) < PHOTO_COOLDOWN_SECONDS:
            kirim_pesan(
                chat_id,
                "Terlalu cepat mengirim foto, beri jeda sebentar lalu kirim ulang.",
            )
            continue
          user_last_photo_ts[user_id] = now_ts
          mid = kirim_pesan(
              chat_id,
              PESAN_PILIH_TF,
              pilih_tf_kb(pair or "XAUUSD"),
          )
          catat_pesan_langkah(user_id, chat_id, mid)
          continue

        antrean_saat_ini = user_photo_queue.get(user_id) or {}
        jumlah_terkumpul = len(antrean_saat_ini.get("photos") or [])
        if jumlah_terkumpul >= target_tf:
          now_ts = time.monotonic()
          last_ts = user_last_photo_ts.get(user_id, 0.0)
          if PHOTO_COOLDOWN_SECONDS > 0 and last_ts > 0 and (now_ts - last_ts) < PHOTO_COOLDOWN_SECONDS:
            kirim_pesan(
                chat_id,
                "Terlalu cepat mengirim foto, beri jeda sebentar lalu kirim ulang.",
            )
            continue
          user_last_photo_ts[user_id] = now_ts
          kirim_pesan(
              chat_id,
              f"Jumlah foto sudah melebihi {target_tf}TF yang dipilih.",
              antrean_tf_kb(pair, target_tf),
          )
          continue

        file_id = msg["photo"][-1]["file_id"]
        file_info = requests.get(
            f"{TG_API}/getFile", params={"file_id": file_id}, timeout=12
        ).json()
        file_path = file_info["result"]["file_path"]
        img_bytes = requests.get(f"{TG_FILE_API}/{file_path}", timeout=15).content

        if not cek_gambar_chart_valid(img_bytes):
          now_ts = time.monotonic()
          last_ts = user_last_photo_ts.get(user_id, 0.0)
          if PHOTO_COOLDOWN_SECONDS > 0 and last_ts > 0 and (now_ts - last_ts) < PHOTO_COOLDOWN_SECONDS:
            kirim_pesan(
                chat_id,
                "Terlalu cepat mengirim foto, beri jeda sebentar lalu kirim ulang.",
            )
            continue
          user_last_photo_ts[user_id] = now_ts
          kirim_pesan(
              chat_id,
              "Foto bukan chart trading yang jelas, kirim screenshot chart yang valid.",
              antrean_tf_kb(pair, target_tf),
          )
          continue

        teks_label_foto = " ".join(
            part for part in (msg.get("caption"), msg.get("text")) if part
        )
        detected_pair = deteksi_pair_dari_teks(teks_label_foto)
        if detected_pair and detected_pair != pair:
          now_ts = time.monotonic()
          last_ts = user_last_photo_ts.get(user_id, 0.0)
          if PHOTO_COOLDOWN_SECONDS > 0 and last_ts > 0 and (now_ts - last_ts) < PHOTO_COOLDOWN_SECONDS:
            kirim_pesan(
                chat_id,
                "Terlalu cepat mengirim foto, beri jeda sebentar lalu kirim ulang.",
            )
            continue
          user_last_photo_ts[user_id] = now_ts
          kirim_pesan(chat_id, PESAN_PAIR_BERBEDA)
          continue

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

        if len(antrean["photos"]) == 1:
          bersihkan_pesan_langkah(user_id, chat_id)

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

      is_wr_callback = data_cb.startswith("wr_")
      is_kartu = _adalah_kartu_analisa(cb_msg)
      is_info = _adalah_pesan_info(cb_msg)
      is_pesan_tetap = is_kartu or is_info

      if not is_wr_callback:
        markup_baru = (
            _markup_setelah_klik_navigasi_kartu(cb_msg)
            if is_kartu
            else {"inline_keyboard": []}
        )
        edit_reply_markup(chat_id, cb_msg_id, markup_baru)

      try:
        requests.post(
            f"{TG_API}/answerCallbackQuery",
            json={"callback_query_id": cb_id},
            timeout=6,
        )
      except Exception:
        pass

      if data_cb == "menu_utama":
        bersihkan_pesan_langkah(user_id, chat_id)
        if cb_msg_id and not is_pesan_tetap:
          hapus_pesan(chat_id, cb_msg_id)
        reset_sesi_user(user_id)
        mid = kirim_pesan(
            chat_id,
            TEKS_MENU_STANDAR,
            menu_utama_kb(),
            parse_mode="Markdown",
        )
        catat_pesan_langkah(user_id, chat_id, mid)

      elif data_cb == "ganti_pair":
        bersihkan_pesan_langkah(user_id, chat_id)
        if cb_msg_id and not is_pesan_tetap:
          hapus_pesan(chat_id, cb_msg_id)
        reset_sesi_user(user_id)
        mid = kirim_pesan(
            chat_id,
            "Silahkan pilih pair:",
            {
                "inline_keyboard": [
                    [
                        {"text": "🥇 XAUUSD", "callback_data": "market_XAUUSD"},
                        {"text": "₿ BTCUSD", "callback_data": "market_BTCUSD"},
                    ],
                    [
                        {
                            "text": "🏠 Kembali ke menu",
                            "callback_data": "menu_utama",
                        }
                    ],
                ]
            },
        )
        catat_pesan_langkah(user_id, chat_id, mid)

      elif data_cb.startswith("ganti_tf_"):
        pair = data_cb.split("_", 2)[2].upper()
        bersihkan_pesan_langkah(user_id, chat_id)
        if cb_msg_id and not is_pesan_tetap:
          hapus_pesan(chat_id, cb_msg_id)
        user_market[user_id] = pair
        user_tf_target.pop(user_id, None)
        user_photo_queue.pop(user_id, None)
        mid = kirim_pesan(
            chat_id,
            f"✅ Pair *{pair}*.\nSilahkan pilih TF:",
            pilih_tf_kb(pair),
            parse_mode="Markdown",
        )
        catat_pesan_langkah(user_id, chat_id, mid)

      elif data_cb.startswith("market_"):
        pair = data_cb.split("_", 1)[1].upper()
        bersihkan_pesan_langkah(user_id, chat_id)
        if cb_msg_id and not is_pesan_tetap:
          hapus_pesan(chat_id, cb_msg_id)
        reset_sesi_user(user_id)
        user_market[user_id] = pair
        mid = kirim_pesan(
            chat_id,
            f"✅ Pair *{pair}* dipilih.\nSilahkan pilih TF:",
            pilih_tf_kb(pair),
            parse_mode="Markdown",
        )
        catat_pesan_langkah(user_id, chat_id, mid)

      elif data_cb.startswith("tf_"):
        bagian = data_cb.split("_", 2)
        target_tf = int(bagian[1])
        pair = (
            bagian[2].upper()
            if len(bagian) > 2
            else user_market.get(user_id, "XAUUSD")
        )
        bersihkan_pesan_langkah(user_id, chat_id)
        if cb_msg_id and not is_pesan_tetap:
          hapus_pesan(chat_id, cb_msg_id)
        user_market[user_id] = pair
        user_tf_target[user_id] = target_tf
        user_photo_queue[user_id] = {
            "chat_id": chat_id,
            "pair": pair,
            "target_tf": target_tf,
            "photos": [],
        }
        mid = kirim_pesan(
            chat_id,
            format_pesan_antrean_tf(target_tf),
            antrean_tf_kb(pair, target_tf),
            parse_mode="Markdown",
        )
        catat_pesan_langkah(user_id, chat_id, mid)

      elif data_cb.startswith("batal_tf_"):
        bersihkan_pesan_langkah(user_id, chat_id)
        if cb_msg_id and not is_pesan_tetap:
          hapus_pesan(chat_id, cb_msg_id)
        reset_sesi_user(user_id)
        kirim_pesan(
            chat_id,
            "Analisa dibatalkan.",
            kembali_ke_menu_kb(),
        )

      elif data_cb.startswith("wr_"):
        bagian = data_cb.split("_", 2)
        if len(bagian) == 3:
          outcome_kode = bagian[1]
          sig_id = bagian[2]
          pair_sinyal = cari_pair_sinyal_winrate(sig_id)
          tandai_hasil_winrate(sig_id, outcome_kode)
          edit_reply_markup(chat_id, cb_msg_id, {"inline_keyboard": []})
          kirim_pesan(
              chat_id,
              TEKS_SIMPAN_RIWAYAT,
              pasca_winrate_kb(pair_sinyal),
          )

      elif data_cb.startswith("info_"):
        bersihkan_pesan_langkah(user_id, chat_id)
        if cb_msg_id and not is_pesan_tetap:
          hapus_pesan(chat_id, cb_msg_id)
        topik = data_cb.replace("info_", "", 1)
        info_teks = ambil_info_non_vision(topik)
        kirim_pesan(
            chat_id,
            info_teks,
            kembali_ke_menu_kb(),
            parse_mode="Markdown",
        )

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
