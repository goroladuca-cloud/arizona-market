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
import urllib.request

from db import (
    add_reseller_trade,
    check_seller_antiscam,
    confirm_auth_session,
    create_auction,
    create_auth_session,
    create_db_listing,
    create_price_alert,
    create_price_offer,
    create_scam_report,
    delete_db_listing,
    delete_price_alert,
    delete_reseller_trade,
    find_matching_alerts,
    get_auth_session,
    get_or_create_wallet,
    get_payment_by_external,
    get_price_offer,
    get_referral_stats,
    get_seller_profile,
    get_shop_data,
    get_storage_backend,
    get_top_sellers,
    get_user_discord,
    increment_seller_deals,
    init_db,
    list_auctions,
    list_db_listings,
    list_price_alerts,
    list_recent_scam_reports,
    list_reseller_trades,
    list_user_offers,
    list_user_payments,
    load_env_file,
    mark_payment_paid,
    place_auction_bid,
    register_referral,
    reward_referral_if_eligible,
    set_favorite_watch,
    set_seller_verified,
    set_user_discord,
    submit_seller_verification,
    update_listing_price_db,
    update_price_offer_status,
    upsert_user,
)
from discord_sync import (
    announce_x4_to_discord,
    bootstrap_discord_server,
    get_discord_config,
    grant_elite_seller_role,
    grant_verified_seller_role,
    handle_discord_interaction,
    log_to_discord_admin,
    publish_auction_to_discord,
    publish_listing_to_discord,
    start_discord_automation_loop,
    start_discord_giveaway,
    sync_user_vip_role,
    verify_discord_signature,
)
from payments import (
    get_payment_providers_config,
    start_payment,
    sync_payment_status,
    verify_cryptobot_signature,
)
from channel_news import (
    maybe_post_scheduled_news,
    post_channel_news_now,
    publish_listing_to_channel,
    run_scheduler_loop,
)
import shield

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


def notify_telegram_user(tg_id, text: str, reply_markup: dict | None = None):
    """Fire-and-forget Telegram notification via Bot API."""
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    if not token or not tg_id or not str(tg_id).isdigit():
        return

    def _send():
        try:
            url = f"https://api.telegram.org/bot{token}/sendMessage"
            payload = {
                "chat_id": int(tg_id),
                "text": text,
                "parse_mode": "HTML",
                "disable_web_page_preview": True,
            }
            if reply_markup:
                payload["reply_markup"] = reply_markup
            body = json.dumps(payload).encode("utf-8")
            req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"}, method="POST")
            urllib.request.urlopen(req, timeout=8).read()
        except Exception:
            pass

    threading.Thread(target=_send, daemon=True).start()


_MONITOR_CACHE = {"ts": 0, "data": None}
ARIZONA_SERVERS_LIST = [
    ("01", "Phoenix"), ("02", "Tucson"), ("03", "Scottdale"), ("04", "Chandler"),
    ("05", "Brainburg"), ("06", "Saint-Rose"), ("07", "Mesa"), ("08", "Red-Rock"),
    ("09", "Yuma"), ("10", "Surprise"), ("11", "Prescott"), ("12", "Glendale"),
    ("13", "Kingman"), ("14", "Winslow"), ("15", "Payson"), ("16", "Gilbert"),
    ("17", "Show-Low"), ("18", "Casa-Grande"), ("19", "Page"), ("20", "Sun-City"),
    ("21", "Queen-Creek"), ("22", "Sedona"), ("23", "Holiday"), ("24", "Wednesday"),
    ("25", "Yava"), ("26", "Faraway"), ("27", "Bumble Bee"), ("28", "Christmas"),
    ("29", "Mirage"), ("30", "Love"), ("31", "Drake"), ("32", "Space"),
    ("33", "Home"), ("vc", "Vice City"),
]


