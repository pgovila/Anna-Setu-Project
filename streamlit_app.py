"""
Anna-Setu: Streamlit Interface for Campus Food Rescue & Plate-Waste Bio-Recycling Network
Grounded in FSSAI Food Safety and Standards (Recovery and Distribution of Surplus Food) Regulations, 2019.
Covers Dual Tracks: Track A (Rule-based safety engine + keyword retriever) + Track B (IoT plate-waste simulator).
"""

import streamlit as st
import pandas as pd
import altair as alt
import pydeck as pdk
import base64
import json
import os
import urllib.parse
import urllib.request
from datetime import datetime, time as dt_time, timedelta, timezone
from rag.pipeline import AnnaSetuRAGPipeline
from analytics_engine import (
    DINING_HALL_CONFIG,
    generate_synthetic_campus_dataset,
    train_turnout_ml_model,
    detect_plate_waste_anomalies,
    compute_correlation_matrix,
)
from telemetry_db import log_iot_event, fetch_recent_iot_events
from doc_generator import compute_batch_id, generate_gate_pass_qr, generate_schedule_ii_pdf
from i18n import (
    LANG_CODES,
    LANG_LABELS,
    MEAL_KEYS,
    PLAN_MEAL_KEYS,
    DAY_KEYS,
    CALENDAR_KEYS,
    WEATHER_KEYS,
    HOSTEL_BLOCK_KEYS,
    QA_FILTER_KEYS,
    FACILITY_KEYS,
    HANDLING_KEYS,
    ROLE_KEYS,
    t,
    t_opt,
    bridge_query_to_english,
    localize_verdict_badge,
    localize_whatsapp_alert,
)

def _img_to_b64(path: str) -> str:
    """Return a base64 data URI for an image file, for use in HTML."""
    if not os.path.exists(path):
        return ""
    with open(path, "rb") as f:
        data = base64.b64encode(f.read()).decode()
    ext = path.rsplit(".", 1)[-1].lower()
    mime = {"png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg"}.get(ext, "image/png")
    return f"data:{mime};base64,{data}"

LOGO_B64 = _img_to_b64("Anna Setu Transparent.png") or _img_to_b64("Anna Setu.png")

st.set_page_config(
    page_title="Anna-Setu: Campus Food Rescue Network",
    page_icon="Anna Setu Transparent.png" if os.path.exists("Anna Setu Transparent.png") else "Anna Setu.png",
    layout="wide"
)

# ── Global CSS ────────────────────────────────────────────────────────────────
st.markdown("""
<style>
/* ── Font & base ── */
html, body, [class*="css"] { font-family: 'Segoe UI', system-ui, sans-serif; }

/* ── Force light color-scheme so browser never applies dark-mode UA styles ── */
:root { color-scheme: light !important; }
html { color-scheme: light !important; }

/* ── App background ── */
.stApp,
[data-testid="stAppViewContainer"],
[data-testid="stMain"],
[data-testid="stAppViewBlockContainer"] {
    background: radial-gradient(circle at 50% 0%, #ebf7ee 0%, #f4f9f5 55%, #edf6ef 100%) !important;
}

/* ── Streamlit Top-Right Header & Toolbar: frosted glass bar so scrolled banners never clash ── */
[data-testid="stHeader"],
header[data-testid="stHeader"],
.stAppHeader {
    background: rgba(244, 249, 245, 0.90) !important;
    backdrop-filter: blur(10px) !important;
    -webkit-backdrop-filter: blur(10px) !important;
    border-bottom: 1px solid rgba(26, 122, 60, 0.08) !important;
}

/* ── All layout blocks transparent so app bg shows through ── */
[data-testid="stVerticalBlock"],
[data-testid="stHorizontalBlock"],
[data-testid="column"],
[data-testid="stColumn"],
div[data-testid="stForm"],
div[data-testid="stForm"] > div {
    background-color: transparent !important;
}

/* ── Bordered containers - polished white card ── */
[data-testid="stVerticalBlockBorderWrapper"],
[data-testid="stVerticalBlockBorderWrapper"] > div,
[data-testid="stVerticalBlockBorderWrapper"] > div > div,
[data-testid="stVerticalBlockBorderWrapper"] > div > div > div {
    background-color: #ffffff !important;
    background: #ffffff !important;
    color: #1a1a1a !important;
}
[data-testid="stVerticalBlockBorderWrapper"] {
    border: 1.5px solid #d0ebd6 !important;
    border-radius: 18px !important;
    box-shadow: 0 4px 20px rgba(13,74,34,.06), 0 1px 3px rgba(0,0,0,.02) !important;
    padding: 22px 24px !important;
    transition: transform 0.2s ease, box-shadow 0.2s ease !important;
}

/* ── Widget labels dark ── */
[data-testid="stWidgetLabel"] p,
[data-testid="stWidgetLabel"] span,
.stTextInput label, .stSelectbox label,
.stNumberInput label, .stSlider label, .stTextArea label,
[data-testid="stMarkdownContainer"] p,
[data-testid="stMarkdownContainer"] li,
[data-testid="stMarkdownContainer"] span,
[data-testid="stMarkdownContainer"] strong {
    color: #1a1a1a !important;
}

/* ── ELIMINATE ALL BLACK BOXES ACROSS THE ENTIRE APP ── */
/* Force light appearance on every BaseUI/Streamlit input control */
div[data-baseweb],
div[data-baseweb] * {
    color-scheme: light !important;
}
div[data-baseweb="select"],
div[data-baseweb="select"] > div,
div[data-baseweb="select"] > div > div,
div[data-baseweb="select"] div,
div[data-baseweb="select"] span,
div[data-baseweb="select"] input,
div[data-baseweb="select"] [data-testid="stMarkdownContainer"],
div[data-baseweb="select"] [data-testid="stMarkdownContainer"] p,
div[data-baseweb="input"],
div[data-baseweb="base-input"],
div[data-testid="stSelectbox"],
div[data-testid="stSelectbox"] div,
div[data-testid="stTextInput"],
div[data-testid="stTextInput"] div,
div[data-testid="stNumberInput"],
div[data-testid="stNumberInput"] div,
div[data-testid="stTextArea"],
div[data-testid="stTextArea"] div {
    background-color: #ffffff !important;
    background: #ffffff !important;
    color: #1a1a1a !important;
}
div[data-baseweb="select"] > div {
    border: 1.5px solid #a8cfb0 !important;
    border-radius: 12px !important;
    box-shadow: 0 1px 4px rgba(13,74,34,.06) !important;
    min-height: 42px !important;
}
div[data-baseweb="select"] > div:hover,
div[data-baseweb="select"] > div:focus-within {
    border-color: #1a7a3c !important;
    box-shadow: 0 0 0 3px rgba(26,122,60,.18) !important;
}
div[data-baseweb="select"] svg,
div[data-baseweb="select"] svg path {
    fill: #1a7a3c !important;
    color: #1a7a3c !important;
}

/* ── RESTART TUTORIAL BUTTON: white bg, green text, pill shape ── */
.restart-tutorial-container button,
.restart-tutorial-container button[kind="secondary"],
.restart-tutorial-container button[data-testid="baseButton-secondary"] {
    background-color: #ffffff !important;
    background: #ffffff !important;
    border: 2px solid #1a7a3c !important;
    color: #0d4a22 !important;
    border-radius: 999px !important;
    font-weight: 800 !important;
    font-size: 14px !important;
    box-shadow: 0 2px 10px rgba(26,122,60,.2) !important;
}
.restart-tutorial-container button p,
.restart-tutorial-container button span,
.restart-tutorial-container button div {
    color: #0d4a22 !important;
    background: transparent !important;
    background-color: transparent !important;
    font-weight: 800 !important;
    font-size: 14px !important;
    opacity: 1 !important;
    visibility: visible !important;
}
.restart-tutorial-container button:hover {
    background-color: #e8f5e9 !important;
    background: #e8f5e9 !important;
    border-color: #0d4a22 !important;
    color: #0d4a22 !important;
}
.restart-tutorial-container button:hover p,
.restart-tutorial-container button:hover span {
    color: #0d4a22 !important;
}

/* Dropdown popover list items */
div[data-baseweb="popover"],
div[data-baseweb="popover"] > div,
div[data-baseweb="popover"] div,
div[data-baseweb="menu"],
ul[data-baseweb="menu"],
ul[data-baseweb="menu"] li,
li[role="option"] {
    background-color: #ffffff !important;
    background: #ffffff !important;
    color: #1a1a1a !important;
}
ul[data-baseweb="menu"] {
    border: 1.5px solid #a8cfb0 !important;
    border-radius: 12px !important;
    box-shadow: 0 8px 24px rgba(0,0,0,.12) !important;
}
li[role="option"] {
    color: #1a1a1a !important;
    padding: 10px 14px !important;
}
li[role="option"]:hover,
li[role="option"][aria-selected="true"] {
    background-color: #e8f5e9 !important;
    background: #e8f5e9 !important;
    color: #1a7a3c !important;
}
li[role="option"] *,
li[role="option"] p,
li[role="option"] span,
li[role="option"] div {
    color: inherit !important;
    background: transparent !important;
}
li[role="option"]:hover *,
li[role="option"][aria-selected="true"] * {
    color: #1a7a3c !important;
    font-weight: 700 !important;
}

/* ── TEXT INPUTS & TEXTAREA: PLAIN WHITE CONTAINERS ── */
[data-testid="stTextInput"],
[data-testid="stTextInput"] > div,
[data-testid="stTextInput"] div[data-baseweb="input"],
[data-testid="stTextInput"] div[data-baseweb="base-input"],
[data-testid="stTextInput"] input,
.stTextInput,
.stTextInput input,
[data-testid="stTextArea"],
[data-testid="stTextArea"] > div,
[data-testid="stTextArea"] div[data-baseweb="textarea"],
[data-testid="stTextArea"] div[data-baseweb="base-input"],
[data-testid="stTextArea"] textarea,
.stTextArea,
.stTextArea textarea {
    background-color: #ffffff !important;
    background: #ffffff !important;
    color: #1a1a1a !important;
}
[data-testid="stTextInput"] input,
[data-testid="stTextArea"] textarea,
.stTextInput input,
.stTextArea textarea {
    border: 1.5px solid #a8cfb0 !important;
    border-radius: 12px !important;
    background-color: #ffffff !important;
    background: #ffffff !important;
    color: #1a1a1a !important;
    padding: 10px 14px !important;
}
[data-testid="stTextInput"] input:focus,
[data-testid="stTextArea"] textarea:focus {
    border-color: #1a7a3c !important;
    box-shadow: 0 0 0 3px rgba(26,122,60,.18) !important;
}

/* ── NUMBER INPUT: PLAIN WHITE CONTAINER ── */
[data-testid="stNumberInput"],
[data-testid="stNumberInput"] > div,
[data-testid="stNumberInput"] div[data-baseweb="input"],
[data-testid="stNumberInput"] div[data-baseweb="base-input"],
[data-testid="stNumberInput"] input,
.stNumberInput,
.stNumberInput input {
    background-color: #ffffff !important;
    background: #ffffff !important;
    color: #1a1a1a !important;
}
[data-testid="stNumberInput"] input,
.stNumberInput input {
    border: 1.5px solid #a8cfb0 !important;
    border-radius: 8px !important;
    background-color: #ffffff !important;
    background: #ffffff !important;
    color: #1a1a1a !important;
}
[data-testid="stNumberInput"] button,
.stNumberInput button {
    background-color: #f0f7f2 !important;
    color: #1a7a3c !important;
    border-color: #a8cfb0 !important;
}

/* ── Hero banner ── */
.hero-banner {
    background: linear-gradient(135deg, #0d4a22 0%, #1a7a3c 45%, #2a9d50 75%, #f5a623 100%);
    border-radius: 22px;
    padding: 20px 28px 18px;
    margin-bottom: 10px;
    box-shadow: 0 4px 20px rgba(13,74,34,.32);
}
.hero-banner h1 { font-size: 28px; font-weight: 800; margin: 0 0 4px; color: #ffffff !important; }
.hero-banner p  { font-size: 14px; opacity: .92; margin: 0; color: #ffffff !important; }
.hero-tag {
    display: inline-block; background: rgba(255,255,255,.22);
    border-radius: 999px; padding: 4px 16px;
    font-size: 11px; font-weight: 600; margin-top: 10px; color: #ffffff !important;
}
.hero-banner h1, .hero-banner h1 *, div.hero-banner h1,
div.hero-banner p, div.hero-banner span { color: #ffffff !important; }

/* ── Student Kiosk Screen (Tab 3): Strictly White & High-Contrast Accents ── */
.kiosk-screen,
.kiosk-screen *,
.kiosk-screen p,
.kiosk-screen span,
.kiosk-screen strong,
.kiosk-screen div,
div.kiosk-screen,
div.kiosk-screen * {
    color: #ffffff !important;
}
.kiosk-screen .kiosk-gold,
div.kiosk-screen .kiosk-gold {
    color: #ffd54f !important;
    font-weight: 800 !important;
}
.kiosk-screen .kiosk-highlight,
div.kiosk-screen .kiosk-highlight {
    color: #a3e635 !important;
    font-weight: 700 !important;
}
.kiosk-screen .kiosk-subtext,
div.kiosk-screen .kiosk-subtext {
    color: #d1e7dd !important;
    font-size: 12.5px !important;
}

/* ── Hero stat chips ── */
.hero-stats { display: flex; gap: 11px; margin-top: 14px; flex-wrap: wrap; }
.hero-stat {
    background: rgba(255,255,255,.18); border-radius: 14px;
    padding: 9px 14px; text-align: center;
    border: 1px solid rgba(255,255,255,.25);
}
.hero-stat .num { font-size: 19px; font-weight: 800; display: block; color: #ffffff !important; }
.hero-stat .lbl { font-size: 10px; opacity: .90; letter-spacing: .04em; color: #ffffff !important; }

/* ── Section card ── */
.section-card {
    background: #ffffff !important;
    border-radius: 20px;
    padding: 20px 24px;
    margin-bottom: 14px;
    border: 1px solid rgba(26,122,60,.18);
    box-shadow: 0 2px 10px rgba(13,74,34,.10);
    color: #1a1a1a !important;
}
.section-card * { color: #1a1a1a !important; }

/* ── Step pills ── */
.step-pill {
    display: inline-block;
    background: linear-gradient(135deg, #13602f 0%, #1a7a3c 50%, #2a9d50 100%);
    color: #ffffff !important;
    border-radius: 999px;
    padding: 6px 18px;
    font-size: 12.5px;
    font-weight: 700;
    margin-bottom: 12px;
    box-shadow: 0 3px 10px rgba(26,122,60,.28);
    letter-spacing: 0.2px;
}

/* ── Modern Pill Navigation Tabs with Rounded Active Tab Edges ── */
.stTabs {
    margin-top: 10px !important;
    margin-bottom: 24px !important;
}
.stTabs [data-baseweb="tab-list"] {
    background: #ffffff !important;
    border-radius: 999px !important;
    padding: 6px 8px !important;
    gap: 6px !important;
    border: 1.5px solid #cce5d2 !important;
    box-shadow: 0 4px 16px rgba(13,74,34,.07) !important;
    display: inline-flex !important;
    flex-wrap: wrap !important;
    align-items: center !important;
}
.stTabs [data-baseweb="tab"],
.stTabs [role="tab"],
.stTabs button[role="tab"],
.stTabs div[role="tab"] {
    border-radius: 999px !important;
    -webkit-border-radius: 999px !important;
    font-weight: 600 !important;
    font-size: 13.5px !important;
    padding: 8px 18px !important;
    color: #235431 !important;
    background: transparent !important;
    border: none !important;
    outline: none !important;
    transition: all 0.2s cubic-bezier(0.4, 0, 0.2, 1) !important;
    cursor: pointer !important;
}
.stTabs [data-baseweb="tab"]::after,
.stTabs [data-baseweb="tab"]::before,
.stTabs button[role="tab"]::after,
.stTabs button[role="tab"]::before {
    display: none !important;
}
.stTabs [data-baseweb="tab-highlight"],
.stTabs [data-baseweb="tab-border"] {
    display: none !important;
}

/* Active Tab: Smooth rounded pill with emerald green gradient and bold orange text */
.stTabs [aria-selected="true"],
.stTabs [data-baseweb="tab"][aria-selected="true"],
.stTabs button[role="tab"][aria-selected="true"],
.stTabs div[role="tab"][aria-selected="true"] {
    background: linear-gradient(135deg, #1a7a3c 0%, #2a9d50 100%) !important;
    color: #f5a623 !important;
    font-weight: 800 !important;
    border-radius: 999px !important;
    -webkit-border-radius: 999px !important;
    box-shadow: 0 4px 14px rgba(26,122,60,.35) !important;
    padding: 8px 20px !important;
    border: none !important;
}
.stTabs [aria-selected="false"],
.stTabs [data-baseweb="tab"][aria-selected="false"],
.stTabs button[role="tab"][aria-selected="false"] {
    color: #235431 !important;
    background: transparent !important;
    border-radius: 999px !important;
}
.stTabs [aria-selected="false"]:hover,
.stTabs [data-baseweb="tab"][aria-selected="false"]:hover,
.stTabs button[role="tab"][aria-selected="false"]:hover {
    background: #e8f5e9 !important;
    color: #1a7a3c !important;
    border-radius: 999px !important;
}
.stTabs [data-baseweb="tab"] p,
.stTabs [data-baseweb="tab"] span,
.stTabs [data-baseweb="tab"] div,
.stTabs button[role="tab"] p,
.stTabs button[role="tab"] span,
.stTabs button[role="tab"] div {
    color: inherit !important;
    font-size: inherit !important;
}
.stTabs [aria-selected="true"] p,
.stTabs [aria-selected="true"] span,
.stTabs [aria-selected="true"] div {
    color: #f5a623 !important;
    font-weight: 800 !important;
}

/* ── Buttons - secondary / default (Restart Tutorial and all secondary buttons) ── */
div[data-testid="stButton"] button,
div[data-testid="stButton"] button[kind="secondary"],
.stButton button,
.stButton > button,
button[data-testid="baseButton-secondary"],
button[kind="secondary"],
.restart-tutorial-container button {
    background-color: #ffffff !important;
    background: #ffffff !important;
    border: 2px solid #1a7a3c !important;
    color: #0d4a22 !important;
    border-radius: 999px !important;
    font-weight: 700 !important;
    font-size: 13.5px !important;
    padding: 6px 18px !important;
    box-shadow: 0 2px 8px rgba(26,122,60,.16) !important;
    cursor: pointer !important;
}
/* Explicitly target the inner <p> that Streamlit renders inside every button */
div[data-testid="stButton"] button p,
div[data-testid="stButton"] button span,
div[data-testid="stButton"] button div,
.stButton > button p,
.stButton > button span,
.stButton > button div,
button[data-testid="baseButton-secondary"] p,
button[data-testid="baseButton-secondary"] span,
.restart-tutorial-container button p,
.restart-tutorial-container button span,
.restart-tutorial-container button div {
    color: #0d4a22 !important;
    background: transparent !important;
    background-color: transparent !important;
    font-weight: 700 !important;
    font-size: 13.5px !important;
    opacity: 1 !important;
    visibility: visible !important;
}
div[data-testid="stButton"] button:hover,
button[data-testid="baseButton-secondary"]:hover,
button[kind="secondary"]:hover,
.stButton > button:hover,
.restart-tutorial-container button:hover {
    background-color: #e8f5e9 !important;
    background: #e8f5e9 !important;
    border-color: #0d4a22 !important;
    color: #0d4a22 !important;
}
div[data-testid="stButton"] button:hover p,
div[data-testid="stButton"] button:hover span,
button[data-testid="baseButton-secondary"]:hover p,
button[data-testid="baseButton-secondary"]:hover span,
.restart-tutorial-container button:hover p,
.restart-tutorial-container button:hover span {
    color: #0d4a22 !important;
}

/* ── Buttons - primary: green gradient, white text ── */
button[data-testid="baseButton-primary"],
button[kind="primary"],
.stButton > button[kind="primary"],
.stButton > button[data-testid="baseButton-primary"],
div[data-testid="stButton"] button[kind="primary"],
div[data-testid="stButton"] button[data-testid="baseButton-primary"] {
    background: linear-gradient(135deg, #1a7a3c, #2a9d50) !important;
    background-color: #1a7a3c !important;
    border: none !important;
    color: #ffffff !important;
    font-weight: 700 !important;
    padding: 10px 24px !important;
    box-shadow: 0 3px 12px rgba(26,122,60,.35) !important;
    border-radius: 999px !important;
}
button[data-testid="baseButton-primary"] *,
button[kind="primary"] *,
.stButton > button[kind="primary"] *,
.stButton > button[data-testid="baseButton-primary"] *,
div[data-testid="stButton"] button[kind="primary"] *,
div[data-testid="stButton"] button[data-testid="baseButton-primary"] *,
button[data-testid="baseButton-primary"] p,
button[kind="primary"] p {
    color: #ffffff !important;
    background: transparent !important;
    font-weight: 700 !important;
}
button[data-testid="baseButton-primary"]:hover,
button[kind="primary"]:hover {
    background: linear-gradient(135deg, #0d4a22, #1a7a3c) !important;
    background-color: #0d4a22 !important;
    box-shadow: 0 5px 18px rgba(26,122,60,.45) !important;
}

/* ── Metric cards ── */
[data-testid="metric-container"] {
    background: #ffffff !important;
    border-radius: 20px !important;
    border: 1px solid rgba(26,122,60,.18) !important;
    padding: 14px 18px !important;
    box-shadow: 0 2px 8px rgba(13,74,34,.08) !important;
}
[data-testid="metric-container"] label,
[data-testid="metric-container"] [data-testid="stMetricLabel"] p,
[data-testid="metric-container"] [data-testid="stMetricValue"] { color: #1a1a1a !important; }

/* ── Expanders ── */
[data-testid="stExpander"] {
    background: #ffffff !important;
    border-radius: 16px !important;
    border: 1px solid rgba(26,122,60,.18) !important;
}
[data-testid="stExpander"] summary { color: #1a7a3c !important; font-weight: 600 !important; }

/* ── Alerts ── */
.stAlert { border-radius: 16px !important; }
.stAlert p { color: inherit !important; }

/* ── Slider ── */
[data-testid="stSlider"] [data-baseweb="slider"] [role="progressbar"] {
    background: #1a7a3c !important;
}

/* ── Tables ── */
.dataframe thead th {
    background: linear-gradient(135deg, #1a7a3c, #2a9d50) !important;
    color: #ffffff !important;
}
.dataframe tbody td { color: #1a1a1a !important; }

/* ── Toggle label visibility (Easy-Read toggle) ── */
[data-testid="stToggle"] label,
[data-testid="stToggle"] p,
[data-testid="stToggle"] span {
    color: #1a1a1a !important;
    font-weight: 600 !important;
}

/* ── Multiselect tags & Download buttons ── */
span[data-baseweb="tag"] {
    background-color: #e8f5e9 !important;
    border: 1px solid #1a7a3c !important;
    color: #0d4a22 !important;
    border-radius: 999px !important;
}
span[data-baseweb="tag"] span,
span[data-baseweb="tag"] svg {
    color: #0d4a22 !important;
    fill: #0d4a22 !important;
}
.stDownloadButton button {
    background-color: #ffffff !important;
    border: 1.5px solid #1a7a3c !important;
    color: #0d4a22 !important;
    border-radius: 999px !important;
    font-weight: 700 !important;
}
.stDownloadButton button * {
    color: #0d4a22 !important;
}
a[data-testid="stBaseLinkButton-primary"],
a[data-testid="stLinkButton-primary"],
[data-testid="stLinkButton"] a[kind="primary"] {
    background: linear-gradient(135deg, #1a7a3c, #2a9d50) !important;
    background-color: #1a7a3c !important;
    border: none !important;
    color: #ffffff !important;
    font-weight: 700 !important;
    padding: 10px 24px !important;
    border-radius: 999px !important;
    box-shadow: 0 3px 12px rgba(26,122,60,.35) !important;
    text-decoration: none !important;
}
a[data-testid="stBaseLinkButton-primary"] *,
a[data-testid="stLinkButton-primary"] *,
[data-testid="stLinkButton"] a[kind="primary"] * {
    color: #ffffff !important;
}

/* ── Sidebar: Crisp Light-Mint Workspace Chrome ── */
[data-testid="stSidebar"] {
    background: #f5fbf7 !important;
    border-right: 1px solid #d5e8da !important;
}
[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p,
[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] span,
[data-testid="stSidebar"] [data-testid="stWidgetLabel"] p,
[data-testid="stSidebar"] [data-testid="stWidgetLabel"] span,
[data-testid="stSidebar"] label {
    color: #1a472a !important;
}
</style>
""", unsafe_allow_html=True)

