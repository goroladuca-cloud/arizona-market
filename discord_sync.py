"""
Arizona RP Market — Full Discord Integration (REST API v10 + Interactions Webhook).

Features:
1. Automatic VIP role sync (VIP / VIP Pro / VIP Plus)
2. Verified seller role (✅ Проверенный продавец) & Elite 100+ deals role (🏆 Элитный продавец (100+))
3. Auto-posting new listings & auctions into bot-only channels (ЦР / АБ / Недвижимость / VIP-лоты)
4. Server bootstrap: creates roles, secret 100+ category, support staff hierarchy + closed chats,
   ticket panel, verification/server selector panel, and locks trade channels to bot-only write
5. Interactive Discord Webhook (/api/discord/interactions) with Ed25519 verification:
   - Verify button (grants 🌴 Игрок Arizona RP)
   - Server selector dropdown (01–33 + Vice City)
   - Support ticket creation, claim, and close with automatic staff promotion & logging

Env vars on Render:
  DISCORD_BOT_TOKEN   — Bot token
  DISCORD_PUBLIC_KEY  — Application Public Key (for /api/discord/interactions)
  DISCORD_GUILD_ID    — Guild ID (default: 1580879776703447070)
"""
import json
import os
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

import db

DISCORD_API = "https://discord.com/api/v10"
DEFAULT_GUILD_ID = "1580879776703447070"
SITE_URL = os.environ.get("PUBLIC_SITE_URL", "https://arizona-market.onrender.com").rstrip("/")

# Permission bits
PERM_VIEW_CHANNEL = 1 << 10       # 1024
PERM_SEND_MESSAGES = 1 << 11      # 2048
PERM_MANAGE_MESSAGES = 1 << 13    # 8192
PERM_EMBED_LINKS = 1 << 14        # 16384
PERM_ATTACH_FILES = 1 << 15       # 32768
PERM_READ_HISTORY = 1 << 16       # 65536
PERM_ADD_REACTIONS = 1 << 6       # 64
PERM_CREATE_PUB_THREADS = 1 << 35
PERM_CREATE_PRV_THREADS = 1 << 36
PERM_SEND_IN_THREADS = 1 << 38
PERM_DENY_WRITE_ALL = PERM_SEND_MESSAGES | PERM_ADD_REACTIONS | PERM_CREATE_PUB_THREADS | PERM_CREATE_PRV_THREADS | PERM_SEND_IN_THREADS
PERM_ADMIN = 1 << 3               # 8

SERVER_NAMES = {
    "01": "[01] Phoenix", "02": "[02] Tucson", "03": "[03] Scottdale", "04": "[04] Chandler",
    "05": "[05] Brainburg", "06": "[06] Saint-Rose", "07": "[07] Mesa", "08": "[08] Red-Rock",
    "09": "[09] Yuma", "10": "[10] Surprise", "11": "[11] Prescott", "12": "[12] Glendale",
    "13": "[13] Kingman", "14": "[14] Winslow", "15": "[15] Payson", "16": "[16] Gilbert",
    "17": "[17] Show-Low", "18": "[18] Casa-Grande", "19": "[19] Page", "20": "[20] Sun-City",
    "21": "[21] Queen-Creek", "22": "[22] Sedona", "23": "[23] Holiday", "24": "[24] Wednesday",
    "25": "[25] Yava", "26": "[26] Faraway", "27": "[27] Bumble Bee", "28": "[28] Christmas",
    "29": "[29] Mirage", "30": "[30] Love", "31": "[31] Drake", "32": "[32] Space",
    "33": "[33] Home", "vc": "[VC] Vice City",
}

SUPPORT_ROLE_NAMES = {
    "curator": "👑 Куратор поддержки",
    "senior": "🎧 Старший саппорт",
    "support": "💬 Саппорт",
    "trainee": "🔰 Стажёр поддержки",
}


def get_discord_config():
    token = os.environ.get("DISCORD_BOT_TOKEN", "").strip()
    pub_key = os.environ.get("DISCORD_PUBLIC_KEY", "").strip()
    guild_id = os.environ.get("DISCORD_GUILD_ID", DEFAULT_GUILD_ID).strip() or DEFAULT_GUILD_ID
    return {
        "configured": bool(token),
        "interactionsConfigured": bool(pub_key),
        "guildId": guild_id,
    }


def _discord_req(method: str, path: str, payload: dict | None = None):
    token = os.environ.get("DISCORD_BOT_TOKEN", "").strip()
    if not token:
        return False, 0, "DISCORD_BOT_TOKEN не настроен на сервере"
    url = f"{DISCORD_API}{path}"
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    headers = {
        "Authorization": f"Bot {token}",
        "User-Agent": "ArizonaMarketBot/2.0 (+https://arizona-market.onrender.com)",
    }
    if data is not None:
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=14) as resp:
            raw = resp.read().decode("utf-8", errors="ignore")
            return True, resp.status, (json.loads(raw) if raw else {})
    except urllib.error.HTTPError as e:
        err_body = e.read().decode("utf-8", errors="ignore")
        return False, e.code, err_body[:300]
    except Exception as exc:
        return False, 0, str(exc)


def _get_guild_roles(guild_id: str) -> list:
    ok, _, roles = _discord_req("GET", f"/guilds/{guild_id}/roles")
    return roles if (ok and isinstance(roles, list)) else []


def _get_guild_channels(guild_id: str) -> list:
    ok, _, chs = _discord_req("GET", f"/guilds/{guild_id}/channels")
    return chs if (ok and isinstance(chs, list)) else []


def _get_bot_user_id() -> str:
    ok, _, me = _discord_req("GET", "/users/@me")
    return str(me.get("id") or "") if (ok and isinstance(me, dict)) else ""


def _find_role_by_keyword(roles: list, *keywords) -> str | None:
    for r in roles:
        name = (r.get("name") or "").lower()
        if any(k.lower() in name for k in keywords):
            return str(r.get("id"))
    return None


def _find_vip_role_ids(guild_id: str) -> dict:
    roles = _get_guild_roles(guild_id)
    mapping = {}
    for r in roles:
        name = (r.get("name") or "").lower()
        rid = str(r.get("id") or "")
        if not rid:
            continue
        if "vip plus" in name or "vip+" in name:
            mapping["vip_plus"] = rid
        elif "vip pro" in name:
            mapping["vip_pro"] = rid
        elif "vip" in name and "vip_pro" not in name and "vip_plus" not in name:
            mapping.setdefault("vip", rid)
    return mapping


def _find_member_id(guild_id: str, discord_handle: str) -> tuple[str | None, str]:
    raw = (discord_handle or "").strip().lstrip("@")
    if not raw:
        return None, "Укажите ваш Discord-ник в настройках профиля"
    if raw.isdigit() and len(raw) >= 17:
        ok, _, mem = _discord_req("GET", f"/guilds/{guild_id}/members/{raw}")
        if ok and isinstance(mem, dict) and mem.get("user"):
            return str(mem["user"]["id"]), ""
        return None, "Пользователь с таким Discord ID не найден на сервере Arizona RP Market"

    q = urllib.parse.quote(raw.split("#")[0])
    ok, _, members = _discord_req("GET", f"/guilds/{guild_id}/members/search?query={q}&limit=10")
    if not ok or not isinstance(members, list):
        return None, f"Ошибка поиска участника в Discord: {members}"
    low = raw.split("#")[0].lower()
    for m in members:
        u = m.get("user") or {}
        uname = (u.get("username") or "").lower()
        gname = (u.get("global_name") or "").lower()
        nick = (m.get("nick") or "").lower()
        if low in (uname, gname, nick):
            return str(u["id"]), ""
    if len(members) == 1 and (members[0].get("user") or {}).get("id"):
        return str(members[0]["user"]["id"]), ""
    return None, "Вы не найдены на Discord-сервере. Сначала вступите по ссылке discord.gg/H644ffP2Dt"


# ==================== ROLE SYNC FUNCTIONS ====================

def sync_user_vip_role(discord_handle: str, vip_tier: str) -> tuple[bool, str]:
    cfg = get_discord_config()
    if not cfg["configured"]:
        return False, "Discord-бот автовыдачи ещё не подключён"
    tier = (vip_tier or "").strip().lower()
    if tier not in ("vip", "vip_pro", "vip_plus"):
        return False, "У вас нет активного VIP-статуса для выдачи роли"

    guild_id = cfg["guildId"]
    member_id, err = _find_member_id(guild_id, discord_handle)
    if not member_id:
        return False, err

    role_map = _find_vip_role_ids(guild_id)
    target_role_id = role_map.get(tier)
    if not target_role_id:
        return False, f"Роль для тарифа {tier} не найдена на сервере Discord"

    for other_tier, other_rid in role_map.items():
        if other_tier != tier and other_rid != target_role_id:
            _discord_req("DELETE", f"/guilds/{guild_id}/members/{member_id}/roles/{other_rid}")

    ok, status, _ = _discord_req("PUT", f"/guilds/{guild_id}/members/{member_id}/roles/{target_role_id}")
    if ok or status == 204:
        tier_names = {"vip": "⭐ VIP", "vip_pro": "🔥 VIP Pro", "vip_plus": "💎 VIP Plus"}
        return True, f"Роль {tier_names.get(tier, tier)} успешно выдана в Discord!"
    return False, f"Discord API отказал в выдаче роли (код {status})."