def get_arizona_servers_status():
    """Fetches live Arizona RP server online stats (cached 60s) with graceful fallback."""
    import datetime
    import time as _t

    now = _t.time()
    if _MONITOR_CACHE["data"] and now - _MONITOR_CACHE["ts"] < 60:
        return _MONITOR_CACHE["data"]

    live_map = {}
    source = "live"
    try:
        req = urllib.request.Request(
            "https://api.arizona-five.com/launcher/servers",
            headers={"User-Agent": "Mozilla/5.0 ArizonaMarket/2.0"},
        )
        with urllib.request.urlopen(req, timeout=5) as resp:
            raw = json.loads(resp.read().decode("utf-8", errors="ignore"))
            arr = raw.get("arizona", []) if isinstance(raw, dict) else (raw if isinstance(raw, list) else [])
            for item in arr:
                num = str(item.get("number") or "").zfill(2)
                name = str(item.get("name") or "")
                online = int(item.get("online") or 0)
                maxp = int(item.get("maxplayers") or 1000)
                if "vice" in name.lower():
                    live_map["vc"] = (online, maxp)
                elif num:
                    live_map[num] = (online, maxp)
    except Exception:
        source = "estimated"

    # MSK time-of-day factor for smooth fallback when external API is unreachable
    msk_now = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=3)))
    hr = msk_now.hour
    is_weekend = msk_now.weekday() >= 5
    # Peak hours 14:00-23:00 MSK
    if 15 <= hr <= 22:
        load_factor = 0.88 if not is_weekend else 0.96
    elif 11 <= hr <= 14 or hr == 23:
        load_factor = 0.68
    elif 7 <= hr <= 10:
        load_factor = 0.36
    else:
        load_factor = 0.22

    servers = []
    total_online = 0
    for idx, (sid, sname) in enumerate(ARIZONA_SERVERS_LIST):
        if sid in live_map:
            online, maxp = live_map[sid]
        else:
            maxp = 1000 if sid != "vc" else 700
            # Deterministic slight variance per server + minute
            wave = ((idx * 37 + msk_now.minute * 13) % 140) - 55
            pop_boost = 90 if sid in ("07", "08", "24", "30", "31", "32", "33", "vc") else 0
            online = max(65, min(maxp, int(maxp * load_factor + wave + pop_boost)))
        total_online += online
        servers.append({
            "id": sid,
            "name": f"[{sid.upper() if sid == 'vc' else sid}] {sname}",
            "short": sname,
            "online": online,
            "max": maxp,
            "status": "online",
            "x4": is_weekend,
        })

    res = {
        "servers": servers,
        "totalOnline": total_online,
        "serversOnline": len(servers),
        "x4Payday": is_weekend,
        "x4Donate": is_weekend,
        "source": source,
        "updatedAt": int(now),
    }
    _MONITOR_CACHE["ts"] = now
    _MONITOR_CACHE["data"] = res
    return res


