"""
Arizona RP Market — Anti-DDoS, Rate Limiter & Bot-Check Shield (Zero external dependencies)

Механизмы защиты:
1. Per-IP sliding-window rate limiter (общий + строгий на /api/auth, /api/upload, /api/payments)
2. Автоматический временный бан IP (429 Too Many Requests) при флуде
3. Блокировка сканеров и вредоносных User-Agent
4. Интерактивная проверка на бота («Я не бот» + SHA-256 Proof-of-Work + Honeypot + подписанная HMAC cookie на 12 ч)
"""
import hashlib
import hmac
import os
import secrets
import threading
import time
from collections import defaultdict, deque

# Persistent secret per server boot (or from env SHIELD_SECRET)
SHIELD_SECRET = os.environ.get("SHIELD_SECRET", "").strip() or secrets.token_hex(32)
COOKIE_NAME = "az_shield"
COOKIE_TTL_SECONDS = 12 * 3600  # 12 hours
POW_DIFFICULTY = 3  # 3 leading hex zeros (~4096 SHA-256 hashes, ~30-120ms in browser)

# Rate limit thresholds
GENERAL_WINDOW_SEC = 60
GENERAL_MAX_REQ = 120
BURST_WINDOW_SEC = 5
BURST_MAX_REQ = 30
API_WINDOW_SEC = 60
API_MAX_REQ = 25
BAN_DURATION_SEC = 300  # 5 minutes

BAD_UA_SIGNATURES = (
    "sqlmap",
    "nikto",
    "masscan",
    "zgrab",
    "nmap",
    "acunetix",
    "dirbuster",
    "gobuster",
    "wpscan",
    "nuclei",
    "hydra",
    "havij",
    "libwww-perl",
)

# Paths exempt from the browser bot-check gate (webhooks, health checks, cron, static assets after verify)
EXEMPT_PREFIXES = (
    "/health",
    "/assets/",
    "/manifest.json",
    "/sw.js",
    "/api/tg-webhook",
    "/api/payments/webhook/",
    "/api/discord/interactions",
    "/api/discord/bootstrap",
    "/api/cron/",
    "/api/shield/",
)

_LOCK = threading.Lock()
_GENERAL_HITS = defaultdict(deque)
_BURST_HITS = defaultdict(deque)
_API_HITS = defaultdict(deque)
_BANNED_IPS = {}  # ip -> unban_ts
_CHALLENGES = {}  # challenge_id -> { salt, ip, ua_hash, created_at }
_STATS = {
    "blocked_ddos": 0,
    "blocked_bots": 0,
    "verified_humans": 0,
    "started_at": int(time.time()),
}


def get_client_ip(headers, client_address) -> str:
    xff = headers.get("X-Forwarded-For", "").strip()
    if xff:
        return xff.split(",")[0].strip()
    xri = headers.get("X-Real-IP", "").strip()
    if xri:
        return xri
    return client_address[0] if client_address else "127.0.0.1"


def _ua_hash(ua: str) -> str:
    return hashlib.sha256((ua or "").encode("utf-8")).hexdigest()[:16]


def is_exempt_path(path: str) -> bool:
    return any(path.startswith(p) for p in EXEMPT_PREFIXES)


def check_bad_bot_ua(ua: str, path: str) -> bool:
    low = (ua or "").lower()
    for sig in BAD_UA_SIGNATURES:
        if sig in low:
            with _LOCK:
                _STATS["blocked_bots"] += 1
            return True
    # Block completely empty User-Agent on HTML pages
    if not low and path in ("/", "/index.html"):
        with _LOCK:
            _STATS["blocked_bots"] += 1
        return True
    return False


