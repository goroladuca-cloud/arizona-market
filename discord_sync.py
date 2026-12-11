"""
Arizona RP Market — Automatic Discord VIP Role Sync (Discord REST API v10, zero external dependencies).

Env vars required on Render:
  DISCORD_BOT_TOKEN  — Bot token from https://discord.com/developers/applications
  DISCORD_GUILD_ID   — Server ID (default: 1580879776703447070)
"""
import json
import os
import urllib.error
import urllib.parse
import urllib.request

DISCORD_API = "https://discord.com/api/v10"
DEFAULT_GUILD_ID = "1580879776703447070"

TIER_KEYWORDS = {
    "vip_plus": ("vip plus", "vip+"),
    "vip_pro": ("vip pro",),
    "vip": ("⭐ vip", "vip"),
}


def get_discord_config():
    token = os.environ.get("DISCORD_BOT_TOKEN", "").strip()
    guild_id = os.environ.get("DISCORD_GUILD_ID", DEFAULT_GUILD_ID).strip() or DEFAULT_GUILD_ID
    return {
        "configured": bool(token),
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
        "User-Agent": "ArizonaMarketBot/1.0 (+https://arizona-market.onrender.com)",
    }
    if data is not None:
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=12) as resp:
            raw = resp.read().decode("utf-8", errors="ignore")
            return True, resp.status, (json.loads(raw) if raw else {})
    except urllib.error.HTTPError as e:
        err_body = e.read().decode("utf-8", errors="ignore")
        return False, e.code, err_body[:240]
    except Exception as exc:
        return False, 0, str(exc)


def _find_vip_role_ids(guild_id: str) -> dict:
    """Resolve role IDs for vip / vip_pro / vip_plus dynamically from guild roles."""
    ok, _, roles = _discord_req("GET", f"/guilds/{guild_id}/roles")
    if not ok or not isinstance(roles, list):
        return {}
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
    """Find Discord user ID in the guild by numeric ID or username/display name."""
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


def sync_user_vip_role(discord_handle: str, vip_tier: str) -> tuple[bool, str]:
    """Grant the matching VIP role (and remove old VIP tiers) on Arizona RP Market Discord server."""
    cfg = get_discord_config()
    if not cfg["configured"]:
        return False, "Discord-бот автовыдачи ещё не подключён (требуется DISCORD_BOT_TOKEN)"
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

    # Remove older VIP tier roles if upgrading
    for other_tier, other_rid in role_map.items():
        if other_tier != tier and other_rid != target_role_id:
            _discord_req("DELETE", f"/guilds/{guild_id}/members/{member_id}/roles/{other_rid}")

    ok, status, resp = _discord_req("PUT", f"/guilds/{guild_id}/members/{member_id}/roles/{target_role_id}")
    if ok or status == 204:
        tier_names = {"vip": "⭐ VIP", "vip_pro": "🔥 VIP Pro", "vip_plus": "💎 VIP Plus"}
        return True, f"Роль {tier_names.get(tier, tier)} успешно выдана в Discord!"
    return False, f"Discord API отказал в выдаче роли (код {status}). Проверьте, что роль бота выше VIP-ролей."