def grant_verified_seller_role(discord_handle: str) -> tuple[bool, str]:
    """Grants '✅ Проверенный продавец' role in Discord."""
    cfg = get_discord_config()
    if not cfg["configured"] or not discord_handle:
        return False, "Discord не привязан или бот не настроен"
    guild_id = cfg["guildId"]
    member_id, err = _find_member_id(guild_id, discord_handle)
    if not member_id:
        return False, err
    roles = _get_guild_roles(guild_id)
    rid = _find_role_by_keyword(roles, "проверенный продавец")
    if not rid:
        return False, "Роль Проверенный продавец не найдена"
    ok, status, _ = _discord_req("PUT", f"/guilds/{guild_id}/members/{member_id}/roles/{rid}")
    if ok or status == 204:
        return True, "Роль ✅ Проверенный продавец выдана в Discord!"
    return False, f"Ошибка выдачи роли (код {status})"


def grant_elite_seller_role(discord_handle: str) -> tuple[bool, str]:
    """Grants '🏆 Элитный продавец (100+)' role in Discord (unlocks secret 100+ category)."""
    cfg = get_discord_config()
    if not cfg["configured"] or not discord_handle:
        return False, "Discord не привязан или бот не настроен"
    guild_id = cfg["guildId"]
    member_id, err = _find_member_id(guild_id, discord_handle)
    if not member_id:
        return False, err
    roles = _get_guild_roles(guild_id)
    rid = _find_role_by_keyword(roles, "элитный продавец", "100+")
    if not rid:
        return False, "Роль Элитный продавец (100+) не найдена"
    ok, status, _ = _discord_req("PUT", f"/guilds/{guild_id}/members/{member_id}/roles/{rid}")
    if ok or status == 204:
        return True, "Роль 🏆 Элитный продавец (100+) выдана! Секретный канал открыт."
    return False, f"Ошибка выдачи роли (код {status})"


def sync_support_rank_role(discord_user_id: str, new_rank: str) -> bool:
    cfg = get_discord_config()
    if not cfg["configured"]:
        return False
    guild_id = cfg["guildId"]
    roles = _get_guild_roles(guild_id)
    rank_ids = {}
    for rkey, rname in SUPPORT_ROLE_NAMES.items():
        rid = _find_role_by_keyword(roles, rname.split(" ", 1)[-1])
        if rid:
            rank_ids[rkey] = rid
    target = rank_ids.get(new_rank)
    if not target:
        return False
    for rkey, rid in rank_ids.items():
        if rkey != new_rank and rid != target:
            _discord_req("DELETE", f"/guilds/{guild_id}/members/{discord_user_id}/roles/{rid}")
    ok, status, _ = _discord_req("PUT", f"/guilds/{guild_id}/members/{discord_user_id}/roles/{target}")
    return bool(ok or status == 204)


# ==================== AUTO-POSTING LISTINGS & AUCTIONS TO DISCORD ====================

def _fmt_price(amount: int, currency: str = "SA$") -> str:
    try:
        n = int(amount)
    except Exception:
        n = 0
    if n >= 1_000_000_000:
        s = f"{n / 1_000_000_000:.2f} млрд"
    elif n >= 1_000_000:
        s = f"{n / 1_000_000:.1f} млн"
    else:
        s = f"{n:,}".replace(",", " ")
    return f"{s} {currency}"


def _resolve_channel_id(channels: list, *keywords) -> str | None:
    for ch in channels:
        if ch.get("type") != 0:
            continue
        name = (ch.get("name") or "").lower()
        if any(k.lower() in name for k in keywords):
            return str(ch.get("id"))
    return None


def publish_listing_to_discord(
    listing: dict,
    seller_vip_tier: str = "",
    seller_verified: bool = False,
    seller_deals: int = 0,
):
    """Posts a new listing card into the appropriate bot-only Discord trade channel (and VIP-lots channel if VIP)."""
    cfg = get_discord_config()
    if not cfg["configured"]:
        return False

    def _worker():
        try:
            guild_id = cfg["guildId"]
            channels = _get_guild_channels(guild_id)
            if not channels:
                return
            cat = str(listing.get("category") or "accessories").lower()
            if cat in ("cars", "transport", "auto"):
                target_ch = _resolve_channel_id(channels, "автобазар")
                cat_label = "Автобазар"
                color = 0x3B82F6
            elif cat in ("houses", "businesses", "estate", "biz"):
                target_ch = _resolve_channel_id(channels, "дома-и-бизнесы", "недвижимость", "бизнес")
                cat_label = "Дома и Бизнесы"
                color = 0x10B981
            else:
                target_ch = _resolve_channel_id(channels, "аксессуары-и-сеты", "центральный-рынок")
                cat_label = "Аксессуары / ЦР"
                color = 0xE62E4D

            srv_id = str(listing.get("server_id") or "vc")
            srv_name = SERVER_NAMES.get(srv_id, f"[{srv_id}]")
            deal_label = "🟢 ПРОДАЖА" if listing.get("deal_type", "sell") == "sell" else "🔵 СКУПКА"
            price_str = _fmt_price(listing.get("price_sa", 0), listing.get("currency", "SA$"))

            seller_nick = str(listing.get("seller_nick") or "Игрок")
            seller_tg = str(listing.get("seller_tg") or "").strip()
            seller_tg_id = str(listing.get("seller_tg_id") or "")
            ds_handle = db.get_user_discord(seller_tg_id) if seller_tg_id else ""

            badges = []
            if seller_verified:
                badges.append("✅ Проверенный")
            if seller_deals >= 100:
                badges.append("🏆 100+ сделок")
            if seller_vip_tier == "vip_plus":
                badges.append("💎 VIP Plus")
                color = 0xF59E0B
            elif seller_vip_tier == "vip_pro":
                badges.append("🔥 VIP Pro")
            elif seller_vip_tier == "vip":
                badges.append("⭐ VIP")
            badge_str = f" ({' · '.join(badges)})" if badges else ""

            contact_lines = []
            if seller_tg:
                tg_clean = seller_tg.lstrip("@")
                contact_lines.append(f"Telegram: [@{tg_clean}](https://t.me/{tg_clean})")
            if ds_handle:
                contact_lines.append(f"Discord: `{ds_handle}`")
            shop_url = f"{SITE_URL}/?shop={urllib.parse.quote(seller_nick)}"
            contact_lines.append(f"[Лавка продавца на сайте]({shop_url})")

            desc = (listing.get("description") or "").strip()[:320]
            embed = {
                "title": f"{deal_label} · {listing.get('title', 'Лот')[:120]}",
                "url": shop_url,
                "description": desc or "Подробности уточняйте у продавца по контактам ниже.",
                "color": color,
                "fields": [
                    {"name": "💰 Цена", "value": f"**{price_str}**", "inline": True},
                    {"name": "🌴 Сервер", "value": srv_name, "inline": True},
                    {"name": "📦 Раздел", "value": cat_label, "inline": True},
                    {"name": "👤 Продавец", "value": f"**{seller_nick}**{badge_str}", "inline": False},
                    {"name": "📞 Связь с продавцом", "value": "\n".join(contact_lines), "inline": False},
                ],
                "footer": {"text": "Arizona RP Market · Только бот · Пишите продавцу напрямую"},
            }
            img = str(listing.get("image") or "").strip()
            if img.startswith("http://") or img.startswith("https://"):
                embed["image"] = {"url": img}
            elif img.startswith("/"):
                embed["image"] = {"url": f"{SITE_URL}{img}"}

            payload = {
                "embeds": [embed],
                "components": [
                    {
                        "type": 1,
                        "components": [
                            {
                                "type": 2,
                                "style": 5,
                                "label": "Открыть на сайте",
                                "url": shop_url,
                            }
                        ],
                    }
                ],
            }

            if target_ch:
                _discord_req("POST", f"/channels/{target_ch}/messages", payload)

            # VIP listings also go into dedicated #💎-vip-лоты (never touching #vip-чат!)
            if seller_vip_tier in ("vip", "vip_pro", "vip_plus"):
                vip_ch = _resolve_channel_id(channels, "vip-лоты")
                if vip_ch:
                    _discord_req("POST", f"/channels/{vip_ch}/messages", payload)
        except Exception:
            pass

    threading.Thread(target=_worker, daemon=True).start()
    return True


def publish_auction_to_discord(auction: dict):
    """Posts a new auction announcement to the trade channel & VIP-lots channel."""
    cfg = get_discord_config()
    if not cfg["configured"]:
        return False

    def _worker():
        try:
            guild_id = cfg["guildId"]
            channels = _get_guild_channels(guild_id)
            if not channels:
                return
            target_ch = _resolve_channel_id(channels, "аукционы", "центральный-рынок")
            srv_id = str(auction.get("server_id") or "vc")
            srv_name = SERVER_NAMES.get(srv_id, f"[{srv_id}]")
            start_p = _fmt_price(auction.get("start_price", 0), "SA$")
            buyout_p = _fmt_price(auction.get("buyout_price", 0), "SA$") if int(auction.get("buyout_price") or 0) > 0 else "Нет"
            seller_nick = str(auction.get("seller_nick") or "Игрок")
            seller_tg = str(auction.get("seller_tg") or "").strip()
            contact = f"TG: [@{seller_tg.lstrip('@')}](https://t.me/{seller_tg.lstrip('@')})" if seller_tg else f"Ник: `{seller_nick}`"
            embed = {
                "title": f"🔨 АУКЦИОН · {auction.get('title', 'Лот')[:110]}",
                "url": SITE_URL,
                "description": (auction.get("description") or "Ставки принимаются на сайте Arizona RP Market.")[:300],
                "color": 0xF59E0B,
                "fields": [
                    {"name": "🏷️ Старт", "value": f"**{start_p}**", "inline": True},
                    {"name": "⚡ Блиц-выкуп", "value": f"**{buyout_p}**", "inline": True},
                    {"name": "🌴 Сервер", "value": srv_name, "inline": True},
                    {"name": "👤 Продавец", "value": f"**{seller_nick}** · {contact}", "inline": False},
                ],
                "footer": {"text": "Arizona RP Market · Раздел Аукционы"},
            }
            img = str(auction.get("image") or "").strip()
            if img.startswith("http"):
                embed["image"] = {"url": img}
            elif img.startswith("/"):
                embed["image"] = {"url": f"{SITE_URL}{img}"}
            payload = {
                "embeds": [embed],
                "components": [
                    {
                        "type": 1,
                        "components": [
                            {"type": 2, "style": 5, "label": "Сделать ставку на сайте", "url": SITE_URL}
                        ],
                    }
                ],
            }
            if target_ch:
                _discord_req("POST", f"/channels/{target_ch}/messages", payload)
            vip_ch = _resolve_channel_id(channels, "vip-лоты")
            if vip_ch:
                _discord_req("POST", f"/channels/{vip_ch}/messages", payload)
        except Exception:
            pass

    threading.Thread(target=_worker, daemon=True).start()
    return True