def check_rate_limit(ip: str, path: str) -> tuple[bool, int]:
    """Returns (allowed, retry_after_seconds)."""
    if path.startswith("/assets/") or path.startswith("/uploads/") or path == "/favicon.ico":
        return True, 0
    now = time.time()
    with _LOCK:
        # Check existing ban
        unban_at = _BANNED_IPS.get(ip)
        if unban_at:
            if now < unban_at:
                _STATS["blocked_ddos"] += 1
                return False, max(1, int(unban_at - now))
            del _BANNED_IPS[ip]

        # Sliding window: burst (5s)
        bq = _BURST_HITS[ip]
        while bq and now - bq[0] > BURST_WINDOW_SEC:
            bq.popleft()
        bq.append(now)

        # Sliding window: general (60s)
        gq = _GENERAL_HITS[ip]
        while gq and now - gq[0] > GENERAL_WINDOW_SEC:
            gq.popleft()
        gq.append(now)

        if len(bq) > BURST_MAX_REQ or len(gq) > GENERAL_MAX_REQ:
            _BANNED_IPS[ip] = now + BAN_DURATION_SEC
            _STATS["blocked_ddos"] += 1
            return False, BAN_DURATION_SEC

        # Strict limit on sensitive write APIs
        if path in ("/api/auth/start", "/api/upload", "/api/payments/create"):
            aq = _API_HITS[ip]
            while aq and now - aq[0] > API_WINDOW_SEC:
                aq.popleft()
            aq.append(now)
            if len(aq) > API_MAX_REQ:
                _STATS["blocked_ddos"] += 1
                return False, 60

    return True, 0


def _sign_token(payload: str) -> str:
    return hmac.new(SHIELD_SECRET.encode("utf-8"), payload.encode("utf-8"), hashlib.sha256).hexdigest()


def make_shield_cookie(ip: str, ua: str) -> str:
    exp = int(time.time()) + COOKIE_TTL_SECONDS
    payload = f"{exp}:{_ua_hash(ua)}"
    sig = _sign_token(payload)
    return f"{payload}:{sig}"


def verify_shield_cookie(cookie_header: str, ip: str, ua: str) -> bool:
    if not cookie_header:
        return False
    token = ""
    for part in cookie_header.split(";"):
        part = part.strip()
        if part.startswith(COOKIE_NAME + "="):
            token = part.split("=", 1)[1].strip()
            break
    if not token:
        return False
    parts = token.split(":")
    if len(parts) != 3:
        return False
    exp_str, ua_h, sig = parts
    try:
        exp = int(exp_str)
    except ValueError:
        return False
    if exp < int(time.time()):
        return False
    if ua_h != _ua_hash(ua):
        return False
    expected = _sign_token(f"{exp_str}:{ua_h}")
    return hmac.compare_digest(expected, sig)


def create_challenge(ip: str, ua: str) -> dict:
    now = int(time.time())
    cid = secrets.token_hex(12)
    salt = secrets.token_hex(16)
    with _LOCK:
        # Clean up expired challenges (> 5 min)
        expired = [k for k, v in _CHALLENGES.items() if now - v["created_at"] > 300]
        for k in expired:
            del _CHALLENGES[k]
        _CHALLENGES[cid] = {
            "salt": salt,
            "ip": ip,
            "ua_hash": _ua_hash(ua),
            "created_at": now,
        }
    return {"challengeId": cid, "salt": salt, "difficulty": POW_DIFFICULTY}


def verify_challenge(challenge_id: str, nonce: str, honeypot: str, ip: str, ua: str) -> tuple[bool, str]:
    if honeypot:
        with _LOCK:
            _STATS["blocked_bots"] += 1
        return False, "Проверка не пройдена"

    with _LOCK:
        ch = _CHALLENGES.pop(challenge_id, None)
    if not ch:
        return False, "Сессия проверки истекла. Обновите страницу."
    if int(time.time()) - ch["created_at"] > 300:
        return False, "Время проверки истекло."
    if ch["ua_hash"] != _ua_hash(ua):
        return False, "Несоответствие браузера."

    digest = hashlib.sha256(f"{ch['salt']}:{nonce}".encode("utf-8")).hexdigest()
    if not digest.startswith("0" * POW_DIFFICULTY):
        with _LOCK:
            _STATS["blocked_bots"] += 1
        return False, "Неверное решение проверки."

    with _LOCK:
        _STATS["verified_humans"] += 1
    return True, make_shield_cookie(ip, ua)


