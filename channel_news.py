"""Automatic 5-hour visual news & market digest publisher for @arizona_rp_market_news."""
import os
import time

from db import get_setting, list_db_listings, set_setting

CHANNEL_ID = os.environ.get("TELEGRAM_CHANNEL_ID", "@arizona_rp_market_news").strip()
POST_INTERVAL_SECONDS = 5 * 3600  # 5 hours
SITE_URL = "https://arizona-market.onrender.com"

BANNERS = {
    "vc": f"{SITE_URL}/assets/news/vc.jpg",
    "ab": f"{SITE_URL}/assets/news/ab.jpg",
    "analytics": f"{SITE_URL}/assets/news/analytics.jpg",
    "vip": f"{SITE_URL}/assets/news/vip.jpg",
}


def _build_news_post(index: int) -> tuple[str, str]:
    """Returns (banner_url, html_caption)."""
    import bot as tg_bot

    slot = index % 10

    # 0. Топ аксессуаров ЦР (Vice City)
    if slot == 0:
        picks = tg_bot.PRICES_DB[:5]
        lines = "\n".join(
            f"▸ <b>{name}</b> — {tg_bot.fmt_compact(vc)} VC$ <i>(~{tg_bot.fmt_compact(vc * tg_bot.DEFAULT_VC_RATE)} SA$)</i>"
            for name, vc, _ in picks
        )
        return BANNERS["vc"], (
            "<b>СВОДКА ЦЕН ЦР · VICE CITY</b>\n\n"
            f"<blockquote>{lines}</blockquote>\n\n"
            "Быстрая проверка любого предмета: <code>/price шар</code> в @arizona_market_auth_bot\n"
            f"Графики за 30 дней: {SITE_URL}"
        )

    # 1. Рынок Автобазара и тюнинга
    if slot == 1:
        picks = [tg_bot.PRICES_DB[9], tg_bot.PRICES_DB[10], tg_bot.PRICES_DB[13]]
        lines = "\n".join(
            f"▸ <b>{name}</b> — {tg_bot.fmt_compact(vc)} VC$ <i>({rng})</i>"
            for name, vc, rng in picks
        )
        return BANNERS["ab"], (
            "<b>АВТОБАЗАР И ТЮНИНГ · ARIZONA RP</b>\n\n"
            f"<blockquote>{lines}</blockquote>\n\n"
            "Совет: перед перегоном лимитки на другой сервер сверяйте курс VC$ в боте командой <code>/vc 24.5кк</code>.\n"
            f"Разместить авто с фото: {SITE_URL}"
        )

    # 2. Дайджест свежих лотов с площадки
    if slot == 2:
        lots = list_db_listings(limit=5)
        if lots:
            lines = "\n".join(
                f"▸ <b>{l['title']}</b> — {tg_bot.fmt_compact(l['price_sa'])} SA$ ({tg_bot.SERVERS_MAP.get(l['server_id'], l['server_id'])}) · {l['seller_tg']}"
                for l in lots
            )
            return BANNERS["vc"], (
                "<b>СВЕЖИЕ ЛОТЫ НА ARIZONA RP MARKET</b>\n\n"
                f"<blockquote>{lines}</blockquote>\n\n"
                f"Подать свой лот с фото (до 5 шт.): {SITE_URL} или <code>/post</code> в @arizona_market_auth_bot"
            )
        return BANNERS["vc"], (
            "<b>ПРОДАЖА БЕЗ ОЖИДАНИЯ НА ЦЕНТРАЛЬНОМ РЫНКЕ</b>\n\n"
            "<blockquote>Выставляйте аксессуары, авто, дома, бизнесы и скины по всем 33 серверам (01 Phoenix — 33 Home) + Vice City. "
            "Загружайте до 5 скриншотов и копируйте готовую строку для игрового /vr в 1 клик.</blockquote>\n\n"
            f"Подать объявление: {SITE_URL} или <code>/post</code> в @arizona_market_auth_bot"
        )

    # 3. Майнинг и фарм (Видеокарты + Кирка + Грабли)
    if slot == 3:
        picks = [tg_bot.PRICES_DB[0], tg_bot.PRICES_DB[7], tg_bot.PRICES_DB[11], tg_bot.PRICES_DB[12]]
        lines = "\n".join(
            f"▸ <b>{name}</b> — {tg_bot.fmt_compact(vc)} VC$ <i>(~{tg_bot.fmt_compact(vc * tg_bot.DEFAULT_VC_RATE)} SA$)</i>"
            for name, vc, _ in picks
        )
        return BANNERS["analytics"], (
            "<b>МАЙНИНГ И ФАРМ · АКТУАЛЬНЫЕ ЦЕНЫ</b>\n\n"
            f"<blockquote>{lines}</blockquote>\n\n"
            "Видеокарты 7–10 LVL и Огненная кирка остаются самыми ликвидными активами для стабильного фарма.\n"
            f"Все графики и коридоры цен: {SITE_URL}"
        )

    # 4. Гайд перекупа: экономия на комиссии ЦР
    if slot == 4:
        return BANNERS["analytics"], (
            "<b>КАК НЕ ТЕРЯТЬ НА КОМИССИИ ЦР</b>\n\n"
            "<blockquote>При перепродаже дорогих аксессуаров на 15–30 млн VC$ разница между обычной лавкой (4%) и ADD VIP (2%) "
            "составляет сотни миллионов SA$ с одной сделки.\n\n"
            "Считайте чистую прибыль и ROI заранее в боте:\n"
            "<code>/calc 15кк 16.5кк</code></blockquote>\n\n"
            f"Калькулятор перекупа на сайте: {SITE_URL}"
        )

    # 5. Скины с бегом CJ и Охранники
    if slot == 5:
        picks = [tg_bot.PRICES_DB[8], tg_bot.PRICES_DB[14]]
        lines = "\n".join(
            f"▸ <b>{name}</b> — {tg_bot.fmt_compact(vc)} VC$ <i>({rng})</i>"
            for name, vc, rng in picks
        )
        return BANNERS["vc"], (
            "<b>СКИНЫ CJ И ОХРАННИКИ · ОБЗОР РЫНКА</b>\n\n"
            f"<blockquote>{lines}</blockquote>\n\n"
            "Скин Хикка +12 и охранники с баффами к ЗП стабильно держат цену на Vice City.\n"
            f"Найти или продать: {SITE_URL}"
        )

    # 6. Вечная ADD VIP и ADD VIP 30 дней
    if slot == 6:
        picks = [tg_bot.PRICES_DB[5], tg_bot.PRICES_DB[6]]
        lines = "\n".join(
            f"▸ <b>{name}</b> — {tg_bot.fmt_compact(vc)} VC$ <i>(~{tg_bot.fmt_compact(vc * tg_bot.DEFAULT_VC_RATE)} SA$)</i>"
            for name, vc, _ in picks
        )
        return BANNERS["vip"], (
            "<b>ADD VIP НА ARIZONA RP · СРЕДНИЕ ЦЕНЫ</b>\n\n"
            f"<blockquote>{lines}</blockquote>\n\n"
            "Вечная ADD VIP окупается активным торговцам за счёт сниженной комиссии ЦР и дополнительных бонусов PayDay.\n"
            "Проверить цену: <code>/price add</code> в @arizona_market_auth_bot"
        )

    # 7. Перенос имущества через Vice City
    if slot == 7:
        return BANNERS["ab"], (
            "<b>ПАМЯТКА: СДЕЛКИ ЧЕРЕЗ VICE CITY</b>\n\n"
            "<blockquote>1. Уточняйте курс VC$ на сервере покупки и сервере продажи.\n"
            "2. Для авто переводите транспорт в сертификат заранее.\n"
            "3. В окне <code>/trade</code> всегда проверяйте заточку, нашивку и перенос характеристик.\n"
            "4. Сделки фиксируйте в чате площадки для честного рейтинга.</blockquote>\n\n"
            f"Каталог по всем 33 серверам + VC: {SITE_URL}"
        )

    # 8. Все возможности бота @arizona_market_auth_bot
    if slot == 8:
        return BANNERS["analytics"], (
            "<b>БОТ ARIZONA RP MARKET В TELEGRAM</b>\n\n"
            "<blockquote>Не обязательно открывать браузер — всё работает прямо в Telegram:\n"
            "▸ <code>/post</code> — подать объявление и получить строку для /vr\n"
            "▸ <code>/market</code> — поиск и просмотр свежих лотов\n"
            "▸ <code>/price</code> — реальные цены Vice City\n"
            "▸ <code>/vc</code> и <code>/calc</code> — конвертер и калькулятор перекупа\n"
            "▸ <code>/buy</code> — покупка VIP и пополнение баланса</blockquote>\n\n"
            "Запустить бота: @arizona_market_auth_bot"
        )

    # 9. Тарифы VIP / VIP Pro / VIP Plus
    return BANNERS["vip"], (
        "<b>ПРОДВИЖЕНИЕ ЛОТОВ: VIP / VIP PRO / VIP PLUS</b>\n\n"
        "<blockquote>Хотите продать дорогой аксессуар, авто или бизнес быстрее?\n"
        "▸ <b>VIP (199 ₽)</b> — выделение, автоподнятие каждые 6ч\n"
        "▸ <b>VIP Pro (449 ₽)</b> — приоритет выдачи, автоотправка каждый час\n"
        "▸ <b>VIP Plus (899 ₽)</b> — закреп в топе и автоотправка каждые 15 мин</blockquote>\n\n"
        "Оплата через <b>CryptoBot (СБП P2P / USDT / TON)</b> и <b>Telegram Stars (⭐)</b>.\n"
        f"Подключить: {SITE_URL} или <code>/buy</code> в @arizona_market_auth_bot"
    )


