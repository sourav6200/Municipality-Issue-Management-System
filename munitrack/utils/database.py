import sqlite3
import hashlib
import uuid
from datetime import datetime

DB_PATH = "munitrack.db"


def get_conn():
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def hash_pw(password: str) -> str:
    return hashlib.sha256(password.encode()).hexdigest()


def now_str() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


# ── Schema ────────────────────────────────────────────────────────────────────

def init_db():
    conn = get_conn()
    conn.executescript("""
    CREATE TABLE IF NOT EXISTS users (
        id         TEXT PRIMARY KEY,
        name       TEXT NOT NULL,
        email      TEXT UNIQUE NOT NULL,
        password   TEXT NOT NULL,
        role       TEXT NOT NULL CHECK(role IN ('citizen','admin','worker')),
        dept       TEXT,
        phone      TEXT,
        is_active  INTEGER DEFAULT 1,
        created_at TEXT DEFAULT (datetime('now'))
    );

    CREATE TABLE IF NOT EXISTS issues (
        id           TEXT PRIMARY KEY,
        title        TEXT NOT NULL,
        description  TEXT,
        category     TEXT,
        priority     TEXT DEFAULT 'medium' CHECK(priority IN ('high','medium','low')),
        status       TEXT DEFAULT 'pending'
                          CHECK(status IN ('pending','assigned','resolved','rejected')),
        citizen_id   TEXT REFERENCES users(id),
        worker_id    TEXT REFERENCES users(id),
        lat          REAL,
        lng          REAL,
        address      TEXT,
        before_image BLOB,
        after_image  BLOB,
        reported_at  TEXT DEFAULT (datetime('now')),
        assigned_at  TEXT,
        resolved_at  TEXT
    );

    CREATE TABLE IF NOT EXISTS timeline (
        id         INTEGER PRIMARY KEY AUTOINCREMENT,
        issue_id   TEXT NOT NULL REFERENCES issues(id),
        actor      TEXT,
        text       TEXT NOT NULL,
        color      TEXT DEFAULT '#3b82f6',
        created_at TEXT DEFAULT (datetime('now'))
    );

    CREATE INDEX IF NOT EXISTS idx_issues_status  ON issues(status);
    CREATE INDEX IF NOT EXISTS idx_issues_citizen ON issues(citizen_id);
    CREATE INDEX IF NOT EXISTS idx_issues_worker  ON issues(worker_id);
    CREATE INDEX IF NOT EXISTS idx_timeline_issue ON timeline(issue_id);
    """)
    conn.commit()
    conn.close()
    init_otp_table()


# ── Auth ──────────────────────────────────────────────────────────────────────

def has_any_admin() -> bool:
    conn = get_conn()
    n = conn.execute("SELECT COUNT(*) FROM users WHERE role='admin'").fetchone()[0]
    conn.close()
    return n > 0


def email_exists(email: str) -> bool:
    conn = get_conn()
    row = conn.execute(
        "SELECT id FROM users WHERE email=?", (email.strip().lower(),)
    ).fetchone()
    conn.close()
    return row is not None


def authenticate(email: str, password: str):
    conn = get_conn()
    row = conn.execute(
        "SELECT * FROM users WHERE email=? AND password=? AND is_active=1",
        (email.strip().lower(), hash_pw(password))
    ).fetchone()
    conn.close()
    return dict(row) if row else None


def register_user(name, email, password, role, phone, dept=None):
    if email_exists(email):
        return False, "An account with this email already exists."
    uid = "u_" + uuid.uuid4().hex[:10]
    try:
        conn = get_conn()
        conn.execute(
            "INSERT INTO users (id,name,email,password,role,dept,phone,created_at)"
            " VALUES (?,?,?,?,?,?,?,?)",
            (uid, name.strip(), email.strip().lower(),
             hash_pw(password), role, dept, phone.strip(), now_str())
        )
        conn.commit()
        row = conn.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
        conn.close()
        return True, dict(row)
    except Exception as e:
        return False, str(e)


def create_first_admin(name, email, password, phone):
    if has_any_admin():
        return False, "An admin account already exists."
    return register_user(name, email, password, "admin", phone)


# ── User management ───────────────────────────────────────────────────────────

