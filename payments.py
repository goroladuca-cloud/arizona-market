"""
Arizona RP Market — Payment Gateways Engine (Zero external dependencies)

Поддерживаемые платёжные шлюзы:
1. Telegram Stars (XTR) — мгновенная оплата звёздами Telegram через @arizona_market_auth_bot
2. CryptoBot (Crypto Pay API: USDT, TON, BTC, P2P BYN/RUB) -> CRYPTO_PAY_TOKEN
3. Прямой перевод (карта РБ / СБП) с подтверждением администратора в Telegram -> ADMIN_TG_ID + SBP_REQUISITES
"""
import base64
import hashlib
import hmac
import json
import math
import os
import urllib.error
import urllib.request
import uuid

from db import (
    create_payment_record,
    get_payment,
    get_setting,
    mark_payment_paid,
)

RUB_PER_STAR = 1.8  # ~1.8 RUB per 1 Telegram Star


def rub_to_stars(amount_rub: int) -> int:
    return max(1, math.ceil(int(amount_rub) / RUB_PER_STAR))


def get_payment_providers_config():
    tg_token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    crypto_token = os.environ.get("CRYPTO_PAY_TOKEN", "").strip()
    admin_tg = os.environ.get("ADMIN_TG_ID", "").strip() or get_setting("admin_tg_id", "")
    sbp_req = os.environ.get("SBP_REQUISITES", "").strip() or get_setting("sbp_requisites", "")

    providers = {
        "cryptobot": {
            "id": "cryptobot",
            "name": "CryptoBot (СБП P2P / USDT / TON)",
            "subtitle": "Оплата криптой или по СБП · вывод в Беларусь (BYN)",
            "configured": bool(crypto_token),
        },
        "stars": {
            "id": "stars",
            "name": "Telegram Stars (Звёзды ⭐)",
            "subtitle": "Мгновенная оплата звёздами в Telegram (~1.8 ₽ = 1 ⭐)",
            "configured": bool(tg_token),
        },
    }
    if admin_tg and sbp_req:
        providers["sbp_manual"] = {
            "id": "sbp_manual",
            "name": "Перевод на карту (СБП / Белкарт-Мир)",
            "subtitle": "Прямой перевод с проверкой в Telegram-боте",
            "configured": True,
            "requisites": sbp_req,
        }
    return providers


def _http_json(url, method="GET", payload=None, headers=None, timeout=15):
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    req_headers = {
        "Content-Type": "application/json",
        "User-Agent": "ArizonaMarket/1.0 (+https://arizona-market.onrender.com)",
    }
    if headers:
        req_headers.update(headers)
    req = urllib.request.Request(url, data=data, headers=req_headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="ignore")
        return {"ok": False, "error": f"HTTP {e.code}: {body[:200]}"}
    except Exception as e:
        return {"ok": False, "error": str(e)}


# ==================== TELEGRAM STARS (XTR) ====================

def create_stars_invoice_link(amount_rub, title, description, pay_id):
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    if not token:
        return None, "TELEGRAM_BOT_TOKEN не настроен"
    stars_amount = rub_to_stars(amount_rub)
    res = _http_json(
        f"https://api.telegram.org/bot{token}/createInvoiceLink",
        method="POST",
        payload={
            "title": title[:32],
            "description": description[:255],
            "payload": pay_id,
            "provider_token": "",
            "currency": "XTR",
            "prices": [{"label": title[:32], "amount": stars_amount}],
        },
    )
    if res.get("ok") and res.get("result"):
        return {
            "external_id": f"XTR:{stars_amount}",
            "pay_url": res["result"],
            "stars": stars_amount,
        }, None
    return None, res.get("description") or res.get("error") or "Ошибка Telegram Stars API"


# ==================== CRYPTOBOT (Crypto Pay API) ====================

def create_cryptobot_invoice(amount_rub, description, pay_id):
    token = os.environ.get("CRYPTO_PAY_TOKEN", "").strip()
    if not token:
        return None, "CRYPTO_PAY_TOKEN не настроен"
    res = _http_json(
        "https://pay.crypt.bot/api/createInvoice",
        method="POST",
        payload={
            "currency_type": "fiat",
            "fiat": "RUB",
            "amount": str(int(amount_rub)),
            "description": description,
            "payload": pay_id,
            "expires_in": 1800,
        },
        headers={"Crypto-Pay-API-Token": token},
    )
    if res.get("ok") and res.get("result"):
        inv = res["result"]
        return {
            "external_id": str(inv["invoice_id"]),
            "pay_url": inv.get("bot_invoice_url") or inv.get("pay_url") or "",
        }, None
    return None, res.get("error", "Ошибка CryptoBot API")


def check_cryptobot_invoice(external_id):
    token = os.environ.get("CRYPTO_PAY_TOKEN", "").strip()
    if not token or not external_id:
        return None
    res = _http_json(
        f"https://pay.crypt.bot/api/getInvoices?invoice_ids={external_id}",
        headers={"Crypto-Pay-API-Token": token},
    )
    if res.get("ok") and res.get("result", {}).get("items"):
        return res["result"]["items"][0].get("status")  # active | paid | expired
    return None


def verify_cryptobot_signature(raw_body_bytes: bytes, signature_header: str) -> bool:
    token = os.environ.get("CRYPTO_PAY_TOKEN", "").strip()
    if not token or not signature_header:
        return False
    secret = hashlib.sha256(token.encode("utf-8")).digest()
    expected = hmac.new(secret, raw_body_bytes, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature_header.strip())


# ==================== YOOKASSA (СБП / Карты РФ) ====================