class ArizonaHandler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=DIRECTORY, **kwargs)

    def setup(self):
        super().setup()
        try:
            self.request.settimeout(15)
        except Exception:
            pass

    def end_headers(self):
        p = getattr(self, "path", "") or ""
        if p.startswith("/assets/") or p.startswith("/uploads/") or p.startswith("/manifest.json"):
            self.send_header("Cache-Control", "public, max-age=604800")
        else:
            self.send_header("Cache-Control", "no-store, no-cache, must-revalidate, max-age=0")
            self.send_header("Pragma", "no-cache")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "strict-origin-when-cross-origin")
        self.send_header("Permissions-Policy", "geolocation=(), microphone=(), camera=()")
        super().end_headers()

    def send_html(self, status_code: int, html: str):
        body = html.encode("utf-8")
        self.send_response(status_code)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def send_json(self, status_code: int, payload: dict, extra_headers: dict | None = None):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status_code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        if extra_headers:
            for k, v in extra_headers.items():
                self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def enforce_shield(self, path: str) -> bool:
        """Returns True if request is allowed to proceed, False if already blocked/challenged."""
        if shield.is_exempt_path(path):
            return True

        ip = shield.get_client_ip(self.headers, self.client_address)
        ua = self.headers.get("User-Agent", "")

        if shield.check_bad_bot_ua(ua, path):
            self.send_json(403, {"error": "Доступ заблокирован системой AZ-Shield"})
            return False

        allowed, retry_after = shield.check_rate_limit(ip, path)
        if not allowed:
            self.send_json(
                429,
                {"error": "Слишком много запросов. Повторите позже.", "retryAfter": retry_after},
                extra_headers={"Retry-After": str(retry_after)},
            )
            return False

        # Gate HTML entry pages behind human bot-check if cookie is missing/invalid
        if path in ("/", "/index.html"):
            cookie_hdr = self.headers.get("Cookie", "")
            if not shield.verify_shield_cookie(cookie_hdr, ip, ua):
                ch = shield.create_challenge(ip, ua)
                self.send_html(200, shield.render_bot_check_html(ch, path))
                return False

        return True

    def read_json_body(self, max_bytes: int = 65536):
        length = int(self.headers.get("Content-Length", "0") or "0")
        if length <= 0:
            return {}
        if length > max_bytes:
            return None
        raw = self.rfile.read(length).decode("utf-8", errors="ignore")
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            return {}

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)

        if parsed.path == "/health":
            self.send_json(200, {"status": "ok", "storage": get_storage_backend()})
            return

        if parsed.path == "/api/listings":
            rows = list_db_listings(limit=100)
            self.send_json(200, {"listings": rows, "storage": get_storage_backend()})
            return

        if parsed.path == "/api/auctions":
            qs = urllib.parse.parse_qs(parsed.query)
            srv = (qs.get("server_id") or ["all"])[0]
            self.send_json(200, {"auctions": list_auctions(server_id=srv, limit=50)})
            return

        if parsed.path == "/api/alerts":
            qs = urllib.parse.parse_qs(parsed.query)
            tg_id = (qs.get("tg_id") or [""])[0].strip()
            self.send_json(200, {"alerts": list_price_alerts(tg_id) if tg_id else []})
            return

        if parsed.path == "/api/antiscam/check":
            qs = urllib.parse.parse_qs(parsed.query)
            q = (qs.get("q") or [""])[0].strip()
            self.send_json(200, check_seller_antiscam(q))
            return

        if parsed.path == "/api/antiscam/recent":
            self.send_json(200, {"reports": list_recent_scam_reports(limit=25)})
            return

        if parsed.path == "/api/shop":
            qs = urllib.parse.parse_qs(parsed.query)
            nick = (qs.get("nick") or [""])[0].strip()
            data = get_shop_data(nick)
            self.send_json(200, data or {"seller": None, "listings": [], "auctions": [], "reports_count": 0})
            return

        if parsed.path == "/api/shield/stats":
            self.send_json(200, shield.get_shield_stats())
            return

        if parsed.path == "/api/servers/status":
            self.send_json(200, get_arizona_servers_status())
            return

        if parsed.path == "/api/leaders":
            self.send_json(200, {"leaders": get_top_sellers(limit=25)})
            return

        if parsed.path == "/api/portfolio":
            qs = urllib.parse.parse_qs(parsed.query)
            tg_id = (qs.get("tg_id") or [""])[0].strip()
            trades = list_reseller_trades(tg_id) if tg_id else []
            total_profit = sum(int(t["profit_sa"]) for t in trades)
            total_buy = sum(int(t["buy_sa"]) for t in trades)
            roi = round((total_profit / total_buy) * 100, 1) if total_buy > 0 else 0.0
            self.send_json(200, {"trades": trades, "totalProfitSA": total_profit, "totalBuySA": total_buy, "roi": roi})
            return

        if parsed.path == "/api/offers":
            qs = urllib.parse.parse_qs(parsed.query)
            tg_id = (qs.get("tg_id") or [""])[0].strip()
            self.send_json(200, list_user_offers(tg_id) if tg_id else {"incoming": [], "outgoing": []})
            return

        if parsed.path == "/api/referrals":
            qs = urllib.parse.parse_qs(parsed.query)
            tg_id = (qs.get("tg_id") or [""])[0].strip()
            stats = get_referral_stats(tg_id)
            bot_u = get_bot_config().get("botUsername", "arizona_market_auth_bot")
            site_url = os.environ.get("SITE_URL", "https://arizona-market.onrender.com").rstrip("/")
            stats["siteLink"] = f"{site_url}/?ref={tg_id}" if tg_id else site_url
            stats["botLink"] = f"https://t.me/{bot_u}?start=ref_{tg_id}" if tg_id else f"https://t.me/{bot_u}"
            self.send_json(200, stats)
            return

        if parsed.path == "/api/seller/profile":
            qs = urllib.parse.parse_qs(parsed.query)
            tg_id = (qs.get("tg_id") or [""])[0].strip()
            sp = get_seller_profile(tg_id)
            self.send_json(200, {
                "tg_id": sp.get("tg_id", ""),
                "verified": bool(sp.get("verified")),
                "deals_count": int(sp.get("deals_count", 0)),
                "elite": int(sp.get("deals_count", 0)) >= 100,
                "verify_status": sp.get("verify_status", "none"),
                "next_elite_target": 100,
            })
            return

        if not self.enforce_shield(parsed.path):
            return

        if parsed.path == "/api/cron/channel-post":
            self.send_json(200, {"ok": False, "message": "Автопостинг в Telegram-канал отключён"})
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

        if parsed.path == "/api/shield/verify":
            data = self.read_json_body(max_bytes=8192)
            if data is None:
                self.send_json(413, {"error": "Payload too large"})
                return
            ip = shield.get_client_ip(self.headers, self.client_address)
            ua = self.headers.get("User-Agent", "")
            ok, result = shield.verify_challenge(
                str(data.get("challengeId") or ""),
                str(data.get("nonce") or ""),
                str(data.get("honeypot") or ""),
                ip,
                ua,
            )
            if not ok:
                self.send_json(403, {"ok": False, "error": result})
                return
            secure_flag = "; Secure" if os.environ.get("RENDER_EXTERNAL_URL") else ""
            cookie_val = f"{shield.COOKIE_NAME}={result}; Path=/; HttpOnly; SameSite=Lax; Max-Age={shield.COOKIE_TTL_SECONDS}{secure_flag}"
            self.send_json(200, {"ok": True}, extra_headers={"Set-Cookie": cookie_val})
            return

        if not self.enforce_shield(parsed.path):
            return

        if parsed.path == "/api/listings":
            data = self.read_json_body(max_bytes=65536)
            if data is None:
                self.send_json(413, {"error": "Payload too large"})
                return
            title = str(data.get("title") or "").strip()
            if not title:
                self.send_json(400, {"error": "Укажите заголовок"})
                return
            rec = create_db_listing(
                title=title,
                category=str(data.get("category") or "accessories"),
                deal_type=str(data.get("dealType") or "sell"),
                server_id=str(data.get("serverId") or "vc"),
                price_sa=int(data.get("priceSA") or 0),
                currency=str(data.get("currency") or "SA$"),
                description=str(data.get("description") or ""),
                seller_tg_id=str(data.get("sellerTgId") or "guest"),
                seller_nick=str(data.get("sellerNick") or "Player"),
                seller_tg=str(data.get("sellerTg") or ""),
                image=str(data.get("image") or ""),
                meta={
                    "images": data.get("images") or [],
                    "specs": data.get("specs") or {},
                    "tags": data.get("tags") or [],
                    "vcAvailable": bool(data.get("vcAvailable")),
                    "vip": bool(data.get("vip")),
                    "vipTier": data.get("vipTier") or "",
                    "dailyIncomeSA": int(data.get("dailyIncomeSA") or 0),
                },
            )
            channel_ok = False
            channel_msg = ""
            if data.get("publishToChannel"):
                channel_ok, channel_msg = publish_listing_to_channel(rec)
            # Trigger Telegram Sniper alerts for matching watchers
            try:
                matched = find_matching_alerts(rec["title"], rec["server_id"], rec["price_sa"], rec["seller_tg_id"])
                site_url = os.environ.get("SITE_URL", "https://arizona-market.onrender.com").rstrip("/")
                price_fmt = f"{int(rec['price_sa']):,}".replace(",", " ")
                for al in matched:
                    notify_telegram_user(
                        al["tg_id"],
                        f"🎯 <b>Снайпер ЦР/АБ поймал лот!</b>\n\n"
                        f"📦 <b>{rec['title']}</b>\n"
                        f"💰 Цена: <b>{price_fmt} SA$</b>\n"
                        f"🌐 Сервер: <b>{rec['server_id'].upper()}</b>\n"
                        f"👤 Продавец: <b>{rec['seller_nick']}</b>\n\n"
                        f"🔗 Открыть: {site_url}",
                    )
            except Exception:
                pass
            # Auto-post new listing into bot-only Discord channels (+ VIP-лоты if VIP)
            try:
                s_tg = str(rec.get("seller_tg_id") or "")
                w_s = get_or_create_wallet(s_tg) if s_tg and s_tg != "guest" else {}
                sp_s = get_seller_profile(s_tg) if s_tg and s_tg != "guest" else {}
                publish_listing_to_discord(
                    rec,
                    seller_vip_tier=w_s.get("vip_tier", ""),
                    seller_verified=bool(sp_s.get("verified")),
                    seller_deals=int(sp_s.get("deals_count", 0)),
                )
                # Reward referral bonus on first listing
                if s_tg and s_tg != "guest":
                    ref_res = reward_referral_if_eligible(s_tg)
                    if ref_res:
                        notify_telegram_user(
                            ref_res["referrer_tg_id"],
                            f"🎁 <b>Реферальный бонус!</b>\n\n"
                            f"Ваш приглашённый друг разместил первый лот.\n"
                            f"На ваш АМ-баланс начислено <b>+{ref_res['reward_rub']} ₽</b>!",
                        )
            except Exception:
                pass
            self.send_json(200, {"ok": True, "listing": rec, "channelPublished": channel_ok, "channelMessage": channel_msg})
            return

        if parsed.path == "/api/alerts":
            data = self.read_json_body(max_bytes=8192) or {}
            tg_id = str(data.get("tgId") or "").strip()
            query = str(data.get("query") or "").strip()
            if not tg_id or not query:
                self.send_json(400, {"error": "Войдите через Telegram и укажите название предмета"})
                return
            # Enforce VIP sniper quota (Free: 2, VIP: 5, VIP Pro: 15, VIP Plus: unlimited)
            w = get_or_create_wallet(tg_id)
            tier = (w.get("vip_tier") or "").lower()
            max_alerts = {"vip": 5, "vip_pro": 15, "vip_plus": 999}.get(tier, 2)
            cur_alerts = list_price_alerts(tg_id)
            if len(cur_alerts) >= max_alerts:
                self.send_json(403, {"error": f"Лимит снайперов для вашего тарифа ({max_alerts} шт.). Подключите VIP / VIP Pro / VIP Plus для расширения лимита!"})
                return
            rec = create_price_alert(
                tg_id=tg_id,
                query=query,
                server_id=str(data.get("serverId") or "all"),
                max_price=int(data.get("maxPrice") or 0),
                currency=str(data.get("currency") or "SA$"),
            )
            self.send_json(200, {"ok": True, "alert": rec})
            return

        if parsed.path == "/api/alerts/delete":
            data = self.read_json_body(max_bytes=4096) or {}
            ok = delete_price_alert(str(data.get("id") or ""), str(data.get("tgId") or ""))
            self.send_json(200, {"ok": ok})
            return

        if parsed.path == "/api/auctions":
            data = self.read_json_body(max_bytes=32768) or {}
            title = str(data.get("title") or "").strip()
            seller_tg_id = str(data.get("sellerTgId") or "").strip()
            if not seller_tg_id:
                self.send_json(401, {"error": "Войдите через Telegram, чтобы создать аукцион"})
                return
            if not title or int(data.get("startPrice") or 0) <= 0:
                self.send_json(400, {"error": "Укажите название лота и стартовую цену"})
                return
            auc = create_auction(
                title=title,
                category=str(data.get("category") or "accessories"),
                server_id=str(data.get("serverId") or "vc"),
                description=str(data.get("description") or ""),
                image=str(data.get("image") or ""),
                start_price=int(data.get("startPrice") or 0),
                step_price=int(data.get("stepPrice") or 1000000),
                buyout_price=int(data.get("buyoutPrice") or 0),
                duration_hours=int(data.get("durationHours") or 24),
                seller_tg_id=seller_tg_id,
                seller_nick=str(data.get("sellerNick") or "Игрок"),
                seller_tg=str(data.get("sellerTg") or ""),
            )
            try:
                publish_auction_to_discord(auc)
            except Exception:
                pass
            self.send_json(200, {"ok": True, "auction": auc})
            return

        if parsed.path == "/api/auctions/bid":
            data = self.read_json_body(max_bytes=8192) or {}
            auc_id = str(data.get("auctionId") or "").strip()
            bidder_tg_id = str(data.get("bidderTgId") or "").strip()
            bidder_nick = str(data.get("bidderNick") or "Игрок").strip()
            if not bidder_tg_id:
                self.send_json(401, {"error": "Войдите через Telegram, чтобы делать ставки"})
                return
            ok, msg, auc, prev_leader = place_auction_bid(
                auc_id=auc_id,
                bidder_tg_id=bidder_tg_id,
                bidder_nick=bidder_nick,
                amount=int(data.get("amount") or 0),
                is_buyout=bool(data.get("isBuyout")),
            )
            if not ok:
                self.send_json(400, {"ok": False, "error": msg})
                return
            site_url = os.environ.get("SITE_URL", "https://arizona-market.onrender.com").rstrip("/")
            bid_fmt = f"{int(auc['current_bid']):,}".replace(",", " ")
            if prev_leader and str(prev_leader) != str(bidder_tg_id):
                notify_telegram_user(
                    prev_leader,
                    f"⚡ <b>Вашу ставку перебили на аукционе!</b>\n\n"
                    f"🔨 Лот: <b>{auc['title']}</b>\n"
                    f"💰 Новая ставка: <b>{bid_fmt} SA$</b> (от {bidder_nick})\n\n"
                    f"🔗 Перебить ставку: {site_url}",
                )
            if auc["status"] == "sold":
                notify_telegram_user(
                    auc["seller_tg_id"],
                    f"🏆 <b>Ваш аукцион выкуплен по блиц-цене!</b>\n\n"
                    f"🔨 Лот: <b>{auc['title']}</b>\n"
                    f"💰 Сумма: <b>{bid_fmt} SA$</b>\n"
                    f"👤 Покупатель: <b>{bidder_nick}</b>\n\n"
                    f"🔗 Перейти на площадку: {site_url}",
                )
            self.send_json(200, {"ok": True, "message": msg, "auction": auc})
            return

        if parsed.path == "/api/antiscam/report":
            data = self.read_json_body(max_bytes=16384) or {}
            target_nick = str(data.get("targetNick") or "").strip()
            reason = str(data.get("reason") or "").strip()
            if not target_nick or not reason:
                self.send_json(400, {"error": "Укажите ник нарушителя и описание ситуации"})
                return
            rep = create_scam_report(
                target_nick=target_nick,
                target_tg=str(data.get("targetTg") or ""),
                server_id=str(data.get("serverId") or "all"),
                reason=reason,
                proof_url=str(data.get("proofUrl") or ""),
                reporter_tg_id=str(data.get("reporterTgId") or ""),
                reporter_nick=str(data.get("reporterNick") or "Игрок"),
            )
            self.send_json(200, {"ok": True, "report": rep})
            return

        if parsed.path == "/api/discord/interactions":
            length = int(self.headers.get("Content-Length", "0") or 0)
            if length <= 0 or length > 262144:
                self.send_json(400, {"error": "Invalid body"})
                return
            raw_body = self.rfile.read(length)
            sig = self.headers.get("X-Signature-Ed25519", "")
            ts = self.headers.get("X-Signature-Timestamp", "")
            if not verify_discord_signature(raw_body, sig, ts):
                self.send_json(401, {"error": "Invalid request signature"})
                return
            try:
                payload = json.loads(raw_body.decode("utf-8"))
            except Exception:
                self.send_json(400, {"error": "Bad JSON"})
                return
            resp = handle_discord_interaction(payload)
            self.send_json(200, resp)
            return

        if parsed.path == "/api/discord/bootstrap":
            token = os.environ.get("DISCORD_BOT_TOKEN", "").strip()
            expected_key = os.environ.get("ADMIN_BOOTSTRAP_KEY", "").strip() or (token[-12:] if len(token) >= 12 else "arz-setup")
            provided_key = self.headers.get("X-Bootstrap-Key", "").strip()
            if not provided_key or provided_key != expected_key:
                self.send_json(403, {"error": "Forbidden"})
                return
            res = bootstrap_discord_server()
            self.send_json(200 if res.get("ok") else 400, res)
            return

        if parsed.path == "/api/discord/announce-x4":
            data = self.read_json_body(max_bytes=4096) or {}
            ok, msg = announce_x4_to_discord(
                title=str(data.get("title") or ""),
                message=str(data.get("message") or ""),
            )
            self.send_json(200 if ok else 400, {"ok": ok, "message": msg})
            return

        if parsed.path == "/api/discord/giveaway":
            data = self.read_json_body(max_bytes=4096) or {}
            prize = str(data.get("prize") or "").strip()
            winners = int(data.get("winners") or 1)
            if not prize:
                self.send_json(400, {"error": "Укажите приз розыгрыша"})
                return
            ok, msg = start_discord_giveaway(prize, winners)
            self.send_json(200 if ok else 400, {"ok": ok, "message": msg})
            return

        if parsed.path == "/api/portfolio":
            data = self.read_json_body(max_bytes=8192) or {}
            tg_id = str(data.get("tgId") or "").strip()
            item_name = str(data.get("itemName") or "").strip()
            if not tg_id or not item_name:
                self.send_json(400, {"error": "Войдите в аккаунт и укажите предмет"})
                return
            tr = add_reseller_trade(
                tg_id=tg_id,
                item_name=item_name,
                buy_sa=int(data.get("buySA") or 0),
                sell_sa=int(data.get("sellSA") or 0),
                comm_pct=float(data.get("commPct") or 2.0),
                server_id=str(data.get("serverId") or "vc"),
            )
            self.send_json(200, {"ok": True, "trade": tr})
            return

        if parsed.path == "/api/portfolio/delete":
            data = self.read_json_body(max_bytes=4096) or {}
            ok = delete_reseller_trade(str(data.get("id") or ""), str(data.get("tgId") or ""))
            self.send_json(200, {"ok": ok})
            return

        if parsed.path == "/api/favorites/watch":
            data = self.read_json_body(max_bytes=4096) or {}
            lid = str(data.get("listingId") or "").strip()
            tg_id = str(data.get("tgId") or "").strip()
            active = bool(data.get("active", True))
            if lid and tg_id:
                set_favorite_watch(lid, tg_id, active=active)
            self.send_json(200, {"ok": True})
            return

        if parsed.path == "/api/listings/update-price":
            data = self.read_json_body(max_bytes=4096) or {}
            lid = str(data.get("id") or "").strip()
            tg_id = str(data.get("sellerTgId") or "").strip()
            new_price = int(data.get("newPriceSA") or 0)
            if not lid or not tg_id or new_price <= 0:
                self.send_json(400, {"error": "Неверные параметры"})
                return
            updated, old_price, watchers = update_listing_price_db(lid, tg_id, new_price)
            if not updated:
                self.send_json(404, {"error": "Лот не найден"})
                return
            notified = 0
            if new_price < old_price and watchers:
                drop_pct = round(((old_price - new_price) / max(1, old_price)) * 100, 1)
                old_fmt = f"{old_price:,}".replace(",", " ")
                new_fmt = f"{new_price:,}".replace(",", " ")
                site_url = os.environ.get("SITE_URL", "https://arizona-market.onrender.com").rstrip("/")
                for w_tg in watchers:
                    if w_tg.isdigit():
                        notify_telegram_user(
                            w_tg,
                            f"📉 <b>Цена на избранный лот снижена (-{drop_pct}%)!</b>\n\n"
                            f"📦 <b>{updated['title']}</b>\n"
                            f"💸 Было: <s>{old_fmt} SA$</s>\n"
                            f"🔥 Стало: <b>{new_fmt} SA$</b>\n\n"
                            f"🔗 Открыть: {site_url}",
                        )
                        notified += 1
            self.send_json(200, {"ok": True, "listing": updated, "notifiedWatchers": notified})
            return

        if parsed.path == "/api/offers":
            data = self.read_json_body(max_bytes=8192) or {}
            buyer_tg_id = str(data.get("buyerTgId") or "").strip()
            seller_tg_id = str(data.get("sellerTgId") or "").strip()
            offered_price = int(data.get("offeredPrice") or 0)
            if not buyer_tg_id:
                self.send_json(401, {"error": "Войдите через Telegram, чтобы предложить цену"})
                return
            if offered_price <= 0:
                self.send_json(400, {"error": "Укажите корректную цену"})
                return
            off = create_price_offer(
                listing_id=str(data.get("listingId") or ""),
                listing_title=str(data.get("listingTitle") or "Лот"),
                seller_tg_id=seller_tg_id or "seller",
                seller_nick=str(data.get("sellerNick") or "Продавец"),
                buyer_tg_id=buyer_tg_id,
                buyer_nick=str(data.get("buyerNick") or "Покупатель"),
                buyer_tg=str(data.get("buyerTg") or ""),
                offered_price=offered_price,
                currency=str(data.get("currency") or "SA$"),
                comment=str(data.get("comment") or ""),
            )
            price_fmt = f"{offered_price:,}".replace(",", " ")
            buyer_contact = f"@{off['buyer_tg'].lstrip('@')}" if off.get("buyer_tg") else off["buyer_nick"]
            comment_line = f"\n💬 Комментарий: <i>{off['comment']}</i>" if off.get("comment") else ""
            if seller_tg_id.isdigit():
                notify_telegram_user(
                    seller_tg_id,
                    f"🤝 <b>Новое предложение цены!</b>\n\n"
                    f"📦 Лот: <b>{off['listing_title']}</b>\n"
                    f"💰 Предлагают: <b>{price_fmt} {off['currency']}</b>\n"
                    f"👤 Покупатель: <b>{off['buyer_nick']}</b> ({buyer_contact}){comment_line}\n\n"
                    f"Выберите действие кнопками ниже:",
                    reply_markup={
                        "inline_keyboard": [[
                            {"text": "✅ Принять цену", "callback_data": f"offer:accept:{off['id']}"},
                            {"text": "❌ Отклонить", "callback_data": f"offer:decline:{off['id']}"},
                        ]]
                    },
                )
            self.send_json(200, {"ok": True, "offer": off})
            return

        if parsed.path == "/api/offers/respond":
            data = self.read_json_body(max_bytes=4096) or {}
            offer_id = str(data.get("offerId") or "").strip()
            decision = str(data.get("decision") or "").strip().lower()
            if decision not in ("accepted", "declined"):
                self.send_json(400, {"error": "Invalid decision"})
                return
            off = update_price_offer_status(offer_id, decision)
            if not off:
                self.send_json(404, {"error": "Offer not found"})
                return
            price_fmt = f"{int(off['offered_price']):,}".replace(",", " ")
            if str(off["buyer_tg_id"]).isdigit():
                if decision == "accepted":
                    notify_telegram_user(
                        off["buyer_tg_id"],
                        f"✅ <b>Продавец принял вашу цену!</b>\n\n"
                        f"📦 Лот: <b>{off['listing_title']}</b>\n"
                        f"💰 Согласованная цена: <b>{price_fmt} {off['currency']}</b>\n"
                        f"👤 Продавец: <b>{off['seller_nick']}</b>\n\n"
                        f"Свяжитесь с продавцом для завершения сделки!",
                    )
                else:
                    notify_telegram_user(
                        off["buyer_tg_id"],
                        f"❌ <b>Продавец отклонил предложение</b> по лоту <b>{off['listing_title']}</b> ({price_fmt} {off['currency']}).",
                    )
            self.send_json(200, {"ok": True, "offer": off})
            return

        if parsed.path == "/api/referrals/apply":
            data = self.read_json_body(max_bytes=4096) or {}
            referred = str(data.get("referredTgId") or "").strip()
            referrer = str(data.get("referrerTgId") or "").strip()
            ok = register_referral(referred, referrer)
            self.send_json(200, {"ok": ok})
            return

        if parsed.path == "/api/seller/verify":
            data = self.read_json_body(max_bytes=8192) or {}
            tg_id = str(data.get("tgId") or "").strip()
            nick = str(data.get("nick") or "Игрок").strip()
            proof = str(data.get("proofUrl") or "").strip()
            if not tg_id or not proof:
                self.send_json(400, {"error": "Загрузите скриншот /stats + /time"})
                return
            sp = submit_seller_verification(tg_id, proof)
            admin_id = os.environ.get("ADMIN_TG_ID", "").strip()
            site_url = os.environ.get("SITE_URL", "https://arizona-market.onrender.com").rstrip("/")
            proof_link = proof if proof.startswith("http") else f"{site_url}{proof}"
            if admin_id.isdigit():
                notify_telegram_user(
                    admin_id,
                    f"🛡️ <b>Заявка на верификацию продавца ✅</b>\n\n"
                    f"👤 Ник: <b>{nick}</b> (TG ID: <code>{tg_id}</code>)\n"
                    f"📸 Скрин /stats + /time: {proof_link}\n\n"
                    f"Одобрить выдачу значка ✅ и роли в Discord?",
                    reply_markup={
                        "inline_keyboard": [[
                            {"text": "✅ Одобрить", "callback_data": f"verify:approve:{tg_id}"},
                            {"text": "❌ Отклонить", "callback_data": f"verify:reject:{tg_id}"},
                        ]]
                    },
                )
            self.send_json(200, {"ok": True, "profile": sp})
            return

        if parsed.path == "/api/seller/deal-complete":
            data = self.read_json_body(max_bytes=4096) or {}
            tg_id = str(data.get("tgId") or "").strip()
            base_delta = max(1, min(10, int(data.get("delta") or 1)))
            if not tg_id:
                self.send_json(400, {"error": "Missing tgId"})
                return
            w_d = get_or_create_wallet(tg_id)
            tier_d = (w_d.get("vip_tier") or "").lower()
            cur_sp = get_seller_profile(tg_id)
            if tier_d == "vip_plus":
                delta = base_delta * 2
            elif tier_d == "vip_pro" and (int(cur_sp.get("deals_count", 0)) % 2 == 1):
                delta = base_delta + 1
            else:
                delta = base_delta
            sp, just_100 = increment_seller_deals(tg_id, delta=delta)
            elite_msg = ""
            if just_100 or int(sp.get("deals_count", 0)) >= 100:
                ds_handle = get_user_discord(tg_id)
                if ds_handle:
                    ok_e, elite_msg = grant_elite_seller_role(ds_handle)
                if just_100:
                    log_to_discord_admin(
                        "🏆 Новый Элитный продавец (100+ сделок)",
                        f"Продавец TG ID `{tg_id}` (Discord: `{ds_handle or 'не привязан'}`) достиг **100 выполненных сделок** и получил доступ в Закрытый клуб!",
                        color=0xF59E0B,
                    )
                if just_100 and tg_id.isdigit():
                    notify_telegram_user(
                        tg_id,
                        f"🏆 <b>ПОЗДРАВЛЯЕМ! 100 ВЫПОЛНЕННЫХ СДЕЛОК!</b>\n\n"
                        f"Вы получили статус <b>Элитный продавец (100+)</b>!\n"
                        f"В Discord вам выдана эксклюзивная роль <b>🏆 Элитный продавец (100+)</b> и открыт доступ в <b>секретный закрытый канал топов</b>!\n"
                        f"Если Discord ещё не привязан — укажите его в профиле на сайте.",
                    )
            self.send_json(200, {"ok": True, "profile": sp, "justReached100": just_100, "discordMessage": elite_msg})
            return

        if parsed.path == "/api/discord/link":
            data = self.read_json_body(max_bytes=4096) or {}
            tg_id = str(data.get("tgId") or "").strip()
            handle = str(data.get("discordHandle") or "").strip()
            if not tg_id:
                self.send_json(401, {"error": "Войдите в аккаунт"})
                return
            set_user_discord(tg_id, handle)
            wallet = get_or_create_wallet(tg_id)
            sp = get_seller_profile(tg_id)
            tier = wallet.get("vip_tier") or str(data.get("vipTier") or "")
            synced, sync_msg = (False, "Discord сохранён")
            if handle and tier in ("vip", "vip_pro", "vip_plus"):
                synced, sync_msg = sync_user_vip_role(handle, tier)
            if handle and sp.get("verified"):
                grant_verified_seller_role(handle)
            if handle and int(sp.get("deals_count", 0)) >= 100:
                grant_elite_seller_role(handle)
            self.send_json(200, {"ok": True, "synced": synced, "message": sync_msg, "discord": get_discord_config()})
            return

        if parsed.path == "/api/discord/sync-vip":
            data = self.read_json_body(max_bytes=4096) or {}
            tg_id = str(data.get("tgId") or "").strip()
            handle = str(data.get("discordHandle") or "").strip() or (get_user_discord(tg_id) if tg_id else "")
            wallet = get_or_create_wallet(tg_id) if tg_id else {}
            tier = wallet.get("vip_tier") or str(data.get("vipTier") or "")
            if tg_id and handle:
                set_user_discord(tg_id, handle)
            ok, msg = sync_user_vip_role(handle, tier)
            self.send_json(200 if ok else 400, {"ok": ok, "message": msg})
            return

        if parsed.path == "/api/listings/publish-channel":
            data = self.read_json_body(max_bytes=32768)
            if data is None:
                self.send_json(413, {"error": "Payload too large"})
                return
            ok, msg = publish_listing_to_channel(data)
            self.send_json(200 if ok else 400, {"ok": ok, "message": msg})
            return

        if parsed.path == "/api/listings/delete":
            data = self.read_json_body(max_bytes=4096) or {}
            lot_id = str(data.get("id") or "")
            tg_id = str(data.get("sellerTgId") or "")
            ok = delete_db_listing(lot_id, tg_id) if lot_id and tg_id else False
            self.send_json(200, {"ok": ok})
            return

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
            # Acknowledge Telegram immediately (<5ms) and process update asynchronously
            self.send_json(200, {"ok": True})
            if upd:
                def _process_tg_update(u, tok):
                    import bot as tg_bot
                    client = tg_bot.TelegramBot(tok)
                    try:
                        if "pre_checkout_query" in u:
                            tg_bot.handle_pre_checkout(client, u["pre_checkout_query"])
                        elif "inline_query" in u:
                            tg_bot.handle_inline_query(client, u["inline_query"])
                        elif "message" in u:
                            tg_bot.handle_message(client, u["message"])
                        elif "callback_query" in u:
                            tg_bot.handle_callback(client, u["callback_query"])
                    except Exception as exc:
                        print(f"[Webhook handler error] {exc}")

                threading.Thread(target=_process_tg_update, args=(upd, token), daemon=True).start()
            return

        if parsed.path == "/api/upload":
            data = self.read_json_body(max_bytes=9 * 1024 * 1024)
            if data is None:
                self.send_json(413, {"error": "Файл слишком большой (макс. 6 МБ)"})
                return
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
        # Register clean Russian menu commands for Telegram bottom-left Menu button
        client.call("setMyCommands", {
            "commands": [
                {"command": "start", "description": "🏠 Главное меню и кнопки"},
                {"command": "sell", "description": "➕ Подать объявление с фото"},
                {"command": "search", "description": "🔎 Поиск лотов на рынке"},
                {"command": "budget", "description": "💰 Подбор лотов под бюджет"},
                {"command": "sniper", "description": "🎯 Снайпер цен ЦР / АБ"},
                {"command": "price", "description": "📊 Цены Vice City"},
                {"command": "verify", "description": "🛡️ Верификация продавца ✅"},
                {"command": "ref", "description": "🎁 Реферальная программа (+50₽)"},
                {"command": "digest", "description": "📈 Личная сводка продавца"},
                {"command": "profile", "description": "👤 Мой профиль и сервер"},
            ]
        }, timeout=15)
    elif os.environ.get("RUN_BOT_INLINE") == "1":
        threading.Thread(target=tg_bot.main, daemon=True).start()


if __name__ == "__main__":
    threading.Thread(target=configure_telegram_bot, daemon=True).start()
    start_discord_automation_loop()
    # Telegram channel auto-posting scheduler disabled per user request (manual /postnews & listing share only)

    with ReusableHTTPServer((HOST, PORT), ArizonaHandler) as httpd:
        cfg = get_bot_config()
        print(f"Arizona Market running at http://{HOST}:{PORT}")
        print(f"Telegram Bot: @{cfg['botUsername']} ({'configured' if cfg['configured'] else 'demo mode — set TELEGRAM_BOT_TOKEN in .env'})")
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\nShutting down Arizona Market server.")
