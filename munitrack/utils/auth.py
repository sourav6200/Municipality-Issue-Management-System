import streamlit as st
import re
import time
from utils.database import (
    authenticate, register_user, create_first_admin,
    has_any_admin, email_exists, save_otp, verify_otp, cleanup_expired_otps
)
from utils.otp_sender import generate_otp, send_otp_email

DEPARTMENTS = ["Roads", "Water", "Electricity", "Sanitation", "Parks", "Buildings", "Drainage"]

def _valid_email(e):  return bool(re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", e.strip()))
def _valid_phone(p):  return 7 <= len(re.sub(r"\D", "", p)) <= 15


# ── Shared page header ────────────────────────────────────────────────────────

def _header():
    st.markdown("""
    <style>
    #MainMenu,footer,header{visibility:hidden}
    div[data-testid="stTabs"] button{font-size:15px!important;font-weight:600!important;padding:10px 24px!important}
    .strength-wrap{height:4px;background:#334155;border-radius:4px;margin:6px 0 2px;overflow:hidden}
    .strength-bar{height:100%;border-radius:4px}
    .otp-digit-row{display:flex;gap:10px;justify-content:center;margin:16px 0}
    </style>
    <div style="text-align:center;padding:32px 0 20px">
      <div style="font-size:48px;margin-bottom:8px">🏛️</div>
      <div style="font-size:26px;font-weight:800;color:#f1f5f9;letter-spacing:-0.5px">MuniTrack</div>
      <div style="font-size:13px;color:#64748b;margin-top:4px">Municipality Issue Management System</div>
    </div>
    """, unsafe_allow_html=True)


# ── First-run admin setup ─────────────────────────────────────────────────────

def _first_run_setup():
    st.markdown("""
    <div style="background:#1e3a5f;border:1px solid #2563eb;border-radius:12px;
                padding:16px 20px;margin-bottom:20px;">
      <div style="font-size:15px;font-weight:700;color:#93c5fd;margin-bottom:4px">⚙️ First-Time Setup</div>
      <div style="font-size:13px;color:#60a5fa;">
        No administrator account exists yet. Create the first admin account to get started.
      </div>
    </div>
    """, unsafe_allow_html=True)

    with st.form("first_admin_form"):
        name  = st.text_input("Full Name *",        placeholder="Your full name")
        email = st.text_input("Email Address *",     placeholder="admin@municipality.gov.in")
        phone = st.text_input("Phone Number *",      placeholder="9800000000")
        pw1   = st.text_input("Password *",          type="password", placeholder="Minimum 8 characters")
        pw2   = st.text_input("Confirm Password *",  type="password", placeholder="Re-enter password")
        sub   = st.form_submit_button("Create Admin Account", type="primary", use_container_width=True)

    if sub:
        errs = []
        if not name.strip():        errs.append("Full name is required.")
        if not _valid_email(email): errs.append("Enter a valid email address.")
        if not _valid_phone(phone): errs.append("Enter a valid phone number.")
        if len(pw1) < 8:            errs.append("Password must be at least 8 characters.")
        if pw1 != pw2:              errs.append("Passwords do not match.")
        if errs:
            for e in errs: st.error(e)
            return
        ok, result = create_first_admin(name, email, pw1, phone)
        if ok:
            st.success("Admin account created! Logging you in…")
            st.session_state["user"] = result
            st.rerun()
        else:
            st.error(result)


# ── Login tab ─────────────────────────────────────────────────────────────────

def _login_tab():
    _, col, _ = st.columns([1, 5, 1])
    with col:
        email    = st.text_input("Email Address", placeholder="you@example.com", key="li_email")
        password = st.text_input("Password", type="password", placeholder="••••••••", key="li_pass")
        st.markdown("<div style='height:4px'></div>", unsafe_allow_html=True)
        if st.button("Sign In", use_container_width=True, type="primary", key="li_btn"):
            if not email.strip() or not password:
                st.error("Please enter your email and password.")
            else:
                user = authenticate(email, password)
                if user:
                    st.session_state["user"] = user
                    st.rerun()
                else:
                    st.error("Incorrect email or password.")
        st.markdown(
            "<p style='text-align:center;font-size:13px;color:#64748b;margin-top:20px;'>"
            "Don't have an account? Switch to the <b>Register</b> tab.</p>",
            unsafe_allow_html=True
        )


# ── OTP helpers ───────────────────────────────────────────────────────────────

def _otp_cooldown_ok(email: str) -> tuple[bool, int]:
    """Returns (can_send, seconds_remaining)."""
    last_sent = st.session_state.get("otp_sent_at", 0)
    elapsed   = time.time() - last_sent
    cooldown  = 60  # seconds between resends
    if elapsed < cooldown:
        return False, int(cooldown - elapsed)
    return True, 0


def _send_otp_flow(email: str, name: str):
    """Generate, save and email OTP. Show result in UI."""
    otp = generate_otp(6)
    save_otp(email, otp, purpose="register")
    ok, msg = send_otp_email(email, otp, name=name, purpose="register")

    st.session_state["otp_sent_at"]    = time.time()
    st.session_state["otp_sent_email"] = email.strip().lower()

    if ok:
        st.session_state["otp_delivery"] = "email"
        st.success(f"✅ OTP sent to **{email}**. Check your inbox (and spam folder).")
    elif msg == "NO_SMTP":
        # No SMTP configured — show OTP on screen for development/testing
        st.session_state["otp_delivery"] = "screen"
        st.session_state["dev_otp"]      = otp
    else:
        st.session_state["otp_delivery"] = "failed"
        st.error(f"Could not send email: {msg}")


def _otp_status_banner():
    """Show current OTP delivery status banner."""
    delivery = st.session_state.get("otp_delivery")
    email    = st.session_state.get("otp_sent_email", "")
    if delivery == "email":
        st.markdown(f"""
        <div style="background:#052e16;border:1.5px solid #16a34a;border-radius:10px;
                    padding:12px 16px;margin:10px 0;">
          <div style="font-size:13px;font-weight:700;color:#22c55e;">📧 OTP Sent via Email</div>
          <div style="font-size:12px;color:#86efac;margin-top:3px;">
            A 6-digit OTP was sent to <b>{email}</b>.<br>
            Check your inbox and spam folder. Valid for <b>10 minutes</b>.
          </div>
        </div>
        """, unsafe_allow_html=True)
    elif delivery == "screen":
        dev_otp = st.session_state.get("dev_otp", "")
        st.markdown(f"""
        <div style="background:#1c1400;border:1.5px solid #f59e0b;border-radius:10px;
                    padding:14px 16px;margin:10px 0;">
          <div style="font-size:13px;font-weight:700;color:#f59e0b;">⚙️ Development Mode — No SMTP Configured</div>
          <div style="font-size:12px;color:#fcd34d;margin-top:4px;line-height:1.6;">
            Configure <code>smtp_host</code>, <code>smtp_user</code>, <code>smtp_password</code>
            in <code>.streamlit/secrets.toml</code> to send real emails.<br><br>
            Your OTP for testing:
          </div>
          <div style="font-size:36px;font-weight:800;color:#fbbf24;letter-spacing:10px;
                      font-family:monospace;text-align:center;margin-top:10px;padding:12px;
                      background:#0a0a00;border-radius:8px;border:1px dashed #f59e0b;">
            {dev_otp}
          </div>
          <div style="font-size:11px;color:#92400e;margin-top:6px;text-align:center;">
            ⚠️ In production, this OTP will be sent by email and NOT shown here.
          </div>
        </div>
        """, unsafe_allow_html=True)


# ── Registration: Step 1 — fill details ──────────────────────────────────────

def _reg_step1():
    """Collect user details and send OTP."""
    _, col, _ = st.columns([1, 5, 1])
    with col:
        # Progress indicator
        st.markdown("""
        <div style="display:flex;align-items:center;gap:8px;margin-bottom:20px;">
          <div style="width:28px;height:28px;border-radius:50%;background:#3b82f6;
                      display:flex;align-items:center;justify-content:center;
                      font-size:13px;font-weight:700;color:#fff;">1</div>
          <div style="flex:1;height:2px;background:#334155;"></div>
          <div style="width:28px;height:28px;border-radius:50%;background:#334155;
                      display:flex;align-items:center;justify-content:center;
                      font-size:13px;font-weight:700;color:#64748b;">2</div>
          <div style="flex:1;height:2px;background:#334155;"></div>
          <div style="width:28px;height:28px;border-radius:50%;background:#334155;
                      display:flex;align-items:center;justify-content:center;
                      font-size:13px;font-weight:700;color:#64748b;">3</div>
        </div>
        <p style="font-size:13px;color:#64748b;margin-bottom:14px;">Step 1 of 3 — Enter your details</p>
        """, unsafe_allow_html=True)

        # Role cards
        st.markdown("<p style='font-size:12px;font-weight:700;color:#94a3b8;text-transform:uppercase;letter-spacing:.5px;margin-bottom:8px;'>Select Role</p>", unsafe_allow_html=True)
        if "reg_role" not in st.session_state:
            st.session_state["reg_role"] = "Citizen"

        rc1, rc2 = st.columns(2)
        for col_obj, rname, icon, rdesc in [
            (rc1, "Citizen", "👤", "Report local issues"),
            (rc2, "Worker",  "🔧", "Resolve assigned tasks"),
        ]:
            with col_obj:
                sel    = st.session_state["reg_role"] == rname
                border = "#3b82f6" if sel else "#334155"
                bg     = "rgba(59,130,246,.12)" if sel else "#1e293b"
                st.markdown(
                    f"<div style='border:2px solid {border};border-radius:12px;background:{bg};"
                    f"padding:14px 10px;text-align:center;'>"
                    f"<div style='font-size:26px'>{icon}</div>"
                    f"<div style='font-size:13px;font-weight:700;color:#f1f5f9'>{'✓ ' if sel else ''}{rname}</div>"
                    f"<div style='font-size:11px;color:#64748b;margin-top:2px'>{rdesc}</div>"
                    f"</div>", unsafe_allow_html=True
                )
                if st.button(f"Select {rname}", key=f"pick_{rname}", use_container_width=True):
                    st.session_state["reg_role"] = rname
                    st.rerun()

        role = st.session_state["reg_role"].lower()
        st.markdown("<div style='height:12px'></div>", unsafe_allow_html=True)

        st.markdown("**Personal Information**")
        name  = st.text_input("Full Name *",  placeholder="e.g. Amit Kumar", key="rg_name")
        c1,c2 = st.columns(2)
        with c1: email = st.text_input("Email Address *", placeholder="you@example.com", key="rg_email")
        with c2: phone = st.text_input("Phone Number *",  placeholder="9800000000",      key="rg_phone")

        dept = None
        if role == "worker":
            st.markdown("**Department**")
            dept = st.selectbox("Department *", DEPARTMENTS, key="rg_dept")

        st.markdown("**Set Password**")
        p1,p2 = st.columns(2)
        with p1: pw1 = st.text_input("Password *",         type="password", placeholder="Min 8 chars", key="rg_pw1")
        with p2: pw2 = st.text_input("Confirm Password *", type="password", placeholder="Re-enter",    key="rg_pw2")

        if pw1:
            score = sum([len(pw1)>=8, len(pw1)>=12,
                         bool(re.search(r"[A-Z]",pw1)), bool(re.search(r"\d",pw1)),
                         bool(re.search(r"[^A-Za-z0-9]",pw1))])
            clr = ["#ef4444","#f59e0b","#f59e0b","#22c55e","#22c55e"][min(score,4)]
            lbl = ["Weak","Fair","Good","Strong","Very Strong"][min(score,4)]
            st.markdown(
                f"<div class='strength-wrap'><div class='strength-bar' style='width:{int(score/5*100)}%;background:{clr};'></div></div>"
                f"<span style='font-size:11px;color:{clr};'>{lbl}</span>",
                unsafe_allow_html=True
            )
        if pw2 and pw1 != pw2:
            st.markdown("<p style='color:#ef4444;font-size:12px;'>Passwords do not match.</p>", unsafe_allow_html=True)

        st.markdown("<div style='height:6px'></div>", unsafe_allow_html=True)
        agreed = st.checkbox("I confirm my information is accurate and will be used for municipality services only.", key="rg_agree")

        if st.button("Send OTP to Email →", use_container_width=True, type="primary", key="rg_send_otp"):
            errs = []
            if not name.strip():          errs.append("Full name is required.")
            if not _valid_email(email):   errs.append("Enter a valid email address.")
            if not _valid_phone(phone):   errs.append("Enter a valid phone number.")
            if len(pw1) < 8:              errs.append("Password must be at least 8 characters.")
            if pw1 != pw2:                errs.append("Passwords do not match.")
            if not agreed:                errs.append("Please accept the terms.")
            if role == "worker" and not dept: errs.append("Select your department.")
            if email_exists(email):       errs.append("An account with this email already exists.")
            if errs:
                for e in errs: st.error(e); return

            # Cooldown check
            can_send, wait = _otp_cooldown_ok(email)
            if not can_send:
                st.warning(f"Please wait {wait}s before requesting a new OTP.")
                return

            # Save pending registration data
            st.session_state["pending_reg"] = {
                "name": name.strip(), "email": email.strip().lower(),
                "phone": phone.strip(), "role": role, "dept": dept, "password": pw1,
            }
            st.session_state["reg_step"] = 2
            _send_otp_flow(email, name)
            st.rerun()

        st.markdown(
            "<p style='text-align:center;font-size:13px;color:#64748b;margin-top:16px;'>"
            "Already have an account? Switch to the <b>Login</b> tab.</p>",
            unsafe_allow_html=True
        )


# ── Registration: Step 2 — verify OTP ────────────────────────────────────────

def _reg_step2():
    """Show OTP input and verify."""
    pending = st.session_state.get("pending_reg", {})
    email   = pending.get("email", "")

    _, col, _ = st.columns([1, 5, 1])
    with col:
        # Progress indicator
        st.markdown("""
        <div style="display:flex;align-items:center;gap:8px;margin-bottom:20px;">
          <div style="width:28px;height:28px;border-radius:50%;background:#22c55e;
                      display:flex;align-items:center;justify-content:center;font-size:13px;font-weight:700;color:#fff;">✓</div>
          <div style="flex:1;height:2px;background:#22c55e;"></div>
          <div style="width:28px;height:28px;border-radius:50%;background:#3b82f6;
                      display:flex;align-items:center;justify-content:center;font-size:13px;font-weight:700;color:#fff;">2</div>
          <div style="flex:1;height:2px;background:#334155;"></div>
          <div style="width:28px;height:28px;border-radius:50%;background:#334155;
                      display:flex;align-items:center;justify-content:center;font-size:13px;font-weight:700;color:#64748b;">3</div>
        </div>
        <p style="font-size:13px;color:#64748b;margin-bottom:6px;">Step 2 of 3 — Verify your email</p>
        """, unsafe_allow_html=True)

        _otp_status_banner()

        st.markdown(f"""
        <div style="background:#1e293b;border:1px solid #334155;border-radius:10px;
                    padding:14px 16px;margin:12px 0 16px;">
          <div style="font-size:13px;color:#94a3b8;">Verifying email address:</div>
          <div style="font-size:15px;font-weight:700;color:#f1f5f9;margin-top:3px;">📧 {email}</div>
        </div>
        """, unsafe_allow_html=True)

        st.markdown("**Enter the 6-digit OTP**")
        otp_input = st.text_input(
            "OTP Code", placeholder="Enter 6-digit OTP",
            max_chars=6, key="otp_input",
            help="Check your email inbox. Also check spam/junk folder."
        )

        # Live format hint
        if otp_input and len(otp_input) < 6:
            st.markdown(
                f"<p style='font-size:12px;color:#64748b;'>{len(otp_input)}/6 digits entered</p>",
                unsafe_allow_html=True
            )

        c1, c2 = st.columns(2)
        with c1:
            verify_btn = st.button("✓ Verify OTP", use_container_width=True, type="primary", key="otp_verify_btn")
        with c2:
            back_btn = st.button("← Go Back", use_container_width=True, key="otp_back_btn")

        if back_btn:
            st.session_state["reg_step"] = 1
            st.session_state.pop("pending_reg", None)
            st.session_state.pop("otp_delivery", None)
            st.session_state.pop("dev_otp", None)
            st.rerun()

        if verify_btn:
            if not otp_input.strip():
                st.error("Please enter the OTP.")
                return
            if len(otp_input.strip()) != 6 or not otp_input.strip().isdigit():
                st.error("OTP must be exactly 6 digits.")
                return
            cleanup_expired_otps()
            ok, reason = verify_otp(email, otp_input.strip(), purpose="register")
            if ok:
                st.session_state["reg_step"] = 3
                st.rerun()
            else:
                st.error(f"❌ {reason}")

        # Resend OTP
        st.markdown("<div style='height:8px'></div>", unsafe_allow_html=True)
        can_send, wait = _otp_cooldown_ok(email)
        if can_send:
            if st.button("📨 Resend OTP", key="otp_resend", use_container_width=True):
                _send_otp_flow(email, pending.get("name",""))
                st.rerun()
        else:
            st.markdown(
                f"<p style='font-size:12px;color:#64748b;text-align:center;'>"
                f"Resend available in {wait}s</p>",
                unsafe_allow_html=True
            )


# ── Registration: Step 3 — account created ───────────────────────────────────

def _reg_step3():
    """OTP verified — create the account and log in."""
    pending = st.session_state.get("pending_reg", {})
    if not pending:
        st.session_state["reg_step"] = 1
        st.rerun()
        return

    # Create the account
    ok, result = register_user(
        name=pending["name"], email=pending["email"],
        password=pending["password"], role=pending["role"],
        phone=pending["phone"], dept=pending.get("dept")
    )

    # Clean up registration state
    for k in ["pending_reg","reg_step","otp_delivery","dev_otp","otp_sent_at","otp_sent_email"]:
        st.session_state.pop(k, None)

    if ok:
        _, col, _ = st.columns([1, 5, 1])
        with col:
            st.markdown("""
            <div style="display:flex;align-items:center;gap:8px;margin-bottom:20px;">
              <div style="width:28px;height:28px;border-radius:50%;background:#22c55e;display:flex;align-items:center;justify-content:center;font-size:13px;font-weight:700;color:#fff;">✓</div>
              <div style="flex:1;height:2px;background:#22c55e;"></div>
              <div style="width:28px;height:28px;border-radius:50%;background:#22c55e;display:flex;align-items:center;justify-content:center;font-size:13px;font-weight:700;color:#fff;">✓</div>
              <div style="flex:1;height:2px;background:#22c55e;"></div>
              <div style="width:28px;height:28px;border-radius:50%;background:#22c55e;display:flex;align-items:center;justify-content:center;font-size:13px;font-weight:700;color:#fff;">✓</div>
            </div>
            """, unsafe_allow_html=True)
            st.markdown(f"""
            <div style="background:#052e16;border:1.5px solid #16a34a;border-radius:12px;
                        padding:24px;text-align:center;margin-bottom:16px;">
              <div style="font-size:36px;margin-bottom:8px;">🎉</div>
              <div style="font-size:18px;font-weight:700;color:#22c55e;">Email Verified!</div>
              <div style="font-size:14px;color:#86efac;margin-top:6px;">
                Account created successfully.<br>
                Welcome, <b>{result['name']}</b>!
              </div>
            </div>
            """, unsafe_allow_html=True)
            st.balloons()
            time.sleep(1.5)
        st.session_state["user"] = result
        st.rerun()
    else:
        st.error(f"Account creation failed: {result}")
        st.session_state["reg_step"] = 1


# ── Register tab (orchestrates steps) ────────────────────────────────────────

def _register_tab():
    step = st.session_state.get("reg_step", 1)
    if   step == 1: _reg_step1()
    elif step == 2: _reg_step2()
    elif step == 3: _reg_step3()


# ── Entry point ───────────────────────────────────────────────────────────────

def login_page():
    _header()
    _, col, _ = st.columns([1, 5, 1])
    with col:
        if not has_any_admin():
            _first_run_setup()
            return
        tab1, tab2 = st.tabs(["  🔑  Login  ", "  ✏️  Register  "])
        with tab1:
            st.markdown("<div style='height:10px'></div>", unsafe_allow_html=True)
            _login_tab()
        with tab2:
            st.markdown("<div style='height:10px'></div>", unsafe_allow_html=True)
            _register_tab()