# ==================== DISCORD SERVER BOOTSTRAP (ROLES, CHANNELS, PANELS) ====================

def bootstrap_discord_server() -> dict:
    """
    Idempotently configures Arizona RP Market Discord server:
    - Creates Elite 100+ deals role + Support hierarchy roles
    - Locks trade channels (ЦР, АБ, Недвижимость) to bot-only write
    - Adds #💎-vip-лоты inside VIP-ЗОНА (does NOT touch #vip-чат)
    - Creates Secret 100+ Deals category & channels
    - Creates Support Staff category (closed chats + promotion system)
    - Creates public #🎫-поддержка ticket panel & active tickets category
    - Creates #🎭-верификация-и-сервер interactive panel
    """
    cfg = get_discord_config()
    if not cfg["configured"]:
        return {"ok": False, "error": "DISCORD_BOT_TOKEN not set"}

    guild_id = cfg["guildId"]
    bot_id = _get_bot_user_id()
    log = []

    roles = _get_guild_roles(guild_id)
    everyone_id = guild_id  # @everyone role ID equals guild_id

    def ensure_role(name: str, color: int, hoist: bool = True, keyword: str = ""):
        nonlocal roles
        kw = keyword or name.split(" ", 1)[-1]
        existing = _find_role_by_keyword(roles, kw)
        if existing:
            return existing
        ok, st, data = _discord_req(
            "POST",
            f"/guilds/{guild_id}/roles",
            {"name": name, "color": color, "hoist": hoist, "mentionable": True},
        )
        if ok and isinstance(data, dict) and data.get("id"):
            roles.append(data)
            log.append(f"Created role: {name}")
            return str(data["id"])
        log.append(f"Failed role {name}: {st} {data}")
        return None

    # 1. Ensure roles
    admin_rid = _find_role_by_keyword(roles, "администратор")
    mod_rid = _find_role_by_keyword(roles, "модератор")
    player_rid = _find_role_by_keyword(roles, "игрок arizona")
    vip_rid = _find_role_by_keyword(roles, "⭐ vip")
    vip_pro_rid = _find_role_by_keyword(roles, "vip pro")
    vip_plus_rid = _find_role_by_keyword(roles, "vip plus")

    elite_rid = ensure_role("🏆 Элитный продавец (100+)", 0xF59E0B, hoist=True, keyword="элитный продавец")
    curator_rid = ensure_role("👑 Куратор поддержки", 0xA855F7, hoist=True, keyword="куратор поддержки")
    senior_rid = ensure_role("🎧 Старший саппорт", 0x06B6D4, hoist=True, keyword="старший саппорт")
    support_rid = ensure_role("💬 Саппорт", 0x3B82F6, hoist=True, keyword="💬 саппорт")
    trainee_rid = ensure_role("🔰 Стажёр поддержки", 0x22C55E, hoist=True, keyword="стажёр поддержки")

    # Activity progression roles (Item 10)
    ensure_role("💎 Магнат Vice City", 0xEAB308, hoist=False, keyword="магнат vice city")
    ensure_role("💼 Перекуп", 0x38BDF8, hoist=False, keyword="перекуп")
    ensure_role("🌱 Новичок ЦР", 0x86EFAC, hoist=False, keyword="новичок цр")

    staff_rids = [r for r in (admin_rid, mod_rid, curator_rid, senior_rid, support_rid, trainee_rid) if r]
    vip_rids = [r for r in (vip_rid, vip_pro_rid, vip_plus_rid) if r]

    channels = _get_guild_channels(guild_id)

    def find_cat(*keywords):
        for ch in channels:
            if ch.get("type") == 4 and any(k.lower() in (ch.get("name") or "").lower() for k in keywords):
                return str(ch["id"])
        return None

    def ensure_cat(name: str, overwrites: list, *keywords):
        nonlocal channels
        cid = find_cat(*(keywords or (name,)))
        if cid:
            return cid
        ok, st, data = _discord_req(
            "POST",
            f"/guilds/{guild_id}/channels",
            {"name": name, "type": 4, "permission_overwrites": overwrites},
        )
        if ok and isinstance(data, dict) and data.get("id"):
            channels.append(data)
            log.append(f"Created category: {name}")
            return str(data["id"])
        log.append(f"Failed cat {name}: {st} {data}")
        return None

    def ensure_text_ch(name: str, parent_id: str | None, overwrites: list, topic: str = "", *keywords):
        nonlocal channels
        cid = _resolve_channel_id(channels, *(keywords or (name,)))
        if cid:
            return cid, False
        payload = {
            "name": name,
            "type": 0,
            "topic": topic,
            "permission_overwrites": overwrites,
        }
        if parent_id:
            payload["parent_id"] = parent_id
        ok, st, data = _discord_req("POST", f"/guilds/{guild_id}/channels", payload)
        if ok and isinstance(data, dict) and data.get("id"):
            channels.append(data)
            log.append(f"Created channel: #{name}")
            return str(data["id"]), True
        log.append(f"Failed channel {name}: {st} {data}")
        return None, False

    def bot_ow():
        if not bot_id:
            return []
        return [{
            "id": bot_id,
            "type": 1,
            "allow": str(PERM_VIEW_CHANNEL | PERM_SEND_MESSAGES | PERM_EMBED_LINKS | PERM_ATTACH_FILES | PERM_READ_HISTORY | PERM_MANAGE_MESSAGES),
            "deny": "0",
        }]

    # 2. Lock trade channels (ЦР, АБ, Дома и бизнесы, Аукционы) so ONLY bot & admins can write (no threads!)
    bot_only_trade_ow = [
        {"id": everyone_id, "type": 0, "allow": "0", "deny": str(PERM_VIEW_CHANNEL | PERM_DENY_WRITE_ALL)},
    ] + bot_ow()
    if player_rid:
        bot_only_trade_ow.append({"id": player_rid, "type": 0, "allow": str(PERM_VIEW_CHANNEL | PERM_READ_HISTORY), "deny": str(PERM_DENY_WRITE_ALL)})
    if admin_rid:
        bot_only_trade_ow.append({"id": admin_rid, "type": 0, "allow": str(PERM_VIEW_CHANNEL | PERM_SEND_MESSAGES | PERM_READ_HISTORY), "deny": "0"})

    # Also lock #правила and #ссылки cleanly (no "Create Thread" button for @everyone!)
    info_readonly_ow = [
        {"id": everyone_id, "type": 0, "allow": str(PERM_VIEW_CHANNEL | PERM_READ_HISTORY), "deny": str(PERM_DENY_WRITE_ALL)},
    ] + bot_ow()
    if admin_rid:
        info_readonly_ow.append({"id": admin_rid, "type": 0, "allow": str(PERM_VIEW_CHANNEL | PERM_SEND_MESSAGES | PERM_READ_HISTORY), "deny": "0"})
    for info_kw in ("правила", "сайт-и-бот", "ссылки", "верификация-и-сервер", "акции-и-x4", "создать-комнату", "розыгрыши"):
        ich = _resolve_channel_id(channels, info_kw)
        if ich:
            _discord_req("PATCH", f"/channels/{ich}", {"permission_overwrites": info_readonly_ow})
            log.append(f"Locked info/panel channel ({info_kw}) without threads")

    # Ensure #👋-добро-пожаловать welcome channel exists in 📌 ИНФОРМАЦИЯ
    info_cat_early = find_cat("информация")
    welcome_ch, created_wch = ensure_text_ch(
        "👋-добро-пожаловать",
        info_cat_early,
        info_readonly_ow,
        "Приветствие новых игроков Arizona RP Market! Автовыдача роли и выбор сервера.",
        "добро-пожаловать",
    )
    if welcome_ch and created_wch:
        _discord_req(
            "POST",
            f"/channels/{welcome_ch}/messages",
            {
                "embeds": [{
                    "title": "🌴 Добро пожаловать на сервер Arizona RP Market!",
                    "description": (
                        "Рады видеть тебя в официальном Discord-сообществе торговой площадки **Arizona RP (33 сервера + Vice City)**!\n\n"
                        "✅ Роль **🌴 Игрок Arizona RP** выдаётся тебе **автоматически** при входе!\n"
                        "🎭 Выбери свой сервер и забери ранг активности в канале **#🎭-верификация-и-сервер**\n"
                        "🛒 Следи за свежими лотами в `#центральный-рынок`, `#автобазар`, `#дома-и-бизнесы` и `#аукционы`\n"
                        "🎫 Нужна помощь? Открой приватный тикет в `#поддержка`!"
                    ),
                    "color": 0xE62E4D,
                }],
                "components": [{
                    "type": 1,
                    "components": [
                        {"type": 2, "style": 3, "label": "✅ Получить роль прямо сейчас", "custom_id": "verify_player"},
                        {"type": 2, "style": 5, "label": "🌐 Открыть сайт", "url": SITE_URL},
                    ],
                }],
            },
        )

    for kw in ("аксессуары-и-сеты", "центральный-рынок", "автобазар", "дома-и-бизнесы", "аукционы"):
        ch_id = _resolve_channel_id(channels, kw)
        if ch_id:
            _discord_req(
                "PATCH",
                f"/channels/{ch_id}",
                {
                    "permission_overwrites": bot_only_trade_ow,
                    "topic": "Автоматическая лента лотов с сайта Arizona RP Market. Пишет только бот — связь с продавцом указана в карточке.",
                },
            )
            log.append(f"Locked trade channel ({kw}) to bot-only")

    # 3. Add #💎-vip-лоты inside VIP-ЗОНА (do NOT touch #vip-чат!)
    vip_cat_id = find_cat("vip-зона", "vip")
    vip_lots_ow = [
        {"id": everyone_id, "type": 0, "allow": "0", "deny": str(PERM_VIEW_CHANNEL | PERM_SEND_MESSAGES)},
    ] + bot_ow()
    for vr in vip_rids:
        vip_lots_ow.append({"id": vr, "type": 0, "allow": str(PERM_VIEW_CHANNEL | PERM_READ_HISTORY), "deny": str(PERM_SEND_MESSAGES)})
    if admin_rid:
        vip_lots_ow.append({"id": admin_rid, "type": 0, "allow": str(PERM_VIEW_CHANNEL | PERM_SEND_MESSAGES), "deny": "0"})
    vip_lots_ch, created_viplots = ensure_text_ch(
        "💎-vip-лоты",
        vip_cat_id,
        vip_lots_ow,
        "Приоритетные VIP-лоты и аукционы с сайта Arizona RP Market (пишет только бот).",
        "vip-лоты",
    )
    if vip_lots_ch and created_viplots:
        _discord_req(
            "POST",
            f"/channels/{vip_lots_ch}/messages",
            {
                "embeds": [{
                    "title": "💎 VIP-Лоты Arizona RP Market",
                    "description": "Сюда бот автоматически публикует все объявления от владельцев **⭐ VIP**, **🔥 VIP Pro** и **💎 VIP Plus**, а также горячие аукционы.\n\nСвязь с продавцом указана прямо в каждой карточке.",
                    "color": 0xF59E0B,
                }]
            },
        )

    # 4. Secret 100+ Deals Category & Channels
    elite_ow = [
        {"id": everyone_id, "type": 0, "allow": "0", "deny": str(PERM_VIEW_CHANNEL)},
    ] + bot_ow()
    if elite_rid:
        elite_ow.append({"id": elite_rid, "type": 0, "allow": str(PERM_VIEW_CHANNEL | PERM_SEND_MESSAGES | PERM_READ_HISTORY | PERM_ATTACH_FILES | PERM_EMBED_LINKS), "deny": "0"})
    if admin_rid:
        elite_ow.append({"id": admin_rid, "type": 0, "allow": str(PERM_VIEW_CHANNEL | PERM_SEND_MESSAGES | PERM_READ_HISTORY), "deny": "0"})

    elite_cat = ensure_cat("🏆 ЗАКРЫТЫЙ КЛУБ (100+ СДЕЛОК)", elite_ow, "закрытый клуб", "100+")
    sec_chat, created_sec = ensure_text_ch(
        "👑-секретный-чат-топов",
        elite_cat,
        elite_ow,
        "Закрытый чат элитных продавцов Arizona RP Market (100+ выполненных сделок).",
        "секретный-чат",
    )
    ensure_text_ch(
        "📈-инсайды-и-сделки-100",
        elite_cat,
        elite_ow,
        "Крупные сделки, перепродажи Vice City и инсайды только для топов 100+.",
        "инсайды-и-сделки",
    )
    if sec_chat and created_sec:
        _discord_req(
            "POST",
            f"/channels/{sec_chat}/messages",
            {
                "embeds": [{
                    "title": "🏆 Добро пожаловать в Закрытый Клуб (100+ сделок)!",
                    "description": "Сюда попадают только продавцы с **100+ выполненными сделками** на Arizona RP Market.\n\nЗдесь обсуждают крупные оптовые закупки, редкие лимитки и перепродажи на Vice City без лишних глаз.",
                    "color": 0xF59E0B,
                }]
            },
        )

    # 5. Closed Support Staff Category + Promotion System
    staff_ow = [
        {"id": everyone_id, "type": 0, "allow": "0", "deny": str(PERM_VIEW_CHANNEL)},
    ] + bot_ow()
    for sr in staff_rids:
        staff_ow.append({"id": sr, "type": 0, "allow": str(PERM_VIEW_CHANNEL | PERM_SEND_MESSAGES | PERM_READ_HISTORY | PERM_ATTACH_FILES), "deny": "0"})

    staff_readonly_ow = [
        {"id": everyone_id, "type": 0, "allow": "0", "deny": str(PERM_VIEW_CHANNEL)},
    ] + bot_ow()
    for sr in staff_rids:
        can_write = sr in (admin_rid, curator_rid)
        staff_readonly_ow.append({
            "id": sr,
            "type": 0,
            "allow": str(PERM_VIEW_CHANNEL | PERM_READ_HISTORY | (PERM_SEND_MESSAGES if can_write else 0)),
            "deny": "0" if can_write else str(PERM_SEND_MESSAGES),
        })

    staff_cat = ensure_cat("🎧 ПОДДЕРЖКА (STAFF)", staff_ow, "поддержка (staff)")
    rules_ch, created_srules = ensure_text_ch(
        "📋-регламент-и-повышения",
        staff_cat,
        staff_readonly_ow,
        "Регламент работы поддержки и автоматическая система повышений.",
        "регламент-и-повышения",
    )
    ensure_text_ch(
        "💬-чат-поддержки",
        staff_cat,
        staff_ow,
        "Закрытый рабочий чат команды поддержки Arizona RP Market.",
        "чат-поддержки",
    )
    ensure_text_ch(
        "📈-отчёты-и-логи-тикетов",
        staff_cat,
        staff_readonly_ow,
        "Автоматические логи закрытых тикетов, начисление баллов и повышения саппортов.",
        "отчёты-и-логи",
    )

    if rules_ch and created_srules:
        _discord_req(
            "POST",
            f"/channels/{rules_ch}/messages",
            {
                "embeds": [{
                    "title": "🎧 Регламент и Система Повышения Поддержки",
                    "description": (
                        "Команда поддержки помогает игрокам с сайтом, привязкой Telegram/Discord, оплатой VIP и проверкой лотов.\n\n"
                        "**📈 Карьерная лестница (авто-повышение по тикетам):**\n"
                        "• **🔰 Стажёр поддержки** — стартовая роль (0–14 закрытых тикетов)\n"
                        "• **💬 Саппорт** — выдаётся автоматически при **15+ закрытых тикетах** (+150 баллов)\n"
                        "• **🎧 Старший саппорт** — выдаётся автоматически при **50+ закрытых тикетах** (+500 баллов)\n"
                        "• **👑 Куратор поддержки** — выдаётся автоматически при **120+ закрытых тикетах** (или по решению Владельца)\n\n"
                        "**⚙️ Как работать с тикетами:**\n"
                        "1. Когда игрок открывает тикет в `📂 АКТИВНЫЕ ТИКЕТЫ`, нажми **«✋ Взять в работу»**.\n"
                        "2. Вежливо и чётко реши вопрос (время ответа — до 10 минут).\n"
                        "3. После решения нажми **«🔒 Закрыть тикет»** — бот автоматически начислит тебе **+1 тикет и +10 баллов**, запишет отчёт в `#📈-отчёты-и-логи-тикетов` и повысит роль при достижении порога!"
                    ),
                    "color": 0x3B82F6,
                }]
            },
        )

    # 6. Public #поддержка (reuse existing channel if present!) + Private Active Tickets Category
    comm_cat = find_cat("сообщество")
    support_pub_ow = [
        {"id": everyone_id, "type": 0, "allow": str(PERM_VIEW_CHANNEL | PERM_READ_HISTORY), "deny": str(PERM_DENY_WRITE_ALL)},
    ] + bot_ow()
    if admin_rid:
        support_pub_ow.append({"id": admin_rid, "type": 0, "allow": str(PERM_VIEW_CHANNEL | PERM_SEND_MESSAGES), "deny": "0"})

    ticket_panel_ch = _resolve_channel_id(channels, "поддержка")
    created_tpanel = False
    if ticket_panel_ch:
        _discord_req("PATCH", f"/channels/{ticket_panel_ch}", {
            "permission_overwrites": support_pub_ow,
            "topic": "Нажмите кнопку ниже, чтобы открыть приватный тикет в службу поддержки Arizona RP Market.",
        })
        # Check if bot already posted the ticket panel
        ok_m, _, msgs = _discord_req("GET", f"/channels/{ticket_panel_ch}/messages?limit=10")
        has_panel = ok_m and isinstance(msgs, list) and any(
            (m.get("author") or {}).get("id") == bot_id and m.get("components")
            for m in msgs
        )
        created_tpanel = not has_panel
    else:
        ticket_panel_ch, created_tpanel = ensure_text_ch(
            "🎫-поддержка",
            comm_cat,
            support_pub_ow,
            "Нажмите кнопку ниже, чтобы открыть приватный тикет в службу поддержки Arizona RP Market.",
            "🎫-поддержка",
        )
    ensure_cat("📂 АКТИВНЫЕ ТИКЕТЫ", staff_ow, "активные тикеты")

    if ticket_panel_ch and created_tpanel:
        _discord_req(
            "POST",
            f"/channels/{ticket_panel_ch}/messages",
            {
                "embeds": [{
                    "title": "🎫 Служба поддержки Arizona RP Market",
                    "description": (
                        "Нужна помощь с сайтом, оплатой VIP, привязкой Telegram/Discord или возник вопрос по сделке?\n\n"
                        "Нажмите кнопку **«🎫 Открыть тикет поддержки»** ниже — бот мгновенно создаст приватный канал, видимый только вам и команде поддержки."
                    ),
                    "color": 0xE62E4D,
                    "footer": {"text": "Среднее время ответа поддержки: 5–10 минут"},
                }],
                "components": [{
                    "type": 1,
                    "components": [{
                        "type": 2,
                        "style": 1,
                        "label": "🎫 Открыть тикет поддержки",
                        "custom_id": "open_support_ticket",
                    }],
                }],
            },
        )

    # 7. Verification & Server Selection Panel inside 📌 ИНФОРМАЦИЯ
    info_cat = find_cat("информация")
    verify_ch, created_vpanel = ensure_text_ch(
        "🎭-верификация-и-сервер",
        info_cat,
        support_pub_ow,
        "Подтвердите аккаунт для получения роли Игрок Arizona RP и выберите свой сервер.",
        "верификация-и-сервер",
    )
    if verify_ch and created_vpanel:
        srv_opts_1 = [
            {"label": SERVER_NAMES[k], "value": k}
            for k in ("01", "02", "03", "04", "05", "06", "07", "08", "09", "10", "11", "12", "13", "14", "15", "16", "17")
        ]
        srv_opts_2 = [
            {"label": SERVER_NAMES[k], "value": k}
            for k in ("18", "19", "20", "21", "22", "23", "24", "25", "26", "27", "28", "29", "30", "31", "32", "33", "vc")
        ]
        _discord_req(
            "POST",
            f"/channels/{verify_ch}/messages",
            {
                "embeds": [{
                    "title": "🎭 Верификация и выбор сервера Arizona RP",
                    "description": (
                        "1️⃣ Нажми **«✅ Получить роль Игрок Arizona RP»**, чтобы открыть доступ ко всем разделам сервера.\n"
                        "2️⃣ Выбери свой основной сервер из меню ниже — бот выдаст тебе роль сервера!"
                    ),
                    "color": 0x22C55E,
                }],
                "components": [
                    {
                        "type": 1,
                        "components": [
                            {
                                "type": 2,
                                "style": 3,
                                "label": "✅ Получить роль Игрок Arizona RP",
                                "custom_id": "verify_player",
                            },
                            {
                                "type": 2,
                                "style": 1,
                                "label": "📈 Отметиться / Ранг активности",
                                "custom_id": "activity_checkin",
                            },
                        ],
                    },
                    {
                        "type": 1,
                        "components": [{
                            "type": 3,
                            "custom_id": "select_server_1",
                            "placeholder": "🌴 Выбрать сервер (01 Phoenix — 17 Show-Low)",
                            "options": srv_opts_1,
                        }],
                    },
                    {
                        "type": 1,
                        "components": [{
                            "type": 3,
                            "custom_id": "select_server_2",
                            "placeholder": "🌴 Выбрать сервер (18 Casa-Grande — 33 Home + VC)",
                            "options": srv_opts_2,
                        }],
                    },
                ],
            },
        )

    # 8. Private Voice Rooms panel inside 🔊 ГОЛОСОВЫЕ (Item 9)
    voice_cat = find_cat("голосовые", "voice")
    voice_panel_ch, created_vroom = ensure_text_ch(
        "🎙️-создать-комнату",
        voice_cat,
        support_pub_ow,
        "Создайте приватную голосовую комнату для сделки или фамы в 1 клик.",
        "создать-комнату",
    )
    if voice_panel_ch and created_vroom:
        _discord_req(
            "POST",
            f"/channels/{voice_panel_ch}/messages",
            {
                "embeds": [{
                    "title": "🎙️ Приватные голосовые комнаты",
                    "description": (
                        "Нужен отдельный голосовой канал для обсуждения сделки, перегона на Vice City или общения с фамой?\n\n"
                        "• Нажми **«➕ Создать приватный войс»** — бот мгновенно создаст комнату с твоим ником и даст права управления.\n"
                        "• После завершения сделки нажми **«🗑️ Удалить мой войс»**."
                    ),
                    "color": 0x38BDF8,
                }],
                "components": [{
                    "type": 1,
                    "components": [
                        {"type": 2, "style": 3, "label": "➕ Создать приватный войс", "custom_id": "voice_create"},
                        {"type": 2, "style": 4, "label": "🗑️ Удалить мой войс", "custom_id": "voice_delete"},
                    ],
                }],
            },
        )

    # 9. X4 PayDay & Restarts Alerts channel inside 📌 ИНФОРМАЦИЯ (Item 11)
    x4_ch, created_x4 = ensure_text_ch(
        "🔔-акции-и-x4",
        info_cat,
        support_pub_ow,
        "Оповещения об акциях X4 PayDay, X4 Донат и ежедневных рестартах серверов Arizona RP.",
        "акции-и-x4",
    )
    if x4_ch and created_x4:
        _discord_req(
            "POST",
            f"/channels/{x4_ch}/messages",
            {
                "embeds": [{
                    "title": "🔔 Расписание акций X4 PayDay и рестартов Arizona RP",
                    "description": (
                        "Здесь бот публикует важные уведомления по серверам Arizona RP (01–33 + Vice City):\n\n"
                        "• **🌅 Ежедневный рестарт серверов:** каждый день в **05:00 по МСК** (длительность 3–10 минут)\n"
                        "• **🔥 X4 PayDay и X4 Пополнение:** стандартно по выходным (суббота–воскресенье) и в праздничные дни\n"
                        "• **🌴 Слёты и перепродажи Vice City:** следите за курсами и онлайном в разделе «Серверы» на сайте."
                    ),
                    "color": 0xF59E0B,
                    "footer": {"text": "Arizona RP Market · Мониторинг серверов"},
                }]
            },
        )

    # 10. Giveaways channel (#🎉-розыгрыши) inside СООБЩЕСТВО (Item 8)
    gw_ch, created_gw = ensure_text_ch(
        "🎉-розыгрыши",
        comm_cat,
        support_pub_ow,
        "Официальные розыгрыши VIP, AM-баланса и призов от Arizona RP Market.",
        "розыгрыши",
    )
    if gw_ch and created_gw:
        _discord_req(
            "POST",
            f"/channels/{gw_ch}/messages",
            {
                "embeds": [{
                    "title": "🎉 Розыгрыши Arizona RP Market",
                    "description": "Здесь администрация запускает розыгрыши **VIP Plus**, **AM-баланса** и игровых призов!\nНажимайте кнопку **«🎉 Участвовать»** под активным розыгрышем.",
                    "color": 0xEC4899,
                }]
            },
        )

    # 11. Reputation Check button inside existing #анти-скам (Item 9)
    antiscam_ch = _resolve_channel_id(channels, "анти-скам")
    if antiscam_ch:
        ok_am, _, amsgs = _discord_req("GET", f"/channels/{antiscam_ch}/messages?limit=10")
        has_rep_btn = ok_am and isinstance(amsgs, list) and any(
            (m.get("author") or {}).get("id") == bot_id and m.get("components")
            for m in amsgs
        )
        if not has_rep_btn:
            _discord_req(
                "POST",
                f"/channels/{antiscam_ch}/messages",
                {
                    "embeds": [{
                        "title": "🔍 Проверка репутации и Анти-Скам база",
                        "description": (
                            "Перед сделкой нажмите кнопку ниже и введите **RP-ник** или **@Telegram** игрока — "
                            "бот проверит его по базе сайта Arizona RP Market (сделки, статус `✅`, VIP и жалобы на скам)."
                        ),
                        "color": 0xE62E4D,
                    }],
                    "components": [{
                        "type": 1,
                        "components": [{
                            "type": 2,
                            "style": 1,
                            "label": "🔍 Проверить игрока по базе",
                            "custom_id": "antiscam_check_btn",
                        }],
                    }],
                },
            )
            log.append("Posted reputation check panel in #анти-скам")

    # 12. Native Discord AutoMod Rules: Anti-Phishing / Anti-Invites + Mention Spam (Item 10)
    try:
        ok_rules, _, existing_rules = _discord_req("GET", f"/guilds/{guild_id}/auto-moderation/rules")
        rule_names = {(r.get("name") or "").lower() for r in (existing_rules if ok_rules and isinstance(existing_rules, list) else [])}
        log_ch_id = _resolve_channel_id(channels, "логи-сервера")
        exempt_roles = [r for r in (admin_rid, mod_rid, curator_rid) if r]
        actions_base = [{"type": 1, "metadata": {"custom_message": "🛡️ Сообщение заблокировано системой анти-скам и авто-модерации Arizona RP Market."}}]
        if log_ch_id:
            actions_base.append({"type": 2, "metadata": {"channel_id": log_ch_id}})

        if "arizona anti-phishing & invites" not in rule_names:
            ok_r1, _, _ = _discord_req(
                "POST",
                f"/guilds/{guild_id}/auto-moderation/rules",
                {
                    "name": "Arizona Anti-Phishing & Invites",
                    "event_type": 1,
                    "trigger_type": 1,
                    "trigger_metadata": {
                        "keyword_filter": [
                            "discord.gg/*",
                            "discord.com/invite/*",
                            "t.me/+*",
                            "free nitro",
                            "steamcomm*",
                            "steamcommunity*",
                            "airdrop*",
                            "раздача нитро",
                        ],
                        "allow_list": ["discord.gg/H644ffP2Dt"],
                    },
                    "actions": actions_base,
                    "enabled": True,
                    "exempt_roles": exempt_roles,
                },
            )
            if ok_r1:
                log.append("Created Discord AutoMod: Anti-Phishing & Invites")

        if "arizona anti-mention spam" not in rule_names:
            ok_r2, _, _ = _discord_req(
                "POST",
                f"/guilds/{guild_id}/auto-moderation/rules",
                {
                    "name": "Arizona Anti-Mention Spam",
                    "event_type": 1,
                    "trigger_type": 5,
                    "trigger_metadata": {"mention_total_limit": 5},
                    "actions": actions_base,
                    "enabled": True,
                    "exempt_roles": exempt_roles,
                },
            )
            if ok_r2:
                log.append("Created Discord AutoMod: Anti-Mention Spam")
    except Exception:
        pass

    return {"ok": True, "actions": log}