def get_all_users():
    conn = get_conn()
    rows = conn.execute(
        "SELECT * FROM users ORDER BY created_at DESC"
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_workers():
    conn = get_conn()
    rows = conn.execute(
        "SELECT * FROM users WHERE role='worker' AND is_active=1 ORDER BY name"
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def set_user_active(user_id: str, active: bool):
    conn = get_conn()
    conn.execute(
        "UPDATE users SET is_active=? WHERE id=?", (1 if active else 0, user_id)
    )
    conn.commit()
    conn.close()


def update_user_role(user_id: str, role: str, dept=None):
    conn = get_conn()
    conn.execute(
        "UPDATE users SET role=?, dept=? WHERE id=?", (role, dept, user_id)
    )
    conn.commit()
    conn.close()


# ── Issues ────────────────────────────────────────────────────────────────────

def _next_issue_id() -> str:
    conn = get_conn()
    count = conn.execute("SELECT COUNT(*) FROM issues").fetchone()[0]
    conn.close()
    return f"ISS-{count + 1:04d}"


def create_issue(title, description, category, priority,
                 citizen_id, lat, lng, address,
                 before_image_bytes, citizen_name):
    issue_id = _next_issue_id()
    ts = now_str()
    conn = get_conn()
    conn.execute("""
        INSERT INTO issues
          (id,title,description,category,priority,status,
           citizen_id,lat,lng,address,before_image,reported_at)
        VALUES (?,?,?,?,?,'pending',?,?,?,?,?,?)
    """, (issue_id, title, description, category, priority,
          citizen_id, lat, lng, address, before_image_bytes, ts))
    conn.execute(
        "INSERT INTO timeline (issue_id,actor,text,color,created_at) VALUES (?,?,?,?,?)",
        (issue_id, citizen_name,
         f"Issue reported by {citizen_name}", "#3b82f6", ts)
    )
    conn.commit()
    conn.close()
    return issue_id


def get_issues(filters=None):
    conn = get_conn()
    sql = """
        SELECT i.*, u.name AS citizen_name, w.name AS worker_name
        FROM issues i
        LEFT JOIN users u ON i.citizen_id = u.id
        LEFT JOIN users w ON i.worker_id  = w.id
    """
    params = []
    if filters:
        clauses = []
        if "citizen_id" in filters:
            clauses.append("i.citizen_id=?"); params.append(filters["citizen_id"])
        if "worker_id" in filters:
            clauses.append("i.worker_id=?");  params.append(filters["worker_id"])
        if filters.get("status") and filters["status"] != "All":
            clauses.append("i.status=?");     params.append(filters["status"].lower())
        if filters.get("category") and filters["category"] != "All":
            clauses.append("i.category=?");   params.append(filters["category"])
        if clauses:
            sql += " WHERE " + " AND ".join(clauses)
    sql += " ORDER BY i.reported_at DESC"
    rows = conn.execute(sql, params).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_issue(issue_id):
    conn = get_conn()
    row = conn.execute("""
        SELECT i.*, u.name AS citizen_name,
               w.name AS worker_name, wu.dept AS worker_dept
        FROM issues i
        LEFT JOIN users u  ON i.citizen_id = u.id
        LEFT JOIN users w  ON i.worker_id  = w.id
        LEFT JOIN users wu ON i.worker_id  = wu.id
        WHERE i.id=?
    """, (issue_id,)).fetchone()
    conn.close()
    return dict(row) if row else None


def assign_worker(issue_id, worker_id, worker_name, dept, admin_name):
    ts = now_str()
    conn = get_conn()
    conn.execute(
        "UPDATE issues SET worker_id=?,status='assigned',assigned_at=? WHERE id=?",
        (worker_id, ts, issue_id)
    )
    conn.execute(
        "INSERT INTO timeline (issue_id,actor,text,color,created_at) VALUES (?,?,?,?,?)",
        (issue_id, admin_name,
         f"Assigned to {worker_name} ({dept} dept.) by {admin_name}",
         "#a855f7", ts)
    )
    conn.commit()
    conn.close()


def reject_issue(issue_id, admin_name, reason):
    ts = now_str()
    conn = get_conn()
    conn.execute("UPDATE issues SET status='rejected' WHERE id=?", (issue_id,))
    conn.execute(
        "INSERT INTO timeline (issue_id,actor,text,color,created_at) VALUES (?,?,?,?,?)",
        (issue_id, admin_name,
         f"Rejected by {admin_name}. Reason: {reason}",
         "#ef4444", ts)
    )
    conn.commit()
    conn.close()


def resolve_issue(issue_id, worker_name, after_image_bytes):
    ts = now_str()
    conn = get_conn()
    conn.execute(
        "UPDATE issues SET status='resolved',resolved_at=?,after_image=? WHERE id=?",
        (ts, after_image_bytes, issue_id)
    )
    conn.execute(
        "INSERT INTO timeline (issue_id,actor,text,color,created_at) VALUES (?,?,?,?,?)",
        (issue_id, worker_name,
         f"Work completed and verified on-site by {worker_name}",
         "#22c55e", ts)
    )
    conn.commit()
    conn.close()


def get_timeline(issue_id):
    conn = get_conn()
    rows = conn.execute(
        "SELECT * FROM timeline WHERE issue_id=? ORDER BY created_at ASC",
        (issue_id,)
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_stats(filters=None):
    issues = get_issues(filters)
    return {
        "total":    len(issues),
        "pending":  sum(1 for i in issues if i["status"] == "pending"),
        "assigned": sum(1 for i in issues if i["status"] == "assigned"),
        "resolved": sum(1 for i in issues if i["status"] == "resolved"),
        "rejected": sum(1 for i in issues if i["status"] == "rejected"),
    }


# ── OTP helpers ───────────────────────────────────────────────────────────────

def init_otp_table():
    """Ensure otp_codes table exists (called from init_db)."""
    conn = get_conn()
    conn.execute("""
    CREATE TABLE IF NOT EXISTS otp_codes (
        id         INTEGER PRIMARY KEY AUTOINCREMENT,
        email      TEXT NOT NULL,
        code       TEXT NOT NULL,
        purpose    TEXT NOT NULL DEFAULT 'register',
        expires_at TEXT NOT NULL,
        used       INTEGER DEFAULT 0,
        created_at TEXT DEFAULT (datetime('now'))
    )
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS idx_otp_email ON otp_codes(email)")
    conn.commit()
    conn.close()


def save_otp(email: str, code: str, purpose: str = "register", ttl_minutes: int = 10):
    """Store OTP; invalidate previous unused OTPs for same email+purpose."""
    from datetime import datetime, timedelta
    expires = (datetime.now() + timedelta(minutes=ttl_minutes)).strftime("%Y-%m-%d %H:%M:%S")
    conn = get_conn()
    # Mark old ones used
    conn.execute(
        "UPDATE otp_codes SET used=1 WHERE email=? AND purpose=? AND used=0",
        (email.strip().lower(), purpose)
    )
    conn.execute(
        "INSERT INTO otp_codes (email,code,purpose,expires_at) VALUES (?,?,?,?)",
        (email.strip().lower(), code, purpose, expires)
    )
    conn.commit()
    conn.close()


def verify_otp(email: str, code: str, purpose: str = "register") -> tuple[bool, str]:
    """
    Returns (True, "ok") if valid, or (False, reason) if not.
    Marks OTP as used on success.
    """
    from datetime import datetime
    conn = get_conn()
    row = conn.execute("""
        SELECT id, code, expires_at, used
        FROM otp_codes
        WHERE email=? AND purpose=? AND used=0
        ORDER BY created_at DESC LIMIT 1
    """, (email.strip().lower(), purpose)).fetchone()

    if not row:
        conn.close()
        return False, "No OTP found. Please request a new one."

    if row["used"]:
        conn.close()
        return False, "OTP already used. Please request a new one."

    expires = datetime.strptime(row["expires_at"], "%Y-%m-%d %H:%M:%S")
    if datetime.now() > expires:
        conn.close()
        return False, "OTP has expired. Please request a new one."

    if row["code"].strip() != code.strip():
        conn.close()
        return False, "Incorrect OTP. Please try again."

    # Mark used
    conn.execute("UPDATE otp_codes SET used=1 WHERE id=?", (row["id"],))
    conn.commit()
    conn.close()
    return True, "ok"


def cleanup_expired_otps():
    conn = get_conn()
    conn.execute("DELETE FROM otp_codes WHERE expires_at < datetime('now')")
    conn.commit()
    conn.close()