# ── Session state defaults (language & accessibility) ────────────────────────
if "lang" not in st.session_state:
    try:
        _qp_lang = st.query_params.get("lang", "en")
    except Exception:
        _qp_lang = "en"
    st.session_state.lang = _qp_lang if _qp_lang in LANG_CODES else "en"

if "large_text" not in st.session_state:
    st.session_state.large_text = False

if "role" not in st.session_state or st.session_state.role not in ROLE_KEYS:
    st.session_state.role = "all"

if "dispatch_log" not in st.session_state:
    st.session_state.dispatch_log = []

# ── Sidebar Workspace Controls & Live Session Ledger ─────────────────────────
with st.sidebar:
    st.markdown(
        f'<div style="display:flex;align-items:center;gap:10px;padding:4px 0 10px;">'
        f'<img src="{LOGO_B64}" style="width:36px;height:36px;border-radius:9px;object-fit:cover;" alt="Anna-Setu"/>'
        f'<div><div style="font-size:16px;font-weight:800;color:#0d4a22;">Anna-Setu</div>'
        f'<div style="font-size:11px;color:#3d6b4b;">1M1B · IBM SkillsBuild · AICTE</div></div></div>',
        unsafe_allow_html=True,
    )
    _selected_lang = st.selectbox(
        "🌐 Language / भाषा / ভাষা / भाषा / மொழி / Idioma",
        options=LANG_CODES,
        index=LANG_CODES.index(st.session_state.lang),
        format_func=lambda c: LANG_LABELS[c],
        key="top_lang_selector",
    )
    if _selected_lang != st.session_state.lang:
        st.session_state.lang = _selected_lang
        try:
            st.query_params["lang"] = _selected_lang
        except Exception:
            pass
        st.rerun()

    lang = st.session_state.lang

    _selected_role = st.selectbox(
        t(lang, "role_lbl"),
        options=ROLE_KEYS,
        index=ROLE_KEYS.index(st.session_state.role),
        format_func=lambda r: t_opt(lang, "opt_roles", r),
        key="role_sb",
    )
    if _selected_role != st.session_state.role:
        st.session_state.role = _selected_role
        st.rerun()

    _lt = st.toggle(
        t(lang, "large_text_toggle"),
        value=st.session_state.large_text,
        key="top_large_text_toggle",
        help=t(lang, "large_text_help"),
    )
    if _lt != st.session_state.large_text:
        st.session_state.large_text = _lt
        st.rerun()

    st.divider()
    st.markdown(f"**{t(lang, 'sidebar_stats_hdr')}**")
    _log_rows = st.session_state.dispatch_log
    _batches_cnt = len(_log_rows)
    _approved_meals = sum(
        r.get("servings", 0) for r in _log_rows
        if r.get("status") in ("COMPLIANT_SAFE", "COMPLIANT_URGENT")
    )
    _sc1, _sc2 = st.columns(2)
    _sc1.metric(t(lang, "sidebar_batches"), _batches_cnt)
    _sc2.metric(t(lang, "sidebar_rescued"), _approved_meals)

    st.divider()
    if st.button(t(lang, "restart_tutorial"), key="sidebar_restart_tutorial", help=t(lang, "restart_tutorial_help"), use_container_width=True):
        st.session_state.tutorial_done = False
        st.session_state.tutorial_step = 0
        st.rerun()

