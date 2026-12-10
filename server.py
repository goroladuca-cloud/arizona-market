"""Arizona Market — Local Web Server + Telegram Auth API."""
import base64
import http.server
import json
import os
import secrets
import socketserver
import sys
import threading
import urllib.parse

from db import (
    confirm_auth_session,
    create_auth_session,
    get_auth_session,
    get_or_create_wallet,
    get_payment_by_external,
    init_db,
    list_user_payments,
    load_env_file,
    mark_payment_paid,
    upsert_user,
)
from payments import (
    get_payment_providers_config,
    start_payment,
    sync_payment_status,
    verify_cryptobot_signature,
)

load_env_file()
init_db()

PORT = int(sys.argv[1]) if len(sys.argv) > 1 else int(os.environ.get("PORT", "8095"))
HOST = "0.0.0.0" if os.environ.get("PORT") else "127.0.0.1"
DIRECTORY = os.path.dirname(os.path.abspath(__file__))
UPLOADS_DIR = os.path.join(DIRECTORY, "uploads")
os.makedirs(UPLOADS_DIR, exist_ok=True)


def get_bot_config():
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    username = os.environ.get("TELEGRAM_BOT_USERNAME", "arizonamarket_bot").strip().lstrip("@")
    return {
        "configured": bool(token),
        "botUsername": username or "arizonamarket_bot",
    }


