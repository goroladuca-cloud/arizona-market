"""Shared SQLite database layer for Arizona Market website & Telegram Auth Bot."""
import json
import os
import secrets
import sqlite3
import time

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "arizona_market.db")
DATABASE_URL = os.environ.get("DATABASE_URL", "").strip()
SESSION_TTL_SECONDS = 600  # 10 minutes

_USE_PG = False
_PSYCOPG = None
if DATABASE_URL.startswith(("postgres://", "postgresql://")):
    try:
        import psycopg
        from psycopg.rows import dict_row
        _PSYCOPG = psycopg
        _USE_PG = True
    except ImportError:
        _USE_PG = False


class _PgConnWrapper:
    """Thin compatibility wrapper so SQLite '?' queries work transparently on PostgreSQL/Supabase."""
    def __init__(self, conn):
        self._conn = conn

    def execute(self, sql, params=()):
        pg_sql = sql.replace("?", "%s")
        return self._conn.execute(pg_sql, params)

    def commit(self):
        self._conn.commit()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        if exc_type:
            self._conn.rollback()
        else:
            self._conn.commit()
        self._conn.close()


def get_conn():
    if _USE_PG and _PSYCOPG:
        from psycopg.rows import dict_row
        conn = _PSYCOPG.connect(DATABASE_URL, row_factory=dict_row, connect_timeout=10)
        return _PgConnWrapper(conn)
    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    return conn


def get_storage_backend():
    return "postgresql (supabase)" if _USE_PG else "sqlite"