if st.session_state.large_text:
    st.markdown("""
<style>
[data-testid="stMarkdownContainer"] p,
[data-testid="stMarkdownContainer"] li,
[data-testid="stWidgetLabel"] p,
[data-testid="stWidgetLabel"] span,
.section-card,
.stAlert p {
    font-size: 16.5px !important;
    line-height: 1.75 !important;
}
.stTabs [data-baseweb="tab"] {
    font-size: 15px !important;
}
</style>
""", unsafe_allow_html=True)

# ── Pipeline ──────────────────────────────────────────────────────────────────
@st.cache_resource
def get_pipeline():
    return AnnaSetuRAGPipeline()

pipeline = get_pipeline()

# ── Option lists (canonical keys; displayed labels come from i18n) ────────────
CATEGORY_KEYS = [
    "cooked_grains_curry",
    "dry_staples_roti",
    "dairy_sweets",
    "fried_snacks",
    "raw_salads_cut_fruits",
    "plate_waste",
]
STORAGE_KEYS = ["ambient", "hot_holding", "refrigerated"]
ZONE_IDS = [4, 1, 2, 3, 5, 6, 7, 8]

MEAL_PRESETS = {
    "Lunch":             {"time_prep": "12:30", "time_assess": "14:00", "item": "Vegetable Pulao, Dal Tadka & Chapati",      "servings": 45, "cat": "cooked_grains_curry", "stor": "ambient"},
    "Dinner":            {"time_prep": "20:00", "time_assess": "21:30", "item": "Paneer Butter Masala, Dal Makhani & Rotis", "servings": 50, "cat": "dairy_sweets",        "stor": "ambient"},
    "Breakfast":         {"time_prep": "08:00", "time_assess": "09:30", "item": "Vegetable Poha, Idli Sambhar & Boiled Eggs","servings": 35, "cat": "cooked_grains_curry", "stor": "ambient"},
    "Snacks / High Tea": {"time_prep": "16:30", "time_assess": "17:30", "item": "Vegetable Cutlets, Samosas & Tea Cake",     "servings": 30, "cat": "fried_snacks",        "stor": "ambient"},
    "Other":             {"time_prep": "11:00", "time_assess": "12:30", "item": "Mixed Institutional Buffet Catering Spread","servings": 60, "cat": "cooked_grains_curry", "stor": "ambient"},
}

# Demo scenarios for the 3 quick-load buttons
DEMO_SCENARIOS = {
    "red": {
        "label_key": "t1_demo_red",
        "help_key": "t1_demo_red_help",
        "meal": "Lunch",
        "cat": "plate_waste",
        "stor": "ambient",
        "time_prep": "12:00",
        "time_assess": "13:00",
        "item": "Mixed plate scraps from diners' trays",
        "servings": 20,
    },
    "yellow": {
        "label_key": "t1_demo_yellow",
        "help_key": "t1_demo_yellow_help",
        "meal": "Lunch",
        "cat": "cooked_grains_curry",
        "stor": "ambient",
        "time_prep": "12:00",
        "time_assess": "14:30",  # 150 min elapsed + 20 transit = 170 > 150 urgent threshold
        "item": "Vegetable Pulao, Dal Tadka",
        "servings": 40,
    },
    "green": {
        "label_key": "t1_demo_green",
        "help_key": "t1_demo_green_help",
        "meal": "Dinner",
        "cat": "dry_staples_roti",
        "stor": "ambient",
        "time_prep": "19:30",
        "time_assess": "20:15",
        "item": "Rotis and Dry Sabzi",
        "servings": 60,
    },
}

SHELTER_LIST = ["Auto-Match Closest Verified Shelter (Recommended)"] + pipeline.get_shelter_names()

# =============================================================================
# MULTI-STEP POP-UP TUTORIAL
# =============================================================================
TUTORIAL_STEPS = 4   # slide 0 -> 3

if "tutorial_done"  not in st.session_state: st.session_state.tutorial_done  = False
if "tutorial_step"  not in st.session_state: st.session_state.tutorial_step  = 0

_s1_rows = "".join([
    f'<tr style="border-bottom:1px solid #eee;">'
    f'<td style="padding:10px 8px;width:38px;font-size:20px;">{ico}</td>'
    f'<td style="padding:10px 8px;">'
    f'<strong style="color:#1a1a1a;font-size:14px;">{ttl}</strong><br>'
    f'<span style="color:#333;font-size:13px;">{desc}</span>'
    f'</td></tr>'
    for ico, ttl, desc in t(lang, "slide1_tabs")
])

_s2_colors = ["#2e7d32", "#f9a825", "#1565c0"]
_s2_steps_html = "".join([
    f'<div style="display:flex;align-items:flex-start;gap:14px;">'
    f'<div style="background:{_s2_colors[i]};color:white;border-radius:50%;width:32px;height:32px;'
    f'display:flex;align-items:center;justify-content:center;font-weight:800;font-size:15px;flex-shrink:0;">{i+1}</div>'
    f'<div><strong style="font-size:14px;color:#1a1a1a;">{st_t}</strong><br>'
    f'<span style="color:#333;font-size:13px;">{st_d}</span></div></div>'
    for i, (st_t, st_d) in enumerate(t(lang, "slide2_steps"))
])

_s3_tips_html = "".join([f"<li>{tip}</li>" for tip in t(lang, "slide3_tips")])

SLIDE_CONTENT = [
    # Slide 0: Welcome
    {
        "icon": f'<img src="{LOGO_B64}" style="width:72px;height:72px;border-radius:18px;object-fit:cover;" alt="Anna-Setu"/>' if LOGO_B64 else "🍽️",
        "title": t(lang, "slide0_title"),
        "subtitle": t(lang, "slide0_subtitle"),
        "body": f"""
<p style="font-size:15px;line-height:1.75;color:#333;margin:0;">
  {t(lang, "slide0_p1")}<br><br>
  {t(lang, "slide0_p2")}<br><br>
  {t(lang, "slide0_p3")}
</p>
<div style="display:flex;gap:16px;margin-top:20px;flex-wrap:wrap;">
  <div style="background:#e8f5e9;border-radius:10px;padding:12px 18px;flex:1;min-width:140px;">
    <div style="font-size:22px;font-weight:800;color:#2e7d32;">6+</div>
    <div style="font-size:12px;color:#555;">{t(lang, "slide0_stat1")}</div>
  </div>
  <div style="background:#fff8e1;border-radius:10px;padding:12px 18px;flex:1;min-width:140px;">
    <div style="font-size:22px;font-weight:800;color:#f9a825;">10</div>
    <div style="font-size:12px;color:#555;">{t(lang, "slide0_stat2")}</div>
  </div>
  <div style="background:#f3e5f5;border-radius:10px;padding:12px 18px;flex:1;min-width:140px;">
    <div style="font-size:22px;font-weight:800;color:#6a1b9a;">24h</div>
    <div style="font-size:12px;color:#555;">{t(lang, "slide0_stat3")}</div>
  </div>
</div>
""",
    },
    # Slide 1: Tab guide
    {
        "icon": "🗂️",
        "title": t(lang, "slide1_title"),
        "subtitle": t(lang, "slide1_subtitle"),
        "body": f'<table style="width:100%;border-collapse:collapse;font-size:14px;">{_s1_rows}</table>',
    },
    # Slide 2: 3-step quick start
    {
        "icon": "🚀",
        "title": t(lang, "slide2_title"),
        "subtitle": t(lang, "slide2_subtitle"),
        "body": f'<div style="display:flex;flex-direction:column;gap:14px;">{_s2_steps_html}</div>',
    },
    # Slide 3: Ready
    {
        "icon": "✅",
        "title": t(lang, "slide3_title"),
        "subtitle": t(lang, "slide3_subtitle"),
        "body": f"""
<p style="font-size:15px;line-height:1.75;color:#1a1a1a;margin:0 0 20px;">
  {t(lang, "slide3_body")}
</p>
<div style="background:#e8f5e9;border-radius:12px;padding:16px 20px;">
  <p style="margin:0;font-size:13px;color:#1a7a3c;font-weight:700;">
    {t(lang, "slide3_tips_title")}
  </p>
  <ul style="margin:8px 0 0;padding-left:18px;font-size:13px;color:#1a1a1a;line-height:1.8;">
    {_s3_tips_html}
  </ul>
</div>
""",
    },
]

if not st.session_state.tutorial_done:
    step = st.session_state.tutorial_step
    slide = SLIDE_CONTENT[step]

    _icon_html = (
        slide['icon']
        if isinstance(slide['icon'], str) and slide['icon'].startswith('<')
        else '<div style="font-size:52px;line-height:1;">' + str(slide['icon']) + '</div>'
    )
    _dot_parts = []
    for i in range(TUTORIAL_STEPS):
        if i == step:
            _dot_parts.append(
                '<span style="display:inline-block;width:12px;height:12px;'
                'border-radius:50%;background:#1a7a3c;margin:0 3px;"></span>'
            )
        else:
            _dot_parts.append(
                '<span style="display:inline-block;width:10px;height:10px;'
                'border-radius:50%;background:#dce8dc;'
                'border:1.5px solid #a8cfb0;margin:0 3px;"></span>'
            )
    _dots_html = "".join(_dot_parts)

    _modal_html = (
        '<div style="max-width:680px;margin:20px auto 0;'
        'background:#ffffff;border-radius:28px;padding:40px 44px 24px;'
        'box-shadow:0 24px 80px rgba(0,0,0,.35);position:relative;">'
        '<div style="position:absolute;top:0;left:0;right:0;height:7px;'
        'background:linear-gradient(90deg,#0d4a22,#1a7a3c,#2a9d50,#f5a623);'
        'border-radius:28px 28px 0 0;"></div>'
        '<div style="text-align:center;margin-bottom:22px;">'
        + _icon_html
        + '<h2 style="font-size:22px;font-weight:800;margin:12px 0 4px;color:#0d4a22;">'
        + slide['title']
        + '</h2>'
        '<p style="font-size:13px;color:#666;margin:0;">'
        + slide['subtitle']
        + '</p>'
        '</div>'
        '<hr style="border:none;border-top:1px solid #e8f0e8;margin:0 0 20px;">'
        + slide['body']
        + '<div style="display:flex;justify-content:center;gap:6px;margin-top:20px;align-items:center;">'
        + _dots_html
        + '</div>'
        '</div>'
    )
    st.markdown(_modal_html, unsafe_allow_html=True)

    _gap, _btn_area, _gap2 = st.columns([1, 4, 1])
    with _btn_area:
        btn_cols = st.columns([2, 1, 1, 2])

        with btn_cols[0]:
            if st.button(t(lang, "skip_btn"), use_container_width=True):
                st.session_state.tutorial_done = True
                st.rerun()

        with btn_cols[1]:
            if step > 0:
                if st.button(t(lang, "prev_btn"), use_container_width=True):
                    st.session_state.tutorial_step -= 1
                    st.rerun()

        with btn_cols[2]:
            if step < TUTORIAL_STEPS - 1:
                if st.button(t(lang, "next_btn"), type="primary", use_container_width=True):
                    st.session_state.tutorial_step += 1
                    st.rerun()

        with btn_cols[3]:
            if step == TUTORIAL_STEPS - 1:
                if st.button(t(lang, "start_btn"), type="primary", use_container_width=True):
                    st.session_state.tutorial_done = True
                    st.rerun()

    st.stop()   # don't render app tabs while tutorial is showing

# =============================================================================
# HERO BANNER (COMPACT)
# =============================================================================
st.markdown(f"""
<div class="hero-banner">
  <div style="display:flex;align-items:center;gap:14px;">
    <img src="{LOGO_B64}"
         style="width:54px;height:54px;border-radius:12px;object-fit:cover;
                box-shadow:0 2px 10px rgba(0,0,0,.25);"
         alt="Anna-Setu Logo"/>
    <div>
      <h1 style="color:#ffffff !important;font-size:25px;font-weight:800;margin:0 0 2px;">Anna-Setu</h1>
      <p style="color:#ffffff !important;font-size:13.5px;opacity:.92;margin:0;">{t(lang, "hero_subtitle")}</p>
      <span class="hero-tag">🌿 1M1B · IBM SkillsBuild · AICTE · Pankhuri Govila</span>
    </div>
  </div>
  <div class="hero-stats">
    <div class="hero-stat"><span class="num">4h / 2h</span><span class="lbl">{t(lang, "stat_shelters")}</span></div>
    <div class="hero-stat"><span class="num">5°C - 65°C</span><span class="lbl">{t(lang, "stat_rules")}</span></div>
    <div class="hero-stat"><span class="num">QR + PDF</span><span class="lbl">{t(lang, "stat_transit")}</span></div>
    <div class="hero-stat"><span class="num">1-Click</span><span class="lbl">{t(lang, "stat_compost")}</span></div>
    <div class="hero-stat"><span class="num">6</span><span class="lbl">{t(lang, "stat_langs")}</span></div>
  </div>
</div>
""", unsafe_allow_html=True)

# Compact active workspace / language / tutorial strip
_bar_col1, _bar_col2 = st.columns([1.8, 4.2])
with _bar_col1:
    st.markdown('<div class="restart-tutorial-container">', unsafe_allow_html=True)
    if st.button(t(lang, "restart_tutorial"), key="btn_restart_tutorial", help=t(lang, "restart_tutorial_help"), type="secondary"):
        st.session_state.tutorial_done = False
        st.session_state.tutorial_step = 0
        st.rerun()
    st.markdown('</div>', unsafe_allow_html=True)
with _bar_col2:
    _active_role_lbl = t_opt(lang, "opt_roles", st.session_state.role)
    st.markdown(
        f'<div style="display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;'
        f'gap:8px;padding-top:6px;font-size:12.5px;color:#2e5939;">'
        f'<span>{t(lang, "quick_tip")}</span>'
        f'<span style="background:#ffffff;border:1px solid #a8cfb0;border-radius:999px;'
        f'padding:3px 12px;font-size:11.5px;font-weight:700;color:#1a7a3c;">'
        f'{_active_role_lbl} · 🌐 {LANG_LABELS[lang]}</span>'
        f'</div>',
        unsafe_allow_html=True,
    )

def _parse_hhmm_to_time(val, default_t=dt_time(12, 30)):
    if isinstance(val, dt_time):
        return val
    try:
        return datetime.strptime(str(val).strip(), "%H:%M").time()
    except Exception:
        return default_t

