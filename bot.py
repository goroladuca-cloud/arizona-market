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
    get_auth_session,
    get_or_create_wallet,
    get_setting,
    get_user_by_tg_id,
    init_db,
    load_env_file,
    mark_payment_cancelled,
    mark_payment_paid,
    set_setting,
    upsert_user,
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
MIRROR_URL = "https://arizona-market-mirror.onrender.com"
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

    def send_message(self, chat_id: int, text: str, reply_markup: dict | None = None):
        payload = {"chat_id": chat_id, "text": text, "parse_mode": "HTML"}
        if reply_markup:
            payload["reply_markup"] = reply_markup
        return self.call("sendMessage", payload, timeout=15)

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


def main_menu_keyboard():
    return {
        "inline_keyboard": [
            [{"text": "Открыть Arizona RP Market", "url": SITE_URL}],
            [{"text": "Купить VIP / Пополнить баланс", "callback_data": "shop:open"}],
            [
                {"text": "Мой профиль", "callback_data": "menu:profile"},
                {"text": "Сменить сервер", "callback_data": "menu:server"},
            ],
        ]
    }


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
    ]
    if get_setting("sbp_requisites", "") or os.environ.get("SBP_REQUISITES", "").strip():
        rows.append([{"text": "Перевод на карту (СБП / Белкарт-Мир)", "callback_data": f"shop:pay:{item_key}:sbp_manual"}])
    rows.append([{"text": "← Назад к тарифам", "callback_data": "shop:open"}])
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
        "Введите ваш игровой <b>RP-никнейм</b> (например: <code>Connor_Vercetti</code>):",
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
    if not tg_id or not text:
        return

    user = get_user_by_tg_id(tg_id)

    # /start or /start login_ARZ-123456
    if text.startswith("/start"):
        parts = text.split(maxsplit=1)
        code = None
        if len(parts) > 1:
            arg = parts[1].strip()
            if arg.startswith("login_"):
                code = arg.replace("login_", "", 1).upper()
            elif re.match(r"^ARZ-\d{6}$", arg.upper()):
                code = arg.upper()

        if not user:
            start_registration(bot, chat_id, tg_id, pending_code=code)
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
                f"Для входа на сайт отправьте сюда код вида <code>ARZ-123456</code> или перейдите по кнопке ниже.",
                reply_markup=main_menu_keyboard(),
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

    # /buy — встроенный магазин VIP и пополнения баланса прямо в боте
    if text in ("/buy", "/pay", "/vip"):
        bot.send_message(
            chat_id,
            "<b>Магазин Arizona RP Market</b>\n\n"
            "<blockquote>Выберите тариф VIP или пополнение баланса. Оплата доступна через CryptoBot (СБП P2P / крипта) и Telegram Stars (⭐).</blockquote>",
            reply_markup=shop_items_keyboard(),
        )
        return

    # /setcard <реквизиты> — привязка карты РБ (Белкарт-Мир) / СБП для прямых переводов
    if text.startswith("/setcard"):
        parts = text.split(maxsplit=1)
        if len(parts) < 2 or len(parts[1].strip()) < 5:
            cur = get_setting("sbp_requisites", "не заданы")
            bot.send_message(
                chat_id,
                f"<b>Настройка прямого приёма на карту (РБ / СБП)</b>\n\n"
                f"Текущие реквизиты: <code>{cur}</code>\n\n"
                f"Чтобы включить прямые переводы на вашу карту и получать кнопки подтверждения сюда, отправьте:\n"
                f"<code>/setcard 9112 0000 0000 0000 (Белкарт-Мир / Беларусбанк)</code>",
            )
            return
        req_text = parts[1].strip()
        set_setting("admin_tg_id", str(tg_id))
        set_setting("sbp_requisites", req_text)
        bot.send_message(
            chat_id,
            f"<b>Реквизиты сохранены!</b>\n\n"
            f"<blockquote>"
            f"Реквизиты: <code>{req_text}</code>\n"
            f"Администратор: <code>{tg_id}</code>"
            f"</blockquote>\n\n"
            f"Способ «Перевод на карту (СБП / Белкарт-Мир)» теперь активен на сайте и в боте. Все заявки будут приходить вам сюда с кнопкой подтверждения.",
        )
        return

    # /site
    if text == "/site":
        bot.send_message(
            chat_id,
            f"<b>ARIZONA RP MARKET</b>\n\n"
            f"Основной сайт: {SITE_URL}\n"
            f"Зеркало: {MIRROR_URL}",
            reply_markup={"inline_keyboard": [[{"text": "Открыть сайт", "url": SITE_URL}]]},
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

    # Check if user is in registration flow
    flow = USER_FLOW.get(tg_id)
    if flow:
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
                f"🎉 Регистрация завершена!\nНик: <b>{saved_user['rp_nick']}</b>\nСервер: <b>{SERVERS_MAP[srv]}</b>",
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


def handle_callback(bot: TelegramBot, cb: dict):
    cb_id = cb["id"]
    data = cb.get("data") or ""
    msg = cb.get("message", {})
    chat_id = msg.get("chat", {}).get("id")
    from_user = cb.get("from", {})
    tg_id = from_user.get("id")
    username = from_user.get("username") or ""
    first_name = from_user.get("first_name") or ""

    if data == "shop:open":
        bot.answer_callback(cb_id)
        bot.send_message(
            chat_id,
            "<b>Магазин Arizona RP Market</b>\n\n"
            "<blockquote>Выберите тариф VIP или пополнение баланса.</blockquote>",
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

        if provider == "sbp_manual":
            req_text = get_setting("sbp_requisites", "") or os.environ.get("SBP_REQUISITES", "")
            bot.send_message(
                chat_id,
                f"<b>Заявка на перевод создана</b>\n\n"
                f"<blockquote>"
                f"Заказ: <code>{rec['id']}</code>\n"
                f"Сумма: <b>{amount} ₽</b>\n"
                f"Реквизиты: <code>{req_text}</code>"
                f"</blockquote>\n\n"
                f"Переведите указанную сумму с комментарием <code>{rec['id']}</code>. После проверки администратором баланс/VIP начислятся автоматически.",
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
            f"🎉 Регистрация завершена!\nНик: <b>{saved_user['rp_nick']}</b>\nСервер: <b>{SERVERS_MAP.get(srv, srv)}</b>",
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
                elif "callback_query" in upd:
                    handle_callback(bot, upd["callback_query"])
            except Exception as exc:
                print(f"[Handler error] {exc}")


if __name__ == "__main__":
    main()
