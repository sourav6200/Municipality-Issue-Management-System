import streamlit as st
from utils.database import (get_issues, get_issue, get_stats, assign_worker,
                             reject_issue, get_workers, get_timeline, get_all_users,
                             set_user_active, update_user_role)
from utils.ui import (stat_cards, render_issue_card, render_timeline,
                      render_image, status_badge, priority_badge, category_chip,
                      fmt_date, gps_box)

CATEGORIES = ["All","Roads","Water","Electricity","Sanitation","Parks","Buildings","Drainage"]
DEPARTMENTS = ["Roads","Water","Electricity","Sanitation","Parks","Buildings","Drainage"]


def _detail(issue_id):
    user  = st.session_state["user"]
    issue = get_issue(issue_id)
    if not issue: st.error("Issue not found."); return

    c1, c2 = st.columns([4,1])
    with c1: st.markdown(f"### {issue['title']}")
    with c2:
        if st.button("← Back", key="adm_back"):
            st.session_state.pop("adm_view_id", None); st.rerun()

    st.markdown(
        f"{status_badge(issue['status'])} &nbsp; {priority_badge(issue['priority'])} &nbsp; {category_chip(issue['category'])}",
        unsafe_allow_html=True
    )
    st.markdown(f"<p style='color:#94a3b8;font-size:14px;margin-top:8px'>{issue['description']}</p>", unsafe_allow_html=True)
    st.markdown("---")

    c1, c2 = st.columns(2)
    with c1:
        st.markdown(f"**📍 Address:** {issue['address']}")
        st.markdown(f"**👤 Citizen:** {issue.get('citizen_name','—')}")
        st.markdown(f"**🗓️ Reported:** {fmt_date(issue['reported_at'])}")
        if issue.get("worker_name"):  st.markdown(f"**👷 Worker:** {issue['worker_name']} ({issue.get('worker_dept','—')})")
        if issue.get("assigned_at"):  st.markdown(f"**📌 Assigned:** {fmt_date(issue['assigned_at'])}")
        if issue.get("resolved_at"):  st.markdown(f"**✅ Resolved:** {fmt_date(issue['resolved_at'])}")
    with c2:
        gps_box(issue["lat"], issue["lng"])

    st.markdown("#### 📷 Photos")
    pc1, pc2 = st.columns(2)
    with pc1: render_image(issue.get("before_image"), "📸 Before", 200)
    with pc2: render_image(issue.get("after_image"),  "✅ After",  200)

    # ── Actions ──────────────────────────────────────────────────────────────
    if issue["status"] == "pending":
        st.markdown("---")
        st.markdown("#### 👷 Assign Worker")
        workers = get_workers()
        if not workers:
            st.warning("No workers registered yet.")
        else:
            opts = {f"{w['name']} — {w['dept']}": w for w in workers}
            sel  = st.selectbox("Select Worker", list(opts.keys()), key=f"wsel_{issue_id}")
            ac1, ac2 = st.columns(2)
            with ac1:
                if st.button("✓ Assign", type="primary", key=f"asgn_{issue_id}"):
                    w = opts[sel]
                    assign_worker(issue_id, w["id"], w["name"], w["dept"], user["name"])
                    st.success(f"Assigned to {w['name']}")
                    st.session_state.pop("adm_view_id", None); st.rerun()
            with ac2:
                with st.expander("✗ Reject Issue"):
                    reason = st.text_input("Reason for rejection *", key=f"rej_reason_{issue_id}")
                    if st.button("Confirm Reject", key=f"rej_{issue_id}"):
                        if not reason.strip():
                            st.error("Please provide a reason.")
                        else:
                            reject_issue(issue_id, user["name"], reason)
                            st.session_state.pop("adm_view_id", None); st.rerun()

    elif issue["status"] == "assigned":
        st.info(f"⏳ Awaiting resolution by **{issue.get('worker_name','worker')}**")
    elif issue["status"] == "resolved":
        st.success("✅ This issue has been resolved.")
    elif issue["status"] == "rejected":
        st.error("✗ This issue was rejected.")

    st.markdown("#### 📅 Timeline")
    render_timeline(get_timeline(issue_id))


def dashboard():
    if "adm_view_id" in st.session_state:
        _detail(st.session_state["adm_view_id"]); return
    st.markdown("## 🏠 Admin Dashboard")
    stat_cards(get_stats())
    st.markdown("#### 🟡 Pending — Need Assignment")
    pending = get_issues({"status":"Pending"})[:8]
    if not pending: st.success("✅ No pending issues.")
    for iss in pending:
        if render_issue_card(iss, "Assign Worker"):
            st.session_state["adm_view_id"] = iss["id"]; st.rerun()
    st.markdown("#### 📋 All Recent Issues")
    for iss in get_issues()[:8]:
        if render_issue_card(iss, "Manage"):
            st.session_state["adm_view_id"] = iss["id"]; st.rerun()


def all_issues():
    if "adm_view_id" in st.session_state:
        _detail(st.session_state["adm_view_id"]); return
    st.markdown("## 📋 All Issues")
    c1,c2,c3 = st.columns(3)
    with c1: sf = st.selectbox("Status",   ["All","Pending","Assigned","Resolved","Rejected"])
    with c2: cf = st.selectbox("Category", CATEGORIES)
    with c3: pf = st.selectbox("Priority", ["All","high","medium","low"], format_func=lambda x: x.upper() if x!="All" else x)
    issues = get_issues({"status":sf,"category":cf})
    if pf != "All": issues = [i for i in issues if i["priority"]==pf]
    st.caption(f"{len(issues)} issue(s)")
    if not issues: st.info("No issues found."); return
    for iss in issues:
        if render_issue_card(iss, "Manage"):
            st.session_state["adm_view_id"] = iss["id"]; st.rerun()