def get_shield_stats() -> dict:
    now = time.time()
    with _LOCK:
        active_bans = sum(1 for ts in _BANNED_IPS.values() if ts > now)
        return {
            "status": "active",
            "blockedDdos": _STATS["blocked_ddos"],
            "blockedBots": _STATS["blocked_bots"],
            "verifiedHumans": _STATS["verified_humans"],
            "activeBans": active_bans,
        }


def render_bot_check_html(challenge: dict, next_path: str = "/") -> str:
    safe_next = next_path if next_path.startswith("/") and not next_path.startswith("//") else "/"
    return f"""<!DOCTYPE html>
<html lang="ru">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Проверка безопасности — Arizona RP Market</title>
  <style>
    :root {{
      --bg: #0A0B0F;
      --surface: #11131A;
      --border: rgba(255,255,255,0.08);
      --accent: #E62E4D;
      --green: #22C55E;
      --text: #F2F4F8;
      --muted: #8E97A8;
    }}
    * {{ box-sizing: border-box; margin: 0; padding: 0; }}
    body {{
      font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
      background: var(--bg);
      color: var(--text);
      min-height: 100vh;
      display: grid;
      place-items: center;
      padding: 20px;
    }}
    .card {{
      width: 100%;
      max-width: 420px;
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 14px;
      padding: 28px 24px;
    }}
    .brand {{
      display: flex;
      align-items: center;
      gap: 10px;
      margin-bottom: 18px;
    }}
    .mark {{
      width: 38px;
      height: 38px;
      border-radius: 10px;
      background: #0A0B0F;
      border: 1px solid rgba(230, 46, 77, 0.35);
      overflow: hidden;
      flex-shrink: 0;
    }}
    .mark img {{
      width: 100%;
      height: 100%;
      object-fit: cover;
      display: block;
      transform: scale(1.18);
    }}
    .brand-name {{
      font-weight: 800;
      font-size: 15px;
      letter-spacing: 0.02em;
    }}
    .brand-sub {{
      font-size: 11.5px;
      color: var(--muted);
    }}
    h1 {{
      font-size: 18px;
      font-weight: 700;
      margin-bottom: 8px;
    }}
    p {{
      font-size: 13.5px;
      color: var(--muted);
      line-height: 1.5;
      margin-bottom: 20px;
    }}
    .verify-box {{
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
      padding: 14px 16px;
      background: #0D0F15;
      border: 1px solid var(--border);
      border-radius: 10px;
      cursor: pointer;
      user-select: none;
      transition: border-color 0.15s, background 0.15s;
    }}
    .verify-box:hover {{
      border-color: rgba(255,255,255,0.2);
    }}
    .verify-box.verified {{
      border-color: rgba(34,197,94,0.5);
      background: rgba(34,197,94,0.08);
    }}
    .verify-left {{
      display: flex;
      align-items: center;
      gap: 12px;
    }}
    .checkbox {{
      width: 24px;
      height: 24px;
      border-radius: 6px;
      border: 2px solid rgba(255,255,255,0.28);
      display: grid;
      place-items: center;
      flex-shrink: 0;
      transition: all 0.15s;
    }}
    .verify-box.loading .checkbox {{
      border-color: var(--accent);
      border-top-color: transparent;
      border-radius: 50%;
      animation: spin 0.7s linear infinite;
    }}
    .verify-box.verified .checkbox {{
      background: var(--green);
      border-color: var(--green);
      color: #0A0B0F;
    }}
    @keyframes spin {{ to {{ transform: rotate(360deg); }} }}
    .status-text {{
      font-size: 14px;
      font-weight: 600;
    }}
    .shield-tag {{
      font-size: 11px;
      color: var(--muted);
      text-align: right;
    }}
    .error {{
      margin-top: 12px;
      font-size: 12.5px;
      color: #F87171;
      display: none;
    }}
    .hp {{ position: absolute; left: -9999px; opacity: 0; }}
    .foot {{
      margin-top: 18px;
      font-size: 11.5px;
      color: #5A6273;
      display: flex;
      justify-content: space-between;
    }}
  </style>
</head>
<body>
  <div class="card">
    <div class="brand">
      <div class="mark">
        <img src="/assets/logo.jpg" alt="Arizona RP Market" />
      </div>
      <div>
        <div class="brand-name">ARIZONA RP MARKET</div>
        <div class="brand-sub">Anti-DDoS & Bot Protection</div>
      </div>
    </div>

    <h1>Подтвердите, что вы человек</h1>
    <p>Защита площадки от DDoS-атак и автоматических ботов. Нажмите ниже — проверка займёт 1 секунду.</p>

    <input type="text" id="hp-field" class="hp" tabindex="-1" autocomplete="off" />

    <div id="verify-box" class="verify-box" role="button" tabindex="0" aria-label="Я не бот">
      <div class="verify-left">
        <div id="cb" class="checkbox"></div>
        <span id="status-text" class="status-text">Я не бот</span>
      </div>
      <div class="shield-tag">AZ-Shield<br/>SHA-256</div>
    </div>

    <div id="err-msg" class="error"></div>

    <div class="foot">
      <span>ID: {challenge['challengeId'][:10]}</span>
      <span>Защита активна</span>
    </div>
  </div>

  <script>
    const CHALLENGE_ID = {challenge['challengeId']!r};
    const SALT = {challenge['salt']!r};
    const DIFF = {challenge['difficulty']};
    const NEXT_URL = {safe_next!r};
    const box = document.getElementById('verify-box');
    const cb = document.getElementById('cb');
    const statusText = document.getElementById('status-text');
    const errEl = document.getElementById('err-msg');
    let busy = false;

    async function sha256Hex(str) {{
      const buf = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(str));
      return Array.from(new Uint8Array(buf)).map(b => b.toString(16).padStart(2, '0')).join('');
    }}

    async function solvePow() {{
      const prefix = '0'.repeat(DIFF);
      for (let i = 0; i < 200000; i++) {{
        const h = await sha256Hex(SALT + ':' + i);
        if (h.startsWith(prefix)) return String(i);
      }}
      return '0';
    }}

    async function runVerify() {{
      if (busy) return;
      busy = true;
      errEl.style.display = 'none';
      box.classList.add('loading');
      statusText.textContent = 'Проверка браузера...';

      try {{
        const nonce = await solvePow();
        const hp = document.getElementById('hp-field').value || '';
        const res = await fetch('/api/shield/verify', {{
          method: 'POST',
          headers: {{ 'Content-Type': 'application/json' }},
          body: JSON.stringify({{ challengeId: CHALLENGE_ID, nonce, honeypot: hp }}),
        }});
        const data = await res.json();
        if (!res.ok || !data.ok) {{
          throw new Error(data.error || 'Ошибка проверки');
        }}
        box.classList.remove('loading');
        box.classList.add('verified');
        cb.innerHTML = '✓';
        statusText.textContent = 'Проверка пройдена';
        setTimeout(() => {{ window.location.replace(NEXT_URL); }}, 350);
      }} catch (err) {{
        busy = false;
        box.classList.remove('loading');
        statusText.textContent = 'Я не бот';
        errEl.textContent = err.message || 'Не удалось пройти проверку. Обновите страницу.';
        errEl.style.display = 'block';
      }}
    }}

    box.addEventListener('click', runVerify);
    box.addEventListener('keydown', (e) => {{
      if (e.key === 'Enter' || e.key === ' ') {{ e.preventDefault(); runVerify(); }}
    }});
  </script>
</body>
</html>"""