def _yookassa_auth_header():
    shop_id = os.environ.get("YOOKASSA_SHOP_ID", "").strip()
    secret = os.environ.get("YOOKASSA_SECRET_KEY", "").strip()
    if not shop_id or not secret:
        return None
    raw = f"{shop_id}:{secret}".encode("utf-8")
    return "Basic " + base64.b64encode(raw).decode("ascii")


def create_yookassa_payment(amount_rub, description, return_url):
    auth = _yookassa_auth_header()
    if not auth:
        return None, "YOOKASSA_SHOP_ID / YOOKASSA_SECRET_KEY не настроены"
    res = _http_json(
        "https://api.yookassa.ru/v3/payments",
        method="POST",
        payload={
            "amount": {"value": f"{int(amount_rub):.2f}", "currency": "RUB"},
            "capture": True,
            "confirmation": {"type": "redirect", "return_url": return_url},
            "description": description,
        },
        headers={
            "Authorization": auth,
            "Idempotence-Key": str(uuid.uuid4()),
        },
    )
    if res.get("id") and res.get("confirmation", {}).get("confirmation_url"):
        return {
            "external_id": str(res["id"]),
            "pay_url": res["confirmation"]["confirmation_url"],
        }, None
    return None, res.get("description") or res.get("error") or "Ошибка ЮKassa API"


def check_yookassa_payment(external_id):
    auth = _yookassa_auth_header()
    if not auth or not external_id:
        return None
    res = _http_json(
        f"https://api.yookassa.ru/v3/payments/{external_id}",
        headers={"Authorization": auth},
    )
    return res.get("status")  # pending | succeeded | canceled


# ==================== UNIFIED CHECKOUT ====================

def start_payment(user_tg_id, user_nick, amount_rub, provider, purpose="topup", site_url="https://arizona-market.onrender.com"):
    amount_rub = int(amount_rub)
    if amount_rub < 50 or amount_rub > 100000:
        return None, "Сумма должна быть от 50 ₽ до 100 000 ₽"

    purpose_label = {
        "topup": f"Пополнение AM-Баланса ({user_nick})",
        "vip": f"Тариф VIP на 30 дн ({user_nick})",
        "vip_pro": f"Тариф VIP Pro на 30 дн ({user_nick})",
        "vip_plus": f"Тариф VIP Plus на 30 дн ({user_nick})",
    }.get(purpose, f"Оплата Arizona RP Market ({user_nick})")

    external_id = ""
    pay_url = ""
    actual_provider = provider

    if provider == "stars":
        record = create_payment_record(
            user_tg_id=user_tg_id,
            user_nick=user_nick,
            amount_rub=amount_rub,
            provider="stars",
            purpose=purpose,
        )
        inv, err = create_stars_invoice_link(
            amount_rub,
            f"Arizona RP Market",
            purpose_label,
            record["id"],
        )
        if not inv:
            return None, f"Ошибка Telegram Stars: {err}"
        from db import get_conn
        with get_conn() as conn:
            conn.execute(
                "UPDATE payments SET external_id = ?, pay_url = ? WHERE id = ?",
                (inv["external_id"], inv["pay_url"], record["id"]),
            )
            conn.commit()
        return get_payment(record["id"]), None

    elif provider == "cryptobot":
        inv, err = create_cryptobot_invoice(amount_rub, purpose_label, f"{user_tg_id}:{purpose}")
        if inv:
            external_id = inv["external_id"]
            pay_url = inv["pay_url"]
        else:
            return None, f"CryptoBot не подключён ({err})."

    elif provider == "sbp_manual":
        pass
    else:
        return None, "Выберите доступный способ оплаты (Telegram Stars или CryptoBot)."

    record = create_payment_record(
        user_tg_id=user_tg_id,
        user_nick=user_nick,
        amount_rub=amount_rub,
        provider=actual_provider,
        purpose=purpose,
        external_id=external_id,
        pay_url=pay_url,
    )

    if actual_provider == "sbp_manual":
        _notify_admin_sbp_payment(record, purpose_label)

    return record, None


def _notify_admin_sbp_payment(record, purpose_label):
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    admin_tg = os.environ.get("ADMIN_TG_ID", "").strip() or get_setting("admin_tg_id", "")
    if not token or not admin_tg or not str(admin_tg).isdigit():
        return
    import bot as tg_bot

    client = tg_bot.TelegramBot(token)
    client.send_message(
        int(admin_tg),
        f"<b>Новая заявка на оплату СБП</b>\n\n"
        f"<blockquote>"
        f"Заказ: <code>{record['id']}</code>\n"
        f"Игрок: <b>{record['user_nick']}</b>\n"
        f"Сумма: <b>{record['amount_rub']} ₽</b>\n"
        f"Назначение: {purpose_label}"
        f"</blockquote>\n\n"
        f"Проверьте поступление и подтвердите:",
        reply_markup={
            "inline_keyboard": [
                [
                    {"text": f"Подтвердить {record['amount_rub']} ₽", "callback_data": f"pay_ok:{record['id']}"},
                    {"text": "Отклонить", "callback_data": f"pay_no:{record['id']}"},
                ]
            ]
        },
    )


def sync_payment_status(pay_id):
    record = get_payment(pay_id)
    if not record:
        return None, None
    if record["status"] == "paid":
        return record, None

    if record["provider"] == "cryptobot" and record["external_id"]:
        st = check_cryptobot_invoice(record["external_id"])
        if st == "paid":
            _, record, wallet = mark_payment_paid(record["id"])
            return record, wallet
    elif record["provider"] == "yookassa" and record["external_id"]:
        st = check_yookassa_payment(record["external_id"])
        if st == "succeeded":
            _, record, wallet = mark_payment_paid(record["id"])
            return record, wallet

    return record, None
