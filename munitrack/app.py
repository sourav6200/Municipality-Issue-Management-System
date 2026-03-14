import streamlit as st
from utils.database import init_db
from utils.auth import login_page
from views import citizen, admin, worker, db_viewer

st.set_page_config(
    page_title="waste management",
    page_icon="🏛️",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');
html,body,[class*="css"]{font-family:'Inter',sans-serif}
#MainMenu,footer,header{visibility:hidden}
section[data-testid="stSidebar"]{background:#0a1628!important;border-right:1px solid #1e3a5f}
section[data-testid="stSidebar"] .stRadio label{color:#94a3b8!important;font-size:14px}
.stButton>button{border-radius:8px!important;font-weight:500!important}
.badge-pending  {background:#fef3c7;color:#92400e;padding:3px 10px;border-radius:20px;font-size:12px;font-weight:600}
.badge-assigned {background:#dbeafe;color:#1e40af;padding:3px 10px;border-radius:20px;font-size:12px;font-weight:600}
.badge-resolved {background:#dcfce7;color:#166534;padding:3px 10px;border-radius:20px;font-size:12px;font-weight:600}
.badge-rejected {background:#fee2e2;color:#991b1b;padding:3px 10px;border-radius:20px;font-size:12px;font-weight:600}
.gps-box{background:#0d2137;border:1.5px solid #1e3a5f;border-radius:8px;padding:10px 14px;
         font-family:monospace;color:#22c55e;font-size:13px;display:inline-block;margin:4px 0}
.strength-wrap{height:4px;background:#334155;border-radius:4px;margin:6px 0 2px;overflow:hidden}
.strength-bar{height:100%;border-radius:4px}
</style>
""", unsafe_allow_html=True)

init_db()

if "user" not in st.session_state:
    login_page()
    st.stop()

user = st.session_state["user"]

# ── Sidebar ───────────────────────────────────────────────────────────────────
with st.sidebar:
    role_cfg = {
        "citizen": ("#1d4ed8", "#93c5fd"),
        "admin":   ("#7e22ce", "#d8b4fe"),
        "worker":  ("#15803d", "#86efac"),
    }
    rbg, rclr = role_cfg.get(user["role"], ("#334155", "#94a3b8"))

    st.markdown(f"""
    <div style='padding:14px 0 18px'>
      <div style='font-size:20px;font-weight:800;color:#f1f5f9;letter-spacing:-0.5px'>🏛️ MuniTrack</div>
      <div style='font-size:11px;color:#475569;margin-top:1px'>Municipality Issue Manager</div>
    </div>
    <div style='background:#1e293b;border:1px solid #334155;border-radius:10px;
                padding:12px 14px;margin-bottom:18px'>
      <div style='font-size:13px;font-weight:600;color:#f1f5f9'>{user['name']}</div>
      <div style='font-size:11px;color:#64748b;margin-top:1px'>{user['email']}</div>
      <div style='margin-top:7px'>
        <span style='background:{rbg};color:{rclr};padding:3px 10px;border-radius:20px;
                     font-size:11px;font-weight:700;text-transform:uppercase;'>
          {user['role']}
        </span>
        {"<span style='margin-left:6px;font-size:11px;color:#64748b;'>" + (user.get('dept') or '') + "</span>" if user.get('dept') else ""}
      </div>
    </div>
    """, unsafe_allow_html=True)

    if user["role"] == "citizen":
        nav = st.radio("nav", ["🏠 Dashboard", "📋 My Reports", "📍 Report Issue"],
                       label_visibility="collapsed")
    elif user["role"] == "admin":
        nav = st.radio("nav", ["🏠 Dashboard", "📋 All Issues", "👷 Workers",
                               "📊 Analytics", "🗄️ Database"],
                       label_visibility="collapsed")
    else:
        nav = st.radio("nav", ["🏠 Dashboard", "🔧 My Tasks"],
                       label_visibility="collapsed")

    st.markdown("<div style='height:30px'></div>", unsafe_allow_html=True)
    if st.button("🚪 Sign Out", use_container_width=True):
        for k in list(st.session_state.keys()):
            del st.session_state[k]
        st.rerun()

# ── Route ─────────────────────────────────────────────────────────────────────
if user["role"] == "citizen":
    if   "Dashboard"     in nav: citizen.dashboard()
    elif "My Reports"    in nav: citizen.my_reports()
    elif "Report Issue"  in nav: citizen.report_issue()

elif user["role"] == "admin":
    if   "Dashboard"  in nav: admin.dashboard()
    elif "All Issues" in nav: admin.all_issues()
    elif "Workers"    in nav: admin.workers_page()
    elif "Analytics"  in nav: admin.analytics()
    elif "Database"   in nav: db_viewer.database_view()

elif user["role"] == "worker":
    if   "Dashboard" in nav: worker.dashboard()
    elif "My Tasks"  in nav: worker.my_tasks()
