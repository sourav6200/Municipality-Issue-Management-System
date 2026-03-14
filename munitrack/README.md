# 🏛️ MuniTrack — Municipality Issue Management System

A production-ready Streamlit app for managing civic issues.  
Citizens report, admins assign, workers resolve — with GPS + photo proof.

---

## 🚀 Deploy to Streamlit Community Cloud

### Step 1 — Upload to GitHub

Create a new GitHub repository and upload all files keeping this exact structure:

```
munitrack/
├── app.py
├── requirements.txt
├── .streamlit/
│   └── config.toml
├── utils/
│   ├── __init__.py
│   ├── database.py
│   ├── auth.py
│   ├── ui.py
│   └── gps_component.py
└── pages/
    ├── __init__.py
    ├── citizen.py
    ├── admin.py
    ├── worker.py
    └── db_viewer.py
```

> Do NOT upload `munitrack.db` — it is auto-created on first run.

### Step 2 — Deploy

1. Go to https://share.streamlit.io
2. Sign in with GitHub
3. Click **New app**
4. Select your repository → set **Main file path** to `app.py`
5. Click **Deploy**

---

## ⚙️ First-Time Setup

On first launch, the app shows a **Setup screen** — no login, no data.

1. Create the **Admin account** (name, email, password)
2. Admin logs in → goes to **Workers** tab → sees registered workers
3. Citizens and Workers self-register via the **Register** tab
4. Citizens report issues → Admin assigns to workers → Workers resolve with GPS + photo

---

## 👥 Roles

| Role | What they can do |
|------|-----------------|
| **Citizen** | Register, report issues with GPS + photo, track status |
| **Admin** | Assign/reject issues, manage users, view analytics & database |
| **Worker** | View assigned tasks, resolve with GPS verification + after-photo |

---

## 🛠️ Run Locally

```bash
cd munitrack
pip install -r requirements.txt
streamlit run app.py
```

---

## 📦 Production Notes

- **Database**: SQLite (`munitrack.db`) — auto-created, persists on local/server deploys.  
  On Streamlit Community Cloud free tier, the DB resets on redeploy.  
  For persistent cloud storage, replace with PostgreSQL via `st.connection`.

- **Images**: Stored as BLOB in SQLite. For scale, use AWS S3 or Cloudinary.

- **GPS**: Uses browser `navigator.geolocation` API — works on mobile and desktop Chrome/Firefox.
  HTTPS required for GPS on production (Streamlit Cloud provides this automatically).
