"""
Arizona Market — Telegram Registration & Login Bot (Zero external dependencies)

Запуск:
1. Создайте бота в @BotFather и скопируйте токен.
2. Скопируйте .env.example в .env и впишите TELEGRAM_BOT_TOKEN и TELEGRAM_BOT_USERNAME.
3. Запустите: python bot.py
"""
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

from db import (
    cancel_auth_session,
    confirm_auth_session,
    create_db_listing,
    create_price_alert,
    delete_db_listing,
    get_auth_session,
    get_or_create_wallet,
    get_referral_stats,
    get_seller_profile,
    get_setting,
    get_user_by_tg_id,
    get_user_discord,
    increment_seller_deals,
    init_db,
    list_db_listings,
    list_price_alerts,
    list_user_db_listings,
    list_user_offers,
    list_user_payments,
    load_env_file,
    mark_payment_cancelled,
    mark_payment_paid,
    register_referral,
    reward_referral_if_eligible,
    set_seller_verified,
    set_setting,
    set_user_discord,
    submit_seller_verification,
    update_price_offer_status,
    upsert_user,
)
from discord_sync import (
    announce_x4_to_discord,
    grant_elite_seller_role,
    grant_verified_seller_role,
    publish_listing_to_discord,
    start_discord_giveaway,
    sync_user_vip_role,
)

SERVERS_MAP = {
    "01": "[01] Phoenix", "02": "[02] Tucson", "03": "[03] Scottdale",
    "04": "[04] Chandler", "05": "[05] Brainburg", "06": "[06] Saint Rose",
    "07": "[07] Mesa", "08": "[08] Red-Rock", "09": "[09] Yuma",
    "10": "[10] Surprise", "11": "[11] Prescott", "12": "[12] Glendale",
    "13": "[13] Kingman", "14": "[14] Winslow", "15": "[15] Payson",
    "16": "[16] Gilbert", "17": "[17] Show Low", "18": "[18] Casa-Grande",
    "19": "[19] Page", "20": "[20] Sun-City", "21": "[21] Queen-Creek",
    "22": "[22] Sedona", "23": "[23] Holiday", "24": "[24] Wednesday",
    "25": "[25] Yava", "26": "[26] Faraway", "27": "[27] Bumble Bee",
    "28": "[28] Christmas", "29": "[29] Mirage", "30": "[30] Love",
    "31": "[31] Drake", "32": "[32] Space", "33": "[33] Home",
    "vc": "Vice City",
}

SITE_URL = "https://arizona-market.onrender.com"
DEFAULT_VC_RATE = 105

PRICES_DB = [
    ("Огненная кирка (сток)", 32_000_000, "30–34 млн VC$"),
    ("Огненная кирка (+15/+16)", 39_500_000, "37.5–43 млн VC$"),
    ("Магический шар #1–#7 (+16)", 13_500_000, "12.2–14.8 млн VC$"),
    ("Энергетический шар (+16)", 28_500_000, "26.8–30.2 млн VC$"),
    ("Русский боевой топор (+16)", 10_800_000, "9.9–11.6 млн VC$"),
    ("Вечная ADD VIP (сертификат)", 4_400_000, "4.05–4.75 млн VC$"),
    ("ADD VIP (30 дней)", 1_650_000, "1.5–1.8 млн VC$"),
    ("Супер-грабли (+12)", 1_950_000, "1.75–2.15 млн VC$"),
    ("Скин Хикка ID 708 (+12 / Бег CJ)", 2_650_000, "2.35–2.95 млн VC$"),
    ("Brabus 700 (ФТ+ / ТТ2)", 8_200_000, "7.5–9.1 млн VC$"),
    ("Bugatti Bolide (Лимитка)", 24_500_000, "23–26.2 млн VC$"),
    ("Видеокарта BTC 7 LVL", 680_000, "620–740 тыс VC$"),
    ("Видеокарта BTC 10 LVL", 4_350_000, "4.1–4.6 млн VC$"),
    ("TwinTurbo 2 LVL (TT2)", 2_850_000, "2.65–3.05 млн VC$"),
    ("Охранник (+25% к ЗП орг)", 6_400_000, "5.8–7.1 млн VC$"),
]

# In-memory onboarding state: { tg_id: { "step": "nick"|"server", "pending_code": "ARZ-...", "nick": "..." } }
USER_FLOW = {}


def fmt_compact(num: int) -> str:
    if num >= 1_000_000_000:
        return f"{num / 1_000_000_000:.2f}".rstrip("0").rstrip(".") + " млрд"
    if num >= 1_000_000:
        return f"{num / 1_000_000:.2f}".rstrip("0").rstrip(".") + " млн"
    if num >= 1_000:
        return f"{round(num / 1_000)} тыс"
    return str(num)


def parse_short_amount(raw: str) -> int | None:
    s = raw.lower().replace(" ", "").replace(",", ".").replace("$", "").replace("vc", "").replace("sa", "")
    mult = 1
    if s.endswith("ккк") or s.endswith("kkk") or s.endswith("b"):
        mult = 1_000_000_000
        s = re.sub(r"(ккк|kkk|b)$", "", s)
    elif s.endswith("кк") or s.endswith("kk") or s.endswith("m") or s.endswith("млн"):
        mult = 1_000_000
        s = re.sub(r"(кк|kk|m|млн)$", "", s)
    elif s.endswith("к") or s.endswith("k") or s.endswith("тыс"):
        mult = 1_000
        s = re.sub(r"(к|k|тыс)$", "", s)
    try:
        return int(float(s) * mult)
    except ValueError:
        return None


