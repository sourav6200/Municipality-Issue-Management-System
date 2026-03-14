import streamlit as st
from utils.database import get_issues, get_issue, get_stats, create_issue, get_timeline
from utils.ui import (stat_cards, render_issue_card, render_timeline,
                      render_image, status_badge, priority_badge, category_chip,
                      fmt_date, image_to_bytes, gps_box)
from utils.gps_component import get_gps_component, clear_gps

CATEGORIES = ["Roads","Water","Electricity","Sanitation","Parks","Buildings","Drainage"]


def _detail(issue_id):
    issue = get_issue(issue_id)
    if not issue: st.error("Issue not found."); return
    c1, c2 = st.columns([4,1])
    with c1: st.markdown(f"### {issue['title']}")
    with c2:
        if st.button("← Back", key="cit_back"):
            st.session_state.pop("cit_view_id", None); st.rerun()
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
        if issue.get("assigned_at"): st.markdown(f"**📌 Assigned:** {fmt_date(issue['assigned_at'])}")
        if issue.get("resolved_at"): st.markdown(f"**✅ Resolved:** {fmt_date(issue['resolved_at'])}")
        if issue.get("worker_name"): st.markdown(f"**👷 Worker:** {issue['worker_name']}")
    with c2:
        gps_box(issue["lat"], issue["lng"])
    st.markdown("#### 📷 Photos")
    pc1, pc2 = st.columns(2)
    with pc1: render_image(issue.get("before_image"), "📸 Before", 200)
    with pc2: render_image(issue.get("after_image"),  "✅ After",  200)
    st.markdown("#### 📅 Timeline")
    render_timeline(get_timeline(issue_id))


def dashboard():
    user = st.session_state["user"]
    if "cit_view_id" in st.session_state:
        _detail(st.session_state["cit_view_id"]); return
    st.markdown("## 🏠 Dashboard")
    st.markdown(f"Welcome, **{user['name']}**")
    stat_cards(get_stats({"citizen_id": user["id"]}))
    st.markdown("#### Recent Reports")
    for iss in get_issues({"citizen_id": user["id"]})[:5]:
        if render_issue_card(iss, "View Details"):
            st.session_state["cit_view_id"] = iss["id"]; st.rerun()
    if not get_issues({"citizen_id": user["id"]}):
        st.info("No issues reported yet. Use **Report Issue** in the sidebar.")


def my_reports():
    user = st.session_state["user"]
    if "cit_view_id" in st.session_state:
        _detail(st.session_state["cit_view_id"]); return
    st.markdown("## 📋 My Reports")
    c1, c2 = st.columns(2)
    with c1: sf = st.selectbox("Status", ["All","Pending","Assigned","Resolved","Rejected"])
    with c2: cf = st.selectbox("Category", ["All"] + CATEGORIES)
    issues = get_issues({"citizen_id": user["id"], "status": sf, "category": cf})
    st.caption(f"{len(issues)} issue(s)")
    if not issues: st.info("No issues found."); return
    for iss in issues:
        if render_issue_card(iss, "View Details"):
            st.session_state["cit_view_id"] = iss["id"]; st.rerun()


def report_issue():
    user = st.session_state["user"]
    st.markdown("## 📍 Report a New Issue")

    st.markdown("### Step 1 — 📡 Capture Your Location")
    st.markdown("<p style='color:#94a3b8;font-size:13px;'>Your real-time GPS location is required to map the issue.</p>", unsafe_allow_html=True)
    coords = get_gps_component(key_prefix="rep_gps")

    with st.expander("⌨️ Enter coordinates manually"):
        mc1, mc2 = st.columns(2)
        with mc1: mlat = st.number_input("Latitude",  value=0.0, format="%.6f", step=0.000001, key="rep_mlat")
        with mc2: mlng = st.number_input("Longitude", value=0.0, format="%.6f", step=0.000001, key="rep_mlng")
        if st.button("Use Manual Coordinates", key="rep_manual_btn"):
            st.session_state["rep_gps_lat"] = mlat
            st.session_state["rep_gps_lng"] = mlng
            st.session_state["rep_gps_acc"] = 0
            st.rerun()

    gps_ok  = coords is not None
    fin_lat = coords["lat"] if gps_ok else 0.0
    fin_lng = coords["lng"] if gps_ok else 0.0

    st.markdown("---")
    st.markdown("### Step 2 — 📷 Take a Photo")
    st.markdown("<p style='color:#94a3b8;font-size:13px;'>A clear photo of the problem is required.</p>", unsafe_allow_html=True)
    photo = st.file_uploader("Upload / Take Photo *", type=["jpg","jpeg","png","webp"], key="rep_photo")
    if photo: st.image(photo, use_container_width=True)

    st.markdown("---")
    st.markdown("### Step 3 — 📝 Issue Details")

    with st.form("rep_form", clear_on_submit=True):
        title = st.text_input("Issue Title *", placeholder="e.g. Large pothole on Main Road")
        desc  = st.text_area("Description *", placeholder="Describe the problem in detail...", height=100)
        c1, c2 = st.columns(2)
        with c1: cat = st.selectbox("Category *", CATEGORIES)
        with c2: pri = st.selectbox("Priority *", ["high","medium","low"], format_func=str.upper)
        addr = st.text_input("Address / Landmark *", placeholder="e.g. Near City Hospital, Ring Road")

        if gps_ok:
            st.markdown(f'<div class="gps-box">📡 GPS Ready: {fin_lat:.6f}, {fin_lng:.6f}</div>', unsafe_allow_html=True)
        else:
            st.warning("⚠️ GPS not captured — complete Step 1 or enter manually.")

        sub = st.form_submit_button("🚀 Submit Report", use_container_width=True, type="primary")

    if sub:
        errs = []
        if not title.strip(): errs.append("Title is required.")
        if not desc.strip():  errs.append("Description is required.")
        if not addr.strip():  errs.append("Address is required.")
        if not gps_ok:        errs.append("GPS location is required.")
        if not photo:         errs.append("Photo is required.")
        if errs:
            for e in errs: st.error(e)
            return
        issue_id = create_issue(
            title=title.strip(), description=desc.strip(),
            category=cat, priority=pri, citizen_id=user["id"],
            lat=fin_lat, lng=fin_lng, address=addr.strip(),
            before_image_bytes=image_to_bytes(photo),
            citizen_name=user["name"]
        )
        clear_gps("rep_gps")
        st.success(f"✅ Issue submitted! ID: **{issue_id}**")
        st.balloons()
