"""Automatic 5-hour news & market digest publisher for @arizona_rp_market_news."""
import os
import time

from db import get_setting, list_db_listings, set_setting

CHANNEL_ID = os.environ.get("TELEGRAM_CHANNEL_ID", "@arizona_rp_market_news").strip()
POST_INTERVAL_SECONDS = 5 * 3600  # 5 hours
SITE_URL = "https://arizona-market.onrender.com"


def _build_news_post(index: int) -> str:
    import bot as tg_bot

    slot = index % 5

    # Slot 0: Live Vice City Price Digest
    if slot == 0:
        picks = tg_bot.PRICES_DB[:6]
        lines = "\n".join(
            f"• <b>{name}</b> — {tg_bot.fmt_compact(vc)} VC$ (~{tg_bot.fmt_compact(vc * tg_bot.DEFAULT_VC_RATE)} SA$)"
            for name, vc, _ in picks
        )
        return (
            "<b>Сводка цен Vice City · Arizona RP</b>\n\n"
            f"<blockquote>{lines}</blockquote>\n\n"
            f"Проверить любой предмет: <code>/price название</code> в @arizona_market_auth_bot\n"
            f"Все графики: {SITE_URL}"
        )

    # Slot 1: Fresh Listings Digest (or CTA if empty)
    if slot == 1:
        lots = list_db_listings(limit=5)
        if lots:
            lines = "\n".join(
                f"• <b>{l['title']}</b> — {tg_bot.fmt_compact(l['price_sa'])} SA$ ({tg_bot.SERVERS_MAP.get(l['server_id'], l['server_id'])}) · {l['seller_tg']}"
                for l in lots
            )
            return (
                "<b>Свежие объявления на Arizona RP Market</b>\n\n"
                f"<blockquote>{lines}</blockquote>\n\n"
                f"Подать свой лот с фото: {SITE_URL} или команда <code>/post</code> в @arizona_market_auth_bot"
            )
        return (
            "<b>Подача объявлений без ожидания на ЦР</b>\n\n"
            "<blockquote>Выставляйте аксессуары, авто, дома, бизнесы и скины по всем 33 серверам + Vice City. "
            "Можно загрузить до 5 скриншотов и сразу скопировать готовую строку для игрового /vr.</blockquote>\n\n"
            f"Разместить лот: {SITE_URL}\n"
            f"Через Telegram: <code>/post</code> в @arizona_market_auth_bot"
        )

    # Slot 2: Vehicles & Mining Digest
    if slot == 2:
        picks = tg_bot.PRICES_DB[9:15]
        lines = "\n".join(
            f"• <b>{name}</b> — {tg_bot.fmt_compact(vc)} VC$ (~{tg_bot.fmt_compact(vc * tg_bot.DEFAULT_VC_RATE)} SA$)"
            for name, vc, _ in picks
        )
        return (
            "<b>Автобазар, майнинг и охранники · Цены VC$</b>\n\n"
            f"<blockquote>{lines}</blockquote>\n\n"
            f"Конвертер валют в боте: <code>/vc 15кк</code>\n"
            f"Площадка: {SITE_URL}"
        )

    # Slot 3: Reseller Tip & Calculator
    if slot == 3:
        return (
            "<b>Инструменты для перекупов Arizona RP</b>\n\n"
            "<blockquote>В @arizona_market_auth_bot работает быстрый расчёт чистой прибыли с учётом комиссии лавки (2% с ADD VIP и 4% обычная).\n\n"
            "Пример команды: <code>/calc 15кк 16.5кк</code>\n"
            "Проверка цены: <code>/price add</code></blockquote>\n\n"
            f"Веб-версия с графиками за 30 дней: {SITE_URL}"
        )

    # Slot 4: VIP & Auto-Sender Feature Update
    return (
        "<b>Как продать имущество на Arizona RP быстрее</b>\n\n"
        "<blockquote>С тарифами <b>VIP / VIP Pro / VIP Plus</b> ваши лоты закрепляются выше в выдаче каталога и автоматически поднимаются без вашего участия. "
        "Оплата доступна через CryptoBot (СБП P2P / USDT / TON) и Telegram Stars (⭐).</blockquote>\n\n"
        f"Подключить на сайте: {SITE_URL}\n"
        f"Или прямо в боте: <code>/buy</code> в @arizona_market_auth_bot"
    )


def post_channel_news_now() -> tuple[bool, str]:
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    if not token:
        return False, "TELEGRAM_BOT_TOKEN не задан"
    import bot as tg_bot

    idx = int(get_setting("channel_post_index", "0") or "0")
    text = _build_news_post(idx)
    client = tg_bot.TelegramBot(token)
    res = client.send_message(
        CHANNEL_ID,
        text,
        reply_markup={
            "inline_keyboard": [
                [
                    {"text": "Открыть сайт", "url": SITE_URL},
                    {"text": "Открыть бота", "url": "https://t.me/arizona_market_auth_bot"},
                ]
            ]
        },
    )
    if res and res.get("ok"):
        set_setting("channel_post_index", str(idx + 1))
        set_setting("last_channel_post_at", str(int(time.time())))
        return True, f"Опубликован пост #{idx + 1} в {CHANNEL_ID}"
    return False, f"Ошибка публикации в {CHANNEL_ID}: {res}"


def maybe_post_scheduled_news() -> tuple[bool, str]:
    now = int(time.time())
    last = int(get_setting("last_channel_post_at", "0") or "0")
    if now - last < POST_INTERVAL_SECONDS:
        left_min = max(1, (POST_INTERVAL_SECONDS - (now - last)) // 60)
        return False, f"Рано, следующий пост через {left_min} мин"
    return post_channel_news_now()


def run_scheduler_loop():
    """Background loop checking every 15 minutes if 5 hours have elapsed."""
    time.sleep(20)
    while True:
        try:
            ok, msg = maybe_post_scheduled_news()
            if ok:
                print(f"[ChannelAutoPost] {msg}")
        except Exception as exc:
            print(f"[ChannelAutoPost Error] {exc}")
        time.sleep(900)  # check every 15 minutes