class TelegramBot:
    def __init__(self, token: str):
        self.token = token
        self.api_base = f"https://api.telegram.org/bot{token}"

    def call(self, method: str, payload: dict | None = None, timeout: int = 35):
        url = f"{self.api_base}/{method}"
        data = json.dumps(payload or {}).encode("utf-8")
        req = urllib.request.Request(
            url, data=data, headers={"Content-Type": "application/json"}
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", errors="ignore")
            print(f"[TG API Error] {method}: {e.code} {body}")
            return None
        except Exception as e:
            print(f"[TG Network Error] {method}: {e}")
            return None

    def send_message(self, chat_id: int | str, text: str, reply_markup: dict | None = None):
        payload = {"chat_id": chat_id, "text": text, "parse_mode": "HTML"}
        if reply_markup:
            payload["reply_markup"] = reply_markup
        return self.call("sendMessage", payload, timeout=15)

    def send_photo(self, chat_id: int | str, photo_url: str, caption: str, reply_markup: dict | None = None):
        payload = {
            "chat_id": chat_id,
            "photo": photo_url,
            "caption": caption[:1024],
            "parse_mode": "HTML",
        }
        if reply_markup:
            payload["reply_markup"] = reply_markup
        return self.call("sendPhoto", payload, timeout=20)

    def answer_callback(self, callback_id: str, text: str = ""):
        return self.call(
            "answerCallbackQuery",
            {"callback_query_id": callback_id, "text": text},
            timeout=10,
        )

    def send_stars_invoice(self, chat_id: int, title: str, description: str, pay_id: str, stars_amount: int):
        return self.call(
            "sendInvoice",
            {
                "chat_id": chat_id,
                "title": title[:32],
                "description": description[:255],
                "payload": pay_id,
                "provider_token": "",
                "currency": "XTR",
                "prices": [{"label": title[:32], "amount": int(stars_amount)}],
            },
            timeout=15,
        )

    def answer_pre_checkout(self, pre_checkout_id: str, ok: bool = True, error_message: str = ""):
        payload = {"pre_checkout_query_id": pre_checkout_id, "ok": ok}
        if not ok and error_message:
            payload["error_message"] = error_message
        return self.call("answerPreCheckoutQuery", payload, timeout=10)


def server_keyboard():
    return {
        "inline_keyboard": [
            [
                {"text": "[01] Phoenix", "callback_data": "srv:01"},
                {"text": "[02] Tucson", "callback_data": "srv:02"},
                {"text": "[07] Mesa", "callback_data": "srv:07"},
            ],
            [
                {"text": "[08] Red-Rock", "callback_data": "srv:08"},
                {"text": "[24] Wednesday", "callback_data": "srv:24"},
                {"text": "[30] Love", "callback_data": "srv:30"},
            ],
            [
                {"text": "[31] Drake", "callback_data": "srv:31"},
                {"text": "[32] Space", "callback_data": "srv:32"},
                {"text": "[33] Home", "callback_data": "srv:33"},
            ],
        ]
    }


def bottom_menu_keyboard():
    """Persistent bottom ReplyKeyboard so users just tap buttons without typing commands."""
    return {
        "keyboard": [
            [{"text": "➕ Подать лот"}, {"text": "🔎 Поиск на рынке"}],
            [{"text": "💰 Подбор под бюджет"}, {"text": "🎯 Снайпер цен"}],
            [{"text": "📊 Цены Vice City"}, {"text": "💎 Кошелёк и VIP"}],
            [{"text": "🛡️ Верификация ✅"}, {"text": "🎁 Рефералы"}],
            [{"text": "📈 Моя сводка"}, {"text": "🧮 Калькулятор"}],
            [{"text": "👤 Профиль"}, {"text": "🌐 Сайт и Discord"}],
        ],
        "resize_keyboard": True,
        "is_persistent": True,
    }


def main_menu_keyboard():
    return {
        "inline_keyboard": [
            [{"text": "🌐 Открыть Arizona RP Market", "url": SITE_URL}],
            [
                {"text": "➕ Подать объявление", "callback_data": "menu:post"},
                {"text": "🔎 Рынок / Поиск", "callback_data": "menu:market"},
            ],
            [
                {"text": "💎 Кошелёк и VIP", "callback_data": "menu:wallet"},
                {"text": "📊 Цены Vice City", "callback_data": "menu:prices"},
            ],
            [
                {"text": "🛡️ Верификация ✅", "callback_data": "menu:verify"},
                {"text": "🎁 Рефералы (+50₽)", "callback_data": "menu:ref"},
            ],
            [
                {"text": "💰 Подбор под бюджет", "callback_data": "menu:budget"},
                {"text": "📈 Моя сводка", "callback_data": "menu:digest"},
            ],
            [
                {"text": "📦 Мои лоты", "callback_data": "menu:my"},
                {"text": "👤 Мой профиль", "callback_data": "menu:profile"},
            ],
        ]
    }


POST_CATEGORIES = [
    ("accessories", "Аксессуары ЦР"),
    ("vehicles", "Автобазар"),
    ("houses", "Дома"),
    ("businesses", "Бизнесы"),
    ("skins", "Скины"),
    ("guards", "Охранники"),
    ("resources", "Ресурсы и VIP"),
    ("services", "Аренда"),
]


def post_category_keyboard():
    rows = []
    for i in range(0, len(POST_CATEGORIES), 2):
        chunk = POST_CATEGORIES[i : i + 2]
        rows.append([{"text": label, "callback_data": f"postcat:{cid}"} for cid, label in chunk])
    rows.append([{"text": "Отмена", "callback_data": "post:cancel"}])
    return {"inline_keyboard": rows}


def send_wallet_summary(bot: TelegramBot, chat_id: int, tg_id: int):
    wallet = get_or_create_wallet(tg_id)
    txs = list_user_payments(tg_id, limit=5)
    vip_str = f"{wallet['vip_tier'].upper()} (до {wallet['vip_until']})" if wallet.get("vip_tier") else "Нет"
    tx_lines = (
        "\n".join(
            f"• <code>{t['id']}</code> — {t['amount_rub']} ₽ ({t['provider']}, {t['status']})"
            for t in txs
        )
        if txs
        else "Операций пока нет."
    )
    bot.send_message(
        chat_id,
        f"<b>Кошелёк Arizona RP Market</b>\n\n"
        f"<blockquote>"
        f"AM-Баланс: <b>{wallet['balance_rub']} ₽</b>\n"
        f"Статус VIP: <b>{vip_str}</b>"
        f"</blockquote>\n\n"
        f"<b>Последние операции:</b>\n{tx_lines}",
        reply_markup={
            "inline_keyboard": [
                [{"text": "Купить VIP / Пополнить баланс", "callback_data": "shop:open"}],
                [{"text": "Открыть сайт", "url": SITE_URL}],
            ]
        },
    )


def send_market_feed(bot: TelegramBot, chat_id: int, query: str = ""):
    lots = list_db_listings(query=query, limit=8)
    if not lots:
        msg = f"По запросу <code>{query}</code> лотов нет." if query else "Активных лотов пока нет. Вы можете подать первый через /post!"
        bot.send_message(
            chat_id,
            f"<b>Рынок Arizona RP</b>\n\n{msg}",
            reply_markup={"inline_keyboard": [[{"text": "Подать объявление", "callback_data": "menu:post"}]]},
        )
        return
    lines = []
    for l in lots:
        srv = SERVERS_MAP.get(l["server_id"], l["server_id"])
        vc = round(l["price_sa"] / DEFAULT_VC_RATE)
        lines.append(
            f"• <b>{l['title']}</b>\n"
            f"  Цена: <b>{fmt_compact(l['price_sa'])} SA$</b> (~{fmt_compact(vc)} VC$) · {srv}\n"
            f"  Продавец: {l['seller_nick']} ({l['seller_tg']})"
        )
    header = f"Поиск на рынке: «{query}»" if query else "Свежие лоты Arizona RP Market"
    bot.send_message(
        chat_id,
        f"<b>{header}</b>\n\n<blockquote>" + "\n\n".join(lines) + "</blockquote>\n\nПоиск по названию: <code>/market кирка</code>",
        reply_markup={
            "inline_keyboard": [
                [{"text": "Подать своё объявление", "callback_data": "menu:post"}],
                [{"text": "Открыть каталог на сайте", "url": SITE_URL}],
            ]
        },
    )


def send_my_lots(bot: TelegramBot, chat_id: int, tg_id: int):
    lots = list_user_db_listings(tg_id, limit=10)
    if not lots:
        bot.send_message(
            chat_id,
            "<b>Мои объявления</b>\n\nУ вас пока нет активных лотов.",
            reply_markup={"inline_keyboard": [[{"text": "Подать объявление", "callback_data": "menu:post"}]]},
        )
        return
    kb = []
    lines = []
    for l in lots:
        srv = SERVERS_MAP.get(l["server_id"], l["server_id"])
        lines.append(f"• <b>{l['title']}</b> — {fmt_compact(l['price_sa'])} SA$ ({srv})")
        kb.append([{"text": f"Удалить: {l['title'][:24]}", "callback_data": f"mydel:{l['id']}"}])
    kb.append([{"text": "+ Подать ещё", "callback_data": "menu:post"}])
    bot.send_message(
        chat_id,
        "<b>Мои объявления</b>\n\n<blockquote>" + "\n".join(lines) + "</blockquote>",
        reply_markup={"inline_keyboard": kb},
    )


SHOP_ITEMS = {
    "vip": ("Тариф VIP (30 дней)", 199),
    "vip_pro": ("Тариф VIP Pro (30 дней)", 449),
    "vip_plus": ("Тариф VIP Plus (30 дней)", 899),
    "topup": ("Пополнение AM-Баланса (+500 ₽)", 500),
}


def shop_items_keyboard():
    return {
        "inline_keyboard": [
            [{"text": "VIP — 199 ₽ (111 ⭐)", "callback_data": "shop:item:vip"}],
            [{"text": "VIP Pro — 449 ₽ (250 ⭐)", "callback_data": "shop:item:vip_pro"}],
            [{"text": "VIP Plus — 899 ₽ (500 ⭐)", "callback_data": "shop:item:vip_plus"}],
            [{"text": "Пополнить баланс — 500 ₽ (278 ⭐)", "callback_data": "shop:item:topup"}],
        ]
    }


def shop_methods_keyboard(item_key: str):
    rows = [
        [{"text": "Оплатить в CryptoBot (СБП P2P / USDT / TON)", "callback_data": f"shop:pay:{item_key}:cryptobot"}],
        [{"text": "Оплатить Telegram Stars (⭐)", "callback_data": f"shop:pay:{item_key}:stars"}],
        [{"text": "← Назад к тарифам", "callback_data": "shop:open"}],
    ]
    return {"inline_keyboard": rows}


def confirm_login_keyboard(code: str):
    return {
        "inline_keyboard": [
            [
                {"text": "Подтвердить вход", "callback_data": f"confirm:{code}"},
                {"text": "Отмена", "callback_data": f"cancel:{code}"},
            ]
        ]
    }


def start_registration(bot: TelegramBot, chat_id: int, tg_id: int, pending_code: str | None = None):
    USER_FLOW[tg_id] = {"step": "nick", "pending_code": pending_code}
    bot.send_message(
        chat_id,
        "<b>ARIZONA RP MARKET</b>\n\n"
        "<blockquote>Регистрация аккаунта для входа на торговую площадку (33 сервера + Vice City).</blockquote>\n\n"
        "Введите ваш игровой <b>RP-никнейм</b> (например: <code>Connor_Vercetti</code>) или пользуйтесь кнопками меню внизу 👇:",
        reply_markup=bottom_menu_keyboard(),
    )


def prompt_code_confirmation(bot: TelegramBot, chat_id: int, user: dict, code: str):
    session = get_auth_session(code)
    if not session:
        bot.send_message(
            chat_id,
            f"Код <code>{code}</code> не найден. Обновите окно входа на сайте и попробуйте снова.",
        )
        return
    if session["status"] == "expired":
        bot.send_message(
            chat_id,
            f"Срок действия кода <code>{code}</code> истёк. Запросите новый код на сайте.",
        )
        return
    if session["status"] == "confirmed":
        bot.send_message(chat_id, f"Код <code>{code}</code> уже подтверждён.")
        return

    srv_name = SERVERS_MAP.get(user["server_id"], user["server_id"])
    bot.send_message(
        chat_id,
        f"<b>ARIZONA RP MARKET · Вход на сайт</b>\n\n"
        f"<blockquote>"
        f"Код: <code>{code}</code>\n"
        f"Ник: <b>{user['rp_nick']}</b>\n"
        f"Сервер: <b>{srv_name}</b>"
        f"</blockquote>\n\n"
        f"Подтвердите вход, чтобы авторизоваться в браузере:",
        reply_markup=confirm_login_keyboard(code),
    )


def handle_pre_checkout(bot: TelegramBot, query: dict):
    qid = query.get("id")
    if qid:
        bot.answer_pre_checkout(qid, ok=True)


def handle_message(bot: TelegramBot, msg: dict):
    chat_id = msg["chat"]["id"]
    from_user = msg.get("from", {})
    tg_id = from_user.get("id")
    username = from_user.get("username") or ""
    first_name = from_user.get("first_name") or ""

    # Handle Telegram Stars successful_payment
    if msg.get("successful_payment"):
        sp = msg["successful_payment"]
        pay_id = sp.get("invoice_payload") or ""
        ok, pay, _ = mark_payment_paid(pay_id)
        if ok and pay:
            bot.send_message(
                chat_id,
                f"<b>Оплата Telegram Stars подтверждена</b>\n\n"
                f"<blockquote>"
                f"Заказ: <code>{pay['id']}</code>\n"
                f"Зачислено: <b>{pay['amount_rub']} ₽</b> ({sp.get('total_amount', 0)} ⭐)"
                f"</blockquote>\n\n"
                f"Вернитесь на сайт — баланс/VIP уже обновлены.",
                reply_markup=main_menu_keyboard(),
            )
        return

    text = (msg.get("text") or "").strip()
    photos = msg.get("photo") or []
    if not tg_id:
        return

    user = get_user_by_tg_id(tg_id)

    # Handle photo uploads for verification (/verify) or listing creation (/sell)
    if photos:
        flow = USER_FLOW.get(tg_id)
        best_file_id = photos[-1].get("file_id", "")
        if flow and flow.get("step") == "verify_proof":
            USER_FLOW.pop(tg_id, None)
            submit_seller_verification(tg_id, f"tg_photo:{best_file_id}")
            nick = user["rp_nick"] if user else (first_name or "Игрок")
            srv_name = SERVERS_MAP.get(user["server_id"], user["server_id"]) if user else "Не указан"
            admin_id = os.environ.get("ADMIN_TG_ID", "").strip()
            bot.send_message(
                chat_id,
                "✅ <b>Заявка на верификацию отправлена!</b>\n\n"
                "Модератор проверит ваш скриншот <code>/stats + /time</code>. "
                "После одобрения вы получите значок <b>✅ Проверенный продавец</b> на сайте и роль в Discord.",
                reply_markup=main_menu_keyboard(),
            )
            if admin_id.isdigit():
                bot.send_photo(
                    int(admin_id),
                    best_file_id,
                    f"🛡️ <b>Заявка на верификацию продавца ✅</b>\n\n"
                    f"👤 Ник: <b>{nick}</b>\n"
                    f"🌴 Сервер: <b>{srv_name}</b>\n"
                    f"🆔 TG: <code>{tg_id}</code> (@{username or 'нет'})",
                    reply_markup={
                        "inline_keyboard": [[
                            {"text": "✅ Одобрить", "callback_data": f"verify:approve:{tg_id}"},
                            {"text": "❌ Отклонить", "callback_data": f"verify:reject:{tg_id}"},
                        ]]
                    },
                )
            return
        if flow and flow.get("step") == "post_photo":
            # Resolve Telegram photo URL via getFile and download locally into /uploads
            img_path = ""
            try:
                finfo = bot.call("getFile", {"file_id": best_file_id})
                fp = (finfo.get("result") or {}).get("file_path")
                if fp:
                    dl_url = f"https://api.telegram.org/file/bot{bot.token}/{fp}"
                    raw_img = urllib.request.urlopen(dl_url, timeout=10).read()
                    up_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "uploads")
                    os.makedirs(up_dir, exist_ok=True)
                    ext = os.path.splitext(fp)[1] or ".jpg"
                    fname = f"tg_{tg_id}_{int(time.time())}{ext}"
                    with open(os.path.join(up_dir, fname), "wb") as f:
                        f.write(raw_img)
                    img_path = f"/uploads/{fname}"
            except Exception:
                img_path = ""
            _finalize_bot_listing(bot, chat_id, tg_id, user, first_name, username, flow, img_path)
            return

    if not text:
        return

    # /start or /start login_ARZ-123456 or /start ref_123456
    if text.startswith("/start"):
        parts = text.split(maxsplit=1)
        code = None
        if len(parts) > 1:
            arg = parts[1].strip()
            if arg.startswith("login_"):
                code = arg.replace("login_", "", 1).upper()
            elif arg.startswith("ref_"):
                ref_id = arg.replace("ref_", "", 1).strip()
                if ref_id.isdigit() and str(ref_id) != str(tg_id):
                    register_referral(tg_id, ref_id)
            elif re.match(r"^ARZ-\d{6}$", arg.upper()):
                code = arg.upper()

        if not user:
            if code:
                start_registration(bot, chat_id, tg_id, pending_code=code)
                return
            default_nick = re.sub(r"[^A-Za-z0-9_]", "_", (username or first_name or f"Player_{tg_id}"))[:24] or f"Player_{tg_id}"
            user = upsert_user(tg_id, username, first_name, default_nick, "07")
            bot.send_message(
                chat_id,
                f"<b>Добро пожаловать в ARIZONA RP MARKET!</b>\n\n"
                f"<blockquote>"
                f"Ник: <b>{user['rp_nick']}</b>\n"
                f"Сервер: <b>{SERVERS_MAP.get(user['server_id'], '07')}</b>\n"
                f"<i>Сменить RP-ник и сервер можно в разделе «👤 Профиль»</i>"
                f"</blockquote>\n\n"
                f"Все функции доступны по кнопкам меню внизу 👇",
                reply_markup=bottom_menu_keyboard(),
            )
            return

        if code:
            prompt_code_confirmation(bot, chat_id, user, code)
        else:
            srv_name = SERVERS_MAP.get(user["server_id"], user["server_id"])
            bot.send_message(
                chat_id,
                f"<b>ARIZONA RP MARKET</b>\n\n"
                f"<blockquote>"
                f"Игрок: <b>{user['rp_nick']}</b>\n"
                f"Сервер: <b>{srv_name}</b>"
                f"</blockquote>\n\n"
                f"Пользуйтесь удобными кнопками меню внизу 👇 или отправьте код входа с сайта (<code>ARZ-123456</code>).",
                reply_markup=bottom_menu_keyboard(),
            )
        return

    # ==================== PERSISTENT BOTTOM MENU BUTTON HANDLERS ====================
    if text == "➕ Подать лот":
        USER_FLOW[tg_id] = {"step": "post_category"}
        bot.send_message(
            chat_id,
            "<b>➕ Подать объявление на Arizona RP Market</b>\n\nВыберите категорию товара:",
            reply_markup=post_category_keyboard(),
        )
        return

    if text == "🔎 Поиск на рынке":
        USER_FLOW[tg_id] = {"step": "search_query"}
        send_market_feed(bot, chat_id)
        bot.send_message(
            chat_id,
            "🔎 <b>Поиск по названию:</b> просто напишите сюда слово (например: <code>кирка</code>, <code>шар</code>, <code>brabus</code>):",
            reply_markup=bottom_menu_keyboard(),
        )
        return

    if text == "💰 Подбор под бюджет":
        USER_FLOW[tg_id] = {"step": "budget_input"}
        bot.send_message(
            chat_id,
            "💰 <b>Подбор лотов под бюджет</b>\n\nВыберите быстрый бюджет кнопкой ниже или просто напишите свою сумму (например: <code>500кк</code> или <code>15кк vc</code>):",
            reply_markup={
                "inline_keyboard": [
                    [
                        {"text": "100кк SA$", "callback_data": "budget:100kk"},
                        {"text": "500кк SA$", "callback_data": "budget:500kk"},
                    ],
                    [
                        {"text": "1ккк SA$", "callback_data": "budget:1kkk"},
                        {"text": "15кк VC$", "callback_data": "budget:15kkvc"},
                    ],
                ]
            },
        )
        return

    if text == "🎯 Снайпер цен":
        USER_FLOW.pop(tg_id, None)
        alerts = list_price_alerts(tg_id)
        al_lines = "\n".join(
            f"• <b>{a['query']}</b> (до {fmt_compact(a['max_price'])} {a['currency']})" if int(a.get("max_price") or 0) > 0 else f"• <b>{a['query']}</b> (любая цена)"
            for a in alerts[:10]
        )
        bot.send_message(
            chat_id,
            f"🎯 <b>Снайпер ЦР / АБ</b>\n\n"
            f"Как только на сайте появится нужный лот — бот мгновенно пришлёт вам уведомление!\n\n"
            f"<blockquote>{al_lines or 'У вас пока нет активных отслеживаний.'}</blockquote>",
            reply_markup={
                "inline_keyboard": [
                    [{"text": "➕ Добавить отслеживание", "callback_data": "sniper:add"}],
                ]
            },
        )
        return

    if text == "📊 Цены Vice City":
        USER_FLOW[tg_id] = {"step": "price_query"}
        top_lines = "\n".join(
            f"• <b>{name}</b> — {fmt_compact(vc)} VC$ (~{fmt_compact(vc * DEFAULT_VC_RATE)} SA$)"
            for name, vc, _ in PRICES_DB[:7]
        )
        bot.send_message(
            chat_id,
            f"📊 <b>Средние цены Arizona RP (Vice City)</b>\n\n"
            f"<blockquote>{top_lines}</blockquote>\n\n"
            f"Нажмите популярный товар ниже или просто напишите название предмета:",
            reply_markup={
                "inline_keyboard": [
                    [
                        {"text": "Супер-кирка", "callback_data": "qprice:кирка"},
                        {"text": "Маг. шар", "callback_data": "qprice:шар"},
                    ],
                    [
                        {"text": "ADD VIP", "callback_data": "qprice:add"},
                        {"text": "Brabus 700", "callback_data": "qprice:brabus"},
                    ],
                    [
                        {"text": "Видеокарта", "callback_data": "qprice:видеокарта"},
                        {"text": "Нимб", "callback_data": "qprice:нимб"},
                    ],
                ]
            },
        )
        return

    if text == "💎 Кошелёк и VIP":
        USER_FLOW.pop(tg_id, None)
        send_wallet_summary(bot, chat_id, tg_id)
        return

    if text == "🛡️ Верификация ✅":
        sp = get_seller_profile(tg_id)
        deals = int(sp.get("deals_count", 0))
        if sp.get("verified"):
            USER_FLOW.pop(tg_id, None)
            bot.send_message(
                chat_id,
                f"✅ <b>Вы верифицированный продавец!</b>\n\n"
                f"📊 Выполнено сделок: <b>{deals} / 100</b>\n"
                f"{'🏆 У вас открыта роль Элитный продавец (100+) и секретный канал в Discord!' if deals >= 100 else f'До роли 🏆 Элитный продавец и секретного Discord-канала осталось: <b>{max(0, 100 - deals)} сделок</b>.'}",
                reply_markup=bottom_menu_keyboard(),
            )
        else:
            USER_FLOW[tg_id] = {"step": "verify_proof"}
            bot.send_message(
                chat_id,
                "🛡️ <b>Верификация продавца ✅</b>\n\n"
                "Просто отправьте сюда <b>фото/скриншот из игры с /stats + /time</b>.\n"
                "После проверки вы получите галочку <b>✅ Проверенный продавец</b> на сайте и роль в Discord!",
                reply_markup=bottom_menu_keyboard(),
            )
        return

    if text == "🎁 Рефералы":
        USER_FLOW.pop(tg_id, None)
        stats = get_referral_stats(tg_id)
        bot_u = os.environ.get("TELEGRAM_BOT_USERNAME", "arizona_market_auth_bot").strip().lstrip("@")
        bot.send_message(
            chat_id,
            f"🎁 <b>Реферальная программа (+50 ₽ за друга)</b>\n\n"
            f"<blockquote>"
            f"👥 Приглашено: <b>{stats['invited']}</b>\n"
            f"✅ Активных: <b>{stats['rewarded']}</b>\n"
            f"💰 Заработано: <b>{stats['earned_rub']} ₽</b>"
            f"</blockquote>\n\n"
            f"🔗 Ссылка на бота:\n<code>https://t.me/{bot_u}?start=ref_{tg_id}</code>\n\n"
            f"🌐 Ссылка на сайт:\n<code>{SITE_URL}/?ref={tg_id}</code>",
            reply_markup=bottom_menu_keyboard(),
        )
        return

    if text == "📈 Моя сводка":
        USER_FLOW.pop(tg_id, None)
        _send_seller_digest(bot, chat_id, tg_id, user)
        return

    if text == "🧮 Калькулятор":
        USER_FLOW[tg_id] = {"step": "profit_calc"}
        bot.send_message(
            chat_id,
            "🧮 <b>Калькулятор перекупа и комиссий Arizona RP</b>\n\n"
            "Отправьте через пробел <b>цену покупки и цену продажи</b>, например:\n"
            "<code>500кк 620кк</code> или <code>12кк 15кк vc</code>",
            reply_markup=bottom_menu_keyboard(),
        )
        return

    if text == "👤 Профиль":
        USER_FLOW.pop(tg_id, None)
        if not user:
            start_registration(bot, chat_id, tg_id)
            return
        srv_name = SERVERS_MAP.get(user["server_id"], user["server_id"])
        sp = get_seller_profile(tg_id)
        ds_h = get_user_discord(tg_id)
        bot.send_message(
            chat_id,
            f"👤 <b>Ваш профиль Arizona RP Market</b>\n\n"
            f"<blockquote>"
            f"Ник: <b>{user['rp_nick']}</b> {'✅' if sp.get('verified') else ''}\n"
            f"Сервер: <b>{srv_name}</b>\n"
            f"Discord: <b>{ds_h or 'Не привязан'}</b>\n"
            f"Сделок: <b>{sp.get('deals_count', 0)} / 100</b>"
            f"</blockquote>",
            reply_markup={
                "inline_keyboard": [
                    [
                        {"text": "✏️ Сменить RP-ник", "callback_data": "profile:nick"},
                        {"text": "🌐 Сменить сервер", "callback_data": "profile:server"},
                    ],
                    [
                        {"text": "🔗 Привязать Discord", "callback_data": "profile:discord"},
                        {"text": "📦 Мои лоты", "callback_data": "menu:my"},
                    ],
                    [{"text": "🌐 Открыть личный кабинет на сайте", "url": SITE_URL}],
                ]
            },
        )
        return

    if text == "🌐 Сайт и Discord":
        USER_FLOW.pop(tg_id, None)
        bot.send_message(
            chat_id,
            "<b>🌐 Официальные ресурсы Arizona RP Market</b>\n\n"
            "• Торговая площадка (33 сервера + Vice City)\n"
            "• Discord-сервер с авто-лотами, VIP-зоной и поддержкой\n"
            "• Telegram-канал с новостями",
            reply_markup={
                "inline_keyboard": [
                    [{"text": "🌐 Открыть сайт Arizona RP Market", "url": SITE_URL}],
                    [{"text": "💬 Вступить в Discord-сервер", "url": "https://discord.gg/H644ffP2Dt"}],
                    [{"text": "📢 Telegram-канал новостей", "url": "https://t.me/arizona_rp_market_news"}],
                ]
            },
        )
        return

    # /price <query>
    if text.startswith("/price"):
        parts = text.split(maxsplit=1)
        if len(parts) < 2:
            top_lines = "\n".join(
                f"• <b>{name}</b> — {fmt_compact(vc)} VC$ (~{fmt_compact(vc * DEFAULT_VC_RATE)} SA$)"
                for name, vc, _ in PRICES_DB[:6]
            )
            bot.send_message(
                chat_id,
                f"<b>Цены Arizona RP (Vice City)</b>\n\n"
                f"<blockquote>{top_lines}</blockquote>\n\n"
                f"Поиск по названию: <code>/price кирка</code> или <code>/price add</code>",
            )
            return
        q = parts[1].strip().lower()
        hits = [item for item in PRICES_DB if q in item[0].lower()]
        if not hits:
            bot.send_message(
                chat_id,
                f"По запросу <code>{parts[1].strip()}</code> ничего не найдено. Попробуйте: <code>кирка</code>, <code>шар</code>, <code>add</code>, <code>brabus</code>, <code>видеокарта</code>.",
            )
            return
        lines = "\n".join(
            f"• <b>{name}</b>\n  Средняя: <b>{fmt_compact(vc)} VC$</b> (~{fmt_compact(vc * DEFAULT_VC_RATE)} SA$)\n  Коридор: {rng}"
            for name, vc, rng in hits[:6]
        )
        bot.send_message(
            chat_id,
            f"<b>Результаты по «{parts[1].strip()}»</b>\n\n<blockquote>{lines}</blockquote>",
        )
        return

    # /vc <amount>
    if text.startswith("/vc"):
        parts = text.split(maxsplit=1)
        if len(parts) < 2:
            bot.send_message(
                chat_id,
                f"<b>Конвертер Vice City</b> (курс 1 VC$ = {DEFAULT_VC_RATE} SA$)\n\n"
                f"Пример: <code>/vc 15кк</code> или <code>/vc 4400000</code>",
            )
            return
        val = parse_short_amount(parts[1].strip())
        if not val or val <= 0:
            bot.send_message(chat_id, "Укажите сумму, например: <code>/vc 15кк</code> или <code>/vc 500к</code>")
            return
        to_sa = val * DEFAULT_VC_RATE
        to_vc = round(val / DEFAULT_VC_RATE)
        bot.send_message(
            chat_id,
            f"<b>Конвертер VC$ ↔ SA$</b> (курс 1:{DEFAULT_VC_RATE})\n\n"
            f"<blockquote>"
            f"<b>{fmt_compact(val)} VC$</b> = <b>{fmt_compact(to_sa)} SA$</b>\n"
            f"<b>{fmt_compact(val)} SA$</b> = <b>{fmt_compact(to_vc)} VC$</b>"
            f"</blockquote>",
        )
        return

    # /post — подать объявление прямо в боте
    if text == "/post":
        if not user:
            start_registration(bot, chat_id, tg_id)
            return
        USER_FLOW[tg_id] = {"step": "post_cat"}
        bot.send_message(
            chat_id,
            "<b>Подача объявления</b>\n\nВыберите категорию товара:",
            reply_markup=post_category_keyboard(),
        )
        return

    # /sniper [предмет] [макс_цена_SA$] — алерты на новые лоты
    if text.startswith("/sniper"):
        parts = text.split(maxsplit=1)
        if len(parts) < 2 or not parts[1].strip():
            alerts = list_price_alerts(tg_id)
            if not alerts:
                bot.send_message(
                    chat_id,
                    "🎯 <b>Снайпер ЦР / АБ</b>\n\n"
                    "У вас пока нет активных отслеживаний.\n"
                    "Добавьте фильтр командой:\n"
                    "<code>/sniper Магический шар 1500000000</code>\n"
                    "или настройте в разделе «Сохранённые» на сайте.",
                )
            else:
                lines = ["🎯 <b>Ваши активные Снайпер-фильтры:</b>\n"]
                for al in alerts:
                    cap = f"до {int(al['max_price']):,} {al['currency']}".replace(",", " ") if al["max_price"] else "любая цена"
                    lines.append(f"• <b>{al['query']}</b> ({al['server_id'].upper()}, {cap})")
                lines.append("\nУправлять фильтрами можно на сайте в разделе «Сохранённые».")
                bot.send_message(chat_id, "\n".join(lines))
            return
        raw_arg = parts[1].strip()
        tokens = raw_arg.split()
        max_p = 0
        if len(tokens) >= 2 and tokens[-1].replace(" ", "").isdigit():
            max_p = int(tokens[-1])
            q = " ".join(tokens[:-1]).strip()
        else:
            q = raw_arg
        create_price_alert(tg_id, q, server_id="all", max_price=max_p, currency="SA$")
        cap_txt = f"до <b>{max_p:,} SA$</b>".replace(",", " ") if max_p else "по любой цене"
        bot.send_message(
            chat_id,
            f"✅ <b>Снайпер включён!</b>\n\nПредмет: <b>{q}</b>\nПорог: {cap_txt}\n"
            f"Как только на площадке появится подходящий лот, я сразу пришлю уведомление сюда.",
        )
        return

    # /market [запрос] — просмотр и поиск лотов
    if text.startswith("/market"):
        parts = text.split(maxsplit=1)
        q = parts[1].strip() if len(parts) > 1 else ""
        send_market_feed(bot, chat_id, q)
        return

    # /my — мои объявления
    if text == "/my":
        send_my_lots(bot, chat_id, tg_id)
        return

    # /wallet — кошелёк и VIP
    if text == "/wallet":
        send_wallet_summary(bot, chat_id, tg_id)
        return

    # /calc <скупка> <продажа> — калькулятор перекупа (в VC$)
    if text.startswith("/calc"):
        parts = text.split()
        if len(parts) < 3:
            bot.send_message(
                chat_id,
                "<b>Калькулятор перекупа (VC$)</b>\n\n"
                "Пример: <code>/calc 15кк 16.5кк</code>\n"
                "Посчитает чистую прибыль с комиссией ЦР (2% ADD VIP и 4% обычная).",
            )
            return
        buy_v = parse_short_amount(parts[1])
        sell_v = parse_short_amount(parts[2])
        if not buy_v or not sell_v or buy_v <= 0:
            bot.send_message(chat_id, "Укажите две суммы, например: <code>/calc 15кк 16.5кк</code>")
            return
        p_add = sell_v - buy_v - round(sell_v * 0.02)
        p_std = sell_v - buy_v - round(sell_v * 0.04)
        roi = (p_add / buy_v) * 100
        bot.send_message(
            chat_id,
            f"<b>Расчёт перекупа</b>\n\n"
            f"<blockquote>"
            f"Скупка: <b>{fmt_compact(buy_v)} VC$</b>\n"
            f"Продажа: <b>{fmt_compact(sell_v)} VC$</b>\n\n"
            f"С ADD VIP (2%): <b>{'+' if p_add >= 0 else ''}{fmt_compact(p_add)} VC$</b> (~{fmt_compact(p_add * DEFAULT_VC_RATE)} SA$)\n"
            f"Обычная лавка (4%): <b>{'+' if p_std >= 0 else ''}{fmt_compact(p_std)} VC$</b>\n"
            f"Окупаемость (ROI): <b>{roi:.1f}%</b>"
            f"</blockquote>",
        )
        return

    # /buy — встроенный магазин VIP и пополнения баланса прямо в боте
    if text in ("/buy", "/pay", "/vip"):
        bot.send_message(
            chat_id,
            "<b>Магазин Arizona RP Market</b>\n\n"
            "<blockquote>Выберите тариф VIP или пополнение баланса. Оплата доступна через CryptoBot (СБП P2P / крипта) и Telegram Stars (⭐).</blockquote>",
            reply_markup=shop_items_keyboard(),
        )
        return

    # /postnews — ручная публикация новости в канал @arizona_rp_market_news
    if text == "/postnews":
        import channel_news
        ok, msg = channel_news.post_channel_news_now()
        bot.send_message(chat_id, msg)
        return

    # /site
    if text == "/site":
        bot.send_message(
            chat_id,
            f"<b>ARIZONA RP MARKET</b>\n\n"
            f"🌐 Сайт: {SITE_URL}\n"
            f"💬 Discord-сервер: https://discord.gg/H644ffP2Dt\n"
            f"📢 Telegram-канал: https://t.me/arizona_rp_market_news",
            reply_markup={
                "inline_keyboard": [
                    [{"text": "🌐 Открыть сайт", "url": SITE_URL}],
                    [
                        {"text": "💬 Discord-сервер", "url": "https://discord.gg/H644ffP2Dt"},
                        {"text": "📢 ТГ-канал", "url": "https://t.me/arizona_rp_market_news"},
                    ],
                ]
            },
        )
        return

    # /profile
    if text == "/profile":
        if not user:
            start_registration(bot, chat_id, tg_id)
            return
        srv_name = SERVERS_MAP.get(user["server_id"], user["server_id"])
        bot.send_message(
            chat_id,
            f"<b>Профиль Arizona RP Market</b>\n\n"
            f"<blockquote>"
            f"Ник: <b>{user['rp_nick']}</b>\n"
            f"Сервер: <b>{srv_name}</b>\n"
            f"Telegram: @{user['tg_username']}"
            f"</blockquote>\n\n"
            f"Сменить ник: <code>/setnick Name_Surname</code>\n"
            f"Сменить сервер: <code>/setserver 07</code>",
            reply_markup=main_menu_keyboard(),
        )
        return

    # /setnick
    if text.startswith("/setnick"):
        parts = text.split(maxsplit=1)
        if len(parts) < 2 or not re.match(r"^[A-Za-z0-9_]{3,24}$", parts[1].strip()):
            bot.send_message(chat_id, "Укажите ник в формате: <code>/setnick Connor_Vercetti</code>")
            return
        new_nick = parts[1].strip()
        srv_id = user["server_id"] if user else "07"
        upsert_user(tg_id, username, first_name, new_nick, srv_id)
        bot.send_message(chat_id, f"✅ Никнейм обновлён: <b>{new_nick}</b>")
        return

    # /search <query>
    if text.startswith("/search"):
        parts = text.split(maxsplit=1)
        q = parts[1].strip() if len(parts) > 1 else ""
        send_market_feed(bot, chat_id, query=q)
        return

    # /sell — quick step-by-step listing creation
    if text.startswith("/sell"):
        USER_FLOW[tg_id] = {"step": "post_category"}
        bot.send_message(
            chat_id,
            "<b>➕ Выставить объявление на Arizona RP Market</b>\n\nВыберите категорию товара:",
            reply_markup=post_category_keyboard(),
        )
        return

    # /verify — seller verification with /stats + /time screenshot
    if text.startswith("/verify"):
        sp = get_seller_profile(tg_id)
        deals = int(sp.get("deals_count", 0))
        if sp.get("verified"):
            bot.send_message(
                chat_id,
                f"✅ <b>Вы уже верифицированный продавец!</b>\n\n"
                f"📊 Выполнено сделок: <b>{deals} / 100</b>\n"
                f"{'🏆 У вас открыт статус Элитного продавца и секретный канал в Discord!' if deals >= 100 else f'До роли 🏆 Элитный продавец и секретного Discord-канала осталось: <b>{max(0, 100 - deals)} сделок</b>.'}",
                reply_markup=main_menu_keyboard(),
            )
            return
        USER_FLOW[tg_id] = {"step": "verify_proof"}
        bot.send_message(
            chat_id,
            "🛡️ <b>Верификация продавца ✅</b>\n\n"
            "Отправьте сюда <b>скриншот из игры с командой /stats + /time</b> (как фото).\n\n"
            "После одобрения вы получите:\n"
            "• Значок <b>✅ Проверенный продавец</b> на сайте\n"
            "• Роль <b>✅ Проверенный продавец</b> в Discord\n"
            "• Прогресс к <b>🏆 Элитному продавцу (100+ сделок)</b> и секретному каналу!",
        )
        return

    # /ref — referral system
    if text.startswith("/ref"):
        stats = get_referral_stats(tg_id)
        bot_u = os.environ.get("TELEGRAM_BOT_USERNAME", "arizona_market_auth_bot").strip().lstrip("@")
        bot_link = f"https://t.me/{bot_u}?start=ref_{tg_id}"
        site_link = f"{SITE_URL}/?ref={tg_id}"
        bot.send_message(
            chat_id,
            f"🎁 <b>Реферальная программа Arizona RP Market</b>\n\n"
            f"Приглашайте друзей: как только друг выставит первый лот или пополнит баланс — вы получите <b>+50 АМ-₽</b>, а друг <b>+25 АМ-₽</b>!\n\n"
            f"<blockquote>"
            f"👥 Приглашено друзей: <b>{stats['invited']}</b>\n"
            f"✅ Активных (начислено): <b>{stats['rewarded']}</b>\n"
            f"💰 Заработано: <b>{stats['earned_rub']} ₽</b>"
            f"</blockquote>\n\n"
            f"🔗 Ссылка на бота:\n<code>{bot_link}</code>\n\n"
            f"🌐 Ссылка на сайт:\n<code>{site_link}</code>",
            reply_markup=main_menu_keyboard(),
        )
        return

    # /budget <amount> [server_id] — Item 6
    if text.startswith("/budget"):
        parts = text.split()
        if len(parts) < 2:
            bot.send_message(
                chat_id,
                "💰 <b>Подбор лотов под ваш бюджет</b>\n\n"
                "Отправьте сумму (и при желании номер сервера), например:\n"
                "<code>/budget 500кк</code>\n"
                "<code>/budget 15кк vc</code>\n"
                "<code>/budget 1.2ккк 07</code>",
            )
            return
        raw_amt = parts[1]
        is_vc = any(p.lower() in ("vc", "вс", "vc$") for p in parts[1:]) or "vc" in raw_amt.lower()
        amt = parse_short_amount(raw_amt)
        if not amt or amt <= 0:
            bot.send_message(chat_id, "Не понял бюджет. Пример: <code>/budget 500кк</code> или <code>/budget 10кк vc</code>")
            return
        budget_sa = amt * DEFAULT_VC_RATE if is_vc else amt
        srv_filter = None
        for p in parts[2:]:
            pl = p.lower()
            if pl in SERVERS_MAP or (pl.isdigit() and pl.zfill(2) in SERVERS_MAP):
                srv_filter = pl.zfill(2) if pl.isdigit() else pl
        lots = list_db_listings(limit=80)
        matched = [
            l for l in lots
            if int(l.get("price_sa") or 0) > 0
            and int(l.get("price_sa") or 0) <= budget_sa
            and (not srv_filter or str(l.get("server_id")) == srv_filter)
        ]
        matched.sort(key=lambda x: int(x.get("price_sa") or 0), reverse=True)
        lines = []
        for l in matched[:5]:
            s_name = SERVERS_MAP.get(str(l.get("server_id")), str(l.get("server_id")))
            lines.append(f"• <b>{l['title']}</b> — <b>{fmt_compact(l['price_sa'])} SA$</b> ({s_name})\n  Продавец: {l['seller_nick']} {l.get('seller_tg', '')}")
        if not lines:
            # Suggest best items from Vice City price index fitting the budget
            budget_vc = round(budget_sa / DEFAULT_VC_RATE)
            vc_hits = [p for p in PRICES_DB if p[1] <= budget_vc]
            vc_hits.sort(key=lambda x: x[1], reverse=True)
            for name, vc, rng in vc_hits[:5]:
                lines.append(f"• <b>{name}</b> — ~<b>{fmt_compact(vc)} VC$</b> (~{fmt_compact(vc * DEFAULT_VC_RATE)} SA$)")
            header = f"💰 <b>Лучшие ориентиры рынка под бюджет {fmt_compact(budget_sa)} SA$</b>\n(активных лотов ниже суммы пока нет):"
        else:
            header = f"💰 <b>Топ-5 лотов в рамках бюджета {fmt_compact(budget_sa)} SA$:</b>"
        bot.send_message(
            chat_id,
            f"{header}\n\n<blockquote>" + ("\n".join(lines) if lines else "Повысьте бюджет — минимальные цены начинаются от ~50кк SA$.") + f"</blockquote>\n\n🌐 Все лоты: {SITE_URL}",
            reply_markup=main_menu_keyboard(),
        )
        return

    # /digest — Personal Seller Daily Summary in DM only (Item 7)
    if text.startswith("/digest"):
        _send_seller_digest(bot, chat_id, tg_id, user)
        return

    # /profit <buy> <sell> — Item 5
    if text.startswith("/profit"):
        parts = text.split(maxsplit=1)
        if len(parts) < 2:
            USER_FLOW[tg_id] = {"step": "profit_calc"}
            bot.send_message(chat_id, "🧮 Введите цену покупки и продажи через пробел (например: <code>500кк 620кк</code>):")
            return
        _run_profit_calc(bot, chat_id, parts[1])
        return

    # /giveaway <prize> — Item 8 (launch Discord giveaway from Telegram!)
    if text.startswith("/giveaway"):
        parts = text.split(maxsplit=1)
        if len(parts) < 2:
            bot.send_message(chat_id, "🎉 Пример запуска розыгрыша в Discord:\n<code>/giveaway VIP Plus на 30 дней</code>")
            return
        ok, msg_res = start_discord_giveaway(parts[1].strip(), winners_count=1)
        bot.send_message(chat_id, f"{'✅' if ok else '❌'} {msg_res}")
        return

    # /x4alert [text] — Admin announcement to Discord #🔔-акции-и-x4 (Item 11)
    if text.startswith("/x4alert"):
        parts = text.split(maxsplit=1)
        custom_msg = parts[1].strip() if len(parts) > 1 else ""
        ok, msg_res = announce_x4_to_discord(message=custom_msg)
        bot.send_message(chat_id, f"{'✅' if ok else '❌'} {msg_res}")
        return

    # /setserver
    if text.startswith("/setserver"):
        parts = text.split(maxsplit=1)
        if len(parts) < 2:
            bot.send_message(chat_id, "Укажите номер сервера (01–33), например: <code>/setserver 07</code>")
            return
        srv = parts[1].strip().zfill(2) if parts[1].strip().isdigit() else parts[1].strip().lower()
        if srv not in SERVERS_MAP:
            bot.send_message(chat_id, "Неверный номер сервера. Доступны от <code>01</code> до <code>33</code>.")
            return
        nick = user["rp_nick"] if user else (first_name or "Arizona_Player")
        upsert_user(tg_id, username, first_name, nick, srv)
        bot.send_message(chat_id, f"✅ Основной сервер изменён на <b>{SERVERS_MAP[srv]}</b>")
        return

    # Check if user is in registration / interactive button flow
    flow = USER_FLOW.get(tg_id)
    if flow:
        if flow["step"] == "profit_calc":
            USER_FLOW.pop(tg_id, None)
            _run_profit_calc(bot, chat_id, text)
            return

        if flow["step"] == "change_nick":
            if not re.match(r"^[A-Za-z0-9_]{3,24}$", text):
                bot.send_message(chat_id, "Ник должен быть на латинице с <code>_</code> (3–24 символа), например: <code>Connor_Vercetti</code>:")
                return
            srv = user["server_id"] if user else "07"
            upsert_user(tg_id, username, first_name, text, srv)
            USER_FLOW.pop(tg_id, None)
            bot.send_message(chat_id, f"✅ Игровой RP-ник изменён на <b>{text}</b>!", reply_markup=bottom_menu_keyboard())
            return

        if flow["step"] == "link_discord":
            handle = text.strip().lstrip("@")
            if len(handle) < 2 or len(handle) > 40:
                bot.send_message(chat_id, "Введите корректный Discord username (например: <code>dimasikdev</code>):")
                return
            set_user_discord(tg_id, handle)
            USER_FLOW.pop(tg_id, None)
            w = get_or_create_wallet(tg_id)
            sp = get_seller_profile(tg_id)
            sync_lines = [f"🔗 Discord <code>{handle}</code> успешно привязан!"]
            if w.get("vip_tier") in ("vip", "vip_pro", "vip_plus"):
                ok_v, msg_v = sync_user_vip_role(handle, w["vip_tier"])
                sync_lines.append(f"• VIP-роль: {msg_v}")
            if sp.get("verified"):
                _, msg_vr = grant_verified_seller_role(handle)
                sync_lines.append(f"• Верификация: {msg_vr}")
            if int(sp.get("deals_count", 0)) >= 100:
                _, msg_el = grant_elite_seller_role(handle)
                sync_lines.append(f"• 100+ сделок: {msg_el}")
            bot.send_message(chat_id, "\n".join(sync_lines), reply_markup=bottom_menu_keyboard())
            return

        if flow["step"] == "search_query":
            USER_FLOW.pop(tg_id, None)
            send_market_feed(bot, chat_id, query=text)
            return

        if flow["step"] == "budget_input":
            USER_FLOW.pop(tg_id, None)
            _run_budget_search(bot, chat_id, text)
            return

        if flow["step"] == "price_query":
            USER_FLOW.pop(tg_id, None)
            _run_price_lookup(bot, chat_id, text)
            return

        if flow["step"] == "sniper_query":
            flow["query"] = text[:60]
            flow["step"] = "sniper_max"
            bot.send_message(
                chat_id,
                f"🎯 Предмет: <b>{flow['query']}</b>\nУкажите максимальную цену (например <code>500кк</code>) или отправьте <code>0</code> для любой цены:",
            )
            return

        if flow["step"] == "sniper_max":
            max_p = parse_short_amount(text) or 0
            create_price_alert(tg_id=str(tg_id), query=flow["query"], server_id="all", max_price=max_p, currency="SA$")
            USER_FLOW.pop(tg_id, None)
            bot.send_message(
                chat_id,
                f"✅ <b>Снайпер настроен!</b>\nОтслеживаем: <b>{flow['query']}</b>"
                + (f" до <b>{fmt_compact(max_p)} SA$</b>." if max_p > 0 else " (любая цена)."),
                reply_markup=bottom_menu_keyboard(),
            )
            return

        if flow["step"] == "post_title":
            if len(text) < 3 or len(text) > 90:
                bot.send_message(chat_id, "Название должно быть от 3 до 90 символов. Попробуйте снова:")
                return
            flow["title"] = text
            flow["step"] = "post_price"
            bot.send_message(
                chat_id,
                "Укажите цену (можно с валютой, например: <code>15кк VC</code> или <code>500кк SA</code>):",
            )
            return

        if flow["step"] == "post_price":
            val = parse_short_amount(text)
            if not val or val <= 0:
                bot.send_message(chat_id, "Не понял сумму. Пример: <code>15кк VC</code> или <code>850кк SA</code>:")
                return
            is_vc = "vc" in text.lower() or "вс" in text.lower()
            flow["currency"] = "VC$" if is_vc else "SA$"
            flow["price_sa"] = val * DEFAULT_VC_RATE if is_vc else val
            flow["step"] = "post_desc"
            bot.send_message(
                chat_id,
                "Напишите короткое описание (заточка, тюнинг, торг, перегон на VC):",
            )
            return

        if flow["step"] == "post_desc":
            flow["description"] = text
            flow["step"] = "post_photo"
            bot.send_message(
                chat_id,
                "📸 Прикрепите <b>фото товара</b> (просто отправьте картинку) или нажмите «Пропустить фото»:",
                reply_markup={
                    "inline_keyboard": [[
                        {"text": "⏭️ Пропустить фото и опубликовать", "callback_data": "post:skip_photo"},
                        {"text": "Отмена", "callback_data": "post:cancel"},
                    ]]
                },
            )
            return

        if flow["step"] == "nick":
            if not re.match(r"^[A-Za-z0-9_]{3,24}$", text):
                bot.send_message(
                    chat_id,
                    "Ник должен состоять из латинских букв, цифр и <code>_</code> (от 3 до 24 символов), например: <code>Alex_Mercer</code>.",
                )
                return
            flow["nick"] = text
            flow["step"] = "server"
            bot.send_message(
                chat_id,
                f"Отлично, <b>{text}</b>! Теперь выберите ваш основной сервер Arizona RP "
                f"(кнопкой ниже или отправьте номер от <code>01</code> до <code>33</code>):",
                reply_markup=server_keyboard(),
            )
            return

        if flow["step"] == "server":
            srv = text.zfill(2) if text.isdigit() else text.lower()
            if srv not in SERVERS_MAP:
                bot.send_message(chat_id, "Введите номер сервера от <code>01</code> до <code>33</code> или нажмите кнопку выше.")
                return
            saved_user = upsert_user(tg_id, username, first_name, flow["nick"], srv)
            pending_code = flow.get("pending_code")
            USER_FLOW.pop(tg_id, None)
            bot.send_message(
                chat_id,
                f"🎉 <b>Регистрация завершена!</b>\nНик: <b>{saved_user['rp_nick']}</b>\nСервер: <b>{SERVERS_MAP[srv]}</b>\n\nПользуйтесь удобными кнопками меню внизу 👇",
                reply_markup=bottom_menu_keyboard(),
            )
            if pending_code:
                prompt_code_confirmation(bot, chat_id, saved_user, pending_code)
            return

    # Direct ARZ-XXXXXX login code pasted by user
    match = re.search(r"ARZ-\d{6}", text.upper())
    if match:
        code = match.group(0)
        if not user:
            start_registration(bot, chat_id, tg_id, pending_code=code)
        else:
            prompt_code_confirmation(bot, chat_id, user, code)
        return

    bot.send_message(
        chat_id,
        "Отправьте код входа с сайта (например: <code>ARZ-123456</code>) или используйте /profile.",
    )


