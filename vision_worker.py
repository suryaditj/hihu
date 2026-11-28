import base64
import os
import requests

BOT_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
GATEWAY_URL = os.environ["GATEWAY_URL"]
GATEWAY_API_KEY = os.environ["GATEWAY_API_KEY"]
DEFAULT_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "")
PAIR_INPUT = os.environ.get("MARKET_PAIR", "BTCUSD").upper()
IMAGE_PATH = os.environ.get("IMAGE_PATH", "chart.jpg")

TG_API = f"https://api.telegram.org/bot{BOT_TOKEN}"
TG_FILE_API = f"https://api.telegram.org/file/bot{BOT_TOKEN}"


def inline_aksi_kb(pair):
  return {
      "inline_keyboard": [
          [
              {"text": "🥇 XAUUSD", "callback_data": "market_XAUUSD"},
              {"text": "₿ BTCUSD", "callback_data": "market_BTCUSD"},
          ],
          [{"text": f"📸 Kirim Chart {pair} Lagi", "callback_data": f"market_{pair}"}],
      ]
  }


def analisa_vision(img_bytes, pair):
  b64_img = base64.b64encode(img_bytes).decode("utf-8")
  prompt = (
      f"Analisa chart {pair} pada gambar ini menggunakan SMC / SND / SNR. "
      "Deteksi timeframe dari gambar dan tulis hasil singkat, jelas, dan padat:\n"
      f"📊 HASIL ANALISA {pair}\n"
      "• Timeframe: (sesuai gambar)\n"
      "• Status: BUY / SELL / WAIT\n"
      "• Area Entry: (angka spesifik)\n"
      "• SL: (angka spesifik)\n"
      "• TP: (angka spesifik, bulatkan tanpa desimal berlebih)\n"
      "• Reason Entry: (alasan singkat BOS, FVG, OB, atau SNR/SND)"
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


def kirim_hasil_telegram(chat_id, pair, teks):
  resp = requests.post(
      f"{TG_API}/sendMessage",
      json={
          "chat_id": chat_id,
          "text": teks[:4000],
          "reply_markup": inline_aksi_kb(pair),
      },
      timeout=30,
  )
  resp.raise_for_status()


def proses_antrean_telegram():
  offset_file = "last_update_id.txt"
  offset = 0
  if os.path.exists(offset_file):
    with open(offset_file, "r", encoding="utf-8") as f:
      raw = f.read().strip()
      if raw.isdigit():
        offset = int(raw)

  updates = requests.get(
      f"{TG_API}/getUpdates", params={"offset": offset, "timeout": 10}, timeout=20
  ).json()

  max_update_id = None
  ada_foto = False

  for item in updates.get("result", []):
    uid = item["update_id"]
    max_update_id = uid + 1

    if "message" in item and "photo" in item["message"]:
      ada_foto = True
      msg = item["message"]
      chat_id = msg["chat"]["id"]
      caption_pair = (msg.get("caption") or PAIR_INPUT).strip().upper()
      pair = "XAUUSD" if "XAU" in caption_pair else "BTCUSD"

      file_id = msg["photo"][-1]["file_id"]
      file_info = requests.get(
          f"{TG_API}/getFile", params={"file_id": file_id}, timeout=20
      ).json()
      file_path = file_info["result"]["file_path"]
      img_bytes = requests.get(f"{TG_FILE_API}/{file_path}", timeout=30).content

      hasil = analisa_vision(img_bytes, pair)
      kirim_hasil_telegram(chat_id, pair, hasil)

  if max_update_id is not None:
    with open(offset_file, "w", encoding="utf-8") as f:
      f.write(str(max_update_id))

  if not ada_foto and os.path.exists(IMAGE_PATH) and DEFAULT_CHAT_ID:
    with open(IMAGE_PATH, "rb") as f:
      hasil = analisa_vision(f.read(), PAIR_INPUT)
    kirim_hasil_telegram(DEFAULT_CHAT_ID, PAIR_INPUT, hasil)


if __name__ == "__main__":
  proses_antrean_telegram()
