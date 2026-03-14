import streamlit as st
import base64
from datetime import datetime


def fmt_date(iso_str):
    if not iso_str: return "—"
    try:
        dt = datetime.strptime(iso_str[:19], "%Y-%m-%d %H:%M:%S")
        return dt.strftime("%-d %b %Y, %I:%M %p")
    except Exception:
        return str(iso_str)


def status_badge(status):
    cfg = {
        "pending":  ("#fef3c7","#92400e","🟡 Pending"),
        "assigned": ("#dbeafe","#1e40af","🔵 In Progress"),
        "resolved": ("#dcfce7","#166534","🟢 Resolved"),
        "rejected": ("#fee2e2","#991b1b","🔴 Rejected"),
    }
    bg, clr, lbl = cfg.get(status, ("#f1f5f9","#374151", status.title()))
    return f'<span style="background:{bg};color:{clr};padding:3px 12px;border-radius:20px;font-size:12px;font-weight:600;">{lbl}</span>'


def priority_badge(priority):
    cfg = {
        "high":   ("#fee2e2","#991b1b","▲ HIGH"),
        "medium": ("#fef3c7","#92400e","● MEDIUM"),
        "low":    ("#dcfce7","#166534","▼ LOW"),
    }
    bg, clr, lbl = cfg.get(priority, ("#f1f5f9","#374151", priority.upper()))
    return f'<span style="background:{bg};color:{clr};padding:2px 10px;border-radius:5px;font-size:11px;font-weight:700;">{lbl}</span>'


def category_chip(cat):
    icons = {"Roads":"🛣️","Water":"💧","Electricity":"⚡","Sanitation":"🗑️",
             "Parks":"🌳","Buildings":"🏗️","Drainage":"🌊"}
    return f'<span style="background:#1e3a5f;color:#93c5fd;padding:2px 10px;border-radius:6px;font-size:12px;">{icons.get(cat,"🏷️")} {cat}</span>'


def stat_cards(stats):
    items = [
        ("Total",       stats["total"],    "#3b82f6"),
        ("Pending",     stats["pending"],  "#f59e0b"),
        ("In Progress", stats["assigned"], "#60a5fa"),
        ("Resolved",    stats["resolved"], "#22c55e"),
    ]
    if stats.get("rejected"):
        items.append(("Rejected", stats["rejected"], "#ef4444"))
    cols = st.columns(len(items))
    for col, (lbl, val, clr) in zip(cols, items):
        with col:
            st.markdown(f"""
            <div style='background:#1e293b;border:1px solid #334155;border-radius:12px;
                        padding:14px 16px;text-align:center;margin-bottom:14px;'>
              <div style='font-size:28px;font-weight:700;color:{clr};'>{val}</div>
              <div style='font-size:12px;color:#64748b;margin-top:2px;'>{lbl}</div>
            </div>""", unsafe_allow_html=True)


def image_to_bytes(f):
    return f.read() if f else None


def render_image(img_bytes, caption="", height=200):
    if img_bytes:
        b64 = base64.b64encode(img_bytes).decode()
        st.markdown(f"""
        <div style='border-radius:10px;overflow:hidden;border:1px solid #334155;'>
          <img src="data:image/jpeg;base64,{b64}"
               style="width:100%;height:{height}px;object-fit:cover;display:block;">
          {"<div style='background:#1e293b;padding:6px 10px;font-size:12px;color:#94a3b8;'>" + caption + "</div>" if caption else ""}
        </div>""", unsafe_allow_html=True)
    else:
        st.markdown(f"""
        <div style='height:{height}px;background:#1e293b;border:1px solid #334155;
             border-radius:10px;display:flex;align-items:center;justify-content:center;
             flex-direction:column;color:#475569;font-size:13px;'>
          <div style='font-size:28px;margin-bottom:6px'>🖼️</div>
          <div>{caption or "No photo"}</div>
        </div>""", unsafe_allow_html=True)


def render_timeline(events):
    if not events: return
    for ev in events:
        clr = ev.get("color","#3b82f6")
        st.markdown(f"""
        <div style='border-left:2px solid {clr};padding:0 0 14px 16px;margin-left:8px;position:relative;'>
          <div style='width:10px;height:10px;border-radius:50%;background:{clr};
                      position:absolute;left:-6px;top:3px;'></div>
          <div style='font-size:11px;color:#64748b;'>{fmt_date(ev.get("created_at",""))}</div>
          <div style='font-size:13px;color:#cbd5e1;margin-top:2px;'>{ev.get("text","")}</div>
        </div>""", unsafe_allow_html=True)


def render_issue_card(issue, btn_label="View"):
    st.markdown(f"""
    <div style='background:#1e293b;border:1px solid #334155;border-radius:12px;
                padding:14px 18px;margin-bottom:10px;'>
      <div style='display:flex;align-items:center;justify-content:space-between;
                  margin-bottom:6px;flex-wrap:wrap;gap:6px;'>
        <div style='display:flex;align-items:center;gap:8px;flex-wrap:wrap;'>
          <span style='font-family:monospace;font-size:11px;color:#64748b;'>{issue["id"]}</span>
          {priority_badge(issue["priority"])} {category_chip(issue["category"])}
        </div>
        {status_badge(issue["status"])}
      </div>
      <div style='font-size:15px;font-weight:600;color:#f1f5f9;margin-bottom:4px;'>{issue["title"]}</div>
      <div style='font-size:13px;color:#94a3b8;line-height:1.5;margin-bottom:10px;'>
        {(issue.get("description") or "")[:100]}{"..." if len(issue.get("description") or "") > 100 else ""}
      </div>
      <div style='display:flex;gap:16px;flex-wrap:wrap;font-size:12px;color:#64748b;'>
        <span>📍 {issue["address"]}</span>
        <span>🗓️ {fmt_date(issue["reported_at"])}</span>
        {"<span>👷 " + issue["worker_name"] + "</span>" if issue.get("worker_name") else ""}
      </div>
    </div>""", unsafe_allow_html=True)
    return st.button(btn_label, key=f"btn_{issue['id']}_{btn_label}")


def gps_box(lat, lng):
    st.markdown(
        f'<div class="gps-box">📡 {float(lat):.6f}, {float(lng):.6f}</div>',
        unsafe_allow_html=True
    )