# =============================================================================
# TAB 1 - DONATE SURPLUS FOOD
# =============================================================================
def _render_tab1():
    st.markdown(f"""
<div class="section-card" style="background:#f1f8f1;border-left:4px solid #2e7d32;">
  {t(lang, "t1_howto")}
</div>
""", unsafe_allow_html=True)

    # Initialize Tab 1 session state keys cleanly so switching language preserves values
    if "t1_meal" not in st.session_state:
        _p0 = MEAL_PRESETS["Lunch"]
        st.session_state.t1_meal = "Lunch"
        st.session_state.t1_servings = _p0["servings"]
        st.session_state.t1_item = _p0["item"]
        st.session_state.t1_cat = _p0["cat"]
        st.session_state.t1_stor = _p0["stor"]
        st.session_state.t1_prep_time = _parse_hhmm_to_time(_p0["time_prep"], dt_time(12, 30))
        st.session_state.t1_assess_time = _parse_hhmm_to_time(_p0["time_assess"], dt_time(14, 0))
    if "t1_pickup" not in st.session_state:
        st.session_state.t1_pickup = "Gate 2 - Rear Kitchen Entrance"

    def _on_t1_meal_change():
        m = st.session_state.t1_meal
        pr = MEAL_PRESETS.get(m, MEAL_PRESETS["Lunch"])
        st.session_state.t1_servings = pr["servings"]
        st.session_state.t1_item = pr["item"]
        st.session_state.t1_cat = pr["cat"]
        st.session_state.t1_stor = pr["stor"]
        st.session_state.t1_prep_time = _parse_hhmm_to_time(pr["time_prep"], dt_time(12, 30))
        st.session_state.t1_assess_time = _parse_hhmm_to_time(pr["time_assess"], dt_time(14, 0))

    # Demo scenario loader
    st.markdown(f'<div class="step-pill" style="background:linear-gradient(90deg,#555,#777);">{t(lang, "t1_demo_hdr")}</div>', unsafe_allow_html=True)
    demo_cols = st.columns(3)
    for idx, (key, sc) in enumerate(DEMO_SCENARIOS.items()):
        with demo_cols[idx]:
            if st.button(t(lang, sc["label_key"]), key=f"demo_{key}", help=t(lang, sc["help_key"]), use_container_width=True):
                st.session_state.t1_meal = sc["meal"]
                st.session_state.t1_servings = sc["servings"]
                st.session_state.t1_item = sc["item"]
                st.session_state.t1_cat = sc["cat"]
                st.session_state.t1_stor = sc["stor"]
                st.session_state.t1_prep_time = _parse_hhmm_to_time(sc["time_prep"], dt_time(12, 30))
                st.session_state.t1_assess_time = _parse_hhmm_to_time(sc["time_assess"], dt_time(14, 0))
                st.rerun()

    col_input, col_output = st.columns([1, 1], gap="large")

    with col_input:
        st.markdown(f'<div class="step-pill">{t(lang, "t1_step1")}</div>', unsafe_allow_html=True)
        with st.container(border=True):
            c_p1, c_p2 = st.columns(2)
            with c_p1:
                facility_input = st.selectbox(
                    t(lang, "t1_facility"),
                    options=FACILITY_KEYS,
                    format_func=lambda k: t_opt(lang, "opt_facilities", k),
                    key="t1_facility_sb",
                )
            with c_p2:
                origin_zone_id = st.selectbox(
                    t(lang, "t1_zone"),
                    options=ZONE_IDS,
                    format_func=lambda z: t_opt(lang, "opt_zones", z),
                    key="t1_zone_sb",
                )
            pickup_loc_input = st.text_input(
                t(lang, "t1_pickup"),
                key="t1_pickup",
            )

        st.markdown(f'<div class="step-pill">{t(lang, "t1_step2")}</div>', unsafe_allow_html=True)
        with st.container(border=True):
            c_m1, c_m2 = st.columns(2)
            with c_m1:
                meal_type_choice = st.selectbox(
                    t(lang, "t1_meal_type"),
                    options=MEAL_KEYS,
                    format_func=lambda m: t_opt(lang, "opt_meals", m),
                    key="t1_meal",
                    on_change=_on_t1_meal_change,
                )
            with c_m2:
                servings_input = st.number_input(
                    t(lang, "t1_servings"),
                    min_value=1, max_value=2000, step=5,
                    key="t1_servings",
                )
            item_input = st.text_input(
                t(lang, "t1_food_items"),
                key="t1_item",
            )
            c_cat, c_hand = st.columns(2)
            with c_cat:
                category_key = st.selectbox(
                    t(lang, "t1_category"),
                    options=CATEGORY_KEYS,
                    format_func=lambda c: t_opt(lang, "opt_categories", c),
                    key="t1_cat",
                )
            with c_hand:
                handling_state_choice = st.selectbox(
                    t(lang, "t1_handling_lbl"),
                    options=HANDLING_KEYS,
                    format_func=lambda h: t_opt(lang, "opt_handling", h),
                    key="t1_handling_sb",
                )
            c_t1, c_t2 = st.columns(2)
            with c_t1:
                _tp_obj = st.time_input(
                    t(lang, "t1_time_prep"),
                    help=t(lang, "t1_time_prep_help"),
                    step=300,
                    key="t1_prep_time",
                )
            with c_t2:
                _ta_obj = st.time_input(
                    t(lang, "t1_time_curr"),
                    help=t(lang, "t1_time_curr_help"),
                    step=300,
                    key="t1_assess_time",
                )
            def _set_assess_time_now():
                _ist = timezone(timedelta(hours=5, minutes=30))
                st.session_state.t1_assess_time = datetime.now(_ist).time().replace(second=0, microsecond=0)

            st.button(
                t(lang, "t1_now_btn"),
                key="btn_t1_now",
                on_click=_set_assess_time_now,
                use_container_width=True,
            )

            time_prep_input = _tp_obj.strftime("%H:%M") if _tp_obj else "12:30"
            time_assess_input = _ta_obj.strftime("%H:%M") if _ta_obj else "14:00"

            c_s1, c_s2 = st.columns(2)
            with c_s1:
                storage_key = st.selectbox(
                    t(lang, "t1_storage"),
                    options=STORAGE_KEYS,
                    format_func=lambda s: t_opt(lang, "opt_storages", s),
                    key="t1_stor",
                )
            with c_s2:
                temp_input = st.number_input(
                    t(lang, "t1_temp"),
                    min_value=0.0, max_value=100.0, value=None, step=0.5,
                    placeholder=t(lang, "t1_temp_ph"),
                    help=t(lang, "t1_temp_help"),
                    key="t1_temp_input",
                )

            st.markdown(f"**{t(lang, 't1_hygiene_hdr')}**")
            hyg_c1, hyg_c2 = st.columns(2)
            with hyg_c1:
                hyg_smell_ok = st.checkbox(t(lang, "t1_hyg_smell"), value=True, key="t1_hyg_smell_cb")
            with hyg_c2:
                hyg_vessel_ok = st.checkbox(t(lang, "t1_hyg_vessel"), value=True, key="t1_hyg_vessel_cb")
            hygiene_ok = hyg_smell_ok and hyg_vessel_ok
            if not hygiene_ok:
                st.error(t(lang, "t1_hyg_reject"), icon="🚫")

            with st.expander(t(lang, "t1_photo_exp"), expanded=False):
                _photo_file = st.file_uploader(
                    t(lang, "t1_photo_upload"),
                    type=["png", "jpg", "jpeg"],
                    key="t1_photo_up",
                )
                if _photo_file is not None:
                    st.image(_photo_file, width=200, caption=_photo_file.name)

            # Input validation
            _time_error = None
            _temp_warning = None
            try:
                _tp = datetime.strptime(time_prep_input.strip(), "%H:%M")
                _ta = datetime.strptime(time_assess_input.strip(), "%H:%M")
                if _ta < _tp:
                    _time_error = t(lang, "t1_err_yesterday")
            except ValueError:
                _time_error = t(lang, "t1_err_hhmm")
            if storage_key in ("hot_holding", "refrigerated") and (temp_input is None or temp_input == 0.0):
                _temp_warning = t(lang, "t1_warn_temp_hot" if storage_key == "hot_holding" else "t1_warn_temp_cold")
            if _time_error:
                st.error(f"⏰ {_time_error}", icon="⚠️")
            if _temp_warning:
                st.warning(f"🌡️ {_temp_warning}", icon="🌡️")

        # Live safety preview
        st.markdown(f'<div class="step-pill">{t(lang, "t1_step3")}</div>', unsafe_allow_html=True)
        temp_c_val = float(temp_input) if (temp_input is not None) else None

        sync_data = None
        if not _time_error:
            try:
                sync_data = pipeline.sync_ai_pipeline_configurations(
                    origin_zone=origin_zone_id, item=item_input,
                    servings=int(servings_input), category_key=category_key,
                    time_prepared=time_prep_input, assessment_time=time_assess_input,
                    storage_condition=storage_key, measured_temp_celsius=temp_c_val,
                    handling_state=handling_state_choice,
                )
            except ValueError:
                sync_data = None

        with st.container(border=True):
            if sync_data:
                _rule_text = sync_data["retrieved_safety_rule"]
                _shelter_text = sync_data["ai_matched_shelter"]
                st.markdown(
                    f'<div style="background:#f0f7f2;border:1.5px solid #a8cfb0;border-radius:10px;'
                    f'padding:10px 14px;font-size:13px;color:#1a1a1a;margin-bottom:10px;">'
                    f'<strong style="color:#1a7a3c;">{t(lang, "t1_safety_rule")}</strong> {_rule_text}</div>',
                    unsafe_allow_html=True
                )
                st.markdown(
                    f'<div style="background:#f0f7f2;border:1.5px solid #a8cfb0;border-radius:10px;'
                    f'padding:10px 14px;font-size:13px;color:#1a1a1a;">'
                    f'<strong style="color:#1a7a3c;">{t(lang, "t1_nearest_shelter")}</strong> {_shelter_text}</div>',
                    unsafe_allow_html=True
                )
                st.caption(t(lang, "t1_preview_note"))
            else:
                st.info(t(lang, "t1_preview_invalid"))

        run_button = st.button(
            t(lang, "t1_check_btn"),
            type="primary", use_container_width=True
        )

    with col_output:
        st.markdown(t(lang, "t1_results_hdr"))
        if run_button:
            if _time_error:
                st.session_state.pop("t1_last_res", None)
                st.error(t(lang, "t1_err_fix_times"), icon="⚠️")
            else:
                _shelter_display = (
                    sync_data["ai_matched_shelter"]
                    if sync_data
                    else "Auto-Match Closest Verified Shelter (Recommended)"
                )
                _computed_res = pipeline.evaluate_surplus(
                    item=item_input, servings=int(servings_input), category_key=category_key,
                    time_prepared=time_prep_input, assessment_time=time_assess_input,
                    storage_condition=storage_key, origin_zone=origin_zone_id,
                    shelter_display_name=_shelter_display,
                    pickup_location=pickup_loc_input, facility_place=facility_input,
                    meal_type=meal_type_choice, measured_temp_celsius=temp_c_val,
                    handling_state=handling_state_choice,
                )
                if not hygiene_ok:
                    _computed_res["evaluation"]["status"] = "NON_COMPLIANT_REJECTED"
                    _computed_res["evaluation"]["badge"] = "🔴 REJECTED (HYGIENE CHECK FAILED)"
                    _computed_res["evaluation"]["reason"] = t(lang, "t1_hyg_reject")
                    _computed_res["evaluation"]["lnn_action"] = (
                        "Divert immediately to Campus Bio-Recycling / Aerated Composting "
                        "(FSSAI Surplus Food Reg 4(1) organoleptic check failed)."
                    )
                    _computed_res["split_allocations"] = []

                _matched_name = (_computed_res.get("shelter_details") or {}).get("name", "Campus Bio-Recycling")
                if _computed_res["evaluation"]["status"] == "NON_COMPLIANT_REJECTED":
                    _matched_name = "LNN Campus Bio-Recycling"
                _batch_id = compute_batch_id(
                    item=item_input,
                    time_prepared=time_prep_input,
                    shelter=_matched_name,
                )

                st.session_state.t1_last_res = {
                    "res": _computed_res,
                    "batch_id": _batch_id,
                    "origin_zone": origin_zone_id,
                    "storage_key": storage_key,
                    "handling_state": handling_state_choice,
                    "meal_type": meal_type_choice,
                    "hygiene_ok": hygiene_ok,
                    "photo_name": _photo_file.name if _photo_file is not None else None,
                    "item": item_input,
                    "servings": int(servings_input),
                    "time_prepared": time_prep_input,
                    "pickup_loc": pickup_loc_input,
                    "facility": facility_input,
                }
                st.session_state.dispatch_log.append({
                    "time": datetime.now().strftime("%H:%M:%S"),
                    "batch_id": _batch_id,
                    "facility": facility_input,
                    "item": item_input,
                    "servings": int(servings_input),
                    "status": _computed_res["evaluation"]["status"],
                    "destination": _matched_name,
                    "transit_min": _computed_res["evaluation"]["timeline"].get("transit_minutes", 0),
                })
                st.rerun()

        _saved = st.session_state.get("t1_last_res")
        if _saved and not _time_error:
            res = _saved["res"]
            eval_data = res["evaluation"]
            timeline  = eval_data["timeline"]
            status    = eval_data["status"]
            _batch_id = _saved.get("batch_id", "AS-BATCH")

            _shelter_obj = res.get("shelter_details") or {}
            _split_plan = res.get("split_allocations") or []
            _shelter_cap = _shelter_obj.get("capacity_servings", 0) if _shelter_obj else 0
            if status != "NON_COMPLIANT_REJECTED" and len(_split_plan) > 1:
                _total_alloc = sum(sp["allocated_servings"] for sp in _split_plan)
                st.info(
                    f"🚚 **Auto-Split Activated:** {_saved['servings']} servings exceed single-shelter capacity "
                    f"({_shelter_cap}). Automatically split {_total_alloc} servings across {len(_split_plan)} verified shelters below.",
                    icon="🏠",
                )
            elif _shelter_cap and _saved["servings"] > _shelter_cap and status != "NON_COMPLIANT_REJECTED":
                st.warning(
                    t(lang, "t1_cap_warn").format(
                        servings=_saved["servings"],
                        name=_shelter_obj.get("name", "this shelter"),
                        cap=_shelter_cap,
                    ),
                    icon="🏠",
                )

            safe_until = timeline.get("safe_pickup_by", "N/A")
            _remaining = timeline.get("max_allowed_minutes", 240) - timeline.get("total_exposure_minutes", 0)
            _loc_badge = localize_verdict_badge(status, eval_data["badge"], lang)

            if status == "COMPLIANT_SAFE":
                st.markdown(f"""
<div style="background:#1b5e20;border-radius:16px;padding:20px 24px;margin-bottom:16px;text-align:center;">
  <div style="font-size:22px;font-weight:800;color:#ffffff;">{_loc_badge}</div>
  <div style="font-size:14px;color:#a5d6a7;margin-top:6px;">{t(lang, "t1_safe_until")} <strong style="color:#ffffff;">{safe_until}</strong> &nbsp;·&nbsp; <strong style="color:#ffffff;">{_remaining} {t(lang, "t1_min_rem")}</strong></div>
  <div style="font-size:13px;color:#c8e6c9;margin-top:8px;">{eval_data['reason']}</div>
</div>""", unsafe_allow_html=True)
            elif status == "COMPLIANT_URGENT":
                st.markdown(f"""
<div style="background:#e65100;border-radius:16px;padding:20px 24px;margin-bottom:16px;text-align:center;">
  <div style="font-size:22px;font-weight:800;color:#ffffff;">{_loc_badge}</div>
  <div style="font-size:14px;color:#ffe0b2;margin-top:6px;">{t(lang, "t1_act_now")} <strong style="color:#ffffff;">{safe_until}</strong> &nbsp;·&nbsp; <strong style="color:#ffffff;">{_remaining} {t(lang, "t1_min_rem")}</strong></div>
  <div style="font-size:13px;color:#ffccbc;margin-top:8px;">{eval_data['reason']}</div>
</div>""", unsafe_allow_html=True)
            else:
                st.markdown(f"""
<div style="background:#b71c1c;border-radius:16px;padding:20px 24px;margin-bottom:16px;text-align:center;">
  <div style="font-size:22px;font-weight:800;color:#ffffff;">{_loc_badge}</div>
  <div style="font-size:14px;color:#ffcdd2;margin-top:6px;">{t(lang, "t1_no_shelter")}</div>
  <div style="font-size:13px;color:#ef9a9a;margin-top:8px;">{eval_data['reason']}</div>
</div>""", unsafe_allow_html=True)

            if eval_data.get("temp_summary") and eval_data["temp_summary"] != "NOT MEASURED":
                st.warning(f"{t(lang, 't1_temp_lbl')} {eval_data['temp_summary']}")

            _u = t(lang, "t1_m_unit")
            m1, m2, m3, m4 = st.columns(4)
            m1.metric(t(lang, "t1_m_elapsed"),   f"{timeline['elapsed_minutes']} {_u}")
            m2.metric(t(lang, "t1_m_delivery"),  f"{timeline['transit_minutes']} {_u}")
            m3.metric(t(lang, "t1_m_total"),     f"{timeline['total_exposure_minutes']} {_u}")
            m4.metric(
                t(lang, "t1_m_remaining"),
                f"{_remaining} {_u}",
                help=f"{timeline.get('max_allowed_minutes',240)} - {timeline['total_exposure_minutes']} = {_remaining} {_u}",
            )

            _full_loc_str = f"{_saved['facility']} ({_saved['pickup_loc']})" if _saved['facility'] else _saved['pickup_loc']
            _localized_wa = localize_whatsapp_alert(
                raw_alert=res["broadcast_message"],
                status=status,
                shelter_name=_shelter_obj.get("name", eval_data["parameters"]["shelter"]),
                item=_saved["item"],
                servings=_saved["servings"],
                time_prepared=_saved["time_prepared"],
                safe_until=safe_until,
                full_loc=_full_loc_str,
                reason_en=eval_data["reason"],
                action_en=eval_data["lnn_action"],
                lang=lang,
            )

            with st.expander(t(lang, "t1_exp_wa"), expanded=True):
                st.caption(t(lang, "t1_exp_wa_cap"))
                _wa_phone_raw = st.text_input(
                    t(lang, "t1_wa_phone"),
                    value="",
                    placeholder=t(lang, "t1_wa_phone_ph"),
                    key="t1_wa_phone_input",
                )
                _digits = "".join(ch for ch in _wa_phone_raw if ch.isdigit())
                if len(_digits) == 10:
                    _digits = "91" + _digits
                _encoded_msg = urllib.parse.quote(_localized_wa, safe="")
                if _digits:
                    _wa_url = f"https://wa.me/{_digits}?text={_encoded_msg}"
                else:
                    _wa_url = f"https://api.whatsapp.com/send?text={_encoded_msg}"

                st.link_button(
                    t(lang, "t1_wa_direct_btn"),
                    url=_wa_url,
                    type="primary",
                    use_container_width=True,
                )
                st.caption(t(lang, "t1_wa_direct_note"))

                st.write("---")
                st.markdown(f"**{t(lang, 't1_wa_api_hdr')}**")
                _default_wh = ""
                try:
                    _default_wh = st.secrets.get("WHATSAPP_WEBHOOK_URL", "")
                except Exception:
                    _default_wh = ""
                _wh_url = st.text_input(
                    t(lang, "t1_wa_webhook_lbl"),
                    value=_default_wh,
                    placeholder=t(lang, "t1_wa_webhook_ph"),
                    key="t1_wa_webhook_input",
                )
                if st.button(t(lang, "t1_wa_api_btn"), key="t1_wa_api_btn_click", use_container_width=True):
                    _api_payload = {
                        "event": "anna_setu_whatsapp_dispatch",
                        "timestamp": datetime.now().strftime("%Y-%m-%dT%H:%M:%S"),
                        "status": status,
                        "shelter": _shelter_obj.get("name", eval_data["parameters"]["shelter"]),
                        "food_item": _saved["item"],
                        "servings": _saved["servings"],
                        "safe_until_ist": safe_until,
                        "recipient_phone": _digits or "COMMUNITY_GROUP_TARGET",
                        "message": _localized_wa,
                    }
                    if _wh_url.strip().startswith(("http://", "https://")):
                        try:
                            _req = urllib.request.Request(
                                _wh_url.strip(),
                                data=json.dumps(_api_payload).encode("utf-8"),
                                headers={"Content-Type": "application/json"},
                                method="POST",
                            )
                            with urllib.request.urlopen(_req, timeout=8) as _resp:
                                st.success(f"✅ Webhook Dispatch Sent! HTTP {_resp.getcode()}")
                        except Exception as _wh_err:
                            st.error(f"Webhook error: {_wh_err}")
                    else:
                        st.success(t(lang, "t1_wa_api_dryrun"))
                        st.code(json.dumps(_api_payload, indent=2, ensure_ascii=False), language="json")

                st.caption(t(lang, "t1_wa_preview_lbl"))
                st.code(_localized_wa, language="markdown")

            with st.expander(t(lang, "t1_exp_rules"), expanded=False):
                for rule in eval_data.get("retrieved_rules", []):
                    st.markdown(f"**[{rule.get('id')}] {rule.get('clause')}**")
                    st.info(f"\"{rule.get('text')}\"")

            if status != "NON_COMPLIANT_REJECTED" and len(_split_plan) > 1:
                with st.expander(t(lang, "t1_split_hdr"), expanded=True):
                    _split_df = pd.DataFrame([
                        {
                            "Shelter": sp["shelter"]["name"],
                            "Zone": sp["shelter"]["zone_name"],
                            "Allocated Servings": sp["allocated_servings"],
                            "Distance (km)": sp.get("distance_km", 0),
                            "Transit (min)": sp.get("transit_mins", 20),
                        }
                        for sp in _split_plan
                    ])
                    st.dataframe(_split_df, use_container_width=True, hide_index=True)

            with st.expander(t(lang, "t1_map_hdr"), expanded=True):
                _orig_lat, _orig_lon = pipeline.ZONE_COORDS.get(
                    _saved.get("origin_zone", origin_zone_id), (26.8606, 80.9163)
                )
                _ranked = pipeline.rank_shelters(
                    origin_zone=_saved.get("origin_zone", origin_zone_id),
                    servings=_saved["servings"],
                    requires_cold_storage=(_saved.get("storage_key") == "refrigerated"),
                )
                _active_ids = (
                    {sp["shelter"]["id"] for sp in _split_plan}
                    if status != "NON_COMPLIANT_REJECTED" and _split_plan
                    else ({_shelter_obj.get("id")} if status != "NON_COMPLIANT_REJECTED" and _shelter_obj.get("id") else set())
                )
                _map_pts = [{
                    "name": f"ORIGIN: {_saved['facility']}",
                    "role": "Campus Kitchen",
                    "lat": _orig_lat,
                    "lon": _orig_lon,
                    "color": [21, 101, 192, 230],
                    "radius": 380,
                }]
                _arcs = []
                for _rk in _ranked:
                    _sh = _rk["shelter"]
                    _is_sel = _sh.get("id") in _active_ids
                    _map_pts.append({
                        "name": f"{_sh['name']} ({_rk['transit_mins']} min, cap {_sh['capacity_servings']})",
                        "role": "Matched Shelter" if _is_sel else "Alternate Shelter",
                        "lat": _sh.get("lat", 26.85),
                        "lon": _sh.get("lon", 80.95),
                        "color": [26, 122, 60, 240] if _is_sel else [158, 158, 158, 160],
                        "radius": 360 if _is_sel else 240,
                    })
                    if _is_sel:
                        _arcs.append({
                            "src_lon": _orig_lon,
                            "src_lat": _orig_lat,
                            "dst_lon": _sh.get("lon", 80.95),
                            "dst_lat": _sh.get("lat", 26.85),
                            "name": _sh["name"],
                        })

                _layers = [
                    pdk.Layer(
                        "ScatterplotLayer",
                        data=_map_pts,
                        get_position=["lon", "lat"],
                        get_fill_color="color",
                        get_radius="radius",
                        pickable=True,
                    )
                ]
                if _arcs:
                    _layers.append(
                        pdk.Layer(
                            "ArcLayer",
                            data=_arcs,
                            get_source_position=["src_lon", "src_lat"],
                            get_target_position=["dst_lon", "dst_lat"],
                            get_source_color=[21, 101, 192, 200],
                            get_target_color=[26, 122, 60, 220],
                            get_width=4,
                            pickable=True,
                        )
                    )
                _deck = pdk.Deck(
                    map_style=None,
                    initial_view_state=pdk.ViewState(latitude=26.855, longitude=80.945, zoom=11.2, pitch=30),
                    layers=_layers,
                    tooltip={"text": "{name}\n{role}"},
                )
                st.pydeck_chart(_deck, use_container_width=True)

            with st.expander(t(lang, "t1_qr_exp"), expanded=False):
                _qr_col, _pdf_col = st.columns([1.15, 1.85], gap="medium")
                _qr_shelter = _shelter_obj.get("name", eval_data["parameters"]["shelter"])
                _qr_bytes = generate_gate_pass_qr(
                    batch_id=_batch_id,
                    item=_saved["item"],
                    servings=_saved["servings"],
                    safe_until=safe_until,
                    status=status,
                    shelter=_qr_shelter,
                    pickup_loc=_saved["pickup_loc"],
                )
                with _qr_col:
                    st.image(_qr_bytes, use_container_width=True)
                    st.markdown(
                        f'<div style="text-align:center;font-size:11.5px;font-weight:700;color:#1a472a;">'
                        f'Gate Pass: {_batch_id}</div>',
                        unsafe_allow_html=True,
                    )
                with _pdf_col:
                    st.markdown(f"**Batch ID:** `{_batch_id}`")
                    st.markdown(f"**Safe Until:** `{safe_until} IST`")
                    st.markdown(f"**Destination:** {_qr_shelter}")
                    st.markdown(f"**Shelter FSSAI:** `{_shelter_obj.get('fssai_reg_status', 'Verified')}`")
                _pdf_bytes = generate_schedule_ii_pdf(
                    batch_id=_batch_id,
                    eval_data=eval_data,
                    facility=_saved["facility"],
                    meal_type=_saved.get("meal_type", "Lunch"),
                    pickup_loc=_saved["pickup_loc"],
                    qr_png_bytes=_qr_bytes,
                )
                st.download_button(
                    t(lang, "t1_pdf_btn"),
                    data=_pdf_bytes,
                    file_name=f"AnnaSetu_{_batch_id}.pdf",
                    mime="application/pdf",
                    use_container_width=True,
                    key="btn_dl_schedule_pdf",
                )

            with st.expander(t(lang, "t1_exp_manifest"), expanded=False):
                st.markdown(t(lang, "t1_exp_manifest_note"))
                st.code(res["audit_manifest"], language="text")
        elif not run_button:
            _t1_cards_html = "".join([
                f'<div style="background:#f4f9f5;border:1px solid #d8ebd9;border-radius:12px;padding:12px 14px;">'
                f'<div style="font-size:12px;font-weight:700;color:#1a7a3c;margin-bottom:3px;">{ct}</div>'
                f'<div style="font-size:11px;color:#333;line-height:1.5;">{cd}</div></div>'
                for ct, cd in t(lang, "t1_empty_cards")
            ])
            st.markdown(f"""
<div class="section-card" style="padding:22px 24px;border:1.5px solid #cce5d2;border-radius:20px;background:#ffffff;">
  <div style="display:flex;align-items:center;gap:12px;margin-bottom:14px;">
    <div style="width:38px;height:38px;border-radius:10px;background:linear-gradient(135deg,#1a7a3c,#2a9d50);display:flex;align-items:center;justify-content:center;color:#ffffff;font-size:20px;">🛡️</div>
    <div>
      <h4 style="margin:0;font-size:15px;font-weight:800;color:#0d4a22;">{t(lang, "t1_empty_title")}</h4>
      <p style="margin:0;font-size:12px;color:#4a6b51;">{t(lang, "t1_empty_sub")}</p>
    </div>
  </div>
  <div style="display:grid;grid-template-columns:1fr 1fr;gap:10px;margin-bottom:16px;">
    {_t1_cards_html}
  </div>
  <div style="background:#eaf6ec;border:1.5px dashed #a8cfb0;border-radius:12px;padding:14px;text-align:center;">
    <div style="font-size:22px;margin-bottom:4px;">👈</div>
    <div style="font-weight:700;color:#0d4a22;font-size:13px;margin-bottom:2px;">{t(lang, "t1_empty_cta_t")}</div>
    <div style="font-size:11px;color:#55785c;">{t(lang, "t1_empty_cta_s")}</div>
  </div>
  <div style="margin-top:12px;padding:10px 14px;background:#fff8e1;border-radius:10px;border-left:3px solid #f9a825;">
    <div style="font-size:11px;color:#5d4037;line-height:1.6;">
      {t(lang, "t1_empty_shelter_note")}
    </div>
  </div>
</div>
""", unsafe_allow_html=True)

    if st.session_state.dispatch_log:
        with st.expander(t(lang, "t1_log_hdr"), expanded=False):
            _log_df = pd.DataFrame(st.session_state.dispatch_log)[::-1]
            st.dataframe(_log_df, use_container_width=True, hide_index=True)
            st.download_button(
                t(lang, "t1_log_dl"),
                data=_log_df.to_csv(index=False).encode("utf-8"),
                file_name="anna_setu_dispatch_log.csv",
                mime="text/csv",
                key="btn_dl_dispatch_log",
            )