def workers_page():
    st.markdown("## 👷 Workers & User Management")
    tab1, tab2 = st.tabs(["👷 Workers", "👥 All Users"])

    with tab1:
        workers = get_workers()
        all_iss = get_issues()
        if not workers:
            st.info("No workers registered yet. Workers sign up via the Register page.")
        for w in workers:
            wi     = [i for i in all_iss if i["worker_id"]==w["id"]]
            active = sum(1 for i in wi if i["status"]=="assigned")
            done   = sum(1 for i in wi if i["status"]=="resolved")
            st.markdown(f"""
            <div style='background:#1e293b;border:1px solid #334155;border-radius:12px;
                        padding:14px 18px;margin-bottom:10px;'>
              <div style='display:flex;align-items:center;gap:14px;'>
                <div style='width:46px;height:46px;border-radius:50%;background:#1d4ed8;
                            display:flex;align-items:center;justify-content:center;font-size:20px;flex-shrink:0;'>👷</div>
                <div style='flex:1;'>
                  <div style='font-size:15px;font-weight:600;color:#f1f5f9;'>{w['name']}</div>
                  <div style='font-size:12px;color:#94a3b8;'>{w['dept']} Dept &nbsp;·&nbsp; {w['phone']} &nbsp;·&nbsp; {w['email']}</div>
                </div>
                <div style='text-align:right;'>
                  <div style='font-size:13px;color:#f59e0b;font-weight:600;'>{active} active</div>
                  <div style='font-size:12px;color:#22c55e;'>{done} resolved</div>
                  <div style='font-size:11px;color:#64748b;'>{len(wi)} total</div>
                </div>
              </div>
            </div>""", unsafe_allow_html=True)

    with tab2:
        users = get_all_users()
        st.caption(f"{len(users)} registered users")
        for u in users:
            role_clr = {"citizen":"#1d4ed8","admin":"#7e22ce","worker":"#15803d"}.get(u["role"],"#334155")
            role_txt = {"citizen":"#93c5fd","admin":"#d8b4fe","worker":"#86efac"}.get(u["role"],"#94a3b8")
            active_dot = "🟢" if u["is_active"] else "🔴"
            st.markdown(f"""
            <div style='background:#1e293b;border:1px solid #334155;border-radius:10px;
                        padding:12px 16px;margin-bottom:8px;display:flex;align-items:center;gap:12px;'>
              <div style='flex:1;'>
                <div style='font-size:14px;font-weight:600;color:#f1f5f9;'>{active_dot} {u['name']}</div>
                <div style='font-size:12px;color:#64748b;'>{u['email']} &nbsp;·&nbsp; {u['phone'] or '—'}</div>
              </div>
              <span style='background:{role_clr};color:{role_txt};padding:2px 10px;border-radius:20px;
                           font-size:11px;font-weight:700;text-transform:uppercase;'>{u['role']}</span>
              {"<span style='font-size:11px;color:#64748b;'>" + (u['dept'] or '') + "</span>" if u.get('dept') else ""}
            </div>""", unsafe_allow_html=True)

            if u["role"] != "admin":
                ec1, ec2, ec3 = st.columns([2,2,1])
                with ec1:
                    new_role = st.selectbox("Change role", ["citizen","worker"],
                                            index=0 if u["role"]=="citizen" else 1,
                                            key=f"role_{u['id']}")
                with ec2:
                    new_dept = st.selectbox("Dept (if worker)", ["—"]+["Roads","Water","Electricity","Sanitation","Parks","Buildings","Drainage"],
                                            key=f"dept_{u['id']}")
                with ec3:
                    st.markdown("<div style='height:28px'></div>", unsafe_allow_html=True)
                    if st.button("Update", key=f"upd_{u['id']}"):
                        update_user_role(u["id"], new_role, new_dept if new_dept!="—" else None)
                        st.rerun()
                tc1, tc2 = st.columns([1,5])
                with tc1:
                    lbl = "Deactivate" if u["is_active"] else "Activate"
                    if st.button(lbl, key=f"act_{u['id']}"):
                        set_user_active(u["id"], not u["is_active"])
                        st.rerun()


def analytics():
    import pandas as pd
    st.markdown("## 📊 Analytics")
    all_iss = get_issues()
    if not all_iss: st.info("No data yet."); return
    stat_cards(get_stats())
    from collections import Counter
    c1, c2 = st.columns(2)
    with c1:
        st.markdown("**By Category**")
        st.bar_chart(pd.DataFrame(Counter(i["category"] for i in all_iss).most_common(), columns=["Category","Count"]).set_index("Category"))
    with c2:
        st.markdown("**By Status**")
        st.bar_chart(pd.DataFrame(Counter(i["status"] for i in all_iss).most_common(), columns=["Status","Count"]).set_index("Status"))
    c3, c4 = st.columns(2)
    with c3:
        st.markdown("**By Priority**")
        st.bar_chart(pd.DataFrame(Counter(i["priority"] for i in all_iss).most_common(), columns=["Priority","Count"]).set_index("Priority"))
    with c4:
        total    = len(all_iss)
        resolved = sum(1 for i in all_iss if i["status"]=="resolved")
        rate     = round(resolved/total*100, 1) if total else 0
        st.markdown(f"""
        <div style='background:#1e293b;border:1px solid #334155;border-radius:12px;
                    padding:24px;text-align:center;margin-top:28px;'>
          <div style='font-size:42px;font-weight:800;color:#22c55e;'>{rate}%</div>
          <div style='font-size:14px;color:#94a3b8;margin-top:4px;'>Overall Resolution Rate</div>
          <div style='font-size:12px;color:#64748b;margin-top:2px;'>{resolved} of {total} issues resolved</div>
        </div>""", unsafe_allow_html=True)