def _run_profit_calc(bot: TelegramBot, chat_id: int, raw: str):
    parts = raw.strip().split()
    if len(parts) < 2:
        bot.send_message(chat_id, "Укажите две суммы через пробел: покупка и продажа (например: <code>500кк 620кк</code>).", reply_markup=bottom_menu_keyboard())
        return
    is_vc = any(p.lower() in ("vc", "вс", "vc$") for p in parts) or "vc" in raw.lower()
    buy = parse_short_amount(parts[0])
    sell = parse_short_amount(parts[1])
    if not buy or not sell or buy <= 0 or sell <= 0:
        bot.send_message(chat_id, "Не понял суммы. Пример: <code>500кк 620кк</code> или <code>12кк 15кк vc</code>", reply_markup=bottom_menu_keyboard())
        return
    cur = "VC$" if is_vc else "SA$"
    lines = []
    for pct, label in ((1, "ADD VIP + улучшение (1%)"), (2, "ADD VIP (2%)"), (4, "Обычная лавка (4%)")):
        net_sell = round(sell * (1 - pct / 100))
        prof = net_sell - buy
        roi = round((prof / buy) * 100, 1)
        sign = "+" if prof >= 0 else ""
        icon_s = "🟢" if prof > 0 else "🔴"
        lines.append(f"{icon_s} <b>{label}:</b> {sign}{fmt_compact(prof)} {cur} (ROI {sign}{roi}%)")
    bot.send_message(
        chat_id,
        f"🧮 <b>Расчёт перекупа ({fmt_compact(buy)} → {fmt_compact(sell)} {cur})</b>\n\n"
        f"<blockquote>" + "\n".join(lines) + "</blockquote>",
        reply_markup=bottom_menu_keyboard(),
    )