# =============================================================================
# TAB 2 - PLAN HOW MUCH TO COOK
# =============================================================================
def _render_tab2():
    st.markdown(f"""
<div class="section-card" style="background:#fffde7;border-left:4px solid #f9a825;">
  {t(lang, "t2_howto")}
</div>
""", unsafe_allow_html=True)

    col_d1, col_d2 = st.columns([1, 1], gap="large")

    with col_d1:
        st.markdown(f'<div class="step-pill">{t(lang, "t2_step")}</div>', unsafe_allow_html=True)
        with st.container(border=True):
            enrolled_input = st.number_input(
                t(lang, "t2_enrolled"),
                min_value=100, max_value=5000, value=1200, step=50,
                key="t2_enrolled_ni",
            )
            c_m1, c_m2 = st.columns(2)
            with c_m1:
                meal_input = st.selectbox(
                    t(lang, "t2_which_meal"),
                    options=PLAN_MEAL_KEYS,
                    format_func=lambda m: t_opt(lang, "opt_meals", m),
                    key="t2_meal_sb",
                )
            with c_m2:
                day_input = st.selectbox(
                    t(lang, "t2_day"),
                    options=DAY_KEYS,
                    index=2,
                    format_func=lambda d: t_opt(lang, "opt_days", d),
                    key="t2_day_sb",
                )
            c_c1, c_c2 = st.columns(2)
            with c_c1:
                cal_input = st.selectbox(
                    t(lang, "t2_campus"),
                    options=CALENDAR_KEYS,
                    format_func=lambda c: t_opt(lang, "opt_calendar", c),
                    key="t2_cal_sb",
                )
            with c_c2:
                weather_input = st.selectbox(
                    t(lang, "t2_weather"),
                    options=WEATHER_KEYS,
                    format_func=lambda w: t_opt(lang, "opt_weather", w),
                    key="t2_weather_sb",
                )
            base_rate_input = st.slider(
                t(lang, "t2_att_rate"), min_value=50, max_value=100, value=85, step=1,
                help=t(lang, "t2_att_help"),
                key="t2_rate_sl",
            )
            st.caption(t(lang, "t2_att_cap"))
            baseline_buffer_pct = st.slider(
                t(lang, "t2_buf_pct"),
                min_value=0, max_value=50, value=25, step=5,
                help=t(lang, "t2_buf_help"),
                key="t2_buf_sl",
            )
        btn_demand = st.button(t(lang, "t2_btn"), type="primary", use_container_width=True)

    with col_d2:
        st.markdown(t(lang, "t2_plan_hdr"))
        if btn_demand:
            _buf = baseline_buffer_pct / 100.0
            d_res = pipeline.predict_meal_demand(
                enrolled_students=int(enrolled_input), meal_type=meal_input,
                day_of_week=day_input, academic_calendar=cal_input,
                weather=weather_input, base_turnout_rate=float(base_rate_input) / 100.0
            )
            _traditional = int(d_res['predicted_turnout_students'] * (1 + _buf))
            _prevented = max(0, _traditional - d_res['recommended_cooking_target'])
            st.success(
                t(lang, "t2_success").format(
                    turnout=d_res['predicted_turnout_students'],
                    rate=d_res['turnout_rate_pct'],
                    target=d_res['recommended_cooking_target'],
                    trad=_traditional,
                    buf=baseline_buffer_pct,
                )
            )
            st.caption(t(lang, "t2_model_cap").format(buf=baseline_buffer_pct))

            _money_saved = _prevented * 42.50
            dm1, dm2, dm3 = st.columns(3)
            dm1.metric(t(lang, "t2_m_prev"), f"{_prevented}")
            dm2.metric(t(lang, "t2_m_money"), f"Rs.{_money_saved:,.2f}")
            dm3.metric(t(lang, "t2_m_water"), f"{_prevented * 266:,.0f} L")
            st.caption(t(lang, "t2_water_cap"))
            st.info(t(lang, "t2_nodouble"))
            st.write("---")
            st.markdown(t(lang, "t2_ing_hdr"))
            ing = d_res["ingredient_breakdown_kg"]
            _buf_factor = 1 + _buf
            _c_ing = t(lang, "t2_col_ing")
            _c_wo  = t(lang, "t2_col_without")
            _c_wi  = t(lang, "t2_col_with")
            _c_sav = t(lang, "t2_col_saved")
            rows = [
                {_c_ing: t_opt(lang, "opt_ingredients", "rice"),   _c_wo: round(ing['rice_or_grains_kg']*_buf_factor,1),  _c_wi: round(ing['rice_or_grains_kg'],1),  _c_sav: round(ing['rice_or_grains_kg']*_buf,1)},
                {_c_ing: t_opt(lang, "opt_ingredients", "dal"),    _c_wo: round(ing['dal_or_lentils_kg']*_buf_factor,1),  _c_wi: round(ing['dal_or_lentils_kg'],1),  _c_sav: round(ing['dal_or_lentils_kg']*_buf,1)},
                {_c_ing: t_opt(lang, "opt_ingredients", "veg"),    _c_wo: round(ing['vegetables_kg']*_buf_factor,1),      _c_wi: round(ing['vegetables_kg'],1),      _c_sav: round(ing['vegetables_kg']*_buf,1)},
                {_c_ing: t_opt(lang, "opt_ingredients", "oil"),    _c_wo: round(ing['cooking_oil_kg']*_buf_factor,1),     _c_wi: round(ing['cooking_oil_kg'],1),     _c_sav: round(ing['cooking_oil_kg']*_buf,1)},
                {_c_ing: t_opt(lang, "opt_ingredients", "dairy"),  _c_wo: round(ing['dairy_or_paneer_kg']*_buf_factor,1), _c_wi: round(ing['dairy_or_paneer_kg'],1), _c_sav: round(ing['dairy_or_paneer_kg']*_buf,1)},
                {_c_ing: t_opt(lang, "opt_ingredients", "spices"), _c_wo: round(ing['spices_kg']*_buf_factor,1),          _c_wi: round(ing['spices_kg'],1),          _c_sav: round(ing['spices_kg']*_buf,1)},
            ]
            rows.append({
                _c_ing: t_opt(lang, "opt_ingredients", "total"),
                _c_wo:  round(sum(r[_c_wo]  for r in rows), 1),
                _c_wi:  round(sum(r[_c_wi]  for r in rows), 1),
                _c_sav: round(sum(r[_c_sav] for r in rows), 1),
            })
            df_ing = pd.DataFrame(rows)
            st.dataframe(df_ing, use_container_width=True, hide_index=True)
            st.caption(t(lang, "t2_ing_cap").format(buf=baseline_buffer_pct))

            _rec_text = t(lang, "t2_kitchen_msg").format(
                target=d_res['recommended_cooking_target'],
                meal=t_opt(lang, "opt_meals", meal_input),
                turnout=d_res['predicted_turnout_students'],
                prev=_prevented,
                buf=baseline_buffer_pct,
                money=_money_saved,
                water=_prevented * 266,
            )
            st.markdown(f"""
<div style="background:#1b5e20;border-radius:14px;padding:18px 22px;margin-top:12px;">
  <div style="font-size:13px;font-weight:700;color:#a5d6a7;margin-bottom:4px;">
    {t(lang, "t2_kitchen_hdr")}
  </div>
  <div style="font-size:17px;font-weight:800;color:#ffffff;line-height:1.5;">
    {_rec_text}
  </div>
</div>
""", unsafe_allow_html=True)
        else:
            _t2_cards_html = "".join([
                f'<div style="background:#fefce8;border:1px solid #fef08a;border-radius:14px;padding:14px 16px;">'
                f'<div style="font-size:13px;font-weight:700;color:#854d0e;margin-bottom:4px;">{ct}</div>'
                f'<div style="font-size:12px;color:#333;line-height:1.5;">{cd}</div></div>'
                for ct, cd in t(lang, "t2_empty_cards")
            ])
            st.markdown(f"""
<div class="section-card" style="padding:26px 24px;border:1.5px solid #f0dfb4;border-radius:20px;box-shadow:0 6px 24px rgba(249,168,37,.06);background:#ffffff;">
  <div style="display:flex;align-items:center;gap:12px;margin-bottom:18px;">
    <div style="width:42px;height:42px;border-radius:12px;background:linear-gradient(135deg,#f59e0b,#d97706);display:flex;align-items:center;justify-content:center;color:#ffffff;font-size:22px;box-shadow:0 3px 8px rgba(217,119,6,.3);">🔮</div>
    <div>
      <h4 style="margin:0;font-size:16px;font-weight:800;color:#92400e;">{t(lang, "t2_empty_title")}</h4>
      <p style="margin:0;font-size:12px;color:#78350f;">{t(lang, "t2_empty_sub")}</p>
    </div>
  </div>
  <div style="display:grid;grid-template-columns:1fr 1fr;gap:12px;margin-bottom:20px;">
    {_t2_cards_html}
  </div>
  <div style="background:linear-gradient(135deg, #fefce8 0%, #fef9c3 100%);border:1.5px dashed #ca8a04;border-radius:14px;padding:16px;text-align:center;">
    <div style="font-size:24px;margin-bottom:6px;">👈</div>
    <div style="font-weight:700;color:#713f12;font-size:13.5px;margin-bottom:2px;">{t(lang, "t2_empty_cta_t")}</div>
    <div style="font-size:12px;color:#854d0e;">{t(lang, "t2_empty_cta_s")}</div>
  </div>
</div>
""", unsafe_allow_html=True)

