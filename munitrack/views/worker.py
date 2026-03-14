import streamlit as st
import math
from utils.database import get_issues, get_issue, get_stats, resolve_issue, get_timeline
from utils.ui import (stat_cards, render_issue_card, render_timeline,
                      render_image, status_badge, priority_badge, category_chip,
                      fmt_date, image_to_bytes, gps_box)
from utils.gps_component import get_gps_component, clear_gps


def _detail(issue_id):
    user  = st.session_state["user"]
    issue = get_issue(issue_id)
    if not issue: st.error("Task not found."); return

    c1, c2 = st.columns([4,1])
    with c1: st.markdown(f"### {issue['title']}")
    with c2:
        if st.button("← Back", key="wrk_back"):
            st.session_state.pop("wrk_view_id", None)
            clear_gps("res_gps"); st.rerun()

    st.markdown(
        f"{status_badge(issue['status'])} &nbsp; {priority_badge(issue['priority'])} &nbsp; {category_chip(issue['category'])}",
        unsafe_allow_html=True
    )
    st.markdown(f"<p style='color:#94a3b8;font-size:14px;margin-top:8px'>{issue['description']}</p>", unsafe_allow_html=True)
    st.markdown("---")

    c1, c2 = st.columns(2)
    with c1:
        st.markdown(f"**📍 Address:** {issue['address']}")
        st.markdown(f"**🗓️ Reported:** {fmt_date(issue['reported_at'])}")
        st.markdown(f"**📌 Assigned:** {fmt_date(issue.get('assigned_at'))}")
        if issue.get("resolved_at"): st.markdown(f"**✅ Resolved:** {fmt_date(issue['resolved_at'])}")
    with c2:
        st.markdown("**Original Issue Location:**")
        gps_box(issue["lat"], issue["lng"])

    st.markdown("#### 📷 Photos")
    pc1, pc2 = st.columns(2)
    with pc1: render_image(issue.get("before_image"), "📸 Before", 200)
    with pc2: render_image(issue.get("after_image"),  "✅ After",  200)

    if issue["status"] == "assigned" and issue["worker_id"] == user["id"]:
        st.markdown("---")
        st.markdown("### ✅ Submit Resolution")

        st.markdown("#### Step 1 — 📡 Capture Your Current Location")
        st.markdown("<p style='color:#94a3b8;font-size:13px;'>Must be at the site when capturing GPS. This verifies on-site presence.</p>", unsafe_allow_html=True)
        res_coords = get_gps_component(key_prefix="res_gps")

        with st.expander("⌨️ Enter coordinates manually"):
            rc1, rc2 = st.columns(2)
            with rc1: rlat = st.number_input("Latitude",  value=float(issue["lat"]), format="%.6f", step=0.000001, key="res_mlat")
            with rc2: rlng = st.number_input("Longitude", value=float(issue["lng"]), format="%.6f", step=0.000001, key="res_mlng")
            if st.button("Use Manual Coordinates", key="res_manual_btn"):
                st.session_state["res_gps_lat"] = rlat
                st.session_state["res_gps_lng"] = rlng
                st.session_state["res_gps_acc"] = 0
                st.rerun()

        gps_ok = res_coords is not None
        if gps_ok:
            dist = math.sqrt((res_coords["lat"]-issue["lat"])**2 + (res_coords["lng"]-issue["lng"])**2) * 111000
            if dist > 500:
                st.warning(f"⚠️ You are ~{dist:.0f}m from the reported location. Ensure you are at the correct site.")

        st.markdown("---")
        st.markdown("#### Step 2 — 📷 Upload After-Resolution Photo")
        after = st.file_uploader("After-Resolution Photo *", type=["jpg","jpeg","png","webp"], key=f"after_{issue_id}")
        if after: st.image(after, use_container_width=True)

        st.markdown("---")
        st.markdown("#### Step 3 — Submit")

        with st.form("res_form"):
            remarks = st.text_area("Remarks (optional)", placeholder="What was done, materials used, time taken...", height=80)
            checks_html = "".join([
                f"<div style='display:flex;align-items:center;gap:8px;margin-bottom:5px;'>"
                f"<span style='color:{'#22c55e' if ok else '#ef4444'};font-size:15px;'>{'✓' if ok else '✗'}</span>"
                f"<span style='font-size:13px;color:{'#86efac' if ok else '#fca5a5'}'>{lbl}</span></div>"
                for lbl, ok in [("📡 GPS Location captured", gps_ok), ("📷 After photo uploaded", after is not None)]
            ])
            st.markdown(
                f"<div style='background:#1e293b;border:1px solid #334155;border-radius:10px;padding:12px 16px;margin-bottom:10px;'>"
                f"<div style='font-size:11px;font-weight:700;color:#64748b;text-transform:uppercase;letter-spacing:.5px;margin-bottom:8px;'>Checklist</div>"
                f"{checks_html}</div>", unsafe_allow_html=True
            )
            sub = st.form_submit_button("✅ Submit Resolution", type="primary", use_container_width=True)

        if sub:
            errs = []
            if not gps_ok: errs.append("GPS location is required. Capture it in Step 1.")
            if not after:  errs.append("After-resolution photo is required.")
            if errs:
                for e in errs: st.error(e)
                return
            resolve_issue(issue_id, user["name"], image_to_bytes(after))
            clear_gps("res_gps")
            st.success("🎉 Issue resolved! Great work.")
            st.balloons()
            st.session_state.pop("wrk_view_id", None); st.rerun()

    elif issue["status"] == "resolved":
        st.success("✅ Already resolved.")

    st.markdown("#### 📅 Timeline")
    render_timeline(get_timeline(issue_id))


def dashboard():
    user = st.session_state["user"]
    if "wrk_view_id" in st.session_state:
        _detail(st.session_state["wrk_view_id"]); return
    st.markdown("## 🏠 Worker Dashboard")
    st.markdown(f"Welcome, **{user['name']}** — {user.get('dept','')} Dept.")
    stat_cards(get_stats({"worker_id": user["id"]}))
    active = get_issues({"worker_id":user["id"],"status":"Assigned"})
    if active:
        st.markdown("#### 🔧 Active Tasks")
        for iss in active:
            if render_issue_card(iss, "Resolve Issue"):
                st.session_state["wrk_view_id"] = iss["id"]; st.rerun()
    else:
        st.success("No active tasks right now.")
    st.markdown("#### Recent Tasks")
    for iss in get_issues({"worker_id":user["id"]})[:5]:
        if render_issue_card(iss, "View Details"):
            st.session_state["wrk_view_id"] = iss["id"]; st.rerun()


def my_tasks():
    user = st.session_state["user"]
    if "wrk_view_id" in st.session_state:
        _detail(st.session_state["wrk_view_id"]); return
    st.markdown("## 🔧 My Tasks")
    sf = st.selectbox("Filter", ["All","Assigned","Resolved"])
    tasks = get_issues({"worker_id":user["id"],"status":sf})
    st.caption(f"{len(tasks)} task(s)")
    if not tasks: st.info("No tasks found."); return
    for iss in tasks:
        if render_issue_card(iss, "Resolve Issue" if iss["status"]=="assigned" else "View Details"):
            st.session_state["wrk_view_id"] = iss["id"]; st.rerun()