def start_discord_giveaway(prize: str, winners_count: int = 1) -> tuple[bool, str]:
    """Posts a live Giveaway with Join / Finish buttons into #🎉-розыгрыши."""
    cfg = get_discord_config()
    if not cfg["configured"]:
        return False, "DISCORD_BOT_TOKEN не настроен"
    guild_id = cfg["guildId"]
    channels = _get_guild_channels(guild_id)
    ch_id = _resolve_channel_id(channels, "розыгрыши")
    if not ch_id:
        return False, "Канал #🎉-розыгрыши не найден"
    gw = db.create_discord_giveaway(ch_id, "", prize, winners_count)
    gid = gw["id"]
    ok, st, msg_obj = _discord_req(
        "POST",
        f"/channels/{ch_id}/messages",
        {
            "embeds": [{
                "title": f"🎉 РОЗЫГРЫШ · {prize}",
                "description": (
                    f"🏆 **Приз:** {prize}\n"
                    f"👥 **Победителей:** {winners_count}\n\n"
                    f"Нажми кнопку **«🎉 Участвовать»** ниже — бот запишет тебя в список участников!"
                ),
                "color": 0xEC4899,
                "footer": {"text": f"ID розыгрыша: {gid} · Arizona RP Market"},
            }],
            "components": [{
                "type": 1,
                "components": [
                    {"type": 2, "style": 3, "label": "🎉 Участвовать", "custom_id": f"gw_join:{gid}"},
                    {"type": 2, "style": 2, "label": "🏆 Выбрать победителя (Админ)", "custom_id": f"gw_finish:{gid}"},
                ],
            }],
        },
    )
    if ok:
        return True, f"Розыгрыш «{prize}» опубликован в #🎉-розыгрыши (ID: {gid})!"
    return False, f"Ошибка Discord API ({st})"


