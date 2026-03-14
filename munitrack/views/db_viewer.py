import streamlit as st
import pandas as pd
from utils.database import get_conn


def _q(sql, params=()):
    conn = get_conn()
    rows = conn.execute(sql, params).fetchall()
    conn.close()
    return pd.DataFrame([dict(r) for r in rows]) if rows else pd.DataFrame()


def _badge(val, cfg):
    bg, clr = cfg.get(val, ("#334155","#94a3b8"))
    return f"<span style='background:{bg};color:{clr};padding:2px 10px;border-radius:20px;font-size:11px;font-weight:700;text-transform:uppercase;'>{val}</span>"


def _table(df, badge_cols=None, mono_cols=None):
    if df.empty: st.info("No records."); return
    badge_cols = badge_cols or {}
    mono_cols  = mono_cols  or []
    heads = "".join(
        f"<th style='padding:9px 14px;text-align:left;font-size:11px;font-weight:700;"
        f"color:#64748b;text-transform:uppercase;letter-spacing:.5px;"
        f"border-bottom:2px solid #334155;white-space:nowrap;background:#0a1628;'>{c}</th>"
        for c in df.columns
    )
    rows_html = ""
    for _, row in df.iterrows():
        cells = ""
        for col in df.columns:
            v = row[col]
            if v is None or str(v).strip() == "":
                cell = "<span style='color:#475569;'>—</span>"
            elif col in badge_cols:
                cell = badge_cols[col](str(v))
            elif col in mono_cols:
                cell = f"<code style='font-size:11px;background:#1e293b;padding:2px 6px;border-radius:4px;color:#93c5fd;'>{v}</code>"
            else:
                cell = f"<span style='font-size:13px;color:#e2e8f0;'>{v}</span>"
            cells += f"<td style='padding:9px 14px;border-bottom:1px solid #1e293b;white-space:nowrap;vertical-align:middle;'>{cell}</td>"
        rows_html += f"<tr onmouseover=\"this.style.background='#1e293b'\" onmouseout=\"this.style.background=''\">{cells}</tr>"
    st.markdown(
        f"<div style='overflow-x:auto;border:1px solid #334155;border-radius:12px;margin-top:8px;'>"
        f"<table style='width:100%;border-collapse:collapse;background:#0f172a;'>"
        f"<thead><tr>{heads}</tr></thead><tbody>{rows_html}</tbody></table></div>",
        unsafe_allow_html=True
    )