# =============================================================================
# TAB 3 - PLATE-WASTE RECYCLER
# =============================================================================
def _render_live_iot_feed_body(lang_code: str):
    _events = fetch_recent_iot_events(limit=12)
    if _events:
        _ev_df = pd.DataFrame(_events)
        _ev_df["weight_grams"] = (_ev_df["weight_kg"] * 1000.0).round(0)
        _m1, _m2, _m3 = st.columns(3)
        _m1.metric("DB Events", len(_events))
        _m2.metric("Avg Tray Waste", f"{_ev_df['weight_grams'].mean():.0f} g")
        _m3.metric("Total Tracked", f"{_ev_df['weight_kg'].sum():.2f} kg")
        st.dataframe(
            _ev_df[["event_id", "timestamp", "station_id", "food_item", "weight_grams", "water_litres", "co2e_grams"]],
            use_container_width=True,
            hide_index=True,
        )
    else:
        st.info(t(lang_code, "t3_live_empty"))

if hasattr(st, "fragment"):
    @st.fragment(run_every=5)
    def _render_live_iot_feed(lang_code: str):
        _render_live_iot_feed_body(lang_code)
else:
    def _render_live_iot_feed(lang_code: str):
        _render_live_iot_feed_body(lang_code)

def _render_tab3():
    st.markdown(f"""
<div class="section-card" style="background:#f1f8f1;border-left:4px solid #388e3c;">
  {t(lang, "t3_howto")}
</div>
""", unsafe_allow_html=True)

    col_b1, col_b2 = st.columns([1, 1], gap="large")

    with col_b1:
        st.markdown(f'<div class="step-pill">{t(lang, "t3_sim_hdr")}</div>', unsafe_allow_html=True)
        with st.container(border=True):
            sim_hostel_block = st.selectbox(
                t(lang, "t3_hostel"),
                options=HOSTEL_BLOCK_KEYS,
                format_func=lambda b: t_opt(lang, "opt_hostel_blocks", b),
                key="t3_block_sb",
            )
            sim_waste_grams  = st.slider(
                t(lang, "t3_slider"),
                min_value=0, max_value=450, value=175, step=5,
                key="t3_grams_sl",
            )
            sim_daily_diners = st.number_input(
                t(lang, "t3_diners"),
                min_value=100, max_value=5000, value=850, step=50,
                key="t3_diners_ni",
            )

        sim_water_liters = (sim_waste_grams / 1000.0) * 760.0
        sim_co2e_grams   = (sim_waste_grams / 1000.0) * 2300.0
        sim_block_msg    = t_opt(lang, "block_messages", sim_hostel_block)
        sim_block_disp   = t_opt(lang, "opt_hostel_blocks", sim_hostel_block)

        st.markdown(f'<div class="step-pill" style="margin-top:14px;">{t(lang, "t3_kiosk_hdr")}</div>', unsafe_allow_html=True)
        st.markdown(f"""
<div class="kiosk-screen" style="background:linear-gradient(135deg, #0d4a22 0%, #155724 100%);border-radius:18px;padding:22px 26px;color:#ffffff !important;font-size:14.5px;line-height:1.8;box-shadow:0 6px 20px rgba(13,74,34,.35);border:1.5px solid rgba(255,255,255,.18);">
  <div style="font-size:19px;font-weight:800;color:#ffd54f !important;margin-bottom:12px;">
    {t(lang, "t3_kiosk_hey")} <strong class="kiosk-gold" style="color:#ffd54f !important;font-weight:800;">{sim_waste_grams}g</strong> <span style="color:#ffd54f !important;">{t(lang, "t3_kiosk_plate")}</span>
  </div>
  <div style="color:#ffffff !important;margin-bottom:6px;">
    💧 <strong style="color:#ffffff !important;">{t(lang, "t3_kiosk_water")}</strong> <span style="color:#ffffff !important;">~{sim_water_liters:.1f} {t(lang, "t3_kiosk_litres")}</span>
    <span class="kiosk-subtext" style="color:#d1e7dd !important;font-size:12.5px;">{t(lang, "t3_kiosk_water_sub")}</span>
  </div>
  <div style="color:#ffffff !important;margin-bottom:6px;">
    🌍 <strong style="color:#ffffff !important;">{t(lang, "t3_kiosk_carbon")}</strong> <span style="color:#ffffff !important;">{sim_co2e_grams:.0f} {t(lang, "t3_kiosk_co2")}</span>
  </div>
  <div style="color:#ffffff !important;margin-bottom:12px;">
    🏆 <strong style="color:#ffffff !important;">{t(lang, "t3_kiosk_block")} ({sim_block_disp}):</strong> <span class="kiosk-highlight" style="color:#a3e635 !important;font-weight:700;">{sim_block_msg}</span>
  </div>
  <div style="background:rgba(255,255,255,.12);border-radius:10px;padding:12px 16px;color:#ffffff !important;font-size:13px;border-left:3px solid #ffd54f;">
    💡 <strong style="color:#ffffff !important;">{t(lang, "t3_kiosk_tip_lbl")}</strong> <span style="color:#ffffff !important;">{t(lang, "t3_kiosk_tip")}</span>
  </div>
</div>
""", unsafe_allow_html=True)

    with col_b2:
        st.markdown(f'<div class="step-pill">{t(lang, "t3_right_hdr")}</div>', unsafe_allow_html=True)

        cum_daily_waste_kg = (sim_daily_diners * sim_waste_grams) / 1000.0
        compost_yield_kg   = cum_daily_waste_kg * 0.15
        annual_compost_kg  = compost_yield_kg * 240
        methane_avoided_kg = cum_daily_waste_kg * 1.9

        k1, k2 = st.columns(2)
        k1.metric(t(lang, "t3_m1"), f"{cum_daily_waste_kg:.1f} kg")
        k2.metric(t(lang, "t3_m2"), f"{compost_yield_kg:.1f} kg", delta=t(lang, "t3_m2_d"))
        k3, k4 = st.columns(2)
        k3.metric(t(lang, "t3_m3"), f"{annual_compost_kg:,.0f} kg", delta=t(lang, "t3_m3_d"))
        k4.metric(t(lang, "t3_m4"), f"{methane_avoided_kg:.1f} kg CO2e", delta=t(lang, "t3_m4_d"))

        st.write("---")
        st.caption(t(lang, "t3_caption").format(diners=int(sim_daily_diners)))
        st.markdown(t(lang, "t3_steps_hdr"))
        steps_html = "".join([
            f'<div style="display:flex;gap:12px;margin-bottom:10px;">'
            f'<div style="background:#2e7d32;color:white;border-radius:50%;width:26px;height:26px;'
            f'display:flex;align-items:center;justify-content:center;font-weight:700;font-size:12px;flex-shrink:0;">{n}</div>'
            f'<div style="font-size:13px;color:#333;">{txt}</div></div>'
            for n, txt in enumerate(t(lang, "t3_steps"), 1)
        ])
        st.markdown(f'<div style="background:white;border-radius:12px;padding:16px 18px;border:1px solid #e0e8e0;">{steps_html}</div>', unsafe_allow_html=True)

        st.markdown(f'<div class="step-pill" style="margin-top:18px;">{t(lang, "t3_esp_hdr")}</div>', unsafe_allow_html=True)
        st.caption(t(lang, "t3_esp_cap"))
        _c_iot1, _c_iot2 = st.columns(2)
        with _c_iot1:
            _btn_esp = st.button(t(lang, "t3_esp_btn"), key="btn_esp32", use_container_width=True)
        with _c_iot2:
            _btn_log_db = st.button(t(lang, "t3_live_log_btn"), key="btn_log_iot_db", type="primary", use_container_width=True)

        if _btn_log_db:
            _kiosk_id = f"KIOSK-{sim_hostel_block.replace(' ', '-').upper()[:8]}"
            _eid = log_iot_event({
                "station_id": _kiosk_id,
                "event_type": "tray_return",
                "food_item": sim_hostel_block,
                "weight_kg": round(sim_waste_grams / 1000.0, 3),
                "water_litres": round(sim_water_liters, 1),
                "co2e_grams": round(sim_co2e_grams, 0),
                "dry_biomass_grams": round(sim_waste_grams * 0.15, 1),
                "status": "LOGGED",
            })
            st.success(t(lang, "t3_live_logged").format(eid=_eid))

        if _btn_esp:
            import json as _json
            _ts = datetime.now().strftime("%Y-%m-%dT%H:%M:%S")
            _payload = {
                "kiosk_id": f"KIOSK-{sim_hostel_block.replace(' ', '-').upper()[:8]}",
                "timestamp": _ts,
                "weight_grams": sim_waste_grams,
                "hostel_block": sim_hostel_block,
                "event": "tray_return",
                "metrics": {
                    "water_litres": round(sim_water_liters, 1),
                    "co2e_grams": round(sim_co2e_grams, 0),
                    "dry_biomass_grams": round(sim_waste_grams * 0.15, 1)
                }
            }
            st.code(_json.dumps(_payload, indent=2), language="json")
            st.caption(t(lang, "t3_esp_note"))

        st.markdown(f'<div class="step-pill" style="margin-top:16px;">{t(lang, "t3_live_hdr")}</div>', unsafe_allow_html=True)
        _render_live_iot_feed(lang)

