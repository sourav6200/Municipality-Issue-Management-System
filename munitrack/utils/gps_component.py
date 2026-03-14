"""
GPS component using Streamlit's proper bidirectional component protocol.
The HTML widget calls Streamlit.setComponentValue({lat, lng, acc}) when
the user clicks "Save This Location", which sends data back to Python
via the declared component — no query params, no parent.location hacks.
"""

import os
import streamlit as st
import streamlit.components.v1 as components

# Path to the HTML file sitting next to this module
_WIDGET_DIR = os.path.join(os.path.dirname(__file__), "gps_widget")

# Declare the component once (points at our index.html)
_gps_component = components.declare_component(
    "gps_component",
    path=_WIDGET_DIR,
)


def get_gps_component(key_prefix: str = "gps"):
    """
    Renders the GPS capture widget.

    Returns dict {"lat": float, "lng": float, "accuracy": float}
    once the user has captured AND confirmed their location.
    Returns None while waiting.

    key_prefix: unique string so multiple GPS widgets can coexist.
    """
    lat_key = f"{key_prefix}_lat"
    lng_key = f"{key_prefix}_lng"
    acc_key = f"{key_prefix}_acc"

    # ── Already saved in session — show confirmed state ───────────────────────
    if lat_key in st.session_state and lng_key in st.session_state:
        lat = float(st.session_state[lat_key])
        lng = float(st.session_state[lng_key])
        acc = float(st.session_state.get(acc_key, 0))

        st.markdown(f"""
        <div style="background:#052e16;border:1.5px solid #16a34a;border-radius:10px;
                    padding:12px 16px;margin:8px 0 10px;">
          <div style="display:flex;align-items:center;gap:12px;">
            <div style="width:12px;height:12px;border-radius:50%;background:#22c55e;
                        box-shadow:0 0 0 4px rgba(34,197,94,.2);flex-shrink:0;"></div>
            <div style="flex:1;">
              <div style="font-size:13px;font-weight:700;color:#22c55e;">GPS Location Saved</div>
              <div style="font-family:monospace;font-size:13px;color:#86efac;margin-top:2px;">
                {lat:.6f},&nbsp;{lng:.6f}
              </div>
              <div style="font-size:11px;color:#4ade80;margin-top:1px;">
                Accuracy: ±{acc:.0f} m
              </div>
            </div>
            <span style="font-size:22px;">✅</span>
          </div>
        </div>
        """, unsafe_allow_html=True)

        if st.button("🔄 Re-capture Location", key=f"{key_prefix}_recapture"):
            for k in (lat_key, lng_key, acc_key):
                st.session_state.pop(k, None)
            st.rerun()

        return {"lat": lat, "lng": lng, "accuracy": acc}

    # ── Show the component and wait for a value ───────────────────────────────
    result = _gps_component(key=f"{key_prefix}_widget", default=None)

    # result is the dict sent by Streamlit.setComponentValue(...)
    if result and isinstance(result, dict) and "lat" in result and "lng" in result:
        st.session_state[lat_key] = float(result["lat"])
        st.session_state[lng_key] = float(result["lng"])
        st.session_state[acc_key] = float(result.get("acc", 0))
        st.rerun()

    return None


def clear_gps(key_prefix: str = "gps"):
    """Clear stored GPS coordinates for a given key_prefix."""
    for k in (f"{key_prefix}_lat", f"{key_prefix}_lng", f"{key_prefix}_acc"):
        st.session_state.pop(k, None)