def database_view():
    st.markdown("## 🗄️ Database Viewer")
    st.markdown("<p style='color:#94a3b8;font-size:14px;margin-bottom:16px;'>Live view of all database tables. Admin only.</p>", unsafe_allow_html=True)

    conn = get_conn()
    nu = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    ni = conn.execute("SELECT COUNT(*) FROM issues").fetchone()[0]
    nt = conn.execute("SELECT COUNT(*) FROM timeline").fetchone()[0]
    np = conn.execute("SELECT COUNT(*) FROM issues WHERE status='pending'").fetchone()[0]
    na = conn.execute("SELECT COUNT(*) FROM issues WHERE status='assigned'").fetchone()[0]
    nr = conn.execute("SELECT COUNT(*) FROM issues WHERE status='resolved'").fetchone()[0]
    conn.close()

    cols = st.columns(6)
    for col, lbl, val, clr in zip(cols, ["Users","Issues","Activity Logs","Pending","In Progress","Resolved"],
                                         [nu,ni,nt,np,na,nr],
                                         ["#3b82f6","#a855f7","#64748b","#f59e0b","#60a5fa","#22c55e"]):
        with col:
            st.markdown(f"""
            <div style='background:#1e293b;border:1px solid #334155;border-radius:10px;
                        padding:12px 10px;text-align:center;margin-bottom:14px;'>
              <div style='font-size:22px;font-weight:700;color:{clr};'>{val}</div>
              <div style='font-size:11px;color:#64748b;margin-top:2px;'>{lbl}</div>
            </div>""", unsafe_allow_html=True)

    st.markdown("---")
    tab1, tab2, tab3 = st.tabs(["👥  Users", "📋  Issues", "📅  Timeline"])

    ROLE_CFG = {
        "citizen": ("#1d4ed8","#93c5fd"),
        "admin":   ("#7e22ce","#d8b4fe"),
        "worker":  ("#15803d","#86efac"),
    }
    STATUS_CFG = {
        "pending":  ("#fef3c7","#92400e"),
        "assigned": ("#dbeafe","#1e40af"),
        "resolved": ("#dcfce7","#166534"),
        "rejected": ("#fee2e2","#991b1b"),
    }
    PRI_CFG = {
        "high":   ("#fee2e2","#991b1b"),
        "medium": ("#fef3c7","#92400e"),
        "low":    ("#dcfce7","#166534"),
    }

    with tab1:
        st.markdown("#### 👥 Users")
        df = _q("SELECT id,name,email,role,dept,phone,CASE is_active WHEN 1 THEN 'Active' ELSE 'Inactive' END AS status,created_at FROM users ORDER BY created_at DESC")
        c1,c2,_ = st.columns([1,1,2])
        with c1: rf = st.selectbox("Role", ["All","citizen","admin","worker"], key="uf_r")
        with c2: qs = st.text_input("Search", placeholder="name or email", key="uf_s")
        if rf != "All": df = df[df["role"]==rf]
        if qs: df = df[df["name"].str.contains(qs,case=False,na=False)|df["email"].str.contains(qs,case=False,na=False)]
        st.caption(f"{len(df)} record(s)")
        _table(df, badge_cols={"role": lambda v: _badge(v, ROLE_CFG)}, mono_cols=["id"])
        st.download_button("⬇️ Export CSV", df.to_csv(index=False), "users.csv", "text/csv", key="dl_u")

    with tab2:
        st.markdown("#### 📋 Issues")
        df = _q("""
            SELECT i.id, i.title, i.category, i.priority, i.status,
                   u.name AS citizen, w.name AS worker,
                   i.address,
                   ROUND(i.lat,6) AS lat, ROUND(i.lng,6) AS lng,
                   CASE WHEN i.before_image IS NOT NULL THEN 'Yes' ELSE 'No' END AS has_photo,
                   CASE WHEN i.after_image  IS NOT NULL THEN 'Yes' ELSE 'No' END AS after_photo,
                   i.reported_at, i.assigned_at, i.resolved_at
            FROM issues i
            LEFT JOIN users u ON i.citizen_id=u.id
            LEFT JOIN users w ON i.worker_id=w.id
            ORDER BY i.reported_at DESC
        """)
        c1,c2,c3,c4 = st.columns(4)
        with c1: sf = st.selectbox("Status",   ["All","pending","assigned","resolved","rejected"], key="if_s")
        with c2: pf = st.selectbox("Priority", ["All","high","medium","low"], key="if_p")
        with c3:
            cats = ["All"] + sorted(df["category"].dropna().unique().tolist()) if not df.empty else ["All"]
            cf = st.selectbox("Category", cats, key="if_c")
        with c4: qs = st.text_input("Search", placeholder="title or address", key="if_q")
        if sf != "All": df = df[df["status"]==sf]
        if pf != "All": df = df[df["priority"]==pf]
        if cf != "All": df = df[df["category"]==cf]
        if qs: df = df[df["title"].str.contains(qs,case=False,na=False)|df["address"].str.contains(qs,case=False,na=False)]
        st.caption(f"{len(df)} record(s)")
        _table(df,
               badge_cols={"status":   lambda v: _badge(v, STATUS_CFG),
                           "priority": lambda v: _badge(v, PRI_CFG)},
               mono_cols=["id","lat","lng"])
        st.download_button("⬇️ Export CSV", df.to_csv(index=False), "issues.csv", "text/csv", key="dl_i")

    with tab3:
        st.markdown("#### 📅 Timeline / Activity Log")
        df = _q("SELECT id,issue_id,actor,text,created_at FROM timeline ORDER BY created_at DESC")
        qs = st.text_input("Search", placeholder="issue ID or activity text", key="tl_q")
        if qs: df = df[df["issue_id"].str.contains(qs,case=False,na=False)|df["text"].str.contains(qs,case=False,na=False)]
        st.caption(f"{len(df)} record(s)")
        _table(df, mono_cols=["id","issue_id"])
        st.download_button("⬇️ Export CSV", df.to_csv(index=False), "timeline.csv", "text/csv", key="dl_t")

    st.markdown("---")
    with st.expander("🔍 Schema Reference"):
        st.markdown("""
**users** — `id` · `name` · `email` · `password (SHA-256)` · `role (citizen/admin/worker)` · `dept` · `phone` · `is_active` · `created_at`

**issues** — `id` · `title` · `description` · `category` · `priority` · `status` · `citizen_id` · `worker_id` · `lat` · `lng` · `address` · `before_image (BLOB)` · `after_image (BLOB)` · `reported_at` · `assigned_at` · `resolved_at`

**timeline** — `id` · `issue_id` · `actor` · `text` · `color` · `created_at`
        """)
