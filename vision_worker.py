import base64
import os
import time
import requests

BOT_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
GATEWAY_URL = os.environ["GATEWAY_URL"]
GATEWAY_API_KEY = os.environ["GATEWAY_API_KEY"]
MAX_RUNTIME_MINUTES = int(os.environ.get("MAX_RUNTIME_MINUTES", "350"))
POLL_INTERVAL_SECONDS = int(os.environ.get("POLL_INTERVAL_SECONDS", "10"))
BATCH_WAIT_SECONDS = int(os.environ.get("BATCH_WAIT_SECONDS", "12"))
MAX_PHOTOS_PER_BATCH = int(os.environ.get("MAX_PHOTOS_PER_BATCH", "3"))

TG_API = f"https://api.telegram.org/bot{BOT_TOKEN}"
TG_FILE_API = f"https://api.telegram.org/file/bot{BOT_TOKEN}"
OFFSET_FILE = "last_update_id.txt"

# State per user_id:
# user_market[user_id] = "XAUUSD" / "BTCUSD"
# user_photo_queue[user_id] = {"chat_id": int, "pair": str, "photos": [bytes, ...], "last_added": float}
user_market = {}
user_photo_queue = {}


def menu_utama_kb():
  return {
      "inline_keyboard": [[
          {"text": "🥇 XAUUSD", "callback_data": "market_XAUUSD"},
          {"text": "₿ BTCUSD", "callback_data": "market_BTCUSD"},
      ]]
  }


def tunggu_foto_kb(pair):
  return {
      "inline_keyboard": [[
          {"text": "⬅️ Ganti Pair", "callback_data": "menu_utama"},
          {"text": f"📸 {pair}", "callback_data": f"market_{pair}"},
      ]]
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
          ]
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
            "📊 *ANALISA CHART AI VISION (MULTI-TF)*\nPilih pair di tombol"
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
      msg_id = cb["message"]["message_id"]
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
        requests.post(
            f"{TG_API}/editMessageText",
            json={
                "chat_id": chat_id,
                "message_id": msg_id,
                "text": (
                    "📊 *ANALISA CHART AI VISION (MULTI-TF)*\nPilih pair di"
                    " tombol bawah:"
                ),
                "parse_mode": "Markdown",
                "reply_markup": menu_utama_kb(),
            },
            timeout=20,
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
        requests.post(
            f"{TG_API}/editMessageText",
            json={
                "chat_id": chat_id,
                "message_id": msg_id,
                "text": (
                    f"✅ Pair *{pair}* dipilih.\n\n📸 Kirim 1–3 gambar chart"
                    " multi-TF sekarang."
                ),
                "parse_mode": "Markdown",
                "reply_markup": tunggu_foto_kb(pair),
            },
            timeout=20,
        )

      elif data_cb == "reset_foto":
        pair = user_market.get(user_id, "BTCUSD")
        user_photo_queue[user_id] = {
            "chat_id": chat_id,
            "pair": pair,
            "photos": [],
            "last_added": time.monotonic(),
        }
        requests.post(
            f"{TG_API}/editMessageText",
            json={
                "chat_id": chat_id,
                "message_id": msg_id,
                "text": (
                    f"🗑️ Antrean foto *{pair}* direset.\n\n📸 Kirim ulang"
                    " gambar chart."
                ),
                "parse_mode": "Markdown",
                "reply_markup": tunggu_foto_kb(pair),
            },
            timeout=20,
        )

      elif data_cb == "analisa_sekarang":
        if user_id in user_photo_queue and user_photo_queue[user_id]["photos"]:
          jalankan_analisa_antrean(user_id)
        else:
          kirim_pesan(chat_id, "Belum ada foto chart di antrean.")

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