def init_db():
    with get_conn() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                tg_id INTEGER PRIMARY KEY,
                tg_username TEXT NOT NULL DEFAULT '',
                tg_first_name TEXT NOT NULL DEFAULT '',
                rp_nick TEXT NOT NULL DEFAULT '',
                server_id TEXT NOT NULL DEFAULT '07',
                created_at INTEGER NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS auth_sessions (
                code TEXT PRIMARY KEY,
                status TEXT NOT NULL DEFAULT 'pending',
                tg_id INTEGER,
                tg_username TEXT,
                rp_nick TEXT,
                server_id TEXT,
                created_at INTEGER NOT NULL,
                confirmed_at INTEGER
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS wallets (
                tg_id TEXT PRIMARY KEY,
                balance_rub INTEGER NOT NULL DEFAULT 0,
                vip_tier TEXT DEFAULT '',
                vip_until TEXT DEFAULT '',
                updated_at INTEGER NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS payments (
                id TEXT PRIMARY KEY,
                user_tg_id TEXT NOT NULL,
                user_nick TEXT NOT NULL DEFAULT '',
                amount_rub INTEGER NOT NULL,
                provider TEXT NOT NULL,
                external_id TEXT DEFAULT '',
                pay_url TEXT DEFAULT '',
                purpose TEXT NOT NULL DEFAULT 'topup',
                status TEXT NOT NULL DEFAULT 'pending',
                created_at INTEGER NOT NULL,
                paid_at INTEGER
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS bot_settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL DEFAULT ''
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS listings (
                id TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                category TEXT NOT NULL DEFAULT 'accessories',
                deal_type TEXT NOT NULL DEFAULT 'sell',
                server_id TEXT NOT NULL DEFAULT 'vc',
                price_sa BIGINT NOT NULL,
                currency TEXT NOT NULL DEFAULT 'SA$',
                description TEXT NOT NULL DEFAULT '',
                seller_tg_id TEXT NOT NULL,
                seller_nick TEXT NOT NULL,
                seller_tg TEXT NOT NULL DEFAULT '',
                image TEXT NOT NULL DEFAULT '',
                meta_json TEXT NOT NULL DEFAULT '{}',
                created_at INTEGER NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS price_alerts (
                id TEXT PRIMARY KEY,
                tg_id TEXT NOT NULL,
                query TEXT NOT NULL,
                server_id TEXT NOT NULL DEFAULT 'all',
                max_price BIGINT NOT NULL DEFAULT 0,
                currency TEXT NOT NULL DEFAULT 'SA$',
                active INTEGER NOT NULL DEFAULT 1,
                created_at INTEGER NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS auctions (
                id TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                category TEXT NOT NULL DEFAULT 'accessories',
                server_id TEXT NOT NULL DEFAULT 'vc',
                description TEXT NOT NULL DEFAULT '',
                image TEXT NOT NULL DEFAULT '',
                start_price BIGINT NOT NULL,
                step_price BIGINT NOT NULL DEFAULT 1000000,
                buyout_price BIGINT NOT NULL DEFAULT 0,
                current_bid BIGINT NOT NULL DEFAULT 0,
                bids_count INTEGER NOT NULL DEFAULT 0,
                leader_tg_id TEXT NOT NULL DEFAULT '',
                leader_nick TEXT NOT NULL DEFAULT '',
                seller_tg_id TEXT NOT NULL,
                seller_nick TEXT NOT NULL,
                seller_tg TEXT NOT NULL DEFAULT '',
                ends_at INTEGER NOT NULL,
                status TEXT NOT NULL DEFAULT 'active',
                created_at INTEGER NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS auction_bids (
                id TEXT PRIMARY KEY,
                auction_id TEXT NOT NULL,
                bidder_tg_id TEXT NOT NULL,
                bidder_nick TEXT NOT NULL,
                amount BIGINT NOT NULL,
                created_at INTEGER NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS scam_reports (
                id TEXT PRIMARY KEY,
                target_nick TEXT NOT NULL,
                target_tg TEXT NOT NULL DEFAULT '',
                server_id TEXT NOT NULL DEFAULT 'all',
                reason TEXT NOT NULL,
                proof_url TEXT NOT NULL DEFAULT '',
                reporter_tg_id TEXT NOT NULL DEFAULT '',
                reporter_nick TEXT NOT NULL DEFAULT 'Аноним',
                created_at INTEGER NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS user_discord (
                tg_id TEXT PRIMARY KEY,
                discord_handle TEXT NOT NULL DEFAULT '',
                updated_at INTEGER NOT NULL
            )
            """
        )
        # Safe migration for existing SQLite DBs missing meta_json
        if not _USE_PG:
            cols = [r["name"] for r in conn.execute("PRAGMA table_info(listings)").fetchall()]
            if "meta_json" not in cols:
                conn.execute("ALTER TABLE listings ADD COLUMN meta_json TEXT NOT NULL DEFAULT '{}'")
        conn.commit()


def create_auth_session():
    init_db()
    now = int(time.time())
    code = f"ARZ-{secrets.randbelow(900000) + 100000}"
    with get_conn() as conn:
        # Clean up expired pending sessions
        conn.execute(
            "DELETE FROM auth_sessions WHERE status = 'pending' AND created_at < ?",
            (now - SESSION_TTL_SECONDS,),
        )
        conn.execute(
            "INSERT INTO auth_sessions (code, status, created_at) VALUES (?, 'pending', ?)",
            (code, now),
        )
        conn.commit()
    return code, SESSION_TTL_SECONDS


def get_auth_session(code):
    init_db()
    now = int(time.time())
    with get_conn() as conn:
        row = conn.execute(
            "SELECT * FROM auth_sessions WHERE code = ?", (code.upper().strip(),)
        ).fetchone()
        if not row:
            return None
        data = dict(row)
        if data["status"] == "pending" and now - data["created_at"] > SESSION_TTL_SECONDS:
            conn.execute(
                "UPDATE auth_sessions SET status = 'expired' WHERE code = ?",
                (data["code"],),
            )
            conn.commit()
            data["status"] = "expired"
        return data


def get_user_by_tg_id(tg_id):
    init_db()
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM users WHERE tg_id = ?", (tg_id,)).fetchone()
        return dict(row) if row else None


def upsert_user(tg_id, tg_username, tg_first_name, rp_nick, server_id="07"):
    init_db()
    now = int(time.time())
    clean_tg = tg_username.lstrip("@") if tg_username else f"id{tg_id}"
    with get_conn() as conn:
        existing = conn.execute(
            "SELECT tg_id FROM users WHERE tg_id = ?", (tg_id,)
        ).fetchone()
        if existing:
            conn.execute(
                """
                UPDATE users
                SET tg_username = ?, tg_first_name = ?, rp_nick = ?, server_id = ?
                WHERE tg_id = ?
                """,
                (clean_tg, tg_first_name or "", rp_nick, server_id, tg_id),
            )
        else:
            conn.execute(
                """
                INSERT INTO users (tg_id, tg_username, tg_first_name, rp_nick, server_id, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (tg_id, clean_tg, tg_first_name or "", rp_nick, server_id, now),
            )
        conn.commit()
    return get_user_by_tg_id(tg_id)


def confirm_auth_session(code, tg_id, tg_username, rp_nick, server_id="07"):
    init_db()
    now = int(time.time())
    clean_code = code.upper().strip()
    clean_tg = f"@{tg_username.lstrip('@')}" if tg_username else f"@id{tg_id}"
    with get_conn() as conn:
        row = conn.execute(
            "SELECT * FROM auth_sessions WHERE code = ?", (clean_code,)
        ).fetchone()
        if not row:
            return False, "Код не найден или уже истёк."
        if row["status"] == "confirmed":
            return True, "Вход уже подтверждён."
        if now - row["created_at"] > SESSION_TTL_SECONDS:
            conn.execute(
                "UPDATE auth_sessions SET status = 'expired' WHERE code = ?",
                (clean_code,),
            )
            conn.commit()
            return False, "Срок действия кода истёк. Запросите новый на сайте."

        conn.execute(
            """
            UPDATE auth_sessions
            SET status = 'confirmed', tg_id = ?, tg_username = ?, rp_nick = ?, server_id = ?, confirmed_at = ?
            WHERE code = ?
            """,
            (tg_id, clean_tg, rp_nick, server_id, now, clean_code),
        )
        conn.commit()
    return True, "Вход успешно подтверждён!"


def cancel_auth_session(code):
    init_db()
    with get_conn() as conn:
        conn.execute(
            "UPDATE auth_sessions SET status = 'cancelled' WHERE code = ?",
            (code.upper().strip(),),
        )
        conn.commit()


# ==================== WALLETS & PAYMENTS ====================

def get_or_create_wallet(tg_id):
    init_db()
    key = str(tg_id)
    now = int(time.time())
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM wallets WHERE tg_id = ?", (key,)).fetchone()
        if not row:
            conn.execute(
                "INSERT INTO wallets (tg_id, balance_rub, vip_tier, vip_until, updated_at) VALUES (?, 0, '', '', ?)",
                (key, now),
            )
            conn.commit()
            row = conn.execute("SELECT * FROM wallets WHERE tg_id = ?", (key,)).fetchone()
        return dict(row)


def create_payment_record(user_tg_id, user_nick, amount_rub, provider, purpose="topup", external_id="", pay_url=""):
    init_db()
    now = int(time.time())
    pay_id = f"PAY-{secrets.randbelow(900000) + 100000}"
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO payments (id, user_tg_id, user_nick, amount_rub, provider, external_id, pay_url, purpose, status, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'pending', ?)
            """,
            (pay_id, str(user_tg_id), user_nick or "", int(amount_rub), provider, external_id, pay_url, purpose, now),
        )
        conn.commit()
    return get_payment(pay_id)


def get_payment(pay_id):
    init_db()
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM payments WHERE id = ?", (pay_id.upper().strip(),)).fetchone()
        return dict(row) if row else None


def get_payment_by_external(provider, external_id):
    init_db()
    with get_conn() as conn:
        row = conn.execute(
            "SELECT * FROM payments WHERE provider = ? AND external_id = ?",
            (provider, str(external_id)),
        ).fetchone()
        return dict(row) if row else None


def list_user_payments(user_tg_id, limit=15):
    init_db()
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM payments WHERE user_tg_id = ? ORDER BY created_at DESC LIMIT ?",
            (str(user_tg_id), limit),
        ).fetchall()
        return [dict(r) for r in rows]


def mark_payment_paid(pay_id):
    """Idempotently marks a payment paid and credits wallet / activates VIP."""
    init_db()
    now = int(time.time())
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM payments WHERE id = ?", (pay_id.upper().strip(),)).fetchone()
        if not row:
            return False, None, None
        pay = dict(row)
        if pay["status"] == "paid":
            wallet = get_or_create_wallet(pay["user_tg_id"])
            return True, pay, wallet

        conn.execute(
            "UPDATE payments SET status = 'paid', paid_at = ? WHERE id = ?",
            (now, pay["id"]),
        )
        # Ensure wallet exists
        w_row = conn.execute("SELECT * FROM wallets WHERE tg_id = ?", (pay["user_tg_id"],)).fetchone()
        if not w_row:
            conn.execute(
                "INSERT INTO wallets (tg_id, balance_rub, vip_tier, vip_until, updated_at) VALUES (?, 0, '', '', ?)",
                (pay["user_tg_id"], now),
            )

        if pay["purpose"] in ("vip", "vip_pro", "vip_plus"):
            until_ts = now + 30 * 24 * 60 * 60
            until_str = time.strftime("%d.%m.%Y", time.localtime(until_ts))
            conn.execute(
                "UPDATE wallets SET vip_tier = ?, vip_until = ?, updated_at = ? WHERE tg_id = ?",
                (pay["purpose"], until_str, now, pay["user_tg_id"]),
            )
        else:
            conn.execute(
                "UPDATE wallets SET balance_rub = balance_rub + ?, updated_at = ? WHERE tg_id = ?",
                (int(pay["amount_rub"]), now, pay["user_tg_id"]),
            )
        conn.commit()
    # Auto-grant Discord VIP role in background if Discord handle is linked
    if pay["purpose"] in ("vip", "vip_pro", "vip_plus"):
        try:
            d_handle = get_user_discord(pay["user_tg_id"])
            if d_handle:
                import threading
                from discord_sync import sync_user_vip_role
                threading.Thread(
                    target=sync_user_vip_role,
                    args=(d_handle, pay["purpose"]),
                    daemon=True,
                ).start()
        except Exception:
            pass
    return True, get_payment(pay["id"]), get_or_create_wallet(pay["user_tg_id"])


def mark_payment_cancelled(pay_id):
    init_db()
    with get_conn() as conn:
        conn.execute("UPDATE payments SET status = 'cancelled' WHERE id = ? AND status = 'pending'", (pay_id.upper().strip(),))
        conn.commit()
    return get_payment(pay_id)


def get_setting(key, default=""):
    init_db()
    with get_conn() as conn:
        row = conn.execute("SELECT value FROM bot_settings WHERE key = ?", (key,)).fetchone()
        return row["value"] if row else default


def set_setting(key, value):
    init_db()
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO bot_settings (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (key, str(value)),
        )
        conn.commit()


def set_user_discord(tg_id, discord_handle):
    init_db()
    now = int(time.time())
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO user_discord (tg_id, discord_handle, updated_at) VALUES (?, ?, ?) "
            "ON CONFLICT(tg_id) DO UPDATE SET discord_handle = excluded.discord_handle, updated_at = excluded.updated_at",
            (str(tg_id), (discord_handle or "").strip(), now),
        )
        conn.commit()


def get_user_discord(tg_id):
    init_db()
    with get_conn() as conn:
        row = conn.execute("SELECT discord_handle FROM user_discord WHERE tg_id = ?", (str(tg_id),)).fetchone()
        return row["discord_handle"] if row else ""


# ==================== SHARED LISTINGS (BOT <-> SITE) ====================

def create_db_listing(title, category, deal_type, server_id, price_sa, currency, description, seller_tg_id, seller_nick, seller_tg, image="", meta=None):
    init_db()
    now = int(time.time())
    lot_id = f"lot-{secrets.token_hex(4)}"
    meta_str = json.dumps(meta or {}, ensure_ascii=False)
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO listings (id, title, category, deal_type, server_id, price_sa, currency, description, seller_tg_id, seller_nick, seller_tg, image, meta_json, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (lot_id, title.strip(), category, deal_type, server_id, int(price_sa), currency, description.strip(), str(seller_tg_id), seller_nick, seller_tg, image or "", meta_str, now),
        )
        conn.commit()
    return get_db_listing(lot_id)


def get_db_listing(lot_id):
    init_db()
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM listings WHERE id = ?", (lot_id,)).fetchone()
        return dict(row) if row else None


def list_db_listings(query="", limit=15):
    init_db()
    with get_conn() as conn:
        if query and query.strip():
            like = f"%{query.strip().lower()}%"
            rows = conn.execute(
                "SELECT * FROM listings WHERE lower(title) LIKE ? OR lower(description) LIKE ? ORDER BY created_at DESC LIMIT ?",
                (like, like, limit),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM listings ORDER BY created_at DESC LIMIT ?", (limit,)
            ).fetchall()
        return [dict(r) for r in rows]


def list_user_db_listings(seller_tg_id, limit=15):
    init_db()
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM listings WHERE seller_tg_id = ? ORDER BY created_at DESC LIMIT ?",
            (str(seller_tg_id), limit),
        ).fetchall()
        return [dict(r) for r in rows]


def delete_db_listing(lot_id, seller_tg_id):
    init_db()
    with get_conn() as conn:
        cur = conn.execute(
            "DELETE FROM listings WHERE id = ? AND seller_tg_id = ?",
            (lot_id, str(seller_tg_id)),
        )
        conn.commit()
        return cur.rowcount > 0


# ==================== SNIPER PRICE ALERTS ====================

def create_price_alert(tg_id, query, server_id="all", max_price=0, currency="SA$"):
    init_db()
    now = int(time.time())
    alert_id = f"al-{secrets.token_hex(4)}"
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO price_alerts (id, tg_id, query, server_id, max_price, currency, active, created_at)
            VALUES (?, ?, ?, ?, ?, ?, 1, ?)
            """,
            (alert_id, str(tg_id), query.strip(), server_id or "all", int(max_price or 0), currency or "SA$", now),
        )
        conn.commit()
        row = conn.execute("SELECT * FROM price_alerts WHERE id = ?", (alert_id,)).fetchone()
        return dict(row) if row else None


def list_price_alerts(tg_id):
    init_db()
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM price_alerts WHERE tg_id = ? AND active = 1 ORDER BY created_at DESC LIMIT 30",
            (str(tg_id),),
        ).fetchall()
        return [dict(r) for r in rows]


def delete_price_alert(alert_id, tg_id):
    init_db()
    with get_conn() as conn:
        cur = conn.execute(
            "DELETE FROM price_alerts WHERE id = ? AND tg_id = ?",
            (alert_id, str(tg_id)),
        )
        conn.commit()
        return cur.rowcount > 0


def find_matching_alerts(title, server_id, price_sa, seller_tg_id=""):
    init_db()
    t_low = (title or "").lower()
    VC_RATE = 105
    price_vc = round(int(price_sa or 0) / VC_RATE)
    with get_conn() as conn:
        rows = conn.execute("SELECT * FROM price_alerts WHERE active = 1").fetchall()
    matched = []
    for r in rows:
        a = dict(r)
        if seller_tg_id and str(a["tg_id"]) == str(seller_tg_id):
            continue
        q = (a["query"] or "").strip().lower()
        if q and q not in t_low:
            continue
        if a["server_id"] not in ("all", "", server_id):
            continue
        max_p = int(a["max_price"] or 0)
        if max_p > 0:
            lot_val = price_vc if a["currency"] == "VC$" else int(price_sa or 0)
            if lot_val > max_p:
                continue
        matched.append(a)
    return matched


# ==================== AUCTIONS ====================

def create_auction(title, category, server_id, description, image, start_price, step_price, buyout_price, duration_hours, seller_tg_id, seller_nick, seller_tg=""):
    init_db()
    now = int(time.time())
    auc_id = f"auc-{secrets.token_hex(4)}"
    hours = max(1, min(168, int(duration_hours or 24)))
    ends_at = now + hours * 3600
    start_p = max(1, int(start_price))
    step_p = max(1, int(step_price or max(100000, start_p // 20)))
    buyout_p = int(buyout_price or 0)
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO auctions (
                id, title, category, server_id, description, image,
                start_price, step_price, buyout_price, current_bid, bids_count,
                leader_tg_id, leader_nick, seller_tg_id, seller_nick, seller_tg,
                ends_at, status, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 0, 0, '', '', ?, ?, ?, ?, 'active', ?)
            """,
            (
                auc_id, title.strip(), category or "accessories", server_id or "vc",
                (description or "").strip(), image or "",
                start_p, step_p, buyout_p,
                str(seller_tg_id), seller_nick or "Игрок", seller_tg or "",
                ends_at, now,
            ),
        )
        conn.commit()
    return get_auction(auc_id)


def get_auction(auc_id):
    init_db()
    now = int(time.time())
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM auctions WHERE id = ?", (auc_id,)).fetchone()
        if not row:
            return None
        auc = dict(row)
        if auc["status"] == "active" and auc["ends_at"] <= now:
            conn.execute("UPDATE auctions SET status = 'finished' WHERE id = ?", (auc_id,))
            conn.commit()
            auc["status"] = "finished"
        bids = conn.execute(
            "SELECT * FROM auction_bids WHERE auction_id = ? ORDER BY created_at DESC LIMIT 20",
            (auc_id,),
        ).fetchall()
        auc["bids"] = [dict(b) for b in bids]
        return auc


def list_auctions(server_id="all", limit=40):
    init_db()
    now = int(time.time())
    with get_conn() as conn:
        conn.execute("UPDATE auctions SET status = 'finished' WHERE status = 'active' AND ends_at <= ?", (now,))
        conn.commit()
        if server_id and server_id != "all":
            rows = conn.execute(
                "SELECT * FROM auctions WHERE server_id = ? ORDER BY CASE WHEN status = 'active' THEN 0 ELSE 1 END, ends_at ASC LIMIT ?",
                (server_id, limit),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM auctions ORDER BY CASE WHEN status = 'active' THEN 0 ELSE 1 END, ends_at ASC LIMIT ?",
                (limit,),
            ).fetchall()
        result = []
        for r in rows:
            a = dict(r)
            bids = conn.execute(
                "SELECT * FROM auction_bids WHERE auction_id = ? ORDER BY created_at DESC LIMIT 5",
                (a["id"],),
            ).fetchall()
            a["bids"] = [dict(b) for b in bids]
            result.append(a)
        return result


def place_auction_bid(auc_id, bidder_tg_id, bidder_nick, amount, is_buyout=False):
    init_db()
    now = int(time.time())
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM auctions WHERE id = ?", (auc_id,)).fetchone()
        if not row:
            return False, "Аукцион не найден", None, ""
        auc = dict(row)
        if auc["status"] != "active" or auc["ends_at"] <= now:
            if auc["status"] == "active":
                conn.execute("UPDATE auctions SET status = 'finished' WHERE id = ?", (auc_id,))
                conn.commit()
            return False, "Аукцион уже завершён", None, ""
        if str(auc["seller_tg_id"]) == str(bidder_tg_id):
            return False, "Нельзя ставить на свой собственный аукцион", None, ""

        prev_leader_tg_id = auc["leader_tg_id"]
        min_next = auc["start_price"] if auc["bids_count"] == 0 else (auc["current_bid"] + auc["step_price"])

        if is_buyout:
            if not auc["buyout_price"] or auc["buyout_price"] <= 0:
                return False, "У этого лота нет блиц-выкупа", None, ""
            bid_amount = int(auc["buyout_price"])
            new_status = "sold"
        else:
            bid_amount = int(amount or 0)
            if bid_amount < min_next:
                return False, f"Минимальная ставка: {min_next:,} SA$".replace(",", " "), None, ""
            new_status = "sold" if (auc["buyout_price"] > 0 and bid_amount >= auc["buyout_price"]) else "active"

        bid_id = f"bid-{secrets.token_hex(4)}"
        conn.execute(
            "INSERT INTO auction_bids (id, auction_id, bidder_tg_id, bidder_nick, amount, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            (bid_id, auc_id, str(bidder_tg_id), bidder_nick or "Игрок", bid_amount, now),
        )
        # Anti-sniping: extend by 5 min if bid placed in last 3 minutes
        new_ends = auc["ends_at"]
        if new_status == "active" and (auc["ends_at"] - now) < 180:
            new_ends = now + 300
        conn.execute(
            """
            UPDATE auctions
            SET current_bid = ?, bids_count = bids_count + 1, leader_tg_id = ?, leader_nick = ?, status = ?, ends_at = ?
            WHERE id = ?
            """,
            (bid_amount, str(bidder_tg_id), bidder_nick or "Игрок", new_status, new_ends, auc_id),
        )
        conn.commit()
    return True, ("Блиц-выкуп оформлен!" if new_status == "sold" else "Ставка принята!"), get_auction(auc_id), prev_leader_tg_id


# ==================== ANTI-SCAM DATABASE ====================

def create_scam_report(target_nick, target_tg, server_id, reason, proof_url="", reporter_tg_id="", reporter_nick="Аноним"):
    init_db()
    now = int(time.time())
    rep_id = f"rep-{secrets.token_hex(4)}"
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO scam_reports (id, target_nick, target_tg, server_id, reason, proof_url, reporter_tg_id, reporter_nick, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (rep_id, target_nick.strip(), (target_tg or "").strip().lstrip("@"), server_id or "all", reason.strip(), proof_url or "", str(reporter_tg_id or ""), reporter_nick or "Аноним", now),
        )
        conn.commit()
        row = conn.execute("SELECT * FROM scam_reports WHERE id = ?", (rep_id,)).fetchone()
        return dict(row) if row else None


def list_recent_scam_reports(limit=25):
    init_db()
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM scam_reports ORDER BY created_at DESC LIMIT ?", (limit,)
        ).fetchall()
        return [dict(r) for r in rows]


def check_seller_antiscam(query):
    init_db()
    q_raw = (query or "").strip()
    q_clean = q_raw.lstrip("@").lower()
    if not q_clean:
        return {"query": "", "found_user": None, "reports": [], "listings_count": 0, "risk": "unknown"}
    like = f"%{q_clean}%"
    with get_conn() as conn:
        u_row = conn.execute(
            "SELECT * FROM users WHERE lower(rp_nick) = ? OR lower(tg_username) = ? LIMIT 1",
            (q_clean, q_clean),
        ).fetchone()
        reports = conn.execute(
            "SELECT * FROM scam_reports WHERE lower(target_nick) LIKE ? OR lower(target_tg) LIKE ? ORDER BY created_at DESC LIMIT 20",
            (like, like),
        ).fetchall()
        l_cnt = conn.execute(
            "SELECT COUNT(*) AS cnt FROM listings WHERE lower(seller_nick) = ? OR lower(seller_tg) = ?",
            (q_clean, f"@{q_clean}"),
        ).fetchone()
    rep_list = [dict(r) for r in reports]
    user_info = None
    if u_row:
        u = dict(u_row)
        w = get_or_create_wallet(u["tg_id"])
        user_info = {
            "rp_nick": u["rp_nick"],
            "tg_username": u["tg_username"],
            "server_id": u["server_id"],
            "created_at": u["created_at"],
            "vip_tier": w.get("vip_tier", ""),
        }
    risk = "danger" if len(rep_list) >= 2 else ("warning" if len(rep_list) == 1 else "clean")
    return {
        "query": q_raw,
        "found_user": user_info,
        "reports": rep_list,
        "listings_count": int(l_cnt["cnt"]) if l_cnt else 0,
        "risk": risk,
    }


# ==================== PUBLIC SHOP / VITRINA ====================

def get_shop_data(nick):
    init_db()
    n_clean = (nick or "").strip().lstrip("@").lower()
    if not n_clean:
        return None
    with get_conn() as conn:
        u_row = conn.execute(
            "SELECT * FROM users WHERE lower(rp_nick) = ? OR lower(tg_username) = ? LIMIT 1",
            (n_clean, n_clean),
        ).fetchone()
        listings = conn.execute(
            "SELECT * FROM listings WHERE lower(seller_nick) = ? OR lower(seller_tg) = ? ORDER BY created_at DESC LIMIT 50",
            (n_clean, f"@{n_clean}"),
        ).fetchall()
        auctions = conn.execute(
            "SELECT * FROM auctions WHERE (lower(seller_nick) = ? OR lower(seller_tg) = ?) AND status = 'active' ORDER BY ends_at ASC LIMIT 20",
            (n_clean, f"@{n_clean}"),
        ).fetchall()
        reps = conn.execute(
            "SELECT COUNT(*) AS cnt FROM scam_reports WHERE lower(target_nick) = ? OR lower(target_tg) = ?",
            (n_clean, n_clean),
        ).fetchone()
    seller = None
    if u_row:
        u = dict(u_row)
        w = get_or_create_wallet(u["tg_id"])
        seller = {
            "nick": u["rp_nick"] or u["tg_first_name"] or nick,
            "tg_username": u["tg_username"],
            "server_id": u["server_id"],
            "vip_tier": w.get("vip_tier", ""),
            "created_at": u["created_at"],
        }
    elif listings:
        first = dict(listings[0])
        seller = {
            "nick": first["seller_nick"],
            "tg_username": first["seller_tg"].lstrip("@"),
            "server_id": first["server_id"],
            "vip_tier": "",
            "created_at": first["created_at"],
        }
    return {
        "seller": seller,
        "listings": [dict(r) for r in listings],
        "auctions": [dict(a) for a in auctions],
        "reports_count": int(reps["cnt"]) if reps else 0,
    }


def load_env_file():
    """Minimal .env loader (no external dependencies)."""
    env_path = os.path.join(BASE_DIR, ".env")
    if not os.path.exists(env_path):
        return
    with open(env_path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            k = k.strip()
            v = v.strip().strip('"').strip("'")
            if k and k not in os.environ:
                os.environ[k] = v