def announce_x4_to_discord(title: str = "", message: str = "") -> tuple[bool, str]:
    """Posts an X4 PayDay / Restart alert into #🔔-акции-и-x4."""
    cfg = get_discord_config()
    if not cfg["configured"]:
        return False, "DISCORD_BOT_TOKEN not configured"
    guild_id = cfg["guildId"]
    channels = _get_guild_channels(guild_id)
    ch_id = _resolve_channel_id(channels, "акции-и-x4")
    if not ch_id:
        return False, "Канал #🔔-акции-и-x4 не найден (сначала запустите bootstrap)"
    ok, st, _ = _discord_req(
        "POST",
        f"/channels/{ch_id}/messages",
        {
            "embeds": [{
                "title": title or "🔥 Стартовала акция X4 PayDay и X4 Донат на Arizona RP!",
                "description": message or (
                    "На всех 33 серверах Arizona RP активен **X4 PayDay**!\n"
                    "Отличное время качать депозит, майнинг и закупаться на ЦР / Автобазаре.\n\n"
                    f"🌐 Актуальные цены и онлайн серверов: {SITE_URL}"
                ),
                "color": 0xF59E0B,
                "footer": {"text": "Arizona RP Market · Уведомление об акции"},
            }]
        },
    )
    return (True, "Оповещение отправлено в #🔔-акции-и-x4") if ok else (False, f"Ошибка Discord API ({st})")


