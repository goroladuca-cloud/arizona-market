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