def _run_price_lookup(bot: TelegramBot, chat_id: int, raw_q: str):
    q = raw_q.strip().lower()
    hits = [item for item in PRICES_DB if q in item[0].lower()]
    if not hits:
        bot.send_message(
            chat_id,
            f"По запросу <code>{raw_q.strip()}</code> ничего не найдено. Попробуйте: <code>кирка</code>, <code>шар</code>, <code>add</code>, <code>brabus</code>, <code>видеокарта</code>.",
            reply_markup=bottom_menu_keyboard(),
        )
        return
    lines = "\n".join(
        f"• <b>{name}</b>\n  Средняя: <b>{fmt_compact(vc)} VC$</b> (~{fmt_compact(vc * DEFAULT_VC_RATE)} SA$)\n  Коридор: {rng}"
        for name, vc, rng in hits[:6]
    )
    bot.send_message(
        chat_id,
        f"📊 <b>Результаты по «{raw_q.strip()}»</b>\n\n<blockquote>{lines}</blockquote>",
        reply_markup=bottom_menu_keyboard(),
    )


def _run_budget_search(bot: TelegramBot, chat_id: int, raw_text: str):
    parts = raw_text.strip().split()
    raw_amt = parts[0] if parts else raw_text
    is_vc = any(p.lower() in ("vc", "вс", "vc$") for p in parts) or "vc" in raw_amt.lower()
    amt = parse_short_amount(raw_amt)
    if not amt or amt <= 0:
        bot.send_message(chat_id, "Не понял бюджет. Пример: <code>500кк</code> или <code>15кк vc</code>", reply_markup=bottom_menu_keyboard())
        return
    budget_sa = amt * DEFAULT_VC_RATE if is_vc else amt
    lots = list_db_listings(limit=80)
    matched = [l for l in lots if 0 < int(l.get("price_sa") or 0) <= budget_sa]
    matched.sort(key=lambda x: int(x.get("price_sa") or 0), reverse=True)
    lines = []
    for l in matched[:5]:
        s_name = SERVERS_MAP.get(str(l.get("server_id")), str(l.get("server_id")))
        lines.append(f"• <b>{l['title']}</b> — <b>{fmt_compact(l['price_sa'])} SA$</b> ({s_name})\n  Продавец: {l['seller_nick']} {l.get('seller_tg', '')}")
    if not lines:
        budget_vc = round(budget_sa / DEFAULT_VC_RATE)
        vc_hits = [p for p in PRICES_DB if p[1] <= budget_vc]
        vc_hits.sort(key=lambda x: x[1], reverse=True)
        for name, vc, _ in vc_hits[:5]:
            lines.append(f"• <b>{name}</b> — ~<b>{fmt_compact(vc)} VC$</b> (~{fmt_compact(vc * DEFAULT_VC_RATE)} SA$)")
        header = f"💰 <b>Лучшие ориентиры рынка под бюджет {fmt_compact(budget_sa)} SA$:</b>"
    else:
        header = f"💰 <b>Топ-5 лотов под бюджет {fmt_compact(budget_sa)} SA$:</b>"
    bot.send_message(
        chat_id,
        f"{header}\n\n<blockquote>" + ("\n".join(lines) if lines else "Повысьте бюджет — минимальные цены от ~50кк SA$.") + f"</blockquote>\n\n🌐 Все лоты: {SITE_URL}",
        reply_markup=bottom_menu_keyboard(),
    )