def log_to_discord_admin(title: str, description: str, color: int = 0x3B82F6):
    """Fire-and-forget log entry into private #логи-сервера channel."""
    cfg = get_discord_config()
    if not cfg["configured"]:
        return

    def _w():
        try:
            channels = _get_guild_channels(cfg["guildId"])
            ch_id = _resolve_channel_id(channels, "логи-сервера")
            if ch_id:
                _discord_req(
                    "POST",
                    f"/channels/{ch_id}/messages",
                    {"embeds": [{"title": title, "description": description, "color": color}]},
                )
        except Exception:
            pass

    threading.Thread(target=_w, daemon=True).start()


def _sync_new_members_autorole():
    """
    Polls guild members via REST API (Server Members Intent enabled):
    - Automatically grants '🌴 Игрок Arizona RP' + '🌱 Новичок ЦР' to every human member who doesn't have it yet
    - Sends a welcome card with server-selection & site buttons into #👋-добро-пожаловать once per member
    """
    cfg = get_discord_config()
    if not cfg["configured"]:
        return
    guild_id = cfg["guildId"]
    ok, _, members = _discord_req("GET", f"/guilds/{guild_id}/members?limit=200")
    if not ok or not isinstance(members, list):
        return
    roles = _get_guild_roles(guild_id)
    player_rid = _find_role_by_keyword(roles, "игрок arizona")
    novice_rid = _find_role_by_keyword(roles, "новичок цр")
    if not player_rid:
        return
    channels = _get_guild_channels(guild_id)
    welcome_ch = _resolve_channel_id(channels, "добро-пожаловать", "общий-чат")
    verify_ch = _resolve_channel_id(channels, "верификация-и-сервер")

    for m in members:
        u = m.get("user") or {}
        if u.get("bot"):
            continue
        uid = str(u.get("id") or "")
        if not uid:
            continue
        m_roles = [str(r) for r in (m.get("roles") or [])]
        if player_rid not in m_roles:
            _discord_req("PUT", f"/guilds/{guild_id}/members/{uid}/roles/{player_rid}")
            if novice_rid and novice_rid not in m_roles:
                _discord_req("PUT", f"/guilds/{guild_id}/members/{uid}/roles/{novice_rid}")
            if db.mark_discord_welcomed(uid) and welcome_ch:
                v_mention = f"<#{verify_ch}>" if verify_ch else "#🎭-верификация-и-сервер"
                _discord_req(
                    "POST",
                    f"/channels/{welcome_ch}/messages",
                    {
                        "content": f"👋 Добро пожаловать, <@{uid}>!",
                        "embeds": [{
                            "title": "🌴 Новый участник Arizona RP Market!",
                            "description": (
                                f"Привет, <@{uid}>! Тебе автоматически выдана роль **🌴 Игрок Arizona RP** и стартовый ранг **🌱 Новичок ЦР**.\n\n"
                                f"• Выбери свой сервер (01–33 или Vice City) в {v_mention}\n"
                                f"• Торгуй безопасно на сайте: {SITE_URL}"
                            ),
                            "color": 0x22C55E,
                        }],
                        "components": [{
                            "type": 1,
                            "components": [
                                {"type": 2, "style": 5, "label": "🌐 Открыть Arizona RP Market", "url": SITE_URL},
                            ],
                        }],
                    },
                )


def start_discord_automation_loop():
    """
    Runs automatically on server startup:
    1) Idempotently bootstraps all Discord roles, channels, permissions, and panels.
    2) Auto-grants '🌴 Игрок Arizona RP' + welcomes new members every 20 seconds (zero WebSocket needed!).
    3) Checks hourly for Saturday MSK X4 PayDay start (posts once per week, zero spam).
    """
    cfg = get_discord_config()
    if not cfg["configured"]:
        return

    def _runner():
        import datetime
        time.sleep(5)
        try:
            res = bootstrap_discord_server()
            actions = res.get("actions") or []
            print(f"[Discord Auto-Bootstrap] ok={res.get('ok')} actions={len(actions)}")
            if actions:
                log_to_discord_admin(
                    "⚙️ Авто-настройка Discord выполнена",
                    "\n".join(f"• {a}" for a in actions[:20]),
                    color=0x22C55E,
                )
        except Exception as exc:
            print(f"[Discord Auto-Bootstrap error] {exc}")

        tick = 0
        while True:
            try:
                _sync_new_members_autorole()
            except Exception:
                pass
            if tick % 180 == 0:
                try:
                    msk_now = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=3)))
                    if msk_now.weekday() == 5 and msk_now.hour >= 6:
                        week_key = f"{msk_now.year}-W{msk_now.isocalendar().week}"
                        if db.get_setting("last_x4_discord_week", "") != week_key:
                            ok, _ = announce_x4_to_discord()
                            if ok:
                                db.set_setting("last_x4_discord_week", week_key)
                except Exception:
                    pass
            tick += 1
            time.sleep(20)

    threading.Thread(target=_runner, daemon=True).start()


# ==================== DISCORD INTERACTIONS WEBHOOK ====================

def verify_discord_signature(raw_body: bytes, signature: str, timestamp: str) -> bool:
    pub_key = os.environ.get("DISCORD_PUBLIC_KEY", "").strip()
    if not pub_key or not signature or not timestamp:
        return False
    try:
        from nacl.signing import VerifyKey
        vk = VerifyKey(bytes.fromhex(pub_key))
        vk.verify(timestamp.encode("utf-8") + raw_body, bytes.fromhex(signature))
        return True
    except Exception:
        return False


def _eph(text: str) -> dict:
    return {"type": 4, "data": {"content": text, "flags": 64}}


