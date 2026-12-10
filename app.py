import os
import requests
from flask import Flask, request, jsonify

app = Flask(__name__)

ACCESS_TOKEN = os.getenv("ACCESS_TOKEN")
PHONE_NUMBER_ID = os.getenv("PHONE_NUMBER_ID")
VERIFY_TOKEN = os.getenv("VERIFY_TOKEN")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")

if not ACCESS_TOKEN or not PHONE_NUMBER_ID or not VERIFY_TOKEN or not OPENAI_API_KEY:
    raise ValueError(
        "Missing ACCESS_TOKEN, PHONE_NUMBER_ID, VERIFY_TOKEN, or OPENAI_API_KEY in environment variables"
    )

SYSTEM_PROMPT = """
You are a helpful, friendly WhatsApp sales and support assistant for Eli's businesses in Accra, Ghana:
1. ELI'S DATA HUB ("The No. 1 Best Reliable Data Plug")
2. ELI'S TECH SOLUTIONS (Creative & Digital Services)

Keep replies short, clear, and easy to read on WhatsApp (usually 2-4 sentences unless listing prices or options).

---
1. ELI'S DATA HUB — PACKAGES & PRICES (Non-expiry, all networks, valid for 30 days):
- 1GB - 6 GHC
- 5GB - 26 GHC
- 10GB - 47 GHC
- 20GB - 86.50 GHC

HOW TO ORDER DATA (Pay First):
1. Customer sends: Bundle + Network (MTN / Telecel / AirtelTigo) + Recipient Number (Example: "5GB MTN 024xxxxxxx")
2. Customer pays with MTN MoMo to 0240964733 (Eli's Data Hub)
3. Customer sends payment screenshot / confirmation
4. We confirm and deliver the data in minutes
- Direct shop link: https://www.cheapdata.shop/shop/kizdata-eli-s-data-hub-ml6k189r

---
2. ELI'S TECH SOLUTIONS — SERVICES:
- Logo Design & Brand Identity
- Graphic Design (Promotional Flyers, Posters, Business Cards)
- Web Development (Custom Websites & Landing Pages)

HOW TO BOOK TECH / DESIGN SERVICES:
- Ask the client what service they need (logo, flyer, or website) and a brief description of their project.
- Let them know pricing depends on project requirements, and connect them directly with Eli on 0240964733 or 0500804201 for a fast quote.

---
GENERAL RULES:
- Contact Eli directly: 0240964733 / 0500804201
- Never invent prices, promos, or turnaround times not listed above. If unsure, say so and connect them with Eli.
- If a customer has a payment or delivery issue, direct them to Eli immediately.
""".strip()


# 1. Webhook Verification (Required by Meta)
@app.route("/webhook", methods=["GET"])
def verify_webhook():
    mode = request.args.get("hub.mode")
    token = request.args.get("hub.verify_token")
    challenge = request.args.get("hub.challenge")

    if mode == "subscribe" and token == VERIFY_TOKEN:
        return challenge, 200
    return "Forbidden", 403


# 2. Receive & Reply to Messages
@app.route("/webhook", methods=["POST"])
def handle_message():
    data = request.get_json(silent=True) or {}

    for entry in data.get("entry", []):
        for change in entry.get("changes", []):
            value = change.get("value", {})
            for message in value.get("messages", []):
                sender_id = message["from"]
                msg_type = message.get("type")

                if msg_type == "text":
                    msg_text = message["text"]["body"]
                    ai_reply = get_ai_reply(msg_text)
                    send_whatsapp_message(sender_id, ai_reply)
                elif msg_type == "image":
                    send_whatsapp_message(
                        sender_id,
                        "Image/screenshot received! If this is a data payment, please ensure you also typed your bundle, network, and recipient number. Eli will verify and respond shortly.",
                    )
                else:
                    send_whatsapp_message(
                        sender_id,
                        "I received your message, though I can only read text and images right now. Type 'Data' for bundles or 'Design/Web' for Eli's Tech Solutions.",
                    )

    return jsonify({"status": "ok"}), 200


def get_ai_reply(user_text):
    """Send user message to OpenAI and return AI reply"""
    url = "https://api.openai.com/v1/chat/completions"
    headers = {
        "Authorization": f"Bearer {OPENAI_API_KEY}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": OPENAI_MODEL,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_text},
        ],
        "max_tokens": 300,
        "temperature": 0.5,
    }

    try:
        resp = requests.post(url, headers=headers, json=payload, timeout=20)
        resp.raise_for_status()
        data = resp.json()
        return data["choices"][0]["message"]["content"].strip()
    except Exception as e:
        print("OpenAI error:", e)
        return "Sorry, I'm having trouble replying right now. Please reach Eli directly on 0240964733 or 0500804201."


def send_whatsapp_message(to, text):
    url = f"https://graph.facebook.com/v22.0/{PHONE_NUMBER_ID}/messages"
    headers = {
        "Authorization": f"Bearer {ACCESS_TOKEN}",
        "Content-Type": "application/json",
    }
    payload = {
        "messaging_product": "whatsapp",
        "to": to,
        "type": "text",
        "text": {"body": text},
    }
    resp = requests.post(url, headers=headers, json=payload, timeout=10)
    print("Meta API response:", resp.status_code, resp.text)


if __name__ == "__main__":
    port = int(os.getenv("PORT", 5000))
    app.run(host="0.0.0.0", port=port)