def _send_seller_digest(bot: TelegramBot, chat_id: int, tg_id: int, user):
    lots = list_user_db_listings(tg_id)
    offers = list_user_offers(tg_id)
    pending_in = [o for o in offers.get("incoming", []) if o.get("status") == "pending"]
    sp = get_seller_profile(tg_id)
    ref = get_referral_stats(tg_id)
    w = get_or_create_wallet(tg_id)
    deals = int(sp.get("deals_count", 0))
    nick = user["rp_nick"] if user else f"ID {tg_id}"
    bot.send_message(
        chat_id,
        f"📈 <b>Личная сводка продавца · {nick}</b>\n\n"
        f"<blockquote>"
        f"📦 Активных лотов: <b>{len(lots)}</b>\n"
        f"🤝 Ожидают ответа по торгу: <b>{len(pending_in)}</b>\n"
        f"🛡️ Верификация: <b>{'✅ Проверенный' if sp.get('verified') else 'Не пройдена (/verify)'}</b>\n"
        f"🏆 Выполнено сделок: <b>{deals} / 100</b> {'(Секретный канал открыт!)' if deals >= 100 else f'(осталось {100 - deals})'}\n"
        f"🎁 Приглашено друзей: <b>{ref['invited']}</b> (+{ref['earned_rub']} ₽)\n"
        f"💳 AM-Баланс: <b>{w.get('balance_rub', 0)} ₽</b>"
        f"</blockquote>\n\n"
        f"🔗 Ваша лавка: {SITE_URL}/?shop={urllib.parse.quote(nick)}",
        reply_markup=main_menu_keyboard(),
    )