def post_channel_news_now() -> tuple[bool, str]:
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    if not token:
        return False, "TELEGRAM_BOT_TOKEN не задан"
    import bot as tg_bot

    # Deterministic 5-hour slot + manual counter so Render restarts never repeat the same post
    saved_idx = get_setting("channel_post_index", "")
    if saved_idx.isdigit():
        idx = int(saved_idx)
    else:
        idx = int(time.time() // POST_INTERVAL_SECONDS)

    banner_url, caption = _build_news_post(idx)
    client = tg_bot.TelegramBot(token)
    kb = {
        "inline_keyboard": [
            [
                {"text": "Открыть Arizona RP Market", "url": SITE_URL},
                {"text": "Открыть бота", "url": "https://t.me/arizona_market_auth_bot"},
            ]
        ]
    }
    res = client.send_photo(CHANNEL_ID, banner_url, caption, reply_markup=kb)
    if not (res and res.get("ok")):
        # Graceful fallback to text message if Telegram temporarily couldn't fetch photo
        res = client.send_message(CHANNEL_ID, caption, reply_markup=kb)

    if res and res.get("ok"):
        set_setting("channel_post_index", str(idx + 1))
        set_setting("last_channel_post_at", str(int(time.time())))
        return True, f"Опубликован пост #{(idx % 10) + 1} с баннером в {CHANNEL_ID}"
    return False, f"Ошибка публикации в {CHANNEL_ID}: {res}"


def maybe_post_scheduled_news() -> tuple[bool, str]:
    now = int(time.time())
    last = int(get_setting("last_channel_post_at", "0") or "0")
    if now - last < POST_INTERVAL_SECONDS:
        left_min = max(1, (POST_INTERVAL_SECONDS - (now - last)) // 60)
        return False, f"Рано, следующий пост через {left_min} мин"
    return post_channel_news_now()


def publish_listing_to_channel(lot: dict) -> tuple[bool, str]:
    """Publishes a real user listing card directly into @arizona_rp_market_news."""
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    if not token:
        return False, "TELEGRAM_BOT_TOKEN не задан"
    import bot as tg_bot

    title = str(lot.get("title") or "Объявление").strip()
    price_sa = int(lot.get("price_sa") or lot.get("priceSA") or 0)
    vc_val = round(price_sa / tg_bot.DEFAULT_VC_RATE)
    srv_id = str(lot.get("server_id") or lot.get("serverId") or "vc")
    srv_name = tg_bot.SERVERS_MAP.get(srv_id, srv_id)
    deal = str(lot.get("deal_type") or lot.get("dealType") or "sell")
    deal_tag = {"sell": "ПРОДАЖА", "buy": "СКУПКА", "rent": "АРЕНДА", "trade": "ОБМЕН"}.get(deal, "ЛОТ")
    seller_nick = str(lot.get("seller_nick") or lot.get("sellerNick") or "Игрок")
    seller_tg = str(lot.get("seller_tg") or lot.get("sellerTg") or "")
    desc = str(lot.get("description") or "").strip()[:260]
    cat = str(lot.get("category") or "accessories")
    img = str(lot.get("image") or "").strip()

    photo_url = ""
    if img.startswith("http://") or img.startswith("https://"):
        photo_url = img
    elif img.startswith("/uploads/") or img.startswith("/assets/"):
        photo_url = f"{SITE_URL}{img}"
    else:
        banner_key = "ab" if cat == "vehicles" else "analytics" if cat in ("businesses", "resources") else "vc"
        photo_url = BANNERS[banner_key]

    caption = (
        f"<b>[{deal_tag}] {title}</b>\n\n"
        f"<blockquote>"
        f"Цена: <b>{tg_bot.fmt_compact(price_sa)} SA$</b> (~{tg_bot.fmt_compact(vc_val)} VC$)\n"
        f"Сервер: <b>{srv_name}</b>\n"
        f"Продавец: <b>{seller_nick}</b> {seller_tg}"
        f"</blockquote>"
        + (f"\n\n{desc}" if desc else "")
        + f"\n\nРазмещено через {SITE_URL}"
    )
    kb = {
        "inline_keyboard": [
            [
                {"text": "Открыть на Arizona RP Market", "url": SITE_URL},
                {"text": "Бот площадки", "url": "https://t.me/arizona_market_auth_bot"},
            ]
        ]
    }
    client = tg_bot.TelegramBot(token)
    res = client.send_photo(CHANNEL_ID, photo_url, caption, reply_markup=kb)
    if not (res and res.get("ok")):
        res = client.send_message(CHANNEL_ID, caption, reply_markup=kb)
    if res and res.get("ok"):
        return True, f"Лот опубликован в {CHANNEL_ID}"
    return False, f"Ошибка публикации в канал: {res}"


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
        time.sleep(900)