# =============================================================================
# TAB 4 - ASK A FOOD SAFETY QUESTION
# =============================================================================
def _render_tab4():
    st.markdown(f"""
<div class="section-card" style="background:#e8eaf6;border-left:4px solid #3949ab;">
  {t(lang, "t4_howto")}
</div>
""", unsafe_allow_html=True)

    if "t4_query_input" not in st.session_state:
        st.session_state.t4_query_input = t("en", "t4_q_default")
        st.session_state.t4_last_lang = "en"
    elif st.session_state.get("t4_last_lang") != lang:
        # Update default sample prompt if it still matches another language's default
        _all_defaults = {t(lc, "t4_q_default") for lc in LANG_CODES}
        if st.session_state.t4_query_input in _all_defaults:
            st.session_state.t4_query_input = t(lang, "t4_q_default")
        st.session_state.t4_last_lang = lang

    st.markdown(f"**{t(lang, 't4_quick_hdr')}**")
    _qq_cols = st.columns(2)
    for idx, qq in enumerate(t(lang, "t4_quick_qs")):
        with _qq_cols[idx % 2]:
            if st.button(f"💬 {qq}", key=f"t4_qq_{lang}_{idx}", use_container_width=True):
                st.session_state.t4_query_input = qq
                st.rerun()

    c_q1, c_q2 = st.columns([3, 1])
    with c_q1:
        qa_query = st.text_input(
            t(lang, "t4_q_lbl"),
            placeholder=t(lang, "t4_q_ph"),
            key="t4_query_input",
        )
    with c_q2:
        qa_filter = st.selectbox(
            t(lang, "t4_filter_lbl"),
            options=QA_FILTER_KEYS,
            format_func=lambda f: t_opt(lang, "opt_qa_filters", f),
            key="t4_filter_sb",
        )

    with st.expander(t(lang, "t4_llm_exp"), expanded=False):
        _llm_c1, _llm_c2, _llm_c3 = st.columns([2, 1.5, 1.5])
        with _llm_c1:
            llm_url_in = st.text_input(
                t(lang, "t4_llm_url"),
                value="",
                placeholder="https://us-south.ml.cloud.ibm.com/ml/v1/text/chat",
                key="t4_llm_url_in",
            )
        with _llm_c2:
            llm_key_in = st.text_input(
                t(lang, "t4_llm_key"),
                value="",
                type="password",
                key="t4_llm_key_in",
            )
        with _llm_c3:
            llm_model_in = st.text_input(
                t(lang, "t4_llm_model"),
                value="ibm/granite-3-8b-instruct",
                key="t4_llm_model_in",
            )

    if st.button(t(lang, "t4_btn"), type="primary"):
        filter_source = None
        if qa_filter == "FSSAI Regulations Only":
            filter_source = "FSSAI"
        elif qa_filter == "Lucknow Nagar Nigam Rules Only":
            filter_source = "LUCKNOW_NAGAR_NIGAM"

        bridged_query = bridge_query_to_english(qa_query, lang)
        qa_result = pipeline.ask_regulations(
            query=bridged_query,
            top_k=3,
            filter_source=filter_source,
            llm_api_url=llm_url_in,
            llm_api_key=llm_key_in,
            llm_model_id=llm_model_in,
        )
        st.markdown(qa_result.get("synthesized_answer", ""))
        st.write("---")
        with st.expander(t(lang, "t4_rules_exp"), expanded=True):
            for idx, clause in enumerate(qa_result.get("retrieved_clauses", []), 1):
                st.markdown(f"### {idx}. [{clause.get('id')}] {clause.get('title')}")
                st.caption(
                    f"**{t(lang, 't4_source_lbl')}:** {clause.get('source_authority')} | "
                    f"**{t(lang, 't4_rule_lbl')}:** `{clause.get('clause')}` | "
                    f"**{t(lang, 't4_score_lbl')}:** `{clause.get('relevance_score', 0):.3f}`"
                )
                st.info(clause.get("text"))
                st.caption(f"{t(lang, 't4_kw_lbl')}: `{'`, `'.join(clause.get('keywords', []))}`")

# =============================================================================
# TAB 5 - FOOD SAFETY RULES GUIDE
# =============================================================================
def _render_tab5():
    st.markdown(f"""
<div class="section-card" style="background:#f1f8f1;border-left:4px solid #2e7d32;">
  {t(lang, "t5_intro")}
</div>
""", unsafe_allow_html=True)

    col_r1, col_r2 = st.columns(2, gap="large")

    with col_r1:
        st.markdown(t(lang, "t5_left_hdr"))
        st.caption(t(lang, "t5_left_cap"))
        with st.container(border=True):
            st.markdown(t(lang, "t5_danger_hdr"))
            st.markdown(t(lang, "t5_danger_body"))
        with st.container(border=True):
            st.markdown(t(lang, "t5_limits_hdr"))
            st.caption(t(lang, "t5_limits_cap"))
            st.markdown(t(lang, "t5_limits_tbl"))
        with st.container(border=True):
            st.markdown(t(lang, "t5_banned_hdr"))
            st.error(t(lang, "t5_banned_1"), icon="🚫")
            st.error(t(lang, "t5_banned_2"), icon="🚫")
        with st.container(border=True):
            st.markdown(t(lang, "t5_law_hdr"))
            st.success(t(lang, "t5_law_body"), icon="✅")
        with st.container(border=True):
            st.markdown(t(lang, "t5_rec_hdr"))
            st.info(t(lang, "t5_rec_body"), icon="📋")

    with col_r2:
        st.markdown(t(lang, "t5_right_hdr"))
        st.caption(t(lang, "t5_right_cap"))
        with st.container(border=True):
            st.markdown(t(lang, "t5_transit_hdr"))
            st.markdown(t(lang, "t5_transit_body"))
        with st.container(border=True):
            st.markdown(t(lang, "t5_dump_hdr"))
            st.error(t(lang, "t5_dump_body"), icon="⚠️")
        with st.container(border=True):
            st.markdown(t(lang, "t5_compost_hdr"))
            st.warning(t(lang, "t5_compost_body"), icon="🌿")
        with st.container(border=True):
            st.markdown(t(lang, "t5_gate_hdr"))
            st.info(t(lang, "t5_gate_body"), icon="🔖")

# =============================================================================
# TAB 6 - DATA ANALYTICS & ML INSIGHTS (SYNTHETIC 90-DAY TELEMETRY)
# =============================================================================
@st.cache_data
def _get_synthetic_df():
    return generate_synthetic_campus_dataset(days=90, seed=42)

@st.cache_data
def _get_ml_results(df_slice: pd.DataFrame):
    return train_turnout_ml_model(df_slice)

