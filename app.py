"""
app.py  –  SuperBFSI AI Email Marketing  (FULLY LIVE EDITION)
==============================================================
Redesigned with professional BFSI dark dashboard UI.

HOW TO RUN:
  Terminal 1:  python server.py
  Terminal 2:  streamlit run app.py
"""

import streamlit as st
import streamlit.components.v1 as components
import tempfile
import os
import json
import time
import pandas as pd
import requests
from dotenv import dotenv_values

from email_sender import send_email
from data_loader import load_customers, summarise_customers
from agents.segmentation_agent import segment_customers
from agents.email_agent import generate_email, qa_agent
from agents.personalisation_agent import generate_personalised_email
from models.behaviour_predictor import BehaviourPredictor
from tracker.email_tracker import get_tracker
from tracker.conversion_dashboard import render_dashboard
from feedback.feedback_dashboard import render_feedback_dashboard
from evaluation.eval_dashboard import render_eval_dashboard

_cfg = dotenv_values(os.path.join(os.path.dirname(__file__), ".env"))
TRACKING_SERVER = _cfg.get("TRACKING_SERVER_URL", "http://localhost:5001").rstrip("/")

st.set_page_config(
    page_title="SuperBFSI · AI Campaign Intelligence",
    page_icon="🏦",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Syne:wght@400;500;600;700;800&family=Space+Mono:wght@400;700&family=Outfit:wght@300;400;500;600;700&display=swap');

*, *::before, *::after { box-sizing: border-box; }
html, body, .stApp { font-family: 'Outfit', sans-serif; }

/* ── APP BACKGROUND ── */
.stApp {
    background: #03070f;
    background-image:
        radial-gradient(ellipse 100% 60% at 0% 0%, rgba(14,60,180,0.22) 0%, transparent 55%),
        radial-gradient(ellipse 70% 50% at 100% 100%, rgba(99,20,180,0.14) 0%, transparent 55%),
        radial-gradient(ellipse 50% 40% at 50% 50%, rgba(0,200,255,0.04) 0%, transparent 70%);
    background-attachment: fixed;
}

/* Subtle noise grain overlay */
.stApp::before {
    content: '';
    position: fixed; inset: 0; pointer-events: none; z-index: 0;
    background-image: url("data:image/svg+xml,%3Csvg viewBox='0 0 256 256' xmlns='http://www.w3.org/2000/svg'%3E%3Cfilter id='noise'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='0.9' numOctaves='4' stitchTiles='stitch'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23noise)' opacity='0.03'/%3E%3C/svg%3E");
    background-repeat: repeat; background-size: 200px 200px; opacity: 0.4;
}

/* ── SIDEBAR ── */
[data-testid="stSidebar"] {
    background: linear-gradient(180deg, #050b1a 0%, #060d20 60%, #040a16 100%) !important;
    border-right: 1px solid rgba(99,102,241,0.15) !important;
    box-shadow: 4px 0 40px rgba(0,0,0,0.5) !important;
}
[data-testid="stSidebar"] .block-container { padding: 1.5rem 1.1rem; }

/* ── SIDEBAR BRAND ── */
.sidebar-brand {
    display: flex; align-items: center; gap: 12px;
    padding: 6px 0 22px 0;
    border-bottom: 1px solid rgba(255,255,255,0.06);
    margin-bottom: 22px;
}
.sidebar-brand-icon {
    width: 42px; height: 42px;
    background: linear-gradient(135deg, #3b5bdb 0%, #0ea5e9 100%);
    border-radius: 13px;
    display: flex; align-items: center; justify-content: center;
    font-size: 20px;
    box-shadow: 0 4px 20px rgba(59,91,219,0.5), 0 0 0 1px rgba(255,255,255,0.08) inset;
}
.sidebar-brand-title {
    font-family: 'Syne', sans-serif;
    font-size: 16px; font-weight: 800;
    color: #f0f4ff; letter-spacing: -0.3px; line-height: 1.1;
}
.sidebar-brand-sub {
    font-size: 9px; font-weight: 600;
    color: rgba(99,102,241,0.7); letter-spacing: 2.5px; text-transform: uppercase;
    margin-top: 2px;
}

/* ── NAV LABELS ── */
.nav-section-label {
    font-family: 'Space Mono', monospace;
    font-size: 8px; font-weight: 700; letter-spacing: 3px;
    text-transform: uppercase; color: rgba(99,102,241,0.4);
    padding: 18px 0 8px 0; margin: 0;
}

/* ── RADIO NAV ── */
.stRadio > div { gap: 3px !important; }
.stRadio > div > label {
    background: transparent !important;
    border: 1px solid transparent !important;
    border-radius: 11px !important;
    padding: 10px 14px !important;
    color: rgba(148,163,184,0.7) !important;
    font-size: 13px !important; font-weight: 500 !important;
    transition: all 0.18s cubic-bezier(0.4,0,0.2,1) !important;
    cursor: pointer !important; font-family: 'Outfit', sans-serif !important;
}
.stRadio > div > label:hover {
    background: rgba(59,91,219,0.12) !important;
    color: #a5b4fc !important;
    border-color: rgba(99,102,241,0.2) !important;
    transform: translateX(3px) !important;
}

/* ── STATUS BADGES ── */
.status-badge {
    display: flex; align-items: center; gap: 8px;
    padding: 10px 14px; border-radius: 12px;
    font-size: 12px; font-weight: 600; margin-top: 8px;
    font-family: 'Outfit', sans-serif;
}
.status-badge.online {
    background: rgba(16,185,129,0.08); border: 1px solid rgba(16,185,129,0.2); color: #34d399;
}
.status-badge.offline {
    background: rgba(239,68,68,0.08); border: 1px solid rgba(239,68,68,0.2); color: #f87171;
}
.status-dot { width: 8px; height: 8px; border-radius: 50%; flex-shrink: 0; }
.status-dot.green {
    background: #10b981;
    box-shadow: 0 0 0 3px rgba(16,185,129,0.2), 0 0 10px rgba(16,185,129,0.6);
    animation: pulseGreen 2s ease infinite;
}
.status-dot.red { background: #ef4444; }
@keyframes pulseGreen {
    0%,100% { box-shadow: 0 0 0 3px rgba(16,185,129,0.2), 0 0 10px rgba(16,185,129,0.6); }
    50% { box-shadow: 0 0 0 6px rgba(16,185,129,0.08), 0 0 20px rgba(16,185,129,0.3); }
}

/* ── PAGE HEADER ── */
.page-header {
    padding: 32px 0 26px 0;
    border-bottom: 1px solid rgba(255,255,255,0.05);
    margin-bottom: 30px;
    position: relative;
}
.page-header::after {
    content: '';
    position: absolute; bottom: -1px; left: 0; width: 120px; height: 1px;
    background: linear-gradient(90deg, #3b5bdb, transparent);
}
.page-eyebrow {
    font-family: 'Space Mono', monospace;
    font-size: 9px; font-weight: 700; letter-spacing: 4px; text-transform: uppercase;
    background: linear-gradient(90deg, #6366f1, #0ea5e9);
    -webkit-background-clip: text; -webkit-text-fill-color: transparent;
    margin-bottom: 10px; display: inline-block;
}
.page-title {
    font-family: 'Syne', sans-serif;
    font-size: 34px; font-weight: 800; color: #eef2ff;
    line-height: 1.1; margin: 0 0 10px 0; letter-spacing: -0.5px;
}
.page-subtitle { font-size: 14px; color: rgba(148,163,184,0.6); font-weight: 400; margin: 0; }

/* ── SECTION CARDS ── */
.section-card {
    background: rgba(10,18,40,0.6);
    border: 1px solid rgba(99,102,241,0.12);
    border-radius: 20px; overflow: hidden; margin-bottom: 20px;
    backdrop-filter: blur(20px);
    box-shadow: 0 4px 40px rgba(0,0,0,0.3), 0 1px 0 rgba(255,255,255,0.04) inset;
    transition: border-color 0.25s, box-shadow 0.25s;
}
.section-card:hover {
    border-color: rgba(99,102,241,0.22);
    box-shadow: 0 8px 50px rgba(0,0,0,0.4), 0 0 0 1px rgba(99,102,241,0.08), 0 1px 0 rgba(255,255,255,0.05) inset;
}
.section-card-header {
    display: flex; align-items: center; justify-content: space-between;
    padding: 16px 22px; border-bottom: 1px solid rgba(99,102,241,0.1);
    background: rgba(8,14,35,0.6);
}
.section-card-title {
    font-family: 'Syne', sans-serif;
    font-size: 13px; font-weight: 700; color: #a5b4fc; letter-spacing: 0.2px;
}
.section-card-body { padding: 22px; }

/* ── FORM INPUTS ── */
.stTextInput > div > div > input,
.stTextArea > div > div > textarea {
    background: rgba(8,16,45,0.7) !important;
    border: 1px solid rgba(99,102,241,0.2) !important;
    border-radius: 12px !important;
    color: #c7d2fe !important;
    font-family: 'Outfit', sans-serif !important;
    font-size: 14px !important;
    transition: all 0.2s !important;
}
.stTextInput > div > div > input:focus,
.stTextArea > div > div > textarea:focus {
    border-color: rgba(99,102,241,0.55) !important;
    box-shadow: 0 0 0 3px rgba(99,102,241,0.1), 0 0 20px rgba(99,102,241,0.08) !important;
    background: rgba(10,20,55,0.8) !important;
}
label[data-testid="stWidgetLabel"] p {
    font-family: 'Space Mono', monospace !important;
    font-size: 10px !important; font-weight: 700 !important;
    letter-spacing: 1.5px !important; text-transform: uppercase !important;
    color: rgba(99,102,241,0.5) !important;
}

/* ── SELECTBOXES ── */
.stSelectbox > div > div {
    background: rgba(8,16,45,0.7) !important;
    border: 1px solid rgba(99,102,241,0.2) !important;
    border-radius: 12px !important;
    color: #c7d2fe !important;
}

/* ── BUTTONS ── */
.stButton > button {
    background: linear-gradient(135deg, #3b5bdb 0%, #0ea5e9 100%) !important;
    color: #fff !important; border: none !important;
    border-radius: 12px !important;
    font-family: 'Syne', sans-serif !important;
    font-weight: 700 !important; font-size: 13px !important;
    letter-spacing: 0.3px !important;
    box-shadow: 0 4px 24px rgba(59,91,219,0.4), 0 1px 0 rgba(255,255,255,0.15) inset !important;
    transition: all 0.2s cubic-bezier(0.4,0,0.2,1) !important;
    padding: 0.6rem 1.4rem !important;
}
.stButton > button:hover {
    transform: translateY(-2px) !important;
    box-shadow: 0 8px 32px rgba(59,91,219,0.55), 0 0 0 1px rgba(255,255,255,0.1) inset !important;
    filter: brightness(1.1) !important;
}
.stButton > button:active { transform: translateY(0) !important; }

/* ── METRICS ── */
[data-testid="stMetric"] {
    background: rgba(10,18,42,0.6) !important;
    border: 1px solid rgba(99,102,241,0.15) !important;
    border-radius: 16px !important; padding: 18px 20px !important;
    backdrop-filter: blur(10px) !important;
    box-shadow: 0 2px 20px rgba(0,0,0,0.25), 0 1px 0 rgba(255,255,255,0.04) inset !important;
    transition: all 0.2s !important;
}
[data-testid="stMetric"]:hover {
    border-color: rgba(99,102,241,0.28) !important;
    transform: translateY(-2px) !important;
}
[data-testid="stMetricLabel"] p {
    font-family: 'Space Mono', monospace !important;
    font-size: 9px !important; letter-spacing: 2px !important;
    text-transform: uppercase !important; color: rgba(99,102,241,0.5) !important;
    font-weight: 700 !important;
}
[data-testid="stMetricValue"] {
    font-family: 'Space Mono', monospace !important;
    color: #e0e7ff !important; font-size: 28px !important;
}
[data-testid="stMetricDelta"] { font-family: 'Outfit', sans-serif !important; }

/* ── DATAFRAME ── */
[data-testid="stDataFrame"] {
    border-radius: 16px !important; overflow: hidden !important;
    border: 1px solid rgba(99,102,241,0.15) !important;
    box-shadow: 0 4px 30px rgba(0,0,0,0.3) !important;
}

/* ── ALERTS ── */
.stSuccess {
    background: rgba(16,185,129,0.08) !important;
    border: 1px solid rgba(16,185,129,0.22) !important;
    border-radius: 12px !important;
    border-left: 3px solid #10b981 !important;
}
.stWarning {
    background: rgba(245,158,11,0.08) !important;
    border: 1px solid rgba(245,158,11,0.22) !important;
    border-radius: 12px !important;
    border-left: 3px solid #f59e0b !important;
}
.stError {
    background: rgba(239,68,68,0.08) !important;
    border: 1px solid rgba(239,68,68,0.22) !important;
    border-radius: 12px !important;
    border-left: 3px solid #ef4444 !important;
}
.stInfo {
    background: rgba(14,165,233,0.08) !important;
    border: 1px solid rgba(14,165,233,0.22) !important;
    border-radius: 12px !important;
    border-left: 3px solid #0ea5e9 !important;
}

/* ── PROGRESS BAR ── */
.stProgress > div > div > div > div {
    background: linear-gradient(90deg, #3b5bdb, #0ea5e9, #a855f7) !important;
    background-size: 200% 100% !important;
    border-radius: 20px !important;
    animation: shimmerBar 2s linear infinite !important;
}
@keyframes shimmerBar { 0%{background-position:200% 0} 100%{background-position:-200% 0} }
.stProgress > div > div { background: rgba(30,40,80,0.4) !important; border-radius: 20px !important; }

/* ── EXPANDER ── */
.stExpander {
    background: rgba(8,14,38,0.5) !important;
    border: 1px solid rgba(99,102,241,0.12) !important;
    border-radius: 14px !important;
    backdrop-filter: blur(10px) !important;
}
.stExpander summary { font-family: 'Outfit', sans-serif !important; }

/* ── HR ── */
hr { border-color: rgba(99,102,241,0.1) !important; margin: 28px 0 !important; }

/* ── FILE UPLOADER ── */
[data-testid="stFileUploader"] {
    background: rgba(8,16,45,0.5) !important;
    border: 2px dashed rgba(99,102,241,0.25) !important;
    border-radius: 16px !important;
    transition: all 0.2s !important;
}
[data-testid="stFileUploader"]:hover {
    border-color: rgba(99,102,241,0.45) !important;
    background: rgba(10,20,55,0.6) !important;
}

/* ── TABS ── */
.stTabs [data-baseweb="tab-list"] {
    background: rgba(6,10,28,0.8) !important;
    border-radius: 14px !important; padding: 5px !important;
    gap: 3px !important; border: 1px solid rgba(99,102,241,0.15) !important;
}
.stTabs [data-baseweb="tab"] {
    border-radius: 11px !important; color: rgba(148,163,184,0.6) !important;
    font-weight: 600 !important; font-family: 'Outfit', sans-serif !important;
    transition: all 0.2s !important;
}
.stTabs [aria-selected="true"] {
    background: linear-gradient(135deg, rgba(59,91,219,0.35), rgba(14,165,233,0.2)) !important;
    color: #a5b4fc !important;
    box-shadow: 0 2px 12px rgba(59,91,219,0.2) !important;
}

/* ── SCROLLBAR ── */
::-webkit-scrollbar { width: 5px; height: 5px; }
::-webkit-scrollbar-track { background: rgba(4,8,22,0.6); }
::-webkit-scrollbar-thumb {
    background: rgba(99,102,241,0.3); border-radius: 3px;
    transition: background 0.2s;
}
::-webkit-scrollbar-thumb:hover { background: rgba(99,102,241,0.5); }

/* ── MISC ── */
.stCaption { color: rgba(99,102,241,0.45) !important; font-size: 12px !important; }
.stSpinner > div { border-top-color: #6366f1 !important; }
.stToggle span { font-family: 'Outfit', sans-serif !important; }

/* ── CONN BADGE ── */
.conn-badge {
    display: inline-flex; align-items: center; gap: 8px;
    background: rgba(16,185,129,0.07); border: 1px solid rgba(16,185,129,0.18);
    border-radius: 20px; padding: 7px 16px;
    font-size: 12px; font-weight: 600; color: #34d399;
    font-family: 'Outfit', sans-serif;
}

/* ── DIVIDER LABEL ── */
.divider-label {
    display: flex; align-items: center; gap: 14px;
    color: rgba(99,102,241,0.35); font-size: 10px; font-weight: 700;
    letter-spacing: 3px; text-transform: uppercase; margin: 30px 0;
    font-family: 'Space Mono', monospace;
}
.divider-label::before, .divider-label::after {
    content: ''; flex: 1; height: 1px;
    background: linear-gradient(90deg, transparent, rgba(99,102,241,0.2), transparent);
}

/* ── FEATURE CARD ── */
.feature-card {
    border-radius: 16px; padding: 16px 18px; text-align: center;
    background: rgba(10,18,42,0.5);
    border: 1px solid rgba(99,102,241,0.1);
    backdrop-filter: blur(10px);
    transition: all 0.2s;
}
.feature-card:hover {
    transform: translateY(-3px);
    border-color: rgba(99,102,241,0.22);
    box-shadow: 0 8px 30px rgba(0,0,0,0.3);
}

/* ── LINK BUTTON ── */
.stLinkButton a {
    background: rgba(10,18,45,0.6) !important;
    border: 1px solid rgba(99,102,241,0.25) !important;
    color: #a5b4fc !important; border-radius: 12px !important;
    font-family: 'Outfit', sans-serif !important;
    transition: all 0.2s !important;
}
.stLinkButton a:hover {
    background: rgba(59,91,219,0.15) !important;
    border-color: rgba(99,102,241,0.45) !important;
    transform: translateY(-1px) !important;
}

/* ── DOWNLOAD BUTTON ── */
.stDownloadButton > button {
    background: rgba(10,18,45,0.6) !important;
    border: 1px solid rgba(99,102,241,0.25) !important;
    color: #a5b4fc !important; border-radius: 12px !important;
    font-family: 'Outfit', sans-serif !important;
    box-shadow: none !important;
}
.stDownloadButton > button:hover {
    background: rgba(59,91,219,0.15) !important;
    transform: translateY(-1px) !important;
    box-shadow: 0 4px 15px rgba(59,91,219,0.2) !important;
}

/* ── SIDEBAR ENDPOINT BOX ── */
.endpoint-box {
    margin-top: 18px; padding: 14px 16px;
    background: rgba(4,8,22,0.7);
    border: 1px solid rgba(99,102,241,0.12);
    border-radius: 14px;
}
.endpoint-lbl {
    font-family: 'Space Mono', monospace;
    font-size: 8px; font-weight: 700; letter-spacing: 2.5px;
    text-transform: uppercase; color: rgba(99,102,241,0.35); margin-bottom: 7px;
}
.endpoint-val {
    font-family: 'Space Mono', monospace;
    font-size: 10px; color: rgba(99,102,241,0.55);
    word-break: break-all; line-height: 1.5;
}
.sidebar-footer {
    margin-top: 26px; padding-top: 16px;
    border-top: 1px solid rgba(255,255,255,0.05);
    text-align: center;
    font-family: 'Space Mono', monospace;
    font-size: 8px; letter-spacing: 2px; text-transform: uppercase;
    color: rgba(99,102,241,0.25);
}
</style>
""", unsafe_allow_html=True)


# ─── SIDEBAR ──────────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("""
    <div class="sidebar-brand">
        <div class="sidebar-brand-icon">🏦</div>
        <div>
            <div class="sidebar-brand-title">SuperBFSI</div>
            <div class="sidebar-brand-sub">AI Campaign Intelligence</div>
        </div>
    </div>
    """, unsafe_allow_html=True)

    st.markdown('<p class="nav-section-label">Campaign Modes</p>', unsafe_allow_html=True)
    mode = st.radio(
        "Navigation",
        [
            "📝 Single Campaign",
            "📦 Bulk Campaign (Stage 2)",
            "🧠 Personalised Campaign (Stage 3)",
            "👤 Customer Interactions",
            "📊 Conversion Dashboard",
            "⏰ Email Queue Status",
            "🔄 Feedback Loop",
            "🧪 Eval & Observability",
        ],
        label_visibility="collapsed",
    )

    st.markdown('<p class="nav-section-label">Configuration</p>', unsafe_allow_html=True)
    use_ml = st.toggle("ML Segmentation", value=True, help="KMeans clustering; fallback to rule-based if disabled")
    st.caption("Uses KMeans clustering for smarter audience segmentation")

    st.markdown('<p class="nav-section-label">System Status</p>', unsafe_allow_html=True)
    try:
        r = requests.get(f"{TRACKING_SERVER}/health", timeout=2)
        if r.ok:
            st.markdown('<div class="status-badge online"><div class="status-dot green"></div>Tracking server online</div>', unsafe_allow_html=True)
        else:
            st.markdown('<div class="status-badge offline"><div class="status-dot red"></div>Server error</div>', unsafe_allow_html=True)
    except Exception:
        st.markdown('<div class="status-badge offline"><div class="status-dot red"></div>Server offline</div>', unsafe_allow_html=True)
        st.caption("Run `python server.py` to start")

    st.markdown(f"""
    <div class="endpoint-box">
        <div class="endpoint-lbl">Endpoint</div>
        <div class="endpoint-val">{TRACKING_SERVER}</div>
    </div>
    <div class="sidebar-footer">Stage 5 · AI Marketing Platform</div>
    """, unsafe_allow_html=True)


# ─── HELPERS ──────────────────────────────────────────────────────────────────
def query_ollama(prompt):
    from utils.llm import query_ollama as _q
    return _q(prompt)

def research_agent(product, audience):
    return query_ollama(f"You are a BFSI market expert.\nProduct: {product}   Audience: {audience}\nGive: Customer pain points, Financial needs, Buying triggers.")

def strategy_agent(product, audience, goal):
    return query_ollama(f"Create a BFSI marketing strategy.\nProduct: {product}   Audience: {audience}   Goal: {goal}\nProvide: Best email angle, Hook, Tone suggestion.")

def copy_agent(product, audience, goal, tone, research, strategy):
    return query_ollama(f"You are an expert BFSI email marketer.\nProduct: {product}   Audience: {audience}   Goal: {goal}   Tone: {tone}\nResearch: {research}\nStrategy: {strategy}\nWrite a professional marketing email with Subject line, Personalised greeting, Problem + solution, Benefits, Strong CTA.")

def extract_subject(email_text):
    for line in email_text.split("\n"):
        if "subject" in line.lower():
            return line.replace("Subject:", "").replace("subject:", "").strip()
    return "Exclusive Offer for You"

def page_header(eyebrow, title, subtitle=""):
    st.markdown(f"""
    <div class="page-header">
        <div class="page-eyebrow">{eyebrow}</div>
        <h1 class="page-title">{title}</h1>
        {f'<p class="page-subtitle">{subtitle}</p>' if subtitle else ''}
    </div>
    """, unsafe_allow_html=True)


# ══════════════════════════════════════════════════════════════════════════════
# LIVE SSE CSS (shared by all live components)
# ══════════════════════════════════════════════════════════════════════════════
LIVE_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Syne:wght@600;700;800&family=Space+Mono:wght@400;700&family=Outfit:wght@400;500;600;700&display=swap');
:root {
    --bg:#03070f; --bg2:#050c1e; --card:rgba(8,14,38,0.92);
    --border:rgba(99,102,241,0.18); --border2:rgba(99,102,241,0.08);
    --accent:#3b5bdb; --accent2:#0ea5e9;
    --green:#10b981; --yellow:#f59e0b; --red:#ef4444; --violet:#8b5cf6;
    --text:#e0e7ff; --muted:rgba(99,102,241,0.45); --muted2:rgba(99,102,241,0.25);
}
*{box-sizing:border-box;margin:0;padding:0;}
body{
  font-family:'Outfit',system-ui,sans-serif;
  background:var(--bg);
  background-image:
    radial-gradient(ellipse 90% 50% at 10% 0%,rgba(59,91,219,0.18) 0%,transparent 55%),
    radial-gradient(ellipse 60% 40% at 90% 100%,rgba(139,92,246,0.1) 0%,transparent 55%);
  color:var(--text);padding:18px;min-height:100vh;
}

/* HEADER */
.live-header{
  display:flex;align-items:center;justify-content:space-between;
  padding:16px 22px;
  background:linear-gradient(135deg,rgba(10,18,50,0.9),rgba(6,12,35,0.95));
  border:1px solid var(--border);border-radius:18px;margin-bottom:20px;
  box-shadow:0 4px 40px rgba(0,0,0,0.4),0 1px 0 rgba(255,255,255,0.04) inset;
  backdrop-filter:blur(20px);
}
.live-header-left{display:flex;align-items:center;gap:14px;}
.live-header-icon{
  width:42px;height:42px;
  background:linear-gradient(135deg,var(--accent),var(--accent2));
  border-radius:13px;display:flex;align-items:center;justify-content:center;font-size:18px;
  box-shadow:0 4px 20px rgba(59,91,219,0.5),0 0 0 1px rgba(255,255,255,0.1) inset;
}
.live-header h2{
  font-family:'Syne',sans-serif;font-size:16px;font-weight:700;color:#eef2ff;letter-spacing:-0.2px;
}
.live-header-sub{font-size:10px;color:var(--muted);margin-top:3px;font-weight:500;}
.live-badge{
  display:flex;align-items:center;gap:7px;font-size:10px;color:var(--green);font-weight:700;
  background:rgba(16,185,129,0.08);border:1px solid rgba(16,185,129,0.2);
  border-radius:20px;padding:6px 14px;letter-spacing:1px;font-family:'Space Mono',monospace;
}
.dot{
  width:7px;height:7px;border-radius:50%;background:var(--green);
  box-shadow:0 0 0 3px rgba(16,185,129,0.2),0 0 10px rgba(16,185,129,0.6);
  animation:pulse 2s ease infinite;
}
@keyframes pulse{
  0%,100%{box-shadow:0 0 0 3px rgba(16,185,129,0.2),0 0 10px rgba(16,185,129,0.6);}
  50%{box-shadow:0 0 0 6px rgba(16,185,129,0.06),0 0 18px rgba(16,185,129,0.3);}
}
.conn{
  font-size:11px;font-weight:700;padding:5px 14px;border-radius:20px;
  background:rgba(16,185,129,0.08);border:1px solid rgba(16,185,129,0.2);color:var(--green);
  font-family:'Space Mono',monospace;
}
.conn.off{background:rgba(239,68,68,0.08);border-color:rgba(239,68,68,0.2);color:var(--red);}

/* KPI CARDS */
.kpi-row{display:grid;gap:14px;margin-bottom:20px;}
.kpi-row.c4{grid-template-columns:repeat(4,1fr);}
.kpi-row.c5{grid-template-columns:repeat(5,1fr);}
.kpi{
  background:var(--card);border:1px solid var(--border);border-radius:18px;
  padding:20px 22px;position:relative;overflow:hidden;
  transition:transform 0.2s cubic-bezier(.4,0,.2,1),border-color 0.2s,box-shadow 0.2s;
  backdrop-filter:blur(10px);
  box-shadow:0 2px 20px rgba(0,0,0,0.3),0 1px 0 rgba(255,255,255,0.04) inset;
}
.kpi::before{content:'';position:absolute;top:0;left:0;right:0;height:2px;border-radius:18px 18px 0 0;}
.kpi::after{content:'';position:absolute;top:0;left:0;right:0;bottom:0;border-radius:18px;
  background:linear-gradient(135deg,rgba(255,255,255,0.02),transparent);pointer-events:none;}
.kpi.blue::before{background:linear-gradient(90deg,var(--accent),var(--accent2));}
.kpi.green::before{background:linear-gradient(90deg,#059669,var(--green));}
.kpi.yellow::before{background:linear-gradient(90deg,#d97706,var(--yellow));}
.kpi.violet::before{background:linear-gradient(90deg,#6d28d9,var(--violet));}
.kpi.red::before{background:linear-gradient(90deg,#9f1239,var(--red));}
.kpi.sky::before{background:linear-gradient(90deg,#0369a1,var(--accent2));}
.kpi:hover{transform:translateY(-3px);border-color:rgba(99,102,241,0.32);box-shadow:0 10px 40px rgba(0,0,0,0.4);}
.kpi .lbl{
  font-family:'Space Mono',monospace;font-size:8px;color:var(--muted);
  text-transform:uppercase;letter-spacing:2px;margin-bottom:12px;font-weight:700;
}
.kpi .val{
  font-family:'Space Mono',monospace;font-size:32px;font-weight:700;
  line-height:1;color:#e0e7ff;
}
.kpi .sub{font-size:10px;color:var(--muted);margin-top:6px;font-weight:500;}
.kpi .val.flash{animation:numFlash 0.5s ease;}
@keyframes numFlash{0%{color:var(--green)}100%{color:#e0e7ff}}

/* PANELS */
.panel{
  background:var(--card);border:1px solid var(--border);border-radius:18px;
  overflow:hidden;margin-bottom:16px;
  box-shadow:0 4px 30px rgba(0,0,0,0.3);backdrop-filter:blur(10px);
}
.panel-hdr{
  padding:14px 20px;border-bottom:1px solid var(--border2);
  font-family:'Syne',sans-serif;font-weight:700;font-size:11px;
  display:flex;align-items:center;gap:8px;
  background:rgba(6,10,30,0.6);color:#a5b4fc;
  letter-spacing:0.5px;text-transform:uppercase;
}

/* TABLE */
table{width:100%;border-collapse:collapse;font-size:12px;}
th{
  padding:11px 16px;text-align:left;color:var(--muted);font-weight:700;font-size:8px;
  text-transform:uppercase;letter-spacing:2px;border-bottom:1px solid var(--border2);
  background:rgba(4,8,25,0.6);font-family:'Space Mono',monospace;
}
td{padding:12px 16px;border-bottom:1px solid rgba(99,102,241,0.06);}
tr:last-child td{border-bottom:none;}
tr:hover td{background:rgba(99,102,241,0.03);}
tr.hi{animation:rowFlash 0.8s ease;}
@keyframes rowFlash{0%{background:rgba(59,91,219,0.12)}100%{background:transparent}}

/* BADGES */
.badge{
  display:inline-flex;align-items:center;gap:4px;padding:4px 10px;
  border-radius:20px;font-size:9px;font-weight:700;text-transform:uppercase;
  letter-spacing:0.5px;font-family:'Space Mono',monospace;
}
.badge.sent{background:rgba(99,102,241,0.12);color:#a5b4fc;border:1px solid rgba(99,102,241,0.2);}
.badge.opened{background:rgba(245,158,11,0.1);color:var(--yellow);border:1px solid rgba(245,158,11,0.22);}
.badge.clicked{background:rgba(14,165,233,0.1);color:var(--accent2);border:1px solid rgba(14,165,233,0.22);}
.badge.converted{background:rgba(16,185,129,0.1);color:var(--green);border:1px solid rgba(16,185,129,0.22);}
.badge.failed{background:rgba(239,68,68,0.1);color:var(--red);border:1px solid rgba(239,68,68,0.22);}
.badge.queued{background:rgba(245,158,11,0.08);color:var(--yellow);border:1px solid rgba(245,158,11,0.18);}
.badge.helpful{background:rgba(16,185,129,0.1);color:var(--green);border:1px solid rgba(16,185,129,0.2);}
.badge.not_useful{background:rgba(245,158,11,0.1);color:var(--yellow);border:1px solid rgba(245,158,11,0.2);}
.badge.unsubscribe{background:rgba(239,68,68,0.1);color:var(--red);border:1px solid rgba(239,68,68,0.2);}

/* EVENT FEED */
.feed{max-height:240px;overflow-y:auto;}
.feed::-webkit-scrollbar{width:3px;}
.feed::-webkit-scrollbar-thumb{background:rgba(99,102,241,0.3);border-radius:3px;}
.ev-item{
  padding:12px 18px;border-bottom:1px solid rgba(99,102,241,0.06);
  display:flex;align-items:flex-start;gap:12px;
  animation:slideIn 0.3s cubic-bezier(.4,0,.2,1);
  transition:background 0.2s;
}
.ev-item:hover{background:rgba(99,102,241,0.04);}
@keyframes slideIn{from{opacity:0;transform:translateX(12px)}to{opacity:1;transform:translateX(0)}}
.ev-icon{font-size:16px;flex-shrink:0;margin-top:1px;}
.ev-name{font-weight:700;font-size:12px;color:#c7d2fe;}
.ev-detail{font-size:10px;color:var(--muted);margin-top:3px;}
.ev-time{font-size:9px;color:var(--muted2);font-family:'Space Mono',monospace;margin-top:3px;}
.empty{padding:28px;color:var(--muted);font-size:11px;text-align:center;letter-spacing:1px;font-family:'Space Mono',monospace;}

/* QUEUE PILLS */
.q-pills{
  display:flex;align-items:center;gap:8px;padding:14px 18px;
  border-bottom:1px solid var(--border2);flex-wrap:wrap;
  background:rgba(4,8,22,0.5);
}
.q-pill{
  padding:5px 14px;border-radius:20px;font-size:10px;font-weight:700;
  letter-spacing:0.5px;font-family:'Space Mono',monospace;
}
.q-pill.queued{background:rgba(245,158,11,0.1);color:var(--yellow);border:1px solid rgba(245,158,11,0.2);}
.q-pill.sent{background:rgba(16,185,129,0.1);color:var(--green);border:1px solid rgba(16,185,129,0.2);}
.q-pill.failed{background:rgba(239,68,68,0.1);color:var(--red);border:1px solid rgba(239,68,68,0.2);}

/* BUTTONS */
.btn-row{margin-left:auto;display:flex;gap:8px;}
.btn{
  padding:7px 18px;border-radius:10px;font-size:11px;font-weight:700;
  cursor:pointer;font-family:'Outfit',sans-serif;
  transition:all 0.2s cubic-bezier(.4,0,.2,1);border:none;letter-spacing:0.5px;
}
.btn-p{
  background:linear-gradient(135deg,var(--accent),var(--accent2));
  color:#fff;box-shadow:0 4px 16px rgba(59,91,219,0.4);
}
.btn-p:hover{transform:translateY(-2px);box-shadow:0 8px 24px rgba(59,91,219,0.55);filter:brightness(1.1);}
.btn-p:disabled{background:rgba(30,40,80,0.5);cursor:not-allowed;box-shadow:none;color:var(--muted);}
.btn-w{
  background:rgba(245,158,11,0.1);color:var(--yellow);
  border:1px solid rgba(245,158,11,0.25);
}
.btn-w:hover{background:rgba(245,158,11,0.18);transform:translateY(-1px);}

/* LAYOUT */
.two-col{display:grid;grid-template-columns:1fr 1fr;gap:16px;}
.tbl-wrap{max-height:300px;overflow-y:auto;}
.tbl-wrap::-webkit-scrollbar{width:3px;}
.tbl-wrap::-webkit-scrollbar-thumb{background:rgba(99,102,241,0.3);border-radius:3px;}
.scbar-w{width:64px;background:rgba(255,255,255,0.05);border-radius:4px;height:5px;display:inline-block;vertical-align:middle;margin-left:8px;}
.scbar{height:100%;border-radius:4px;background:linear-gradient(90deg,var(--accent),var(--green));}

/* FUNNEL */
.funnel{padding:18px 20px;}
.f-row{display:flex;align-items:center;gap:12px;margin-bottom:14px;}
.f-lbl{width:82px;font-size:11px;color:var(--muted);flex-shrink:0;font-weight:600;}
.f-wrap{flex:1;background:rgba(255,255,255,0.04);border-radius:6px;height:28px;overflow:hidden;}
.f-bar{
  height:100%;border-radius:6px;display:flex;align-items:center;padding:0 12px;
  font-size:11px;font-weight:700;font-family:'Space Mono',monospace;
  transition:width 0.9s cubic-bezier(.25,.46,.45,.94);min-width:32px;
}
.f-bar.b0{background:linear-gradient(90deg,#3b5bdb,#2563eb);}
.f-bar.b1{background:linear-gradient(90deg,#d97706,#f59e0b);}
.f-bar.b2{background:linear-gradient(90deg,#0369a1,#0ea5e9);}
.f-bar.b3{background:linear-gradient(90deg,#059669,#10b981);}
.f-pct{width:42px;font-size:10px;color:var(--muted);text-align:right;font-family:'Space Mono',monospace;}

.msg-success{
  padding:10px 18px;border-radius:10px;font-size:11px;font-weight:600;
  background:rgba(16,185,129,0.08);border:1px solid rgba(16,185,129,0.22);
  color:var(--green);margin:8px 0;border-left:3px solid var(--green);
}

@media(max-width:700px){
  .kpi-row.c4,.kpi-row.c5{grid-template-columns:repeat(2,1fr);}
  .two-col{grid-template-columns:1fr;}
}
</style>
"""


def live_customer_interactions(server_url):
    return f"""<!DOCTYPE html><html><head><meta charset="UTF-8">{LIVE_CSS}</head><body>
<div class="live-header">
  <div class="live-header-left">
    <div class="live-header-icon">👤</div>
    <div><h2>Customer Interaction Tracker</h2><div class="live-header-sub">Real-time journey monitoring across all touchpoints</div></div>
  </div>
  <div style="display:flex;align-items:center;gap:10px">
    <span class="conn" id="conn">Connecting…</span>
    <div class="live-badge"><div class="dot"></div> LIVE</div>
  </div>
</div>
<div class="kpi-row c5">
  <div class="kpi blue"><div class="lbl">Emails Sent</div><div class="val" id="ks">0</div><div class="sub">total delivered</div></div>
  <div class="kpi yellow"><div class="lbl">Opened</div><div class="val" id="ko">0</div><div class="sub" id="kor">—%</div></div>
  <div class="kpi sky"><div class="lbl">Clicked</div><div class="val" id="kc">0</div><div class="sub" id="kcr">—%</div></div>
  <div class="kpi green"><div class="lbl">Converted</div><div class="val" id="kv">0</div><div class="sub" id="kvr">—%</div></div>
  <div class="kpi violet"><div class="lbl">Avg Score</div><div class="val" id="ksc">—</div><div class="sub">conversion prob.</div></div>
</div>
<div class="two-col">
  <div class="panel">
    <div class="panel-hdr">📋 Customer Status <span id="cc" style="color:var(--muted2);font-size:9px;margin-left:auto;font-weight:400;text-transform:none;letter-spacing:0">0 customers</span></div>
    <div class="tbl-wrap"><table>
      <thead><tr><th>Customer</th><th>Product</th><th>Score</th><th>Status</th><th>Last Event</th></tr></thead>
      <tbody id="ctb"></tbody>
    </table></div>
  </div>
  <div class="panel">
    <div class="panel-hdr">⚡ Live Event Feed</div>
    <div class="feed" id="feed"><div class="empty">Awaiting customer interactions…</div></div>
  </div>
</div>
<script>
const S="{server_url}",ICONS={{sent:"📧",opened:"👁️",clicked:"🖱️",converted:"✅",feedback:"💬",reschedule:"🔄",failed:"❌"}};
function sv(id,val){{const e=document.getElementById(id);if(!e)return;if(e.textContent!==String(val)){{e.textContent=val;e.classList.remove("flash");void e.offsetWidth;e.classList.add("flash");}}}}
function upd(s){{sv("ks",s.total_sent||0);sv("ko",s.total_opened||0);sv("kc",s.total_clicked||0);sv("kv",s.total_converted||0);sv("ksc",(s.avg_conversion_score||0).toFixed(2));document.getElementById("kor").textContent=(s.open_rate||0)+"%";document.getElementById("kcr").textContent=(s.click_rate||0)+"%";document.getElementById("kvr").textContent=(s.conversion_rate||0)+"%";}}
function bdg(s){{const m={{sent:"📧 Sent",opened:"👁️ Opened",clicked:"🖱️ Clicked",converted:"✅ Converted",failed:"❌ Failed",queued:"⏳ Queued"}};return`<span class="badge ${{s}}">${{m[s]||s}}</span>`;}}
function fmt(ts){{return ts?new Date(ts).toLocaleTimeString():"—";}}
function renderT(records){{const sorted=[...records].sort((a,b)=>(b.conversion_score||0)-(a.conversion_score||0));document.getElementById("ctb").innerHTML=sorted.map(r=>{{const sc=r.conversion_score||0,last=r.converted_at||r.clicked_at||r.opened_at||r.sent_at;return`<tr><td style="font-weight:700;font-size:12px;color:#a8c8f0">${{r.customer_name||"—"}}<div style="color:var(--muted);font-size:9px;margin-top:2px;font-family:monospace">${{r.email||\"\"}}</div></td><td style="font-size:10px;color:var(--muted)">${{r.product||"—"}}</td><td><span style="font-size:11px;font-family:monospace;color:#d8e8ff">${{sc.toFixed(2)}}</span><div class="scbar-w"><div class="scbar" style="width:${{Math.round(sc*100)}}%"></div></div></td><td>${{bdg(r.status||"sent")}}</td><td style="color:var(--muted);font-size:10px;font-family:monospace">${{fmt(last)}}</td></tr>`;}}).join("");document.getElementById("cc").textContent=records.length+" customers";}}
function addEv(type,data){{const feed=document.getElementById("feed"),ph=feed.querySelector(".empty");if(ph)ph.remove();const name=data.customer_name||data.email||"—",details={{sent:"email delivered",opened:"opened the email",clicked:"clicked CTA",converted:"🎉 CONVERTED!",feedback:"feedback: "+(data.signal||""),reschedule:(data.fixed||0)+" rescheduled"}};const item=document.createElement("div");item.className="ev-item";item.innerHTML=`<div class="ev-icon">${{ICONS[type]||"•"}}</div><div style="flex:1"><div class="ev-name">${{name}}</div><div class="ev-detail">${{details[type]||type}}${{data.product?" · "+data.product:""}}</div><div class="ev-time">${{new Date().toLocaleTimeString()}}</div></div>`;feed.insertBefore(item,feed.firstChild);while(feed.children.length>50)feed.removeChild(feed.lastChild);}}
function flashR(email){{document.querySelectorAll("#ctb tr").forEach(row=>{{if(row.textContent.includes(email.split("@")[0])){{row.classList.remove("hi");void row.offsetWidth;row.classList.add("hi");}}}});}}
function connect(){{const c=document.getElementById("conn"),es=new EventSource(S+"/stream");es.onopen=()=>{{c.textContent="Connected";c.className="conn";}};es.onmessage=(e)=>{{const{{type,data}}=JSON.parse(e.data);if(type==="connected"||type==="stats_update"){{upd(data);if(data.records)renderT(data.records);return;}}if(["opened","clicked","converted","sent","feedback","reschedule"].includes(type)){{addEv(type,data);if(data.stats){{upd(data.stats);if(data.stats.records){{renderT(data.stats.records);if(data.email)flashR(data.email);}}}}}}}};es.onerror=()=>{{c.textContent="Reconnecting…";c.className="conn off";es.close();setTimeout(connect,3000);}};}}
connect();setInterval(()=>{{fetch(S+"/api/stats").then(r=>r.json()).then(s=>{{upd(s);if(s.records)renderT(s.records);}}).catch(()=>{{}})}},8000);
</script></body></html>"""


def live_conversion_dashboard(server_url):
    return f"""<!DOCTYPE html><html><head><meta charset="UTF-8">{LIVE_CSS}</head><body>
<div class="live-header">
  <div class="live-header-left">
    <div class="live-header-icon">📊</div>
    <div><h2>Conversion Analytics Dashboard</h2><div class="live-header-sub">Live KPIs, funnel analysis & product performance</div></div>
  </div>
  <div style="display:flex;align-items:center;gap:10px">
    <span class="conn" id="conn">Connecting…</span>
    <div class="live-badge"><div class="dot"></div> LIVE</div>
  </div>
</div>
<div class="kpi-row c4">
  <div class="kpi blue"><div class="lbl">Emails Sent</div><div class="val" id="ks">0</div><div class="sub">delivered</div></div>
  <div class="kpi yellow"><div class="lbl">👁️ Opened</div><div class="val" id="ko">0</div><div class="sub" id="kor">—%</div></div>
  <div class="kpi sky"><div class="lbl">🖱️ Clicked</div><div class="val" id="kc">0</div><div class="sub" id="kcr">—%</div></div>
  <div class="kpi green"><div class="lbl">✅ Converted</div><div class="val" id="kv">0</div><div class="sub" id="kvr">—%</div></div>
</div>
<div class="two-col">
  <div class="panel">
    <div class="panel-hdr">📉 Conversion Funnel</div>
    <div class="funnel">
      <div class="f-row"><span class="f-lbl">📧 Sent</span><div class="f-wrap"><div class="f-bar b0" id="fb0" style="width:100%">0</div></div><span class="f-pct" id="fp0">100%</span></div>
      <div class="f-row"><span class="f-lbl">👁️ Opened</span><div class="f-wrap"><div class="f-bar b1" id="fb1" style="width:0%">0</div></div><span class="f-pct" id="fp1">0%</span></div>
      <div class="f-row"><span class="f-lbl">🖱️ Clicked</span><div class="f-wrap"><div class="f-bar b2" id="fb2" style="width:0%">0</div></div><span class="f-pct" id="fp2">0%</span></div>
      <div class="f-row"><span class="f-lbl">✅ Converted</span><div class="f-wrap"><div class="f-bar b3" id="fb3" style="width:0%">0</div></div><span class="f-pct" id="fp3">0%</span></div>
    </div>
  </div>
  <div class="panel">
    <div class="panel-hdr">⚡ Live Conversion Events</div>
    <div class="feed" id="feed"><div class="empty">Awaiting interactions…</div></div>
  </div>
</div>
<div class="two-col">
  <div class="panel"><div class="panel-hdr">🛍️ By Product</div><div class="tbl-wrap"><table><thead><tr><th>Product</th><th>Sent</th><th>Opened</th><th>Clicked</th><th>Converted</th></tr></thead><tbody id="ptb"></tbody></table></div></div>
  <div class="panel"><div class="panel-hdr">🎭 By Tone</div><div class="tbl-wrap"><table><thead><tr><th>Tone</th><th>Sent</th><th>Opened</th><th>Clicked</th><th>Converted</th></tr></thead><tbody id="ttb"></tbody></table></div></div>
</div>
<div class="panel">
  <div class="panel-hdr">📋 All Customer Records <span id="rc" style="color:var(--muted2);font-size:9px;margin-left:auto;font-weight:400;text-transform:none;letter-spacing:0"></span></div>
  <div class="tbl-wrap" style="max-height:200px"><table><thead><tr><th>Customer</th><th>Product</th><th>Tone</th><th>Score</th><th>Status</th><th>Opened</th><th>Clicked</th><th>Converted</th></tr></thead><tbody id="rtb"></tbody></table></div>
</div>
<script>
const S="{server_url}",ICONS={{sent:"📧",opened:"👁️",clicked:"🖱️",converted:"✅",feedback:"💬"}};
function sv(id,val){{const e=document.getElementById(id);if(!e)return;if(e.textContent!==String(val)){{e.textContent=val;e.classList.remove("flash");void e.offsetWidth;e.classList.add("flash");}}}}
function upd(s){{sv("ks",s.total_sent||0);sv("ko",s.total_opened||0);sv("kc",s.total_clicked||0);sv("kv",s.total_converted||0);document.getElementById("kor").textContent=(s.open_rate||0)+"%";document.getElementById("kcr").textContent=(s.click_rate||0)+"%";document.getElementById("kvr").textContent=(s.conversion_rate||0)+"%";updFunnel(s);if(s.by_product)updBreak("ptb",s.by_product);if(s.by_tone)updBreak("ttb",s.by_tone);if(s.records)updRec(s.records);}}
function updFunnel(s){{const t=s.total_sent||1,vals=[s.total_sent||0,s.total_opened||0,s.total_clicked||0,s.total_converted||0];vals.forEach((v,i)=>{{const p=Math.round(v/t*100),bar=document.getElementById("fb"+i),lbl=document.getElementById("fp"+i);if(bar){{bar.style.width=p+"%";bar.textContent=v;}}if(lbl)lbl.textContent=p+"%";}});}}
function updBreak(id,map){{const tb=document.getElementById(id);if(!tb)return;tb.innerHTML=Object.entries(map).sort((a,b)=>b[1].sent-a[1].sent).map(([k,v])=>`<tr><td style="font-weight:700;font-size:11px;color:#a8c8f0">${{k}}</td><td style="font-size:11px;font-family:monospace">${{v.sent||0}}</td><td style="font-size:11px;color:var(--yellow);font-family:monospace">${{v.opened||0}}</td><td style="font-size:11px;color:var(--accent2);font-family:monospace">${{v.clicked||0}}</td><td style="font-size:11px;color:var(--green);font-family:monospace">${{v.converted||0}}</td></tr>`).join("");}}
function updRec(records){{const tb=document.getElementById("rtb");if(!tb)return;const s=[...records].sort((a,b)=>(b.conversion_score||0)-(a.conversion_score||0));tb.innerHTML=s.map(r=>`<tr><td style="font-weight:700;font-size:11px;color:#a8c8f0">${{r.customer_name||"—"}}<div style="color:var(--muted);font-size:9px;font-family:monospace;margin-top:1px">${{r.email||\"\"}}</div></td><td style="font-size:10px;color:var(--muted)">${{r.product||"—"}}</td><td style="font-size:10px;color:var(--muted)">${{r.tone||"—"}}</td><td style="font-size:10px;font-family:monospace;color:#d8e8ff">${{(r.conversion_score||0).toFixed(2)}}</td><td><span class="badge ${{r.status||"sent"}}">${{r.status||"sent"}}</span></td><td style="font-size:11px">${{r.opened?"✅":"—"}}</td><td style="font-size:11px">${{r.clicked?"✅":"—"}}</td><td style="font-size:11px">${{r.converted?"✅":"—"}}</td></tr>`).join("");document.getElementById("rc").textContent=records.length+" records";}}
function addEv(type,data){{const feed=document.getElementById("feed"),ph=feed.querySelector(".empty");if(ph)ph.remove();const name=data.customer_name||data.email||"—",d={{sent:"email delivered",opened:"opened the email",clicked:"clicked the CTA",converted:"🎉 CONVERTED!",feedback:"feedback: "+(data.signal||"")}};const item=document.createElement("div");item.className="ev-item";item.innerHTML=`<div class="ev-icon">${{ICONS[type]||"•"}}</div><div style="flex:1"><div class="ev-name">${{name}}</div><div class="ev-detail">${{d[type]||type}}${{data.product?" · "+data.product:""}}</div><div class="ev-time">${{new Date().toLocaleTimeString()}}</div></div>`;feed.insertBefore(item,feed.firstChild);while(feed.children.length>40)feed.removeChild(feed.lastChild);}}
function connect(){{const c=document.getElementById("conn"),es=new EventSource(S+"/stream");es.onopen=()=>{{c.textContent="Connected";c.className="conn";}};es.onmessage=(e)=>{{const{{type,data}}=JSON.parse(e.data);if(type==="connected"||type==="stats_update"){{upd(data);return;}}if(["opened","clicked","converted","sent","feedback"].includes(type)){{addEv(type,data);if(data.stats)upd(data.stats);}}}};es.onerror=()=>{{c.textContent="Reconnecting…";c.className="conn off";es.close();setTimeout(connect,3000);}};}}
connect();setInterval(()=>{{fetch(S+"/api/stats").then(r=>r.json()).then(upd).catch(()=>{{}})}},8000);
</script></body></html>"""


def live_queue_status(server_url):
    return f"""<!DOCTYPE html><html><head><meta charset="UTF-8">{LIVE_CSS}</head><body>
<div class="live-header">
  <div class="live-header-left">
    <div class="live-header-icon">⏰</div>
    <div><h2>Email Queue Status</h2><div class="live-header-sub">Real-time queue monitoring and dispatch controls</div></div>
  </div>
  <div style="display:flex;align-items:center;gap:10px">
    <span class="conn" id="conn">Connecting…</span>
    <div class="live-badge"><div class="dot"></div> LIVE</div>
  </div>
</div>
<div class="kpi-row c4">
  <div class="kpi blue"><div class="lbl">Total</div><div class="val" id="kt">0</div><div class="sub">all time</div></div>
  <div class="kpi yellow"><div class="lbl">⏳ Pending</div><div class="val" id="kq">0</div><div class="sub">waiting to send</div></div>
  <div class="kpi green"><div class="lbl">✅ Sent</div><div class="val" id="ks">0</div><div class="sub">delivered</div></div>
  <div class="kpi red"><div class="lbl">❌ Failed</div><div class="val" id="kf">0</div><div class="sub">errors</div></div>
</div>
<div class="panel">
  <div class="q-pills">
    <span class="q-pill queued" id="qp-q">0 queued</span>
    <span class="q-pill sent" id="qp-s">0 sent</span>
    <span class="q-pill failed" id="qp-f">0 failed</span>
    <div class="btn-row">
      <button class="btn btn-w" id="unstick-btn" onclick="doUnstick()">🔄 Unstick Stuck</button>
      <button class="btn btn-p" id="send-btn" onclick="doSendNow()" disabled>▶ Send Now</button>
    </div>
  </div>
  <div id="msg" style="padding:6px 16px;display:none"></div>
</div>
<div class="two-col">
  <div class="panel">
    <div class="panel-hdr">📋 Queue Details</div>
    <div class="tbl-wrap"><table>
      <thead><tr><th>Customer</th><th>Product</th><th>Best Time</th><th>Score</th><th>Status</th><th>Scheduled</th></tr></thead>
      <tbody id="qtb"></tbody>
    </table></div>
  </div>
  <div class="panel">
    <div class="panel-hdr">⚡ Live Queue Events</div>
    <div class="feed" id="feed"><div class="empty">Awaiting queue events…</div></div>
  </div>
</div>
<script>
const S="{server_url}";
function sv(id,val){{const e=document.getElementById(id);if(!e)return;if(e.textContent!==String(val)){{e.textContent=val;e.classList.remove("flash");void e.offsetWidth;e.classList.add("flash");}}}}
function bdg(s){{const m={{sent:"📧 Sent",queued:"⏳ Queued",failed:"❌ Failed"}};return`<span class="badge ${{s}}">${{m[s]||s}}</span>`;}}
function fmt(ts){{if(!ts)return"—";const d=new Date(ts);return d.toLocaleDateString()+" "+d.toLocaleTimeString([],{{hour:"2-digit",minute:"2-digit"}});}}
function loadQ(){{fetch(S+"/api/queue").then(r=>r.json()).then(q=>{{sv("kt",q.total||0);sv("kq",q.queued||0);sv("ks",q.sent||0);sv("kf",q.failed||0);document.getElementById("qp-q").textContent=(q.queued||0)+" queued";document.getElementById("qp-s").textContent=(q.sent||0)+" sent";document.getElementById("qp-f").textContent=(q.failed||0)+" failed";document.getElementById("send-btn").disabled=(q.queued||0)===0;const tb=document.getElementById("qtb"),items=q.items||[];tb.innerHTML=items.map(i=>`<tr><td style="font-weight:700;font-size:12px;color:#a8c8f0">${{i.customer_name||"—"}}<div style="color:var(--muted);font-size:9px;font-family:monospace;margin-top:1px">${{i.email||\"\"}}</div></td><td style="font-size:10px;color:var(--muted)">${{i.product||"—"}}</td><td style="font-size:10px;color:var(--muted)">${{i.best_time||"—"}}</td><td style="font-size:11px;font-family:monospace;color:#d8e8ff">${{(i.conversion_score||0).toFixed(2)}}</td><td>${{bdg(i.status||"queued")}}</td><td style="font-size:9px;color:var(--muted);font-family:monospace">${{fmt(i.scheduled_at)}}</td></tr>`).join(""); }}).catch(()=>{{}});}}
function addEv(type,txt){{const feed=document.getElementById("feed"),ph=feed.querySelector(".empty");if(ph)ph.remove();const item=document.createElement("div");item.className="ev-item";const icons={{sent:"📧",reschedule:"🔄",failed:"❌",queued:"⏳"}};item.innerHTML=`<div class="ev-icon">${{icons[type]||"•"}}</div><div style="flex:1"><div class="ev-name">Queue Event</div><div class="ev-detail">${{txt}}</div><div class="ev-time">${{new Date().toLocaleTimeString()}}</div></div>`;feed.insertBefore(item,feed.firstChild);while(feed.children.length>40)feed.removeChild(feed.lastChild);}}
function showMsg(txt,col){{const e=document.getElementById("msg");e.innerHTML=`<div class="msg-success" style="color:${{col||"var(--green)"}}">${{txt}}</div>`;e.style.display="block";setTimeout(()=>{{e.style.display="none";}},4500);}}
function doSendNow(){{const btn=document.getElementById("send-btn");btn.disabled=true;btn.textContent="⏳ Sending…";fetch(S+"/api/queue/send-now",{{method:"POST",headers:{{"Content-Type":"application/json"}},body:"{{}}"}}).then(r=>r.json()).then(d=>{{showMsg("✅ Sent "+d.sent+" emails successfully!");addEv("sent","Dispatched "+d.sent+" emails from queue");btn.textContent="▶ Send Now";loadQ();}}).catch(()=>{{btn.textContent="▶ Send Now";btn.disabled=false;}});}}
function doUnstick(){{const btn=document.getElementById("unstick-btn");btn.disabled=true;btn.textContent="⏳…";fetch(S+"/api/queue/reschedule",{{method:"POST",headers:{{"Content-Type":"application/json"}},body:"{{}}"}}).then(r=>r.json()).then(d=>{{showMsg("✅ Rescheduled "+d.fixed+" stuck emails — sending in ~10s");addEv("reschedule","Fixed "+d.fixed+" stuck emails");btn.textContent="🔄 Unstick Stuck";btn.disabled=false;loadQ();}}).catch(()=>{{btn.textContent="🔄 Unstick Stuck";btn.disabled=false;}});}}
function connect(){{const c=document.getElementById("conn"),es=new EventSource(S+"/stream");es.onopen=()=>{{c.textContent="Connected";c.className="conn";loadQ();}};es.onmessage=(e)=>{{const{{type,data}}=JSON.parse(e.data);if(type==="sent"){{addEv("sent","Email sent to "+(data.customer_name||data.email||"customer"));loadQ();}}else if(type==="reschedule"){{addEv("reschedule","Rescheduled "+(data.fixed||0)+" emails");loadQ();}}else if(type==="connected"){{loadQ();}}}};es.onerror=()=>{{c.textContent="Reconnecting…";c.className="conn off";es.close();setTimeout(connect,3000);}};}}
connect();setInterval(loadQ,8000);
</script></body></html>"""


def live_feedback_component(server_url):
    return f"""<!DOCTYPE html><html><head><meta charset="UTF-8">{LIVE_CSS}</head><body>
<div class="live-header">
  <div class="live-header-left">
    <div class="live-header-icon">🔄</div>
    <div><h2>Feedback Loop — Live Signals</h2><div class="live-header-sub">Customer signals powering continuous ML improvement</div></div>
  </div>
  <div style="display:flex;align-items:center;gap:10px">
    <span class="conn" id="conn">Connecting…</span>
    <div class="live-badge"><div class="dot"></div> LIVE</div>
  </div>
</div>
<div class="kpi-row c4">
  <div class="kpi blue"><div class="lbl">Total Signals</div><div class="val" id="kt">0</div><div class="sub">all feedback</div></div>
  <div class="kpi green"><div class="lbl">✅ Positive</div><div class="val" id="kp">0</div><div class="sub">opens+clicks+helpful</div></div>
  <div class="kpi red"><div class="lbl">❌ Negative</div><div class="val" id="kn">0</div><div class="sub">ignored+unsub</div></div>
  <div class="kpi yellow"><div class="lbl">⏳ Unused</div><div class="val" id="ku">0</div><div class="sub">pending retrain</div></div>
</div>
<div class="two-col">
  <div class="panel">
    <div class="panel-hdr">📊 Signal Breakdown</div>
    <div class="tbl-wrap"><table><thead><tr><th>Signal</th><th>Count</th><th>Score Impact</th></tr></thead><tbody id="stb"><tr><td colspan="3" style="text-align:center;color:var(--muted);padding:20px;font-size:11px">Loading signals…</td></tr></tbody></table></div>
  </div>
  <div class="panel">
    <div class="panel-hdr">⚡ Live Feedback Events</div>
    <div class="feed" id="feed"><div class="empty">Awaiting feedback signals…</div></div>
  </div>
</div>
<div class="panel">
  <div class="panel-hdr">📋 Recent Feedback Signals <span id="sc" style="color:var(--muted2);font-size:9px;margin-left:auto;font-weight:400;text-transform:none;letter-spacing:0"></span></div>
  <div class="tbl-wrap" style="max-height:220px"><table><thead><tr><th>Customer</th><th>Signal</th><th>Product</th><th>Tone</th><th>Score</th><th>Used?</th><th>Recorded</th></tr></thead><tbody id="ftb"></tbody></table></div>
</div>
<script>
const S="{server_url}";
const SI={{converted:"✅",clicked:"🖱️",opened:"👁️",helpful:"👍",ignored:"😶",not_useful:"👎",unsubscribe:"🚫"}};
const SS={{converted:0.92,clicked:0.72,opened:0.58,helpful:0.65,ignored:0.12,not_useful:0.18,unsubscribe:0.05}};
const SC={{converted:"converted",clicked:"clicked",opened:"opened",helpful:"helpful",ignored:"sent",not_useful:"not_useful",unsubscribe:"unsubscribe"}};
function sv(id,val){{const e=document.getElementById(id);if(!e)return;if(e.textContent!==String(val)){{e.textContent=val;e.classList.remove("flash");void e.offsetWidth;e.classList.add("flash");}}}}
function updStats(stats){{sv("kt",stats.total||0);sv("kp",stats.positive||0);sv("kn",stats.negative||0);sv("ku",stats.unused||0);const sigs=stats.by_signal||{{}};const stb=document.getElementById("stb");if(Object.keys(sigs).length){{stb.innerHTML=Object.entries(sigs).sort((a,b)=>b[1]-a[1]).map(([sig,cnt])=>`<tr><td><span class="badge ${{SC[sig]||"sent"}}">${{SI[sig]||"•"}} ${{sig}}</span></td><td style="font-weight:700;font-size:12px;font-family:monospace;color:#d8e8ff">${{cnt}}</td><td style="font-size:11px;color:var(--muted);font-family:monospace">→ ${{(SS[sig]||0).toFixed(2)}}</td></tr>`).join("");}}const records=stats.records||[];const ftb=document.getElementById("ftb"),sorted=[...records].sort((a,b)=>(b.recorded_at||"").localeCompare(a.recorded_at||""));ftb.innerHTML=sorted.slice(0,30).map(r=>`<tr><td style="font-weight:700;font-size:12px;color:#a8c8f0">${{r.customer_name||"—"}}<div style="color:var(--muted);font-size:9px;font-family:monospace;margin-top:1px">${{r.email||\"\"}}</div></td><td><span class="badge ${{SC[r.signal||""]||"sent"}}">${{SI[r.signal||""]||"•"}} ${{r.signal||"—"}}</span></td><td style="font-size:10px;color:var(--muted)">${{r.predicted_product||"—"}}</td><td style="font-size:10px;color:var(--muted)">${{r.predicted_tone||"—"}}</td><td style="font-size:11px;font-family:monospace;color:#d8e8ff">${{(r.conversion_score||0).toFixed(2)}}</td><td style="font-size:10px">${{r.used_in_training?"✅ Yes":"⏳ Pending"}}</td><td style="font-size:9px;color:var(--muted);font-family:monospace">${{(r.recorded_at||"").slice(0,16).replace("T"," ")}}</td></tr>`).join("");document.getElementById("sc").textContent=records.length+" signals";}}
function addEv(type,data){{const feed=document.getElementById("feed"),ph=feed.querySelector(".empty");if(ph)ph.remove();const sig=data.signal||type,name=data.customer_name||data.email||"—";const item=document.createElement("div");item.className="ev-item";item.innerHTML=`<div class="ev-icon">${{SI[sig]||"💬"}}</div><div style="flex:1"><div class="ev-name">${{name}}</div><div class="ev-detail">Signal: ${{sig}}${{(data.product||data.predicted_product)?" · "+(data.product||data.predicted_product):""}}</div><div class="ev-time">${{new Date().toLocaleTimeString()}}</div></div>`;feed.insertBefore(item,feed.firstChild);while(feed.children.length>40)feed.removeChild(feed.lastChild);}}
function loadFB(){{fetch(S+"/api/feedback").then(r=>r.json()).then(updStats).catch(()=>{{}});}}
function connect(){{const c=document.getElementById("conn"),es=new EventSource(S+"/stream");es.onopen=()=>{{c.textContent="Connected";c.className="conn";loadFB();}};es.onmessage=(e)=>{{const{{type,data}}=JSON.parse(e.data);if(type==="feedback"){{addEv("feedback",data);setTimeout(loadFB,500);}}else if(["opened","clicked","converted"].includes(type)){{addEv(type,data);setTimeout(loadFB,500);}}else if(type==="connected"){{loadFB();}}}};es.onerror=()=>{{c.textContent="Reconnecting…";c.className="conn off";es.close();setTimeout(connect,3000);}};}}
connect();setInterval(loadFB,8000);
</script></body></html>"""


# ══════════════════════════════════════════════════════════════════════════════
# PAGE ROUTING
# ══════════════════════════════════════════════════════════════════════════════

if mode == "📝 Single Campaign":
    page_header("AI Campaign Generator", "Single Campaign",
                "Generate an AI-powered email for a specific BFSI product and target audience")

    col1, col2 = st.columns([1, 1], gap="large")
    with col1:
        st.markdown('<div class="section-card"><div class="section-card-header"><span class="section-card-title">🎯 Campaign Parameters</span></div><div class="section-card-body">', unsafe_allow_html=True)
        product  = st.selectbox("Product", ["Personal Loan", "Insurance Plan", "Credit Card", "Investment Plan"])
        audience = st.text_input("Target Audience", "Salaried professionals (25–40)")
        goal     = st.selectbox("Campaign Goal", ["Lead Generation", "Conversion", "Awareness"])
        st.markdown('</div></div>', unsafe_allow_html=True)
    with col2:
        st.markdown('<div class="section-card"><div class="section-card-header"><span class="section-card-title">✉️ Delivery Configuration</span></div><div class="section-card-body">', unsafe_allow_html=True)
        tone           = st.selectbox("Email Tone", ["Professional", "Friendly", "Urgent"])
        receiver_email = st.text_input("Receiver Email Address", placeholder="customer@example.com")
        st.markdown('</div></div>', unsafe_allow_html=True)

    st.markdown("")
    if st.button("🚀 Generate & Send Campaign", use_container_width=True):
        with st.spinner("Running AI Agents — Research → Strategy → Copywriting…"):
            research = research_agent(product, audience)
            strategy = strategy_agent(product, audience, goal)
            email    = copy_agent(product, audience, goal, tone, research, strategy)
        st.success("✅ Campaign generated successfully!")
        st.markdown('<div class="section-card"><div class="section-card-header"><span class="section-card-title">📧 Email Preview</span></div><div class="section-card-body">', unsafe_allow_html=True)
        st.write(email)
        st.markdown('</div></div>', unsafe_allow_html=True)
        subject = extract_subject(email)
        if receiver_email:
            status = send_email(receiver_email, subject, email)
            st.info(f"📬 {status}")
        else:
            st.warning("Enter a receiver email address to send the campaign.")


elif mode == "📦 Bulk Campaign (Stage 2)":
    page_header("Stage 2 · Bulk Outreach", "Bulk Campaign",
                "Upload customer data — the system segments with ML and sends personalised emails to each customer")

    with st.expander("📋 Expected File Format", expanded=False):
        col1, col2 = st.columns(2)
        with col1:
            st.markdown("**CSV columns:**")
            st.code("email, name, age, location, income,\nengagement, purchase_history,\nproduct_interest, last_interaction_days", language="text")
        with col2:
            st.markdown("**JSON structure:**")
            st.code(json.dumps([{"email": "user@example.com", "name": "Ravi Kumar", "age": 34, "income": 65000, "engagement": "high", "product_interest": "Personal Loan"}], indent=2), language="json")
        st.caption("Only `email` is required. All other fields use smart defaults if missing.")

    uploaded_file = st.file_uploader("Upload customer file (JSON or CSV)", type=["json", "csv"])

    if uploaded_file:
        suffix = ".json" if uploaded_file.name.endswith(".json") else ".csv"
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
            tmp.write(uploaded_file.read())
            tmp_path = tmp.name
        try:
            customers = load_customers(tmp_path)
            summary   = summarise_customers(customers)
            st.success(f"✅ Loaded **{summary['total']}** customers from `{uploaded_file.name}`")
            c1, c2, c3, c4 = st.columns(4)
            c1.metric("Total Customers", summary["total"])
            c2.metric("Avg Age", summary["avg_age"])
            c3.metric("Avg Income", f"₹{int(summary['avg_income']):,}")
            c4.metric("Locations", len(summary["locations"]))
            st.markdown('<div class="divider-label">Engagement Distribution</div>', unsafe_allow_html=True)
            st.bar_chart(summary["engagement_distribution"])
            st.markdown('<div class="divider-label">Customer Preview</div>', unsafe_allow_html=True)
            df_preview = pd.DataFrame(customers[:5])[["email","name","age","location","income","engagement","product_interest"]]
            st.dataframe(df_preview, use_container_width=True, hide_index=True)
            st.markdown('<div class="divider-label">ML Segmentation</div>', unsafe_allow_html=True)
            with st.spinner("Running ML segmentation…"):
                segments = segment_customers(customers, use_ml=use_ml)
            seg_cols = st.columns(len(segments))
            for i, (seg_name, users) in enumerate(segments.items()):
                seg_cols[i].metric(seg_name, f"{len(users)} customers")
            st.markdown("---")
            if st.button("🚀 Run Bulk Campaign", use_container_width=True):
                progress = st.progress(0)
                status_box = st.empty()
                results = []
                total_segs = len(segments)
                for i, (seg_name, users) in enumerate(segments.items()):
                    status_box.info(f"📧 Processing **{seg_name}** — {len(users)} customers…")
                    sample = users[0] if users else {}
                    raw_email = generate_email(seg_name, len(users), sample)
                    final_email = qa_agent(raw_email)
                    for user in users:
                        body = final_email.replace("{{name}}", user.get("name", "Customer"))
                        body = body.replace("{{product}}", user.get("product_interest", "our product"))
                        body = body.replace("{{location}}", user.get("location", ""))
                        subject = f"Exclusive offer – {user.get('product_interest', 'Special Deal')}"
                        s = send_email(user["email"], subject, body)
                        results.append({"email": user["email"], "segment": seg_name, "status": s})
                    progress.progress((i + 1) / total_segs)
                status_box.success("✅ Bulk campaign complete!")
                sent = sum(1 for r in results if "success" in r["status"].lower() or r["status"] == "sent")
                r1, r2 = st.columns(2)
                r1.metric("Emails Sent", f"{sent} / {len(results)}")
                r2.metric("Success Rate", f"{round(sent/max(len(results),1)*100)}%")
                st.dataframe(pd.DataFrame(results), use_container_width=True, hide_index=True)
                st.download_button("⬇️ Download Report (JSON)", data=json.dumps(results, indent=2), file_name="campaign_results.json", mime="application/json")
        except Exception as e:
            st.error(f"❌ Error processing file: {e}")
        finally:
            os.unlink(tmp_path)


elif mode == "🧠 Personalised Campaign (Stage 3)":
    page_header("Stage 3 · Hyper-Personalisation", "Personalised Campaign",
                "Every customer receives a unique AI-generated email based on individual ML behaviour prediction")

    col_a, col_b, col_c, col_d = st.columns(4)
    cards = [
        (col_a, "rgba(59,91,219,0.1)", "rgba(59,91,219,0.25)", "#818cf8", "🛍️", "BEST PRODUCT", "Right financial product per person"),
        (col_b, "rgba(139,92,246,0.1)", "rgba(139,92,246,0.25)", "#a78bfa", "🎭", "BEST TONE", "Friendly / Professional / Urgent style"),
        (col_c, "rgba(245,158,11,0.1)", "rgba(245,158,11,0.25)", "#fbbf24", "⏰", "BEST SEND TIME", "Max open rate timing per customer"),
        (col_d, "rgba(16,185,129,0.1)", "rgba(16,185,129,0.25)", "#34d399", "📈", "CONVERSION SCORE", "Highest priority sent first"),
    ]
    for col, bg, border, color, icon, label, desc in cards:
        with col:
            st.markdown(f'<div style="background:{bg};border:1px solid {border};border-radius:16px;padding:18px 16px;text-align:center;backdrop-filter:blur(10px);box-shadow:0 4px 20px rgba(0,0,0,0.2);transition:all 0.2s;"><div style="font-size:26px;margin-bottom:8px;">{icon}</div><div style="font-family:\'Space Mono\',monospace;font-size:9px;font-weight:700;color:{color};margin-bottom:5px;letter-spacing:2px;">{label}</div><div style="font-size:11px;color:rgba(148,163,184,0.6);line-height:1.4;">{desc}</div></div>', unsafe_allow_html=True)

    st.markdown("")
    with st.expander("📋 Expected File Format"):
        st.code(json.dumps([{"email": "user@example.com", "name": "Ravi Kumar", "age": 34, "income": 65000, "engagement": "high", "location": "Mumbai", "purchase_history": ["credit_card"], "last_interaction_days": 10}], indent=2), language="json")

    uploaded_file = st.file_uploader("Upload customer file (JSON or CSV)", type=["json", "csv"], key="stage3_upload")

    if uploaded_file:
        suffix = ".json" if uploaded_file.name.endswith(".json") else ".csv"
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
            tmp.write(uploaded_file.read())
            tmp_path = tmp.name
        try:
            customers = load_customers(tmp_path)
            summary = summarise_customers(customers)
            st.success(f"✅ Loaded **{summary['total']}** customers")
            c1, c2, c3, c4 = st.columns(4)
            c1.metric("Total Customers", summary["total"])
            c2.metric("Avg Age", summary["avg_age"])
            c3.metric("Avg Income", f"₹{int(summary['avg_income']):,}")
            c4.metric("Locations", len(summary["locations"]))

            st.markdown('<div class="divider-label">Step 1 · ML Behaviour Predictions</div>', unsafe_allow_html=True)
            with st.spinner("Running behaviour prediction model…"):
                predictor = BehaviourPredictor()
                predictor.ensure_trained()
                predictions = predictor.predict_batch(customers)

            predicted_customers = [{**c, **p} for c, p in zip(customers, predictions)]
            predicted_customers.sort(key=lambda x: x["conversion_score"], reverse=True)

            df_pred = pd.DataFrame([{
                "Name": c["name"], "Age": c["age"], "Income": f"₹{int(c['income']):,}",
                "Location": c["location"], "Predicted Product": c["best_product"],
                "Tone": c["best_tone"], "Send Time": c.get("best_time", c.get("best_time_to_send", "Morning")),
                "Conv. Score": c["conversion_score"],
            } for c in predicted_customers])
            st.dataframe(df_pred.style.background_gradient(subset=["Conv. Score"], cmap="Blues"), use_container_width=True, hide_index=True)

            scores = [c["conversion_score"] for c in predicted_customers]
            col_h, col_m, col_l = st.columns(3)
            col_h.metric("🔴 High Priority (≥0.65)", sum(1 for s in scores if s >= 0.65))
            col_m.metric("🟡 Medium (0.40–0.65)", sum(1 for s in scores if 0.4 <= s < 0.65))
            col_l.metric("🟢 Low (<0.40)", sum(1 for s in scores if s < 0.4))

            st.markdown('<div class="divider-label">Step 2 · Email Preview (Top Customer)</div>', unsafe_allow_html=True)
            top = predicted_customers[0]
            top_prediction = {"best_product": top["best_product"], "best_tone": top["best_tone"],
                              "best_time": top.get("best_time", top.get("best_time_to_send", "Morning")),
                              "conversion_score": top["conversion_score"]}
            with st.spinner(f"Generating personalised email for {top['name']}…"):
                preview = generate_personalised_email(top, top_prediction)
            st.info(f"👤 **{top['name']}** · Product: **{preview['product']}** · Tone: **{preview['tone']}** · Score: **{preview['conversion_score']}**")
            st.markdown(f"**Subject:** {preview['subject']}")
            st.text_area("Email Body Preview", preview["body"], height=250)

            st.markdown('<div class="divider-label">Step 3 · Generate & Schedule Full Campaign</div>', unsafe_allow_html=True)
            if st.button("🚀 Generate & Schedule Campaign", use_container_width=True):
                from scheduler.email_scheduler import get_queue, get_next_send_time
                from collections import Counter
                import uuid
                queue_ = get_queue()
                progress = st.progress(0)
                status_box = st.empty()
                results = []
                total = len(predicted_customers)
                for i, customer in enumerate(predicted_customers):
                    status_box.info(f"✍️ [{i+1}/{total}] Generating for **{customer['name']}** (Score: {customer['conversion_score']})…")
                    best_time = customer.get("best_time", customer.get("best_time_to_send", "Morning"))
                    prediction = {"best_product": customer["best_product"], "best_tone": customer["best_tone"],
                                  "best_time": best_time, "conversion_score": customer["conversion_score"]}
                    try:
                        email_result = generate_personalised_email(customer, prediction)
                        token = uuid.uuid4().hex
                        scheduled_time = get_next_send_time(best_time)
                        queue_.add(email=customer["email"], customer_name=customer["name"],
                                   subject=email_result["subject"], body=email_result["body"],
                                   best_time=best_time, cta_url=email_result.get("cta_url", "https://superbfsi.com"),
                                   product=email_result["product"], tone=email_result["tone"],
                                   conversion_score=email_result["conversion_score"], tracking_token=token)
                        results.append({"name": customer["name"], "email": customer["email"],
                                        "product": email_result["product"], "tone": email_result["tone"],
                                        "best_time": best_time, "scheduled_at": scheduled_time.strftime("%d %b %Y %I:%M %p"),
                                        "conversion_score": email_result["conversion_score"], "status": "⏳ Queued"})
                    except Exception as e:
                        results.append({"name": customer["name"], "email": customer["email"], "status": f"❌ Error: {e}"})
                    progress.progress((i + 1) / total)
                try:
                    resp = requests.post(f"{TRACKING_SERVER}/api/queue/reschedule", timeout=5)
                    unstuck = resp.json().get("fixed", 0)
                except Exception:
                    unstuck = 0
                status_box.success(f"✅ {total} emails generated & queued! ({unstuck} rescheduled to send in ~10s)")
                time_counts = Counter(r.get("best_time", "") for r in results)
                col1, col2, col3, col4 = st.columns(4)
                col1.metric("📋 Total Queued", total)
                col2.metric("🌅 Morning (6:00 AM)", time_counts.get("Morning", 0))
                col3.metric("☀️ Afternoon (12:00 PM)", time_counts.get("Afternoon", 0))
                col4.metric("🌙 Evening (7:00 PM)", time_counts.get("Evening", 0))
                st.dataframe(pd.DataFrame(results), use_container_width=True, hide_index=True)
                st.download_button("⬇️ Download Schedule (JSON)", data=json.dumps(results, indent=2), file_name="email_schedule.json", mime="application/json")
                st.info("⏰ Switch to **👤 Customer Interactions**, **📊 Conversion Dashboard**, or **⏰ Email Queue Status** to watch live updates!")
        except Exception as e:
            st.error(f"❌ Error: {e}")
            import traceback
            st.code(traceback.format_exc())
        finally:
            os.unlink(tmp_path)


elif mode == "👤 Customer Interactions":
    page_header("Live Dashboard", "Customer Interactions",
                "Real-time per-customer email journey — opens, clicks, conversions via SSE")
    server_ok = False
    try:
        r = requests.get(f"{TRACKING_SERVER}/health", timeout=2)
        server_ok = r.ok
    except Exception:
        pass
    if not server_ok:
        st.error(f"⚠️ Tracking server not reachable at `{TRACKING_SERVER}`\n\nStart it with: `python server.py`")
        st.stop()
    col_a, col_b = st.columns([3, 1])
    with col_a:
        st.markdown(f'<div class="conn-badge"><div class="status-dot green"></div>Connected · {TRACKING_SERVER}</div>', unsafe_allow_html=True)
    with col_b:
        st.link_button("🌐 Open Native Dashboard", f"{TRACKING_SERVER}/dashboard", use_container_width=True)
    st.markdown("")
    components.html(live_customer_interactions(TRACKING_SERVER), height=820, scrolling=True)
    st.markdown("---")
    st.markdown('<div class="divider-label">Feedback Loop Status</div>', unsafe_allow_html=True)
    try:
        from tracker.email_tracker import get_tracker as _get_tracker
        from feedback.feedback_store import get_feedback_store
        tracker_ = _get_tracker()
        tracker_.reload()
        store_ = get_feedback_store()
        synced = store_.sync_from_tracker(tracker_._data)
        store_.reload()
        fb_stats = store_.get_stats()
        if synced:
            st.toast(f"🔄 {synced} new interaction(s) synced to feedback store", icon="🔄")
        col1, col2, col3 = st.columns(3)
        col1.metric("📊 Total Signals", fb_stats.get("total", 0))
        col2.metric("✅ Positive", fb_stats.get("positive", 0))
        col3.metric("⏳ Unused (pending)", fb_stats.get("unused", 0))
        unused = fb_stats.get("unused", 0)
        if unused >= 5:
            st.warning(f"🤖 **{unused} new signals** ready — model can be retrained! Go to **🔄 Feedback Loop** to retrain.", icon="🚨")
        else:
            st.info(f"📈 {unused} unused signals. Need {max(0,5-unused)} more to trigger auto-retraining.")
    except Exception as e:
        st.warning(f"Could not load feedback stats: {e}")


elif mode == "📊 Conversion Dashboard":
    page_header("Live Analytics", "Conversion Dashboard",
                "Live KPIs, conversion funnel, product & tone breakdowns — real-time via SSE")
    server_ok = False
    try:
        r = requests.get(f"{TRACKING_SERVER}/health", timeout=2)
        server_ok = r.ok
    except Exception:
        pass
    if not server_ok:
        st.error(f"⚠️ Tracking server not reachable at `{TRACKING_SERVER}`\n\nStart it with: `python server.py`")
        st.stop()
    col_a, col_b = st.columns([3, 1])
    with col_a:
        st.markdown(f'<div class="conn-badge"><div class="status-dot green"></div>Connected · {TRACKING_SERVER}</div>', unsafe_allow_html=True)
    with col_b:
        st.link_button("🌐 Open Native Dashboard", f"{TRACKING_SERVER}/dashboard", use_container_width=True)
    st.markdown("")
    components.html(live_conversion_dashboard(TRACKING_SERVER), height=940, scrolling=True)


elif mode == "⏰ Email Queue Status":
    page_header("Live Queue Monitor", "Email Queue Status",
                "Real-time queue monitoring with instant updates — Send Now and Unstick controls")
    server_ok = False
    try:
        r = requests.get(f"{TRACKING_SERVER}/health", timeout=2)
        server_ok = r.ok
    except Exception:
        pass
    if not server_ok:
        st.error(f"⚠️ Tracking server not reachable at `{TRACKING_SERVER}`\n\nStart it with: `python server.py`")
        st.stop()
    st.markdown(f'<div class="conn-badge"><div class="status-dot green"></div>Connected · {TRACKING_SERVER}</div>', unsafe_allow_html=True)
    st.markdown("")
    components.html(live_queue_status(TRACKING_SERVER), height=760, scrolling=True)
    st.markdown("---")
    st.markdown('<div class="divider-label">Quick Actions (Python Fallback)</div>', unsafe_allow_html=True)
    col_a, col_b = st.columns(2)
    with col_a:
        if st.button("🔄 Unstick All Stuck Emails", use_container_width=True):
            try:
                r = requests.post(f"{TRACKING_SERVER}/api/queue/reschedule", json={}, timeout=10)
                fixed = r.json().get("fixed", 0)
                st.success(f"✅ Rescheduled {fixed} stale emails — sending in ~10s")
            except Exception as e:
                st.error(f"Could not reach server: {e}")
    with col_b:
        if st.button("▶ Send All Queued NOW", use_container_width=True):
            try:
                r = requests.post(f"{TRACKING_SERVER}/api/queue/send-now", json={}, timeout=60)
                result = r.json()
                st.success(f"✅ Sent {result.get('sent', 0)} emails!")
            except Exception as e:
                st.error(f"Could not reach server: {e}")


elif mode == "🔄 Feedback Loop":
    page_header("ML Feedback System", "Feedback Loop",
                "Every interaction becomes a training signal — live feed + model retraining controls")
    server_ok = False
    try:
        r = requests.get(f"{TRACKING_SERVER}/health", timeout=2)
        server_ok = r.ok
    except Exception:
        pass
    if server_ok:
        st.markdown(f'<div class="conn-badge"><div class="status-dot green"></div>Connected · {TRACKING_SERVER}</div>', unsafe_allow_html=True)
        st.markdown("")
        components.html(live_feedback_component(TRACKING_SERVER), height=780, scrolling=True)
    else:
        st.warning(f"⚠️ Tracking server offline (`{TRACKING_SERVER}`). Start with `python server.py` to see live feedback. Retraining controls below still work from local files.")
    st.markdown("---")
    st.markdown('<div class="divider-label">Model Retraining Controls</div>', unsafe_allow_html=True)
    st.caption("Run actual ML retraining in Python. The live feed above shows signals being collected.")
    render_feedback_dashboard()


elif mode == "🧪 Eval & Observability":
    page_header("LLM Eval & Observability", "Eval & Observability",
                "Rubric-based email quality scoring + per-stage latency tracking for the agent pipeline")
    render_eval_dashboard()