def handle_inline_query(bot: TelegramBot, iq: dict):
    """Telegram Inline Mode: @arizona_market_auth_bot <query> in ANY chat (Item 5)."""
    iq_id = iq.get("id")
    if not iq_id:
        return
    q = (iq.get("query") or "").strip().lower()
    results = []

    # 1) Active listings from DB
    lots = list_db_listings(limit=40)
    for l in lots:
        title = str(l.get("title") or "")
        if q and q not in title.lower():
            continue
        srv_name = SERVERS_MAP.get(str(l.get("server_id")), str(l.get("server_id")))
        price_str = f"{fmt_compact(l['price_sa'])} SA$"
        shop_url = f"{SITE_URL}/?shop={urllib.parse.quote(str(l.get('seller_nick') or ''))}"
        results.append({
            "type": "article",
            "id": f"lot_{l['id']}"[:60],
            "title": f"📦 {title[:60]}",
            "description": f"{price_str} · {srv_name} · {l.get('seller_nick', '')}",
            "input_message_content": {
                "message_text": (
                    f"📦 <b>{title}</b>\n"
                    f"💰 Цена: <b>{price_str}</b>\n"
                    f"🌴 Сервер: <b>{srv_name}</b>\n"
                    f"👤 Продавец: <b>{l.get('seller_nick', '')}</b> ({l.get('seller_tg', '')})\n\n"
                    f"🌐 Arizona RP Market: {shop_url}"
                ),
                "parse_mode": "HTML",
            },
        })
        if len(results) >= 6:
            break

    # 2) Market Price Index (Vice City / SA$)
    for idx, (name, vc, rng) in enumerate(PRICES_DB):
        if q and q not in name.lower():
            continue
        sa_est = vc * DEFAULT_VC_RATE
        results.append({
            "type": "article",
            "id": f"prc_{idx}",
            "title": f"📊 {name} — {fmt_compact(vc)} VC$",
            "description": f"~{fmt_compact(sa_est)} SA$ · Коридор: {rng}",
            "input_message_content": {
                "message_text": (
                    f"📊 <b>Рыночная цена Arizona RP</b>\n\n"
                    f"🏷️ Предмет: <b>{name}</b>\n"
                    f"💵 Средняя Vice City: <b>{fmt_compact(vc)} VC$</b> (~{fmt_compact(sa_est)} SA$)\n"
                    f"📈 Коридор: {rng}\n\n"
                    f"🌐 Актуальный рынок: {SITE_URL}"
                ),
                "parse_mode": "HTML",
            },
        })
        if len(results) >= 12:
            break

    bot.call("answerInlineQuery", {
        "inline_query_id": iq_id,
        "results": results[:12],
        "cache_time": 15,
    })