def _render_tab6():
    st.markdown(f"""
<div class="section-card" style="background:#eef7f0;border-left:4px solid #1a7a3c;">
  {t(lang, "t6_howto")}
</div>
""", unsafe_allow_html=True)

    raw_df = _get_synthetic_df()

    # Interactive filter bar
    st.markdown(f'<div class="step-pill">{t(lang, "t6_filters_hdr")}</div>', unsafe_allow_html=True)
    with st.container(border=True):
        fc1, fc2, fc3, fc4 = st.columns([1.4, 1.2, 1.0, 1.0])
        with fc1:
            all_halls = list(DINING_HALL_CONFIG.keys())
            sel_halls = st.multiselect(
                t(lang, "t6_f_hall"),
                options=all_halls,
                default=all_halls,
                key="t6_halls_ms",
            )
        with fc2:
            all_meals = ["Breakfast", "Lunch", "Dinner"]
            sel_meals = st.multiselect(
                t(lang, "t6_f_meal"),
                options=all_meals,
                default=all_meals,
                format_func=lambda m: t_opt(lang, "opt_meals", m),
                key="t6_meals_ms",
            )
        with fc3:
            lookback_days = st.slider(
                t(lang, "t6_f_days"),
                min_value=15, max_value=90, value=90, step=5,
                key="t6_days_sl",
            )
        with fc4:
            z_thresh = st.slider(
                t(lang, "t6_f_z"),
                min_value=1.5, max_value=3.0, value=2.0, step=0.1,
                key="t6_z_sl",
            )

    if not sel_halls:
        sel_halls = list(DINING_HALL_CONFIG.keys())
    if not sel_meals:
        sel_meals = ["Breakfast", "Lunch", "Dinner"]

    cutoff_date = raw_df["date"].max() - pd.Timedelta(days=lookback_days - 1)
    fdf = raw_df[
        (raw_df["dining_hall"].isin(sel_halls))
        & (raw_df["meal_type"].isin(sel_meals))
        & (raw_df["date"] >= cutoff_date)
    ].copy()

    # CSV export + top KPI strip
    dl_col, _sp = st.columns([1.6, 3.4])
    with dl_col:
        st.download_button(
            t(lang, "t6_dl_csv"),
            data=fdf.to_csv(index=False).encode("utf-8"),
            file_name="anna_setu_synthetic_90d_telemetry.csv",
            mime="text/csv",
            use_container_width=True,
        )

    ml_res = _get_ml_results(fdf)
    r2_disp = f"{ml_res['r2']:.3f}" if ml_res.get("ok") else "N/A"

    tk1, tk2, tk3, tk4, tk5 = st.columns(5)
    tk1.metric(t(lang, "t6_kpi_records"), f"{len(fdf):,}")
    tk2.metric(t(lang, "t6_kpi_rescued"), f"{fdf['rescued_food_kg'].sum():,.1f} kg")
    tk3.metric(t(lang, "t6_kpi_compost"), f"{fdf['dry_biomass_kg'].sum():,.1f} kg")
    tk4.metric(t(lang, "t6_kpi_co2"),     f"{fdf['co2e_avoided_kg'].sum():,.1f} kg")
    tk5.metric(t(lang, "t6_kpi_r2"),      r2_disp)

    st.write("---")

    # 1. Supply, Turnout & Surplus Diversion Trends
    st.markdown(f"#### {t(lang, 't6_sec_trends')}")
    st.caption(t(lang, "t6_sec_trends_cap"))

    daily_agg = (
        fdf.groupby("date", as_index=False)
        .agg(
            Prepared=("prepared_portions", "sum"),
            Turnout=("actual_turnout", "sum"),
            Donated=("donated_portions", "sum"),
        )
        .melt(id_vars="date", var_name="Series", value_name="Portions")
    )
    trend_chart = (
        alt.Chart(daily_agg)
        .mark_line(strokeWidth=2.5)
        .encode(
            x=alt.X("date:T", title="Date"),
            y=alt.Y("Portions:Q", title="Daily Portions"),
            color=alt.Color(
                "Series:N",
                scale=alt.Scale(
                    domain=["Prepared", "Turnout", "Donated"],
                    range=["#f5a623", "#1a7a3c", "#1565c0"],
                ),
            ),
            tooltip=["date:T", "Series:N", "Portions:Q"],
        )
        .properties(height=310)
        .interactive()
    )
    st.altair_chart(trend_chart, use_container_width=True)

    st.write("---")

    # 2. Live Scikit-Learn ML Turnout Regression & Feature Importance
    st.markdown(f"#### {t(lang, 't6_sec_ml')}")
    st.caption(t(lang, "t6_sec_ml_cap"))

    if ml_res.get("ok"):
        mm1, mm2, mm3, mm4 = st.columns(4)
        mm1.metric(t(lang, "t6_ml_r2"),   f"{ml_res['r2']:.4f}")
        mm2.metric(t(lang, "t6_ml_mae"),  f"{ml_res['mae']:.1f}")
        mm3.metric(t(lang, "t6_ml_rmse"), f"{ml_res['rmse']:.1f}")
        mm4.metric(t(lang, "t6_ml_mape"), f"{ml_res['mape']:.2f}%")

        ml_c1, ml_c2 = st.columns(2, gap="large")
        with ml_c1:
            st.markdown(f"**{t(lang, 't6_ml_scatter')}**")
            eval_df = ml_res["eval_df"]
            min_v = float(min(eval_df["Actual Turnout"].min(), eval_df["Predicted Turnout"].min()))
            max_v = float(max(eval_df["Actual Turnout"].max(), eval_df["Predicted Turnout"].max()))
            diag_df = pd.DataFrame({"x": [min_v, max_v], "y": [min_v, max_v]})
            scatter = (
                alt.Chart(eval_df)
                .mark_circle(size=55, opacity=0.72)
                .encode(
                    x=alt.X("Actual Turnout:Q", title="Actual Turnout (Test Set)"),
                    y=alt.Y("Predicted Turnout:Q", title="ML Predicted Turnout"),
                    color=alt.Color("Meal:N", scale=alt.Scale(range=["#1a7a3c", "#f5a623", "#1565c0"])),
                    tooltip=["Dining Hall:N", "Meal:N", "Actual Turnout:Q", "Predicted Turnout:Q", "Residual:Q"],
                )
            )
            diag_line = (
                alt.Chart(diag_df)
                .mark_line(strokeDash=[5, 5], color="#b71c1c", strokeWidth=2)
                .encode(x="x:Q", y="y:Q")
            )
            st.altair_chart((scatter + diag_line).properties(height=300).interactive(), use_container_width=True)

        with ml_c2:
            st.markdown(f"**{t(lang, 't6_ml_imp')}**")
            imp_df = ml_res["importance_df"]
            imp_chart = (
                alt.Chart(imp_df)
                .mark_bar(cornerRadiusTopRight=6, cornerRadiusBottomRight=6)
                .encode(
                    x=alt.X("Importance:Q", title="Relative Importance (%)"),
                    y=alt.Y("Feature:N", sort="-x", title=""),
                    color=alt.Color("Importance:Q", scale=alt.Scale(scheme="greens"), legend=None),
                    tooltip=["Feature:N", "Importance:Q"],
                )
                .properties(height=300)
            )
            st.altair_chart(imp_chart, use_container_width=True)

        # Interactive What-If ML Inference Sandbox
        with st.expander(t(lang, "t6_ml_whatif"), expanded=True):
            wc1, wc2, wc3, wc4, wc5, wc6 = st.columns(6)
            with wc1:
                w_hall = st.selectbox("Hall", list(DINING_HALL_CONFIG.keys()), key="t6_w_hall")
            with wc2:
                w_meal = st.selectbox("Meal", ["Lunch", "Dinner", "Breakfast"], key="t6_w_meal")
            with wc3:
                w_dow = st.selectbox("Day", DAY_KEYS, index=2, key="t6_w_dow")
            with wc4:
                w_acad = st.selectbox("Term", ["Regular Term", "Exam Week", "Post-Exam", "Weekend"], key="t6_w_acad")
            with wc5:
                w_weath = st.selectbox("Weather", ["Clear", "Hot", "Monsoon Rain", "Cool"], key="t6_w_weath")
            with wc6:
                w_temp = st.number_input("Temp (C)", min_value=5.0, max_value=48.0, value=26.0, step=1.0, key="t6_w_temp")

            w_enrolled = DINING_HALL_CONFIG[w_hall]["enrolled"]
            w_input = pd.DataFrame([{
                "dining_hall": w_hall,
                "meal_type": w_meal,
                "day_of_week": w_dow,
                "academic_period": w_acad,
                "weather": w_weath,
                "temp_c": float(w_temp),
                "enrolled_diners": w_enrolled,
            }])
            ml_pred_turnout = int(round(float(ml_res["model"].predict(w_input)[0])))
            ml_prep = int(round(ml_pred_turnout * 1.05))
            naive_prep = int(round(w_enrolled * 1.10))
            st.success(t(lang, "t6_ml_whatif_res").format(pred=ml_pred_turnout, prep=ml_prep, naive=naive_prep))
    else:
        st.warning(ml_res.get("error", "Insufficient records for ML training."))

    st.write("---")

    # 3. Statistical Plate-Waste Anomaly Detection & 4. Thermal Danger Zone
    an_col, rk_col = st.columns(2, gap="large")

    with an_col:
        st.markdown(f"#### {t(lang, 't6_sec_anom')}")
        st.caption(t(lang, "t6_sec_anom_cap").format(z=z_thresh))
        anom_df = detect_plate_waste_anomalies(fdf, z_threshold=z_thresh)
        spikes = anom_df[anom_df["status"] == "Anomaly Spike"]
        st.info(
            t(lang, "t6_anom_found").format(
                count=len(spikes),
                ucl=float(anom_df["upper_control_g"].iloc[0]),
                mean=float(anom_df["mean_g"].iloc[0]),
            )
        )
        base_line = alt.Chart(anom_df).mark_line(color="#1a7a3c", strokeWidth=2).encode(
            x=alt.X("date:T", title="Date"),
            y=alt.Y("avg_waste_g:Q", title="Avg Plate Waste (g/diner)"),
        )
        ucl_rule = alt.Chart(anom_df).mark_rule(color="#c62828", strokeDash=[5, 4], strokeWidth=1.8).encode(
            y="upper_control_g:Q"
        )
        pts = alt.Chart(anom_df).mark_circle(size=65).encode(
            x="date:T",
            y="avg_waste_g:Q",
            color=alt.Color(
                "status:N",
                scale=alt.Scale(domain=["Normal", "Anomaly Spike"], range=["#2a9d50", "#c62828"]),
            ),
            tooltip=["date:T", "avg_waste_g:Q", "z_score:Q", "status:N"],
        )
        st.altair_chart((base_line + ucl_rule + pts).properties(height=300).interactive(), use_container_width=True)

    with rk_col:
        st.markdown(f"#### {t(lang, 't6_sec_risk')}")
        st.caption(t(lang, "t6_sec_risk_cap"))
        surplus_df = fdf[fdf["surplus_portions"] > 0].copy()
        dz_band = pd.DataFrame({"y1": [5.0], "y2": [65.0]})
        band = alt.Chart(dz_band).mark_rect(opacity=0.14, color="#f5a623").encode(
            y=alt.Y("y1:Q", title="Holding Temp (C)"),
            y2="y2:Q",
        )
        dots = alt.Chart(surplus_df).mark_circle(size=45, opacity=0.72).encode(
            x=alt.X("elapsed_mins:Q", title="Elapsed Holding Time (min)"),
            y=alt.Y("holding_temp_c:Q", title="Holding Temp (C)"),
            color=alt.Color(
                "fssai_status:N",
                scale=alt.Scale(
                    domain=["Safe", "Urgent", "Rejected"],
                    range=["#1a7a3c", "#f59e0b", "#c62828"],
                ),
            ),
            tooltip=["date_str:N", "dining_hall:N", "meal_type:N", "elapsed_mins:Q", "holding_temp_c:Q", "fssai_status:N"],
        )
        rule_150 = alt.Chart(pd.DataFrame({"x": [150]})).mark_rule(color="#e65100", strokeDash=[4, 4]).encode(x="x:Q")
        rule_240 = alt.Chart(pd.DataFrame({"x": [240]})).mark_rule(color="#b71c1c", strokeDash=[6, 3]).encode(x="x:Q")
        st.altair_chart((band + dots + rule_150 + rule_240).properties(height=300).interactive(), use_container_width=True)

    st.write("---")

    # 5. Hall Benchmarking & Correlation Heatmap
    st.markdown(f"#### {t(lang, 't6_sec_corr')}")
    hc1, hc2 = st.columns(2, gap="large")

    with hc1:
        st.markdown(f"**{t(lang, 't6_hall_bar_title')}**")
        hall_summary = (
            fdf.groupby("dining_hall", as_index=False)
            .agg(
                Avg_Plate_Waste_g=("plate_waste_g_per_diner", "mean"),
                Donated_Portions=("donated_portions", "sum"),
            )
        )
        hall_summary["Avg_Plate_Waste_g"] = hall_summary["Avg_Plate_Waste_g"].round(1)
        bar_c = (
            alt.Chart(hall_summary)
            .mark_bar(cornerRadiusTopLeft=8, cornerRadiusTopRight=8)
            .encode(
                x=alt.X("dining_hall:N", title="Dining Hall", axis=alt.Axis(labelAngle=-15)),
                y=alt.Y("Avg_Plate_Waste_g:Q", title="Avg Plate Waste (g/diner)"),
                color=alt.Color("Donated_Portions:Q", scale=alt.Scale(scheme="greens"), title="Donated"),
                tooltip=["dining_hall:N", "Avg_Plate_Waste_g:Q", "Donated_Portions:Q"],
            )
            .properties(height=300)
        )
        st.altair_chart(bar_c, use_container_width=True)

    with hc2:
        st.markdown(f"**{t(lang, 't6_corr_title')}**")
        corr_long = compute_correlation_matrix(fdf)
        heatmap = (
            alt.Chart(corr_long)
            .mark_rect()
            .encode(
                x=alt.X("Variable X:N", title=""),
                y=alt.Y("Variable Y:N", title=""),
                color=alt.Color(
                    "Correlation:Q",
                    scale=alt.Scale(domain=[-1, 0, 1], range=["#c62828", "#f8fafc", "#1a7a3c"]),
                ),
                tooltip=["Variable X:N", "Variable Y:N", "Correlation:Q"],
            )
        )
        text_labels = heatmap.mark_text(baseline="middle", fontSize=11, fontWeight="bold").encode(
            text=alt.Text("Correlation:Q", format=".2f"),
            color=alt.condition(
                "datum.Correlation > 0.5 || datum.Correlation < -0.5",
                alt.value("#ffffff"),
                alt.value("#1a1a1a"),
            ),
        )
        st.altair_chart((heatmap + text_labels).properties(height=300), use_container_width=True)

    with st.expander(t(lang, "t6_raw_exp"), expanded=False):
        st.dataframe(fdf.head(50), use_container_width=True, hide_index=True)

# =============================================================================
# ROLE-FILTERED TAB DISPATCHER
# =============================================================================
ROLE_TAB_MAP = {
    "all": [0, 1, 2, 3, 4, 5],
    "kitchen": [0, 1, 4],
    "student": [2, 3, 4],
    "admin": [5, 3, 4, 0],
}
_all_tab_labels = t(lang, "tabs")
_active_tab_indices = ROLE_TAB_MAP.get(st.session_state.role, [0, 1, 2, 3, 4, 5])
_tab_renderers = {
    0: _render_tab1,
    1: _render_tab2,
    2: _render_tab3,
    3: _render_tab4,
    4: _render_tab5,
    5: _render_tab6,
}
_rendered_tabs = st.tabs([_all_tab_labels[i] for i in _active_tab_indices])
for _tab_slot, _tab_idx in zip(_rendered_tabs, _active_tab_indices):
    with _tab_slot:
        _tab_renderers[_tab_idx]()