def handle_discord_interaction(payload: dict) -> dict:
    """
    Instant-ACK Discord Interaction router:
    - PING (type 1) -> instant {"type": 1}
    - Modal open (antiscam_check_btn) -> instant Type 9 modal (<1ms)
    - ALL other buttons, select menus & modal submits -> instant Type 5 Deferred ACK (<5ms)
      + async background worker sending final answer via PATCH /webhooks/{app_id}/{token}/messages/@original
      (eliminates Discord's 3-second timeout on Supabase / REST API calls permanently!)
    """
    itype = payload.get("type")
    if itype == 1:
        return {"type": 1}

    data = payload.get("data") or {}
    cid = str(data.get("custom_id") or "")

    # Opening a modal MUST be synchronous (Type 9, zero network calls -> <1ms)
    if itype == 3 and cid == "antiscam_check_btn":
        return {
            "type": 9,
            "data": {
                "custom_id": "antiscam_check_modal",
                "title": "🔍 Проверка репутации игрока",
                "components": [{
                    "type": 1,
                    "components": [{
                        "type": 4,
                        "custom_id": "target_query",
                        "label": "RP-ник или @Telegram игрока",
                        "style": 1,
                        "min_length": 2,
                        "max_length": 48,
                        "placeholder": "Например: Connor_Vercetti или @Porter_88",
                        "required": True,
                    }],
                }],
            },
        }

    app_id = str(payload.get("application_id") or "")
    inter_token = str(payload.get("token") or "")
    is_public = (itype == 3) and (cid in ("ticket_claim", "ticket_close") or cid.startswith("gw_finish:"))

    if app_id and inter_token:
        def _async_followup():
            try:
                res = _process_discord_interaction_sync(payload)
                content = ((res or {}).get("data") or {}).get("content") or "✅ Готово!"
            except Exception as exc:
                content = f"⚠️ Произошла ошибка при обработке: `{str(exc)[:180]}`"
            _discord_req(
                "PATCH",
                f"/webhooks/{app_id}/{inter_token}/messages/@original",
                {"content": content},
            )

        threading.Thread(target=_async_followup, daemon=True).start()
        return {"type": 5} if is_public else {"type": 5, "data": {"flags": 64}}

    return _process_discord_interaction_sync(payload)