class ArizonaHandler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=DIRECTORY, **kwargs)

    def end_headers(self):
        self.send_header("Cache-Control", "no-store, no-cache, must-revalidate, max-age=0")
        self.send_header("Pragma", "no-cache")
        super().end_headers()

    def send_json(self, status_code: int, payload: dict):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status_code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def read_json_body(self):
        length = int(self.headers.get("Content-Length", "0") or "0")
        if length <= 0:
            return {}
        raw = self.rfile.read(length).decode("utf-8", errors="ignore")
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            return {}

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)

        if parsed.path == "/health":
            self.send_json(200, {"status": "ok"})
            return

        if parsed.path == "/api/payments/providers":
            self.send_json(200, get_payment_providers_config())
            return

        if parsed.path == "/api/wallet":
            qs = urllib.parse.parse_qs(parsed.query)
            tg_id = (qs.get("tg_id") or [""])[0]
            if not tg_id:
                self.send_json(400, {"error": "Missing tg_id"})
                return
            wallet = get_or_create_wallet(tg_id)
            history = list_user_payments(tg_id)
            self.send_json(200, {"wallet": wallet, "payments": history})
            return

        if parsed.path == "/api/payments/status":
            qs = urllib.parse.parse_qs(parsed.query)
            pay_id = (qs.get("id") or [""])[0]
            if not pay_id:
                self.send_json(400, {"error": "Missing id"})
                return
            record, wallet = sync_payment_status(pay_id)
            if not record:
                self.send_json(404, {"error": "Payment not found"})
                return
            if wallet is None:
                wallet = get_or_create_wallet(record["user_tg_id"])
            self.send_json(200, {"payment": record, "wallet": wallet})
            return

        if parsed.path == "/api/bot-info":
            self.send_json(200, get_bot_config())
            return

        if parsed.path == "/api/auth/status":
            qs = urllib.parse.parse_qs(parsed.query)
            code = (qs.get("code") or [""])[0]
            if not code:
                self.send_json(400, {"error": "Missing code"})
                return
            session = get_auth_session(code)
            if not session:
                self.send_json(404, {"status": "not_found"})
                return
            self.send_json(200, session)
            return

        super().do_GET()

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)

        if parsed.path == "/api/payments/create":
            data = self.read_json_body()
            user_tg_id = str(data.get("userTgId") or "").strip()
            user_nick = str(data.get("userNick") or "Player").strip()
            amount_rub = int(data.get("amountRub") or 0)
            provider = str(data.get("provider") or "sandbox").strip()
            purpose = str(data.get("purpose") or "topup").strip()
            if not user_tg_id:
                self.send_json(401, {"error": "Войдите в аккаунт для оплаты"})
                return
            site_url = os.environ.get("RENDER_EXTERNAL_URL", "https://arizona-market.onrender.com").rstrip("/")
            record, err = start_payment(user_tg_id, user_nick, amount_rub, provider, purpose, site_url)
            if err:
                self.send_json(400, {"error": err})
                return
            self.send_json(200, {"ok": True, "payment": record})
            return

        if parsed.path == "/api/payments/confirm-sandbox":
            data = self.read_json_body()
            pay_id = str(data.get("id") or "").strip()
            if not pay_id:
                self.send_json(400, {"error": "Missing id"})
                return
            ok, pay, wallet = mark_payment_paid(pay_id)
            if not ok:
                self.send_json(404, {"error": "Платёж не найден"})
                return
            self.send_json(200, {"ok": True, "payment": pay, "wallet": wallet})
            return

        if parsed.path == "/api/payments/webhook/cryptobot":
            length = int(self.headers.get("Content-Length", "0") or "0")
            raw = self.rfile.read(length) if length > 0 else b""
            sig = self.headers.get("Crypto-Pay-API-Signature", "")
            if not verify_cryptobot_signature(raw, sig):
                self.send_json(403, {"error": "Invalid signature"})
                return
            try:
                body = json.loads(raw.decode("utf-8"))
                if body.get("update_type") == "invoice_paid":
                    inv_id = str(body.get("payload", {}).get("invoice_id", ""))
                    rec = get_payment_by_external("cryptobot", inv_id)
                    if rec:
                        mark_payment_paid(rec["id"])
            except Exception as exc:
                print(f"[CryptoBot webhook error] {exc}")
            self.send_json(200, {"ok": True})
            return

        if parsed.path == "/api/payments/webhook/yookassa":
            body = self.read_json_body()
            try:
                if body.get("event") == "payment.succeeded":
                    ext_id = str(body.get("object", {}).get("id", ""))
                    rec = get_payment_by_external("yookassa", ext_id)
                    if rec:
                        mark_payment_paid(rec["id"])
            except Exception as exc:
                print(f"[YooKassa webhook error] {exc}")
            self.send_json(200, {"ok": True})
            return

        if parsed.path == "/api/tg-webhook":
            token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
            if not token:
                self.send_json(503, {"error": "Bot not configured"})
                return
            upd = self.read_json_body()
            if upd:
                import bot as tg_bot
                client = tg_bot.TelegramBot(token)
                try:
                    if "pre_checkout_query" in upd:
                        tg_bot.handle_pre_checkout(client, upd["pre_checkout_query"])
                    elif "message" in upd:
                        tg_bot.handle_message(client, upd["message"])
                    elif "callback_query" in upd:
                        tg_bot.handle_callback(client, upd["callback_query"])
                except Exception as exc:
                    print(f"[Webhook handler error] {exc}")
            self.send_json(200, {"ok": True})
            return

        if parsed.path == "/api/upload":
            data = self.read_json_body()
            data_url = data.get("dataUrl") or ""
            if not data_url.startswith("data:image/"):
                self.send_json(400, {"error": "Нужен файл изображения (PNG, JPG, WebP)"})
                return
            try:
                header, b64 = data_url.split(",", 1)
                mime = header.split(";")[0].replace("data:image/", "").lower()
                ext = {"jpeg": "jpg", "jpg": "jpg", "png": "png", "webp": "webp", "gif": "gif"}.get(mime, "jpg")
                raw_bytes = base64.b64decode(b64)
                if len(raw_bytes) > 6 * 1024 * 1024:
                    self.send_json(413, {"error": "Файл слишком большой (макс. 6 МБ)"})
                    return
                fname = f"lot_{secrets.token_hex(8)}.{ext}"
                fpath = os.path.join(UPLOADS_DIR, fname)
                with open(fpath, "wb") as f:
                    f.write(raw_bytes)
                self.send_json(200, {"ok": True, "url": f"/uploads/{fname}"})
            except Exception as e:
                self.send_json(400, {"error": f"Ошибка загрузки: {e}"})
            return

        if parsed.path == "/api/auth/start":
            code, ttl = create_auth_session()
            cfg = get_bot_config()
            deep_link = f"https://t.me/{cfg['botUsername']}?start=login_{code}"
            self.send_json(
                200,
                {
                    "code": code,
                    "expiresIn": ttl,
                    "deepLink": deep_link,
                    "botUsername": cfg["botUsername"],
                    "botConfigured": cfg["configured"],
                },
            )
            return

        if parsed.path == "/api/auth/demo-confirm":
            data = self.read_json_body()
            code = (data.get("code") or "").strip()
            nick = (data.get("nick") or "Alex_Mercer").strip()
            tg = (data.get("tg") or "@alex_arizona").strip()
            server_id = (data.get("serverId") or "07").strip()
            if not code:
                code, _ = create_auth_session()
            demo_tg_id = 900000001
            upsert_user(demo_tg_id, tg, nick, nick, server_id)
            ok, msg = confirm_auth_session(code, demo_tg_id, tg, nick, server_id)
            session = get_auth_session(code)
            self.send_json(200 if ok else 400, {"ok": ok, "message": msg, "session": session})
            return

        self.send_json(404, {"error": "Not found"})


class ReusableHTTPServer(http.server.ThreadingHTTPServer):
    allow_reuse_address = True
    daemon_threads = True


def configure_telegram_bot():
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    if not token:
        return
    import bot as tg_bot

    external_url = os.environ.get("RENDER_EXTERNAL_URL", "").strip().rstrip("/")
    if external_url:
        webhook_url = f"{external_url}/api/tg-webhook"
        client = tg_bot.TelegramBot(token)
        res = client.call("setWebhook", {"url": webhook_url, "drop_pending_updates": False}, timeout=15)
        print(f"Telegram Webhook registered: {webhook_url} -> {bool(res and res.get('ok'))}")
    elif os.environ.get("RUN_BOT_INLINE") == "1":
        threading.Thread(target=tg_bot.main, daemon=True).start()


if __name__ == "__main__":
    threading.Thread(target=configure_telegram_bot, daemon=True).start()

    with ReusableHTTPServer((HOST, PORT), ArizonaHandler) as httpd:
        cfg = get_bot_config()
        print(f"Arizona Market running at http://{HOST}:{PORT}")
        print(f"Telegram Bot: @{cfg['botUsername']} ({'configured' if cfg['configured'] else 'demo mode — set TELEGRAM_BOT_TOKEN in .env'})")
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\nShutting down Arizona Market server.")