def _finalize_bot_listing(bot: TelegramBot, chat_id: int, tg_id: int, user, first_name: str, username: str, flow: dict, image_url: str = ""):
    saved_user = user or {"rp_nick": first_name or "Player", "tg_username": username or f"id{tg_id}", "server_id": "vc"}
    lot = create_db_listing(
        title=flow["title"],
        category=flow.get("category", "accessories"),
        deal_type="sell",
        server_id=saved_user.get("server_id", "vc"),
        price_sa=flow["price_sa"],
        currency=flow.get("currency", "SA$"),
        description=flow.get("description", ""),
        seller_tg_id=tg_id,
        seller_nick=saved_user["rp_nick"],
        seller_tg=f"@{saved_user['tg_username'].lstrip('@')}",
        image=image_url,
    )
    USER_FLOW.pop(tg_id, None)
    try:
        w = get_or_create_wallet(tg_id)
        sp = get_seller_profile(tg_id)
        publish_listing_to_discord(
            lot,
            seller_vip_tier=w.get("vip_tier", ""),
            seller_verified=bool(sp.get("verified")),
            seller_deals=int(sp.get("deals_count", 0)),
        )
        ref_res = reward_referral_if_eligible(tg_id)
        if ref_res and str(ref_res["referrer_tg_id"]).isdigit():
            bot.send_message(
                int(ref_res["referrer_tg_id"]),
                f"🎁 <b>Реферальный бонус!</b> Ваш друг разместил первый лот — начислено <b>+{ref_res['reward_rub']} АМ-₽</b>!",
            )
    except Exception:
        pass
    srv_name = SERVERS_MAP.get(lot["server_id"], lot["server_id"])
    vc_price = round(lot["price_sa"] / DEFAULT_VC_RATE)
    vr_str = f"/vr [Продам] {lot['title']} | {fmt_compact(lot['price_sa'])} SA$ ({fmt_compact(vc_price)} VC$) | {srv_name} | ТГ: {lot['seller_tg']}"
    bot.send_message(
        chat_id,
        f"✅ <b>Объявление опубликовано на сайте и в Discord!</b>\n\n"
        f"<blockquote>"
        f"<b>{lot['title']}</b>\n"
        f"Цена: {fmt_compact(lot['price_sa'])} SA$ (~{fmt_compact(vc_price)} VC$)\n"
        f"Сервер: {srv_name}"
        f"</blockquote>\n\n"
        f"Готовая строка для игрового /vr:\n<code>{vr_str}</code>",
        reply_markup=main_menu_keyboard(),
    )