def _process_discord_interaction_sync(payload: dict) -> dict:
    itype = payload.get("type")
    # 1 = PING
    if itype == 1:
        return {"type": 1}

    # 3 = MESSAGE_COMPONENT (Button / Select Menu)
    if itype == 3:
        data = payload.get("data") or {}
        cid = str(data.get("custom_id") or "")
        guild_id = str(payload.get("guild_id") or get_discord_config()["guildId"])
        member = payload.get("member") or {}
        user = member.get("user") or {}
        user_id = str(user.get("id") or "")
        username = str(user.get("global_name") or user.get("username") or "user")
        member_roles = [str(r) for r in (member.get("roles") or [])]

        # 1) Verify Player Button
        if cid == "verify_player":
            roles = _get_guild_roles(guild_id)
            prid = _find_role_by_keyword(roles, "игрок arizona")
            if not prid:
                return _eph("Роль `🌴 Игрок Arizona RP` не найдена на сервере.")
            ok, st, _ = _discord_req("PUT", f"/guilds/{guild_id}/members/{user_id}/roles/{prid}")
            if ok or st == 204:
                return _eph("✅ Готово! Вам выдана роль **🌴 Игрок Arizona RP**.")
            return _eph(f"Не удалось выдать роль (код {st}). Обратитесь в поддержку.")

        # 1b) Activity Check-in & Rank Progression (Item 10 + VIP XP Multiplier)
        if cid == "activity_checkin":
            roles = _get_guild_roles(guild_id)
            vp_plus_rid = _find_role_by_keyword(roles, "vip plus")
            vp_pro_rid = _find_role_by_keyword(roles, "vip pro")
            xp_gain = 30 if (vp_plus_rid and vp_plus_rid in member_roles) else (22 if (vp_pro_rid and vp_pro_rid in member_roles) else 15)
            bonus_tag = " (💎 VIP Plus ×2)" if xp_gain == 30 else (" (🔥 VIP Pro ×1.5)" if xp_gain == 22 else "")
            res = db.add_discord_activity_xp(user_id, username, delta=xp_gain)
            rank_labels = {
                "novice": "🌱 Новичок ЦР",
                "reseller": "💼 Перекуп",
                "magnate": "💎 Магнат Vice City",
            }
            rank_rids = {
                "novice": _find_role_by_keyword(roles, "новичок цр"),
                "reseller": _find_role_by_keyword(roles, "перекуп"),
                "magnate": _find_role_by_keyword(roles, "магнат vice city"),
            }
            target_rid = rank_rids.get(res["rank"])
            if target_rid:
                for rk, rid in rank_rids.items():
                    if rk != res["rank"] and rid and rid in member_roles:
                        _discord_req("DELETE", f"/guilds/{guild_id}/members/{user_id}/roles/{rid}")
                _discord_req("PUT", f"/guilds/{guild_id}/members/{user_id}/roles/{target_rid}")
            next_hint = "Максимальный ранг достигнут! 👑" if res["rank"] == "magnate" else (
                f"До **💎 Магнат Vice City**: {200 - res['xp']} XP" if res["rank"] == "reseller" else f"До **💼 Перекуп**: {50 - res['xp']} XP"
            )
            return _eph(
                f"📈 **Активность засчитана (+{xp_gain} XP{bonus_tag})!**\n"
                f"• Всего опыта: **{res['xp']} XP**\n"
                f"• Текущая роль: **{rank_labels.get(res['rank'], res['rank'])}**\n"
                f"• {next_hint}"
            )

        # 1c) Private Voice Room Create / Delete (Item 9)
        if cid == "voice_create":
            existing = db.get_private_voice(user_id)
            if existing and existing.get("channel_id"):
                return _eph(f"У вас уже есть открытая комната: <#{existing['channel_id']}>. Сначала удалите её кнопкой «🗑️ Удалить мой войс».")
            channels = _get_guild_channels(guild_id)
            vcat = None
            for ch in channels:
                if ch.get("type") == 4 and ("голосовые" in (ch.get("name") or "").lower() or "voice" in (ch.get("name") or "").lower()):
                    vcat = str(ch["id"])
                    break
            clean_nick = re.sub(r"[^A-Za-zА-Яа-я0-9_-]", "", username)[:18] or "Игрок"
            v_payload = {
                "name": f"🔊 Комната {clean_nick}",
                "type": 2,
                "user_limit": 10,
                "permission_overwrites": [
                    {"id": user_id, "type": 1, "allow": str(PERM_VIEW_CHANNEL | (1 << 20) | (1 << 4) | (1 << 24)), "deny": "0"},
                ],
            }
            if vcat:
                v_payload["parent_id"] = vcat
            ok, st, new_vc = _discord_req("POST", f"/guilds/{guild_id}/channels", v_payload)
            if not ok or not isinstance(new_vc, dict) or not new_vc.get("id"):
                return _eph(f"Не удалось создать голосовой канал (код {st}).")
            db.set_private_voice(user_id, str(new_vc["id"]))
            return _eph(f"✅ Приватный войс создан: <#{new_vc['id']}>! Вы владелец комнаты.")

        if cid == "voice_delete":
            existing = db.get_private_voice(user_id)
            if not existing or not existing.get("channel_id"):
                return _eph("У вас нет активной приватной комнаты.")
            _discord_req("DELETE", f"/channels/{existing['channel_id']}")
            db.delete_private_voice(user_id)
            return _eph("🗑️ Ваша приватная голосовая комната удалена.")

        # 1d) Giveaway Join / Finish (Item 8 + VIP x2 Chance!)
        if cid.startswith("gw_join:"):
            gid = cid.split(":", 1)[1]
            roles = _get_guild_roles(guild_id)
            vp_plus = _find_role_by_keyword(roles, "vip plus")
            vp_pro = _find_role_by_keyword(roles, "vip pro")
            has_x2 = (vp_plus and vp_plus in member_roles) or (vp_pro and vp_pro in member_roles)
            ok_j, cnt, info = db.join_discord_giveaway(gid, user_id, username)
            if ok_j:
                if has_x2:
                    # Register bonus ticket for VIP Pro / VIP Plus (x2 win chance!)
                    db.join_discord_giveaway(gid, f"{user_id}_vip", f"{username} (VIP x2)")
                    return _eph(f"🎉 Вы участвуете в розыгрыше **{info}** с **×2 VIP-шансом**! Всего билетов: **{cnt + 1}**.")
                return _eph(f"🎉 Вы участвуете в розыгрыше **{info}**! Всего участников: **{cnt}**.")
            return _eph(f"⚠️ {info}")

        if cid.startswith("gw_finish:"):
            gid = cid.split(":", 1)[1]
            gw, winners = db.finish_discord_giveaway(gid)
            if not gw:
                return _eph("Розыгрыш не найден.")
            if not winners:
                return {"type": 4, "data": {"content": f"🎉 Розыгрыш **{gw['prize']}** завершён — участников не было."}}
            mentions = ", ".join(f"<@{str(w['user_discord_id']).replace('_vip', '')}>" for w in winners)
            log_to_discord_admin("🎉 Розыгрыш завершён", f"Приз: **{gw['prize']}**\nПобедитель(и): {mentions}", color=0xEC4899)
            return {
                "type": 4,
                "data": {
                    "content": f"🏆 **ИТОГИ РОЗЫГРЫША «{gw['prize']}»!**\n\nПоздравляем победителя(ей): {mentions} 🎉\nНапишите в `#поддержка` или админу, чтобы забрать приз!",
                },
            }

        # 1e) Reputation Check Modal trigger in #анти-скам (Item 9)
        if cid == "antiscam_check_btn":
            return {
                "type": 9,
                "data": {
                    "custom_id": "antiscam_check_modal",
                    "title": "🔍 Проверка репутации игрока",
                    "components": [{
                        "type": 1,
                        "components": [{
                            "type": 4,
                            "custom_id": "target_query",
                            "label": "RP-ник или @Telegram игрока",
                            "style": 1,
                            "min_length": 2,
                            "max_length": 48,
                            "placeholder": "Например: Connor_Vercetti или @durov",
                            "required": True,
                        }],
                    }],
                },
            }

        # 2) Server Selector Dropdown
        if cid in ("select_server_1", "select_server_2"):
            vals = data.get("values") or []
            if not vals:
                return _eph("Сервер не выбран.")
            srv_code = str(vals[0])
            srv_label = SERVER_NAMES.get(srv_code, f"[{srv_code}]")
            roles = _get_guild_roles(guild_id)
            target_rid = None
            old_srv_rids = []
            for r in roles:
                rname = r.get("name") or ""
                rid = str(r.get("id") or "")
                if rname == srv_label:
                    target_rid = rid
                elif re.match(r"^\[(\d\d|VC)\]\s", rname) and rid in member_roles:
                    old_srv_rids.append(rid)
            if not target_rid:
                ok, _, created = _discord_req(
                    "POST",
                    f"/guilds/{guild_id}/roles",
                    {"name": srv_label, "color": 0x64748B, "hoist": False, "mentionable": False},
                )
                if ok and isinstance(created, dict) and created.get("id"):
                    target_rid = str(created["id"])
            if not target_rid:
                return _eph("Не удалось создать роль сервера.")
            for old_id in old_srv_rids:
                if old_id != target_rid:
                    _discord_req("DELETE", f"/guilds/{guild_id}/members/{user_id}/roles/{old_id}")
            _discord_req("PUT", f"/guilds/{guild_id}/members/{user_id}/roles/{target_rid}")
            return _eph(f"🌴 Сервер установлен: **{srv_label}**!")

        # 3) Open Support Ticket Button
        if cid == "open_support_ticket":
            channels = _get_guild_channels(guild_id)
            roles = _get_guild_roles(guild_id)
            bot_id = _get_bot_user_id()
            cat_id = None
            for ch in channels:
                if ch.get("type") == 4 and "активные тикеты" in (ch.get("name") or "").lower():
                    cat_id = str(ch["id"])
                    break
            safe_name = re.sub(r"[^a-z0-9_-]", "", (user.get("username") or "user").lower())[:18] or "user"
            ch_name = f"ticket-{safe_name}-{int(time.time()) % 1000}"

            overwrites = [
                {"id": guild_id, "type": 0, "allow": "0", "deny": str(PERM_VIEW_CHANNEL)},
                {"id": user_id, "type": 1, "allow": str(PERM_VIEW_CHANNEL | PERM_SEND_MESSAGES | PERM_READ_HISTORY | PERM_ATTACH_FILES), "deny": "0"},
            ]
            if bot_id:
                overwrites.append({"id": bot_id, "type": 1, "allow": str(PERM_VIEW_CHANNEL | PERM_SEND_MESSAGES | PERM_MANAGE_MESSAGES | PERM_EMBED_LINKS), "deny": "0"})
            for kw in ("администратор", "модератор", "куратор поддержки", "старший саппорт", "💬 саппорт", "стажёр поддержки"):
                rid = _find_role_by_keyword(roles, kw)
                if rid:
                    overwrites.append({"id": rid, "type": 0, "allow": str(PERM_VIEW_CHANNEL | PERM_SEND_MESSAGES | PERM_READ_HISTORY | PERM_ATTACH_FILES), "deny": "0"})

            ch_payload = {"name": ch_name, "type": 0, "permission_overwrites": overwrites}
            if cat_id:
                ch_payload["parent_id"] = cat_id
            ok, st, new_ch = _discord_req("POST", f"/guilds/{guild_id}/channels", ch_payload)
            if not ok or not isinstance(new_ch, dict) or not new_ch.get("id"):
                return _eph(f"Не удалось создать канал тикета (код {st}).")

            new_cid = str(new_ch["id"])
            db.create_support_ticket(new_cid, user_id, username)
            vp_plus_rid = _find_role_by_keyword(roles, "vip plus")
            is_vip_plus = bool(vp_plus_rid and vp_plus_rid in member_roles)
            t_title = "💎 [VIP PLUS ПРИОРИТЕТ] Тикет поддержки открыт" if is_vip_plus else "🎫 Тикет поддержки открыт"
            _discord_req(
                "POST",
                f"/channels/{new_cid}/messages",
                {
                    "content": f"<@{user_id}>",
                    "embeds": [{
                        "title": t_title,
                        "description": (
                            f"Здравствуйте, **{username}**!\n"
                            "Подробно опишите ваш вопрос (укажите ник в игре / сервер / скриншот при необходимости).\n\n"
                            + ("⚡ Ваш тикет помечен как **приоритетный (VIP Plus)** — поддержка ответит вне очереди!" if is_vip_plus else "Сотрудник поддержки скоро ответит.")
                        ),
                        "color": 0xF59E0B if is_vip_plus else 0x3B82F6,
                    }],
                    "components": [{
                        "type": 1,
                        "components": [
                            {"type": 2, "style": 3, "label": "✋ Взять в работу", "custom_id": "ticket_claim"},
                            {"type": 2, "style": 4, "label": "🔒 Закрыть тикет", "custom_id": "ticket_close"},
                        ],
                    }],
                },
            )
            return _eph(f"✅ Тикет создан: <#{new_cid}>")

        # 4) Claim Support Ticket
        if cid == "ticket_claim":
            ch_id = str(payload.get("channel_id") or "")
            db.claim_support_ticket(ch_id, user_id, username)
            return {
                "type": 4,
                "data": {
                    "content": f"🎧 Сотрудник поддержки <@{user_id}> (**{username}**) взял тикет в работу!",
                },
            }

        # 5) Close Support Ticket (logs + awards +1 ticket / +10 pts + auto-promotion!)
        if cid == "ticket_close":
            ch_id = str(payload.get("channel_id") or "")
            res = db.close_support_ticket(ch_id, user_id, username)
            staff = res["staff"]
            promoted = res["promoted_to"]
            ticket = res["ticket"] or {}

            def _finalize_close():
                time.sleep(3)
                promo_line = ""
                if promoted:
                    sync_support_rank_role(user_id, promoted)
                    promo_line = f"\n🎉 **АВТО-ПОВЫШЕНИЕ:** <@{user_id}> получил роль **{SUPPORT_ROLE_NAMES.get(promoted, promoted)}**!"
                channels = _get_guild_channels(guild_id)
                log_ch = _resolve_channel_id(channels, "отчёты-и-логи")
                if log_ch:
                    _discord_req(
                        "POST",
                        f"/channels/{log_ch}/messages",
                        {
                            "embeds": [{
                                "title": "✅ Тикет закрыт",
                                "description": (
                                    f"• **Автор тикета:** <@{ticket.get('user_discord_id', '')}> ({ticket.get('user_name', '')})\n"
                                    f"• **Закрыл:** <@{user_id}> (**{username}**)\n"
                                    f"• **Всего закрыто у сотрудника:** `{staff['closed_tickets']}` тикетов (`{staff['points']}` баллов)\n"
                                    f"• **Текущий ранг:** {SUPPORT_ROLE_NAMES.get(staff['rank'], staff['rank'])}"
                                    f"{promo_line}"
                                ),
                                "color": 0x22C55E if not promoted else 0xF59E0B,
                            }]
                        },
                    )
                _discord_req("DELETE", f"/channels/{ch_id}")

            threading.Thread(target=_finalize_close, daemon=True).start()
            return {
                "type": 4,
                "data": {
                    "content": f"🔒 Тикет закрыт сотрудником <@{user_id}> (+10 баллов). Канал будет удалён через 3 секунды...",
                },
            }

    # 5 = MODAL_SUBMIT (Reputation check result — Item 9)
    if itype == 5:
        data = payload.get("data") or {}
        if data.get("custom_id") == "antiscam_check_modal":
            q = ""
            for row in (data.get("components") or []):
                for comp in (row.get("components") or []):
                    if comp.get("custom_id") == "target_query":
                        q = (comp.get("value") or "").strip()
            res = db.check_seller_antiscam(q)
            u = res.get("found_user")
            reps = res.get("reports") or []
            risk_label = "🔴 ВЫСОКИЙ РИСК (СКАМ!)" if res["risk"] == "danger" else ("🟡 ЕСТЬ ЖАЛОБА" if res["risk"] == "warning" else "🟢 ЧИСТ (жалоб нет)")
            lines = [f"🔍 **Проверка игрока:** `{q}`", f"• **Статус Анти-Скама:** {risk_label} (жалоб: `{len(reps)}`)"]
            if u:
                lines.append(f"• **На сайте:** {u['rp_nick']} · Сервер `[{u['server_id']}]`")
                lines.append(f"• **Сделок:** `{u.get('deals_count', 0)}` · Верификация: `{'✅ Да' if u.get('verified') else 'Нет'}`")
                if u.get("vip_tier"):
                    lines.append(f"• **VIP-статус:** `{u['vip_tier']}`")
                lines.append(f"• **Лавка:** {SITE_URL}/?shop={urllib.parse.quote(u['rp_nick'])}")
            else:
                lines.append("• **На сайте:** аккаунт не найден (или ещё не регистрировался).")
            if reps:
                lines.append(f"• **Последняя жалоба:** {reps[0].get('reason', '')[:160]}")
            return _eph("\n".join(lines))

    return _eph("Команда обработана.")
