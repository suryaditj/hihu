import base64
import os
import time
import requests

BOT_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
GATEWAY_URL = os.environ["GATEWAY_URL"]
GATEWAY_API_KEY = os.environ["GATEWAY_API_KEY"]
MAX_RUNTIME_MINUTES = int(os.environ.get("MAX_RUNTIME_MINUTES", "350"))
POLL_INTERVAL_SECONDS = int(os.environ.get("POLL_INTERVAL_SECONDS", "10"))

TG_API = f"https://api.telegram.org/bot{BOT_TOKEN}"
TG_FILE_API = f"https://api.telegram.org/file/bot{BOT_TOKEN}"
OFFSET_FILE = "last_update_id.txt"

user_market = {}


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


def hasil_kb(pair):
  return {
      "inline_keyboard": [
          [
              {
                  "text": f"📸 Kirim Chart {pair} Lagi",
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


def analisa_vision(img_bytes, pair):
  b64_img = base64.b64encode(img_bytes).decode("utf-8")
  prompt = (
      f"Analisa chart {pair} pada gambar ini menggunakan SMC / SND / SNR / FVG /"
      " BOS. Deteksi timeframe dari gambar dan tulis hasil yang rapi, ringkas,"
      " dan jelas PERSIS dengan format berikut (WAJIB angka bulat tanpa desimal"
      " pada level harga, dan JANGAN meniru kalimat contoh statis pada"
      " Catatan Entry):\n"
      "⚡━━━━━━━━━━━━━━━━━━━━━━⚡\n"
      f"     📈 *{pair}* — *[TF TERDETEKSI] ANALYSIS*\n"
      "⚡━━━━━━━━━━━━━━━━━━━━━━⚡\n\n"
      "🟢 *Status* : BUY / SELL / WAIT\n"
      "🕒 *Timeframe* : [TF terdeteksi]\n"
      "🎯 *Area Entry* : [range atau level angka bulat]\n"
      "🛑 *SL* : [range angka bulat, misal 59550 - 59500]\n"
      "🏆 *TP 1* : [angka bulat]\n"
      "🏆 *TP 2* : [angka bulat]\n"
      "🏆 *TP 3* : [angka bulat]\n\n"
      "📌 *Reason Entry* :\n"
      "[1-2 kalimat singkat berdasarkan struktur/level yang terlihat di"
      " chart]\n\n"
      "⚠️ *Catatan Entry* :\n"
      "[1 kalimat analisa kondisi eksekusi spesifik dari chart ini: baca"
      " struktur, area pantulan/penolakan, konfirmasi candle, atau alasan"
      " menahan entry langsung dari kondisi gambar]\n\n"
      "⚡━━━━━━━━━━━━━━━━━━━━━━⚡"
  )
  headers = {
      "Content-Type": "application/json",
      "Authorization": f"Bearer {GATEWAY_API_KEY}",
  }
  payload = {
      "contents": [{
          "parts": [
              {"text": prompt},
              {"inline_data": {"mime_type": "image/jpeg", "data": b64_img}},
          ]
      }]
  }
  res = requests.post(GATEWAY_URL, headers=headers, json=payload, timeout=60)
  res.raise_for_status()
  data = res.json()

  for part in data["candidates"][0]["content"]["parts"]:
    if "text" in part and part["text"].strip():
      return part["text"].strip()
  return "Gagal membaca hasil analisa dari model."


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
        kirim_pesan(
            chat_id,
            "📊 *ANALISA CHART AI VISION*\nPilih pair di tombol bawah:",
            menu_utama_kb(),
            parse_mode="Markdown",
        )

      elif "photo" in msg:
        pair = user_market.get(user_id)
        if not pair:
          caption_pair = (msg.get("caption") or "").strip().upper()
          pair = "XAUUSD" if "XAU" in caption_pair else "BTCUSD"

        kirim_pesan(chat_id, f"⏳ Sedang menganalisa chart {pair}...")

        file_id = msg["photo"][-1]["file_id"]
        file_info = requests.get(
            f"{TG_API}/getFile", params={"file_id": file_id}, timeout=20
        ).json()
        file_path = file_info["result"]["file_path"]
        img_bytes = requests.get(f"{TG_FILE_API}/{file_path}", timeout=30).content

        hasil = analisa_vision(img_bytes, pair)
        kirim_pesan(chat_id, hasil, hasil_kb(pair), parse_mode="Markdown")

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
        requests.post(
            f"{TG_API}/editMessageText",
            json={
                "chat_id": chat_id,
                "message_id": msg_id,
                "text": (
                    "📊 *ANALISA CHART AI VISION*\nPilih pair di tombol bawah:"
                ),
                "parse_mode": "Markdown",
                "reply_markup": menu_utama_kb(),
            },
            timeout=20,
        )

      elif data_cb.startswith("market_"):
        pair = data_cb.split("_")[1]
        user_market[user_id] = pair
        requests.post(
            f"{TG_API}/editMessageText",
            json={
                "chat_id": chat_id,
                "message_id": msg_id,
                "text": (
                    f"✅ Pair *{pair}* dipilih.\n\n📸 *Kirimkan gambar chart*"
                    " sekarang."
                ),
                "parse_mode": "Markdown",
                "reply_markup": tunggu_foto_kb(pair),
            },
            timeout=20,
        )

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