def handle_callback(bot: TelegramBot, cb: dict):
    cb_id = cb["id"]
    data = cb.get("data") or ""
    msg = cb.get("message", {})
    chat_id = msg.get("chat", {}).get("id")
    from_user = cb.get("from", {})
    tg_id = from_user.get("id")
    username = from_user.get("username") or ""
    first_name = from_user.get("first_name") or ""

    if data == "menu:post":
        bot.answer_callback(cb_id)
        user = get_user_by_tg_id(tg_id)
        if not user:
            start_registration(bot, chat_id, tg_id)
            return
        USER_FLOW[tg_id] = {"step": "post_cat"}
        bot.send_message(chat_id, "<b>Подача объявления</b>\n\nВыберите категорию товара:", reply_markup=post_category_keyboard())
        return

    if data == "post:cancel":
        USER_FLOW.pop(tg_id, None)
        bot.answer_callback(cb_id, "Отменено")
        bot.send_message(chat_id, "Подача объявления отменена.", reply_markup=main_menu_keyboard())
        return

    if data.startswith("postcat:"):
        cat = data.split(":", 1)[1]
        USER_FLOW[tg_id] = {"step": "post_title", "category": cat}
        bot.answer_callback(cb_id)
        bot.send_message(chat_id, "Введите название лота (например: <code>Магический шар #3 +16</code>):")
        return

    if data == "menu:market":
        bot.answer_callback(cb_id)
        send_market_feed(bot, chat_id)
        return

    if data == "menu:my":
        bot.answer_callback(cb_id)
        send_my_lots(bot, chat_id, tg_id)
        return

    if data.startswith("mydel:"):
        lot_id = data.split(":", 1)[1]
        ok = delete_db_listing(lot_id, tg_id)
        bot.answer_callback(cb_id, "Объявление удалено" if ok else "Не найдено")
        if ok:
            send_my_lots(bot, chat_id, tg_id)
        return

    if data == "menu:wallet":
        bot.answer_callback(cb_id)
        send_wallet_summary(bot, chat_id, tg_id)
        return

    if data == "menu:prices":
        bot.answer_callback(cb_id)
        top_lines = "\n".join(
            f"• <b>{name}</b> — {fmt_compact(vc)} VC$ (~{fmt_compact(vc * DEFAULT_VC_RATE)} SA$)"
            for name, vc, _ in PRICES_DB[:8]
        )
        bot.send_message(
            chat_id,
            f"<b>Цены Arizona RP (Vice City)</b>\n\n<blockquote>{top_lines}</blockquote>\n\nПоиск: <code>/price кирка</code> · Конвертер: <code>/vc 15кк</code>",
        )
        return

    if data == "shop:open":
        bot.answer_callback(cb_id)
        bot.send_message(
            chat_id,
            "<b>💎 Магазин VIP Arizona RP Market</b>\n\n"
            "<blockquote>"
            "⭐ <b>VIP (199 ₽ / мес)</b>\n"
            "• Роль ⭐ VIP в Discord + VIP-зона + авто-пост в #💎-vip-лоты\n"
            "• 5 снайперов цен, -25% на бусты, +55 ₽ за реферала, экспорт портфеля\n\n"
            "🔥 <b>VIP Pro (449 ₽ / мес)</b>\n"
            "• Роль 🔥 VIP Pro + #инсайды-vice-city + Слив-радар «Дешевле рынка»\n"
            "• 15 снайперов, -50% на бусты, ×2 шанс в розыгрышах, ×1.5 к 100 сделкам и XP, +60 ₽ за реферала\n\n"
            "💎 <b>VIP Plus (899 ₽ / мес)</b>\n"
            "• Закреп в ТОП + <b>0 ₽ (БЕСПЛАТНО)</b> все поднятия и автоотправка!\n"
            "• Безлимит снайперов и лотов, Слив-радар «Дешевле рынка», премиум-витрина Лавки\n"
            "• ×2 прогресс к 100 сделкам (секретный клуб), ×2 рефералы (+100 ₽), ×2 шанс в розыгрышах и приоритет в тикетах поддержки!"
            "</blockquote>\n\n"
            "Выберите тариф (оплата через CryptoBot СБП/USDT или Telegram Stars ⭐):",
            reply_markup=shop_items_keyboard(),
        )
        return

    if data.startswith("shop:item:"):
        item_key = data.split(":", 2)[2]
        item = SHOP_ITEMS.get(item_key)
        bot.answer_callback(cb_id)
        if not item:
            return
        title, amount = item
        bot.send_message(
            chat_id,
            f"<b>{title}</b>\n\n"
            f"<blockquote>Сумма: <b>{amount} ₽</b></blockquote>\n\n"
            f"Выберите способ оплаты:",
            reply_markup=shop_methods_keyboard(item_key),
        )
        return

    if data.startswith("shop:pay:"):
        _, _, item_key, provider = data.split(":", 3)
        item = SHOP_ITEMS.get(item_key)
        bot.answer_callback(cb_id)
        if not item:
            return
        title, amount = item
        user = get_user_by_tg_id(tg_id)
        nick = user["rp_nick"] if user else (username or first_name or f"id{tg_id}")
        import payments as pay_mod

        if provider == "stars":
            stars_qty = pay_mod.rub_to_stars(amount)
            rec = pay_mod.create_payment_record(tg_id, nick, amount, "stars", item_key, f"XTR:{stars_qty}", "")
            bot.send_stars_invoice(chat_id, title, f"Оплата {title} для {nick}", rec["id"], stars_qty)
            return

        rec, err = pay_mod.start_payment(tg_id, nick, amount, provider, item_key, SITE_URL)
        if err or not rec:
            bot.send_message(chat_id, f"Не удалось создать счёт: {err}")
            return

        if provider == "cryptobot" and rec.get("pay_url"):
            bot.send_message(
                chat_id,
                f"<b>Счёт CryptoBot создан</b>\n\n"
                f"<blockquote>"
                f"Заказ: <code>{rec['id']}</code>\n"
                f"Товар: <b>{title}</b>\n"
                f"Сумма: <b>{amount} ₽</b>"
                f"</blockquote>\n\n"
                f"Нажмите «Оплатить в CryptoBot» (доступна крипта и СБП P2P), затем нажмите «Проверить оплату»:",
                reply_markup={
                    "inline_keyboard": [
                        [{"text": "Оплатить в CryptoBot", "url": rec["pay_url"]}],
                        [{"text": "Проверить оплату", "callback_data": f"shop:check:{rec['id']}"}],
                    ]
                },
            )
            return

    if data.startswith("shop:check:"):
        pay_id = data.split(":", 2)[2]
        import payments as pay_mod

        rec, wallet = pay_mod.sync_payment_status(pay_id)
        if rec and rec["status"] == "paid":
            bot.answer_callback(cb_id, "Оплата подтверждена!")
            bot.send_message(
                chat_id,
                f"<b>Оплата {rec['id']} прошла успешно!</b>\n"
                f"Тариф/баланс уже активированы на сайте {SITE_URL}.",
                reply_markup=main_menu_keyboard(),
            )
        else:
            bot.answer_callback(cb_id, "Оплата ещё не поступила. Попробуйте через пару секунд.")
        return

    if data == "menu:profile":
        user = get_user_by_tg_id(tg_id)
        bot.answer_callback(cb_id)
        if not user:
            start_registration(bot, chat_id, tg_id)
            return
        srv_name = SERVERS_MAP.get(user["server_id"], user["server_id"])
        bot.send_message(
            chat_id,
            f"<b>Профиль Arizona RP Market</b>\n\n"
            f"<blockquote>"
            f"Ник: <b>{user['rp_nick']}</b>\n"
            f"Сервер: <b>{srv_name}</b>\n"
            f"Telegram: @{user['tg_username']}"
            f"</blockquote>",
            reply_markup=main_menu_keyboard(),
        )
        return

    if data == "menu:server":
        user = get_user_by_tg_id(tg_id)
        bot.answer_callback(cb_id)
        if not user:
            start_registration(bot, chat_id, tg_id)
            return
        USER_FLOW[tg_id] = {"step": "server", "nick": user["rp_nick"], "pending_code": None}
        bot.send_message(
            chat_id,
            "Выберите основной сервер (или отправьте номер от <code>01</code> до <code>33</code>):",
            reply_markup=server_keyboard(),
        )
        return

    if data.startswith("srv:"):
        srv = data.split(":", 1)[1]
        flow = USER_FLOW.get(tg_id)
        if not flow or flow.get("step") != "server":
            bot.answer_callback(cb_id, "Используйте /setserver для смены сервера.")
            return
        saved_user = upsert_user(tg_id, username, first_name, flow["nick"], srv)
        pending_code = flow.get("pending_code")
        USER_FLOW.pop(tg_id, None)
        bot.answer_callback(cb_id, f"Выбран сервер {SERVERS_MAP.get(srv, srv)}")
        bot.send_message(
            chat_id,
            f"🎉 <b>Регистрация завершена!</b>\nНик: <b>{saved_user['rp_nick']}</b>\nСервер: <b>{SERVERS_MAP.get(srv, srv)}</b>\n\nПользуйтесь удобными кнопками меню внизу 👇",
            reply_markup=bottom_menu_keyboard(),
        )
        if pending_code:
            prompt_code_confirmation(bot, chat_id, saved_user, pending_code)
        return

    if data.startswith("confirm:"):
        code = data.split(":", 1)[1]
        user = get_user_by_tg_id(tg_id)
        if not user:
            bot.answer_callback(cb_id, "Сначала завершите регистрацию.")
            start_registration(bot, chat_id, tg_id, pending_code=code)
            return
        ok, message = confirm_auth_session(
            code, tg_id, user["tg_username"], user["rp_nick"], user["server_id"]
        )
        bot.answer_callback(cb_id, message)
        if ok:
            bot.send_message(
                chat_id,
                f"✅ <b>Вход на Arizona Market подтверждён!</b>\n"
                f"Вернитесь на сайт — вы уже авторизованы как <b>{user['rp_nick']}</b>.",
                reply_markup=bottom_menu_keyboard(),
            )
        else:
            bot.send_message(chat_id, f"⚠️ {message}")
        return

    if data.startswith("pay_ok:"):
        pay_id = data.split(":", 1)[1]
        ok, pay, _ = mark_payment_paid(pay_id)
        if ok and pay:
            bot.answer_callback(cb_id, f"Оплата {pay_id} подтверждена!")
            bot.send_message(
                chat_id,
                f"Оплата <code>{pay['id']}</code> на <b>{pay['amount_rub']} ₽</b> для <b>{pay['user_nick']}</b> подтверждена и зачислена.",
            )
        else:
            bot.answer_callback(cb_id, "Заказ не найден.")
        return

    if data.startswith("pay_no:"):
        pay_id = data.split(":", 1)[1]
        mark_payment_cancelled(pay_id)
        bot.answer_callback(cb_id, "Оплата отклонена.")
        bot.send_message(chat_id, f"Заявка <code>{pay_id}</code> отклонена.")
        return

    if data == "post:skip_photo":
        flow = USER_FLOW.get(tg_id)
        if flow and flow.get("step") == "post_photo":
            bot.answer_callback(cb_id, "Публикуем лот...")
            _finalize_bot_listing(bot, chat_id, tg_id, get_user_by_tg_id(tg_id), first_name, username, flow, "")
        else:
            bot.answer_callback(cb_id, "Сессия истекла")
        return

    if data == "menu:verify":
        bot.answer_callback(cb_id)
        sp = get_seller_profile(tg_id)
        deals = int(sp.get("deals_count", 0))
        if sp.get("verified"):
            bot.send_message(
                chat_id,
                f"✅ <b>Вы уже верифицированный продавец!</b>\n"
                f"📊 Выполнено сделок: <b>{deals} / 100</b>",
                reply_markup=main_menu_keyboard(),
            )
        else:
            USER_FLOW[tg_id] = {"step": "verify_proof"}
            bot.send_message(
                chat_id,
                "🛡️ <b>Верификация продавца ✅</b>\n\n"
                "Отправьте сюда <b>фото/скриншот из игры с /stats + /time</b>.\n"
                "После проверки вам выдадут галочку ✅ на сайте и роль в Discord!",
            )
        return

    if data.startswith("budget:"):
        preset = data.split(":", 1)[1]
        USER_FLOW.pop(tg_id, None)
        bot.answer_callback(cb_id, "Подбираем лоты...")
        _run_budget_search(bot, chat_id, preset)
        return

    if data.startswith("qprice:"):
        q = data.split(":", 1)[1]
        USER_FLOW.pop(tg_id, None)
        bot.answer_callback(cb_id)
        _run_price_lookup(bot, chat_id, q)
        return

    if data == "profile:nick":
        bot.answer_callback(cb_id)
        USER_FLOW[tg_id] = {"step": "change_nick"}
        bot.send_message(chat_id, "✏️ Введите ваш новый игровой <b>RP-никнейм</b> (например: <code>Connor_Vercetti</code>):")
        return

    if data == "profile:discord":
        bot.answer_callback(cb_id)
        USER_FLOW[tg_id] = {"step": "link_discord"}
        bot.send_message(
            chat_id,
            "🔗 Введите ваш <b>Discord username</b> (например: <code>dimasikdev</code>).\n"
            "Бот привяжет аккаунт и сразу выдаст ваши VIP / Проверенный / 100+ роли на сервере!",
        )
        return

    if data == "sniper:add":
        bot.answer_callback(cb_id)
        USER_FLOW[tg_id] = {"step": "sniper_query"}
        bot.send_message(chat_id, "🎯 Введите название предмета для отслеживания (например: <code>Магический шар</code> или <code>Brabus 700</code>):")
        return

    if data == "menu:budget":
        bot.answer_callback(cb_id)
        bot.send_message(
            chat_id,
            "💰 <b>Подбор лотов под бюджет</b>\n\n"
            "Напишите команду с суммой, например:\n"
            "<code>/budget 500кк</code> или <code>/budget 15кк vc</code>",
        )
        return

    if data == "menu:digest":
        bot.answer_callback(cb_id)
        _send_seller_digest(bot, chat_id, tg_id, get_user_by_tg_id(tg_id))
        return

    if data == "menu:ref":
        bot.answer_callback(cb_id)
        stats = get_referral_stats(tg_id)
        bot_u = os.environ.get("TELEGRAM_BOT_USERNAME", "arizona_market_auth_bot").strip().lstrip("@")
        bot.send_message(
            chat_id,
            f"🎁 <b>Реферальная программа</b>\n\n"
            f"Приглашено: <b>{stats['invited']}</b> · Заработано: <b>{stats['earned_rub']} ₽</b>\n\n"
            f"🔗 Ваша ссылка (бот): <code>https://t.me/{bot_u}?start=ref_{tg_id}</code>\n"
            f"🌐 Ваша ссылка (сайт): <code>{SITE_URL}/?ref={tg_id}</code>",
            reply_markup=main_menu_keyboard(),
        )
        return

    if data.startswith("verify:approve:") or data.startswith("verify:reject:"):
        parts = data.split(":")
        action, target_uid = parts[1], parts[2]
        approved = action == "approve"
        set_seller_verified(target_uid, approved)
        if approved:
            ds_handle = get_user_discord(target_uid)
            ds_ok, ds_msg = grant_verified_seller_role(ds_handle) if ds_handle else (False, "Discord не привязан")
            bot.answer_callback(cb_id, "Продавец одобрен ✅")
            bot.send_message(chat_id, f"✅ Продавец <code>{target_uid}</code> верифицирован! Discord: {ds_msg}")
            if target_uid.isdigit():
                bot.send_message(
                    int(target_uid),
                    "🎉 <b>Поздравляем! Ваша заявка на верификацию одобрена!</b>\n\n"
                    "Вы получили значок <b>✅ Проверенный продавец</b> на сайте и роль в Discord.\n"
                    "Проведите <b>100 сделок</b>, чтобы открыть роль <b>🏆 Элитный продавец (100+)</b> и секретный канал!",
                )
        else:
            bot.answer_callback(cb_id, "Заявка отклонена")
            bot.send_message(chat_id, f"❌ Заявка продавца <code>{target_uid}</code> отклонена.")
            if target_uid.isdigit():
                bot.send_message(int(target_uid), "❌ Заявка на верификацию отклонена. Убедитесь, что на скриншоте чётко видно <code>/stats</code> и <code>/time</code>, и попробуйте снова через /verify.")
        return

    if data.startswith("offer:accept:") or data.startswith("offer:decline:"):
        parts = data.split(":")
        action, offer_id = parts[1], parts[2]
        decision = "accepted" if action == "accept" else "declined"
        off = update_price_offer_status(offer_id, decision)
        if not off:
            bot.answer_callback(cb_id, "Предложение не найдено")
            return
        price_fmt = f"{int(off['offered_price']):,}".replace(",", " ")
        if decision == "accepted":
            bot.answer_callback(cb_id, "Цена принята! ✅")
            buyer_contact = f"@{off['buyer_tg'].lstrip('@')}" if off.get("buyer_tg") else off["buyer_nick"]
            bot.send_message(
                chat_id,
                f"✅ <b>Вы приняли предложение!</b>\n\n"
                f"📦 Лот: <b>{off['listing_title']}</b>\n"
                f"💰 Цена: <b>{price_fmt} {off['currency']}</b>\n"
                f"👤 Покупатель: <b>{off['buyer_nick']}</b> ({buyer_contact})\n\n"
                f"Когда завершите сделку в игре — нажмите кнопку ниже, чтобы засчитать +1 к рейтингу и прогрессу до 100 сделок:",
                reply_markup={
                    "inline_keyboard": [[
                        {"text": "🏆 Подтвердить завершение сделки (+1)", "callback_data": f"deal:done:{tg_id}"},
                    ]]
                },
            )
            if str(off["buyer_tg_id"]).isdigit():
                bot.send_message(
                    int(off["buyer_tg_id"]),
                    f"✅ <b>Продавец принял вашу цену!</b>\n\n"
                    f"📦 Лот: <b>{off['listing_title']}</b>\n"
                    f"💰 Согласованная цена: <b>{price_fmt} {off['currency']}</b>\n"
                    f"👤 Продавец: <b>{off['seller_nick']}</b>",
                )
        else:
            bot.answer_callback(cb_id, "Отклонено ❌")
            bot.send_message(chat_id, f"❌ Предложение <b>{price_fmt} {off['currency']}</b> по лоту «{off['listing_title']}» отклонено.")
            if str(off["buyer_tg_id"]).isdigit():
                bot.send_message(
                    int(off["buyer_tg_id"]),
                    f"❌ Продавец отклонил ваше предложение по лоту <b>{off['listing_title']}</b>.",
                )
        return

    if data.startswith("deal:done:"):
        seller_uid = data.split(":")[2]
        w_d = get_or_create_wallet(seller_uid)
        t_d = (w_d.get("vip_tier") or "").lower()
        step_d = 2 if t_d == "vip_plus" else 1
        sp, just_100 = increment_seller_deals(seller_uid, delta=step_d)
        cnt = int(sp.get("deals_count", 0))
        bot.answer_callback(cb_id, f"Сделка засчитана! Всего: {cnt}")
        extra = ""
        if just_100 or cnt >= 100:
            ds_h = get_user_discord(seller_uid)
            if ds_h:
                grant_elite_seller_role(ds_h)
            extra = "\n\n🏆 <b>ДОСТИЖЕНИЕ 100+ СДЕЛОК!</b> Вам выдана роль <b>🏆 Элитный продавец (100+)</b> и открыт секретный Discord-канал!"
        else:
            extra = f"\nДо роли <b>🏆 Элитный продавец (100+)</b> и секретного канала осталось: <b>{100 - cnt}</b>."
        bot.send_message(chat_id, f"✅ Сделка засчитана! Всего выполнено сделок: <b>{cnt} / 100</b>{extra}")
        return

    if data.startswith("cancel:"):
        code = data.split(":", 1)[1]
        cancel_auth_session(code)
        bot.answer_callback(cb_id, "Вход отменён.")
        bot.send_message(chat_id, f"❌ Запрос на вход по коду <code>{code}</code> отменён.")


def main():
    load_env_file()
    init_db()
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    if not token:
        print("Ошибка: не задан TELEGRAM_BOT_TOKEN.")
        print("Создайте файл .env на основе .env.example и вставьте токен от @BotFather.")
        sys.exit(1)

    bot = TelegramBot(token)
    bot.call("deleteWebhook", {"drop_pending_updates": False}, timeout=15)
    me = bot.call("getMe", timeout=15)
    if not me or not me.get("ok"):
        print("Не удалось подключиться к Telegram Bot API. Проверьте TELEGRAM_BOT_TOKEN.")
        sys.exit(1)

    bot_username = me["result"]["username"]
    print(f"Arizona Market Auth Bot запущен: @{bot_username}")

    offset = 0
    while True:
        res = bot.call("getUpdates", {"offset": offset, "timeout": 25}, timeout=35)
        if not res or not res.get("ok"):
            time.sleep(2)
            continue
        for upd in res.get("result", []):
            offset = upd["update_id"] + 1
            try:
                if "message" in upd:
                    handle_message(bot, upd["message"])
                elif "inline_query" in upd:
                    handle_inline_query(bot, upd["inline_query"])
                elif "callback_query" in upd:
                    handle_callback(bot, upd["callback_query"])
            except Exception as exc:
                print(f"[Handler error] {exc}")


if __name__ == "__main__":
    main()
