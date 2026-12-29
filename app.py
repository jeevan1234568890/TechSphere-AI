import io
import json
import os
import re
from xml.sax.saxutils import escape

import pandas as pd
import plotly.express as px
import streamlit as st
from dotenv import load_dotenv
from google import genai
from pypdf import PdfReader
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from supabase import create_client

from modules.traceability import analyze_traceability
from modules.knowledge_store import (
    initialize_database,
    save_project,
    get_all_projects,
    save_test_execution,
    get_test_executions,
)


# -----------------------------------------------------------------------------
# CONFIGURATION
# -----------------------------------------------------------------------------
load_dotenv()
st.set_page_config(page_title="TechSphere AI", page_icon="◈", layout="wide")
st.markdown("""
<style>
:root {
    --ts-bg: #382730;
    --ts-sidebar: #2B1D25;
    --ts-panel: #44313B;
    --ts-panel-raised: #503945;
    --ts-border: #76505F;
    --ts-wine: #6F2D43;
    --ts-rose: #B85B79;
    --ts-rose-bright: #D47A96;
    --ts-text: #F4EEF1;
    --ts-muted: #B8A9B0;
}

.stApp {
    background: radial-gradient(ellipse at 78% 4%, rgba(184,91,121,.20), transparent 36%), linear-gradient(180deg, #3B2A34 0%, #30232B 100%);
    color: var(--ts-text);
}
[data-testid="stHeader"] { background: rgba(54,38,47,.96); }
[data-testid="stSidebar"] {
    background: linear-gradient(180deg, #30212A 0%, #281C23 100%);
    border-right: 1px solid rgba(184,91,121,.22);
}
/* Black Cherry typography across every sidebar widget and navigation item. */
[data-testid="stSidebar"] *,
[data-testid="stSidebar"] [data-testid],
[data-testid="stSidebar"] [data-testid] * {
    color: #D4A5B4 !important;
}
[data-testid="stSidebar"] h1,
[data-testid="stSidebar"] h2,
[data-testid="stSidebar"] h3,
[data-testid="stSidebar"] h4,
[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] strong {
    color: #E09BAD !important;
}
[data-testid="stSidebar"] [aria-current="page"] {
    background: linear-gradient(90deg, rgba(111,45,67,.42), rgba(111,45,67,.12));
    border-radius: 10px;
}
.block-container {
    max-width: 1500px;
    padding-top: 3.1rem;
    padding-bottom: 3rem;
}
h1, h2, h3, h4, p, label, .stMarkdown, [data-testid="stCaptionContainer"] {
    color: var(--ts-text);
}
h1, h2, h3 { letter-spacing: -.025em; }
[data-testid="stMetric"] {
    background: linear-gradient(145deg, rgba(78, 55, 66, .98), rgba(65,45,55,.98));
    border: 1px solid rgba(184,91,121,.36);
    border-radius: 15px;
    padding: 18px 20px;
    min-height: 126px;
    box-shadow: 0 8px 24px rgba(0,0,0,.16), inset 0 1px 0 rgba(255,255,255,.025);
}
[data-testid="stMetricLabel"] { color: #CBBCC3 !important; font-size: .88rem; }
[data-testid="stMetricValue"] { color: #F7EFF2 !important; font-weight: 700; }
[data-testid="stMetricDelta"] { color: var(--ts-rose-bright) !important; }
.stButton > button, [data-testid="stDownloadButton"] button {
    background: linear-gradient(135deg, #78334B, #542337);
    color: #FFF7FA;
    border: 1px solid rgba(212,122,150,.45);
    border-radius: 10px;
    font-weight: 600;
    transition: all .18s ease;
}
.stButton > button:hover, [data-testid="stDownloadButton"] button:hover {
    background: linear-gradient(135deg, #91445F, #673047);
    border-color: #D47A96;
    color: white;
    box-shadow: 0 0 16px rgba(184,91,121,.18);
}
[data-testid="stTextInput"] input, [data-testid="stTextArea"] textarea,
[data-testid="stSelectbox"] [data-baseweb="select"] > div,
[data-testid="stNumberInput"] input, [data-testid="stDateInput"] input {
    background: #3B2A34;
    color: #F4EEF1;
    border-color: #57303F;
    border-radius: 9px;
}
[data-testid="stDataFrame"], [data-testid="stTable"] {
    background: #40303A !important;
    color: #F4EEF1 !important;
    border: 1px solid rgba(184,91,121,.32);
    border-radius: 11px;
    overflow: hidden;
}
/* Native Streamlit tables: remove the bright default table surface. */
[data-testid="stTable"] table,
[data-testid="stTable"] thead,
[data-testid="stTable"] tbody,
[data-testid="stTable"] tr,
[data-testid="stTable"] th,
[data-testid="stTable"] td {
    background-color: #40303A !important;
    color: #F0E7EB !important;
    border-color: rgba(184,91,121,.22) !important;
}
[data-testid="stTable"] th {
    background: #57404B !important;
    color: #E6A0B5 !important;
    font-weight: 650 !important;
}
[data-testid="stDataFrame"] > div {
    background: #40303A !important;
}
/* Uploaders, forms and widget containers use the same dark-wine surfaces. */
[data-testid="stFileUploader"],
[data-testid="stForm"],
[data-testid="stVerticalBlockBorderWrapper"] {
    background: rgba(61,43,53,.94);
    border-color: rgba(184,91,121,.28) !important;
    border-radius: 12px;
}
[data-testid="stFileUploader"] section {
    background: #49343F !important;
    border: 1px dashed rgba(184,91,121,.48) !important;
    border-radius: 10px !important;
}
[data-testid="stFileUploader"] small,
[data-testid="stFileUploader"] span {
    color: #D7C8CF !important;
}
[data-testid="stCheckbox"] label,
[data-testid="stRadio"] label,
[data-testid="stMultiSelect"] label,
[data-testid="stSelectbox"] label {
    color: #E9DDE2 !important;
}
[data-testid="stAlert"] {
    background: #49343F !important;
    border: 1px solid rgba(184,91,121,.32) !important;
    color: #F4EEF1 !important;
}
[data-testid="stExpander"] {
    background: rgba(59,42,52,.92);
    border: 1px solid rgba(184,91,121,.25);
    border-radius: 11px;
}
[data-testid="stTabs"] button { color: #CBBCC3; }
[data-testid="stTabs"] button[aria-selected="true"] {
    color: #E7A0B6;
    border-bottom-color: #B85B79;
}
hr { border-color: rgba(184,91,121,.22); }
small, .stCaption { color: var(--ts-muted) !important; }

/* Harmonize status messages, native widgets and embedded tables. */
[data-testid="stAlert"] {
    background: linear-gradient(135deg, #49313D, #3F2B36) !important;
    border: 1px solid rgba(196, 117, 145, .34) !important;
    border-left: 3px solid #A85B77 !important;
    color: #F1E7EC !important;
}
[data-testid="stAlert"] p,
[data-testid="stAlert"] span,
[data-testid="stAlert"] div {
    color: #F1E7EC !important;
}
[data-testid="stAlert"] svg {
    color: #D99AAF !important;
    fill: #D99AAF !important;
}
[data-testid="stAlert"] svg path {
    stroke: #D99AAF !important;
}
[data-testid="stDataFrame"],
[data-testid="stDataFrame"] > div,
[data-testid="stDataFrame"] iframe {
    background: #40303A !important;
    color: #F1E7EC !important;
    border-color: rgba(196, 117, 145, .28) !important;
}
[data-testid="stTable"] {
    background: #40303A !important;
}
[data-testid="stTable"] table,
[data-testid="stTable"] thead,
[data-testid="stTable"] tbody,
[data-testid="stTable"] tr,
[data-testid="stTable"] td {
    background: #40303A !important;
    color: #F1E7EC !important;
    border-color: rgba(196, 117, 145, .22) !important;
}
[data-testid="stTable"] th {
    background: #59404C !important;
    color: #E8B3C4 !important;
}
[data-testid="stFileUploader"] section,
[data-testid="stForm"],
[data-testid="stVerticalBlockBorderWrapper"],
[data-testid="stExpander"] {
    background: #44323D !important;
    border-color: rgba(196, 117, 145, .30) !important;
}
[data-testid="stSidebar"] [data-testid="stAlert"] {
    background: #493440 !important;
}

/* Keep chart surfaces transparent and chart labels legible. */
.js-plotly-plot .plotly .bg {
    fill: transparent !important;
}
.js-plotly-plot .plotly text {
    fill: #EADFE4 !important;
}
.js-plotly-plot .plotly .gridlayer path {
    stroke: rgba(220, 190, 203, .13) !important;
}

.ts-eyebrow {
    color: #D47A96;
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 2.1px;
    text-transform: uppercase;
    margin-bottom: 8px;
}
.ts-hero-title {
    color: #F7F0F3;
    font-size: clamp(28px, 3vw, 39px);
    font-weight: 750;
    letter-spacing: -1.3px;
    line-height: 1.15;
    margin: 0;
}
.ts-hero-title span {
    color: #D47A96;
}
.ts-hero-subtitle {
    color: #BBAEB4;
    font-size: 14px;
    margin-top: 9px;
    margin-bottom: 0;
}
.ts-section-title {
    color: #F3EAF0;
    font-size: 19px;
    font-weight: 700;
    letter-spacing: -.35px;
    margin: 0 0 4px 0;
}
.ts-section-subtitle {
    color: #B8A9B0;
    font-size: 12px;
    margin: 0;
}

/* Final colour correction: remove Streamlit's default blue, green and white surfaces. */
[data-testid="stAlert"],
[data-testid="stAlert"] > div,
[data-testid="stAlert"] [data-testid="stMarkdownContainer"],
[data-testid="stAlert"] [data-testid="stMarkdownContainer"] > p {
    background: linear-gradient(135deg, #503743 0%, #44303B 100%) !important;
    background-color: #493440 !important;
    color: #F4EAF0 !important;
    border-color: rgba(212, 122, 150, .42) !important;
}
[data-testid="stAlert"] svg,
[data-testid="stAlert"] svg path,
[data-testid="stAlert"] [data-testid="stIconMaterial"] {
    color: #D99AAF !important;
    fill: #D99AAF !important;
    stroke: #D99AAF !important;
}
/* Sidebar informational callouts should not retain Streamlit blue. */
[data-testid="stSidebar"] [data-testid="stAlert"],
[data-testid="stSidebar"] [data-testid="stAlert"] > div {
    background: linear-gradient(135deg, #503743, #44303B) !important;
    border: 1px solid rgba(212, 122, 150, .38) !important;
    border-left: 3px solid #B85B79 !important;
}
/* File uploader and widget interiors: no default white panels. */
[data-testid="stFileUploader"],
[data-testid="stFileUploader"] > section,
[data-testid="stFileUploader"] section,
[data-testid="stFileUploader"] [data-testid="stFileUploaderDropzone"],
[data-testid="stFileUploader"] [data-testid="stFileUploaderDropzoneInstructions"],
[data-testid="stTextInput"] > div,
[data-testid="stTextArea"] > div,
[data-testid="stSelectbox"] [data-baseweb="select"] > div,
[data-testid="stNumberInput"] > div,
[data-testid="stDateInput"] > div {
    background: #493440 !important;
    background-color: #493440 !important;
    color: #F4EAF0 !important;
    border-color: rgba(212, 122, 150, .40) !important;
}
[data-testid="stFileUploader"] button,
[data-testid="stFileUploader"] small,
[data-testid="stFileUploader"] span,
[data-testid="stFileUploader"] p {
    color: #E8D8E0 !important;
}
/* Harmonize status icons and any embedded Plotly SVG accents. */
[data-testid="stAlert"] [class*="icon"],
[data-testid="stAlert"] [data-testid="stIconMaterial"] {
    color: #D99AAF !important;
}
.js-plotly-plot .plotly .barlayer path {
    stroke: #D6A0B2 !important;
}


/* Black Cherry typography palette — preserves the existing wine background. */
:root {
    --ts-text: #D4A5B4;
    --ts-muted: #B98A9A;
    --ts-cherry-heading: #E09BAD;
    --ts-cherry-section: #CA829A;
    --ts-cherry-body: #D4A5B4;
    --ts-cherry-muted: #B98A9A;
}

/* Main page typography */
.stApp,
.stApp p,
.stApp li,
.stApp label,
.stApp [data-testid="stMarkdownContainer"],
.stApp [data-testid="stMarkdownContainer"] p,
.stApp [data-testid="stMarkdownContainer"] li {
    color: var(--ts-cherry-body);
}
.stApp h1,
.stApp h2,
.stApp h3,
.stApp h4,
.ts-hero-title {
    color: var(--ts-cherry-heading) !important;
}
.ts-hero-title span,
.ts-eyebrow,
.ts-section-title,
[data-testid="stTabs"] button[aria-selected="true"] {
    color: var(--ts-cherry-section) !important;
}
.ts-hero-subtitle,
.ts-section-subtitle,
small,
.stCaption,
[data-testid="stCaptionContainer"],
[data-testid="stCaptionContainer"] * {
    color: var(--ts-cherry-muted) !important;
}

/* Sidebar typography */
[data-testid="stSidebar"] p,
[data-testid="stSidebar"] label,
[data-testid="stSidebar"] [data-testid="stMarkdownContainer"],
[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p {
    color: #D4A5B4 !important;
}
[data-testid="stSidebar"] h1,
[data-testid="stSidebar"] h2,
[data-testid="stSidebar"] h3,
[data-testid="stSidebar"] h4 {
    color: #E09BAD !important;
}

/* KPI cards and form controls */
[data-testid="stMetricLabel"],
[data-testid="stCheckbox"] label,
[data-testid="stRadio"] label,
[data-testid="stMultiSelect"] label,
[data-testid="stSelectbox"] label {
    color: #C995A7 !important;
}
[data-testid="stMetricValue"] {
    color: #E09BAD !important;
}
[data-testid="stTextInput"] input,
[data-testid="stTextArea"] textarea,
[data-testid="stSelectbox"] [data-baseweb="select"] *,
[data-testid="stNumberInput"] input,
[data-testid="stDateInput"] input {
    color: #E2B4C1 !important;
    caret-color: #E09BAD !important;
}
[data-testid="stTextInput"] input::placeholder,
[data-testid="stTextArea"] textarea::placeholder {
    color: #B98A9A !important;
    opacity: 1;
}
.stButton > button,
[data-testid="stDownloadButton"] button,
[data-testid="stFileUploader"] button {
    color: #F0C4D0 !important;
}

/* Tables and alerts */
[data-testid="stTable"] th,
[data-testid="stDataFrame"] th {
    color: #E09BAD !important;
}
[data-testid="stTable"] td,
[data-testid="stDataFrame"] td,
[data-testid="stAlert"] p,
[data-testid="stAlert"] span,
[data-testid="stAlert"] div {
    color: #D4A5B4 !important;
}
[data-testid="stAlert"] svg,
[data-testid="stAlert"] [data-testid="stIconMaterial"] {
    color: #CA829A !important;
    fill: #CA829A !important;
}

/* Plotly chart typography; chart surfaces and the page background stay intact. */
.js-plotly-plot .plotly text {
    fill: #D4A5B4 !important;
}
.js-plotly-plot .plotly .legend text,
.js-plotly-plot .plotly .xtick text,
.js-plotly-plot .plotly .ytick text {
    fill: #C995A7 !important;
}


/* TechSphere identity: compact premium wordmark and restrained geometric section marks. */
.ts-brand-lockup { display:flex; align-items:center; gap:12px; min-height:64px; margin:0 0 8px 0; padding:8px 0 12px 0; overflow:visible; }
.ts-brand-mark { width:44px; height:44px; flex:0 0 44px; display:grid; place-items:center; border:1px solid rgba(212,165,180,.38); border-radius:12px; background:linear-gradient(145deg,rgba(111,45,67,.48),rgba(40,28,35,.72)); box-shadow:0 5px 14px rgba(0,0,0,.15),inset 0 1px 0 rgba(255,255,255,.05); }
.ts-brand-mark svg { width:31px; height:31px; }
.ts-brand-copy { min-width:0; display:flex; flex-direction:column; justify-content:center; overflow:visible; }
.ts-brand-name { display:block; margin:0; padding:2px 0 3px; color:#E09BAD; font-size:1.62rem; line-height:1.24; font-weight:760; letter-spacing:-.04em; overflow:visible; }
.ts-brand-subtitle { margin:4px 0 0 1px; color:#D4A5B4; font-size:.75rem; line-height:1.25; letter-spacing:.035em; }
.ts-section-heading { display:flex; align-items:center; gap:9px; margin:1rem 0 .7rem 0; color:#E09BAD; font-size:1.12rem; line-height:1.3; font-weight:680; letter-spacing:-.018em; }
@media (max-width: 700px) { .ts-brand-name { font-size:1.42rem; } .ts-brand-subtitle { font-size:.68rem; } .ts-brand-mark { width:40px; height:40px; flex-basis:40px; } .ts-brand-mark svg { width:28px; height:28px; } }
.ts-section-mark { display:inline-grid; place-items:center; width:27px; height:27px; flex:0 0 27px; border:1px solid rgba(212,165,180,.38); border-radius:8px; color:#E09BAD; background:linear-gradient(145deg,rgba(111,45,67,.42),rgba(55,37,46,.8)); font-size:15px; line-height:1; }
.ts-sidebar-heading { display:flex; align-items:center; gap:9px; margin:.4rem 0 .75rem 0; color:#E09BAD; font-size:1rem; font-weight:700; }
.ts-sidebar-mark { display:inline-grid; place-items:center; width:24px; height:24px; border-radius:7px; border:1px solid rgba(212,165,180,.38); color:#E09BAD; background:rgba(111,45,67,.32); font-size:13px; }

</style>
""", unsafe_allow_html=True)


def get_secret(name: str) -> str:
    """Read a setting from Streamlit secrets first, then environment variables."""
    try:
        value = st.secrets.get(name, "")
        if value:
            return str(value)
    except Exception:
        pass
    return os.getenv(name, "")


GEMINI_API_KEY = get_secret("GEMINI_API_KEY")
SUPABASE_URL = get_secret("SUPABASE_URL")
SUPABASE_KEY = get_secret("SUPABASE_SECRET_KEY")

if GEMINI_API_KEY:
    try:
        gemini_client = genai.Client(api_key=GEMINI_API_KEY)
    except Exception as exc:
        gemini_client = None
        st.warning(f"Gemini could not be initialized: {exc}")
else:
    gemini_client = None

if not SUPABASE_URL or not SUPABASE_KEY:
    st.error("Supabase credentials are missing. Add SUPABASE_URL and SUPABASE_SECRET_KEY to Streamlit secrets or your local .env file.")
    st.stop()

try:
    supabase = create_client(SUPABASE_URL, SUPABASE_KEY)
    initialize_database()
except Exception as exc:
    st.error(f"Could not connect to Supabase or initialize the database: {exc}")
    st.stop()


def retrieve_evidence(record_id: str):
    """Retrieve one evidence record by its exact record ID."""
    record_id = str(record_id).strip()
    if not record_id:
        return []

    response = (
        supabase.table("records")
        .select("record_id, record_type, content, related_ids")
        .eq("record_id", record_id)
        .limit(50)
        .execute()
    )
    return response.data or []


def clean_value(value) -> str:
    if pd.isna(value):
        return ""
    return str(value).strip()


def assess_execution_coverage(requirement_text, test_case_text, actual_result, status):
    """Conservatively check whether a PASS execution demonstrates a requirement."""

    status = str(status).strip().upper()

    if not actual_result or not str(actual_result).strip():
        return "NOT VERIFIED", "No actual execution result is recorded."

    if status != "PASS":
        return "NOT VERIFIED", f"Latest execution status is {status}, not PASS."

    requirement = str(requirement_text).lower()
    test_case = str(test_case_text).lower()
    execution = str(actual_result).lower()

    action_groups = [
        ("log", ("log", "logging", "record", "recording")),
        ("detect", ("detect", "detection")),
        ("send", ("send", "sent", "transmit")),
        ("alert", ("alert", "notification", "notify", "warning")),
        ("display", ("display", "show", "indicate")),
        ("store", ("store", "save", "retain")),
        ("retain", ("retain", "store", "keep")),
    ]

    required_actions = [
        group for group in action_groups
        if re.search(r"\b" + re.escape(group[0]) + r"\b", requirement)
    ]

    if not required_actions:
        return "NOT VERIFIED", "The requirement's behaviour cannot be checked by the current deterministic rules."

    for _, equivalents in required_actions:
        pattern = r"\b(" + "|".join(re.escape(word) for word in equivalents) + r")\b"

        if not re.search(pattern, test_case):
            return "NOT VERIFIED", "The test case does not explicitly cover the required behaviour."

        if not re.search(pattern, execution):
            return "NOT VERIFIED", "The actual execution result does not demonstrate the required behaviour."

    required_numbers = re.findall(r"\b\d+(?:\.\d+)?\b", requirement)

    for number in required_numbers:
        if not re.search(r"\b" + re.escape(number) + r"\b", test_case):
            return "NOT VERIFIED", f"The test case does not demonstrate the required value {number}."

        if not re.search(r"\b" + re.escape(number) + r"\b", execution):
            return "NOT VERIFIED", f"The actual execution result does not demonstrate the required value {number}."

    return "DEMONSTRATED", "The PASS execution explicitly covers the required behaviour and numerical values."


# -----------------------------------------------------------------------------
# SIDEBAR: PROJECT MANAGEMENT AND DATASET
# -----------------------------------------------------------------------------
st.markdown("""
<div class="ts-brand-lockup">
  <div class="ts-brand-mark" aria-label="TechSphere connected-node logo">
    <svg viewBox="0 0 64 64" width="42" height="42" fill="none" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
      <path d="M18 18L32 10L46 18V34L32 42L18 34V18Z" stroke="#E09BAD" stroke-width="2.2" stroke-linejoin="round"/>
      <path d="M18 34L32 42L46 34M32 10V26M18 18L32 26L46 18M32 26V54" stroke="#D4A5B4" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
      <circle cx="32" cy="10" r="3.2" fill="#E09BAD"/><circle cx="18" cy="18" r="3.2" fill="#D4A5B4"/>
      <circle cx="46" cy="18" r="3.2" fill="#D4A5B4"/><circle cx="32" cy="26" r="3.6" fill="#E09BAD"/>
      <circle cx="18" cy="34" r="3.2" fill="#D4A5B4"/><circle cx="46" cy="34" r="3.2" fill="#D4A5B4"/>
      <circle cx="32" cy="54" r="3.2" fill="#E09BAD"/>
    </svg>
  </div>
  <div class="ts-brand-copy"><div class="ts-brand-name">TechSphere AI</div><div class="ts-brand-subtitle">AI-Enabled Engineering Lifecycle Management</div></div>
</div>
""", unsafe_allow_html=True)
st.sidebar.markdown('<div class="ts-sidebar-heading"><span class="ts-sidebar-mark">⌘</span>Project Management</div>', unsafe_allow_html=True)

with st.sidebar.form("create_project_form"):
    project_name = st.text_input("Project Name")
    project_description = st.text_area("Project Description")
    create_project = st.form_submit_button("Create Project")

    if create_project:
        if project_name.strip():
            try:
                save_project(project_name.strip(), project_description)
                st.sidebar.success("Project created successfully!")
                st.rerun()
            except Exception as exc:
                st.sidebar.error(f"Could not create project: {exc}")
        else:
            st.sidebar.warning("Enter a project name.")

try:
    projects = get_all_projects() or []
except Exception as exc:
    projects = []
    st.sidebar.error(f"Could not load projects: {exc}")

if projects:
    project_options = {
        f"{project[1]} (ID: {project[0]})": project[0]
        for project in projects
    }
    selected_project = st.sidebar.selectbox(
        "Select Project", list(project_options.keys())
    )
    st.session_state["project_id"] = project_options[selected_project]
else:
    st.sidebar.info("Create a project to get started.")

st.sidebar.markdown('<div class="ts-sidebar-heading"><span class="ts-sidebar-mark">⇧</span>Project Upload</div>', unsafe_allow_html=True)
uploaded_file = st.sidebar.file_uploader(
    "Upload Engineering Dataset",
    type=["csv", "xlsx", "pdf"]
)


# -----------------------------------------------------------------------------
# LOAD AND VALIDATE DATA
# -----------------------------------------------------------------------------
extracted_pdf_text = ""

try:
    if uploaded_file is not None:
        file_name = uploaded_file.name.lower()

        if file_name.endswith(".csv"):
            uploaded_file.seek(0)
            records = pd.read_csv(uploaded_file).fillna("")
            st.sidebar.success("CSV dataset uploaded successfully!")

        elif file_name.endswith(".xlsx"):
            uploaded_file.seek(0)
            records = pd.read_excel(uploaded_file, engine="openpyxl").fillna("")
            st.sidebar.success("Excel dataset uploaded successfully!")

        elif file_name.endswith(".pdf"):
            uploaded_file.seek(0)
            pdf_reader = PdfReader(uploaded_file)
            extracted_pdf_text = "\n".join(
                page.extract_text() or "" for page in pdf_reader.pages
            ).strip()

            if extracted_pdf_text:
                st.sidebar.success("PDF text extracted successfully.")
            else:
                st.sidebar.warning(
                    "The PDF contains no extractable text. Scanned PDFs may need OCR."
                )

            # Keep the existing traceability workflow based on structured records.
            response = (
                supabase.table("records")
                .select("record_id, record_type, related_ids, content")
                .execute()
            )
            records = pd.DataFrame(response.data or []).fillna("")

        else:
            st.error("Unsupported file format. Upload a CSV, XLSX or PDF file.")
            st.stop()
    else:
        response = (
            supabase.table("records")
            .select("record_id, record_type, related_ids, content")
            .execute()
        )
        records = pd.DataFrame(response.data or []).fillna("")
        st.sidebar.success("Using live Supabase dataset")

    required_columns = ["record_id", "record_type", "related_ids", "content"]
    missing_columns = [col for col in required_columns if col not in records.columns]
    if missing_columns:
        st.error("Missing columns: " + ", ".join(missing_columns))
        st.stop()

    # Reject empty datasets before traceability analysis.
    if records.empty:
        st.error("The dataset contains no records.")
        st.stop()

    # Normalize record IDs and reject blank or duplicate identifiers.
    records["record_id"] = records["record_id"].apply(clean_value)

    if records["record_id"].eq("").any():
        st.error("Dataset contains blank record IDs.")
        st.stop()

    duplicate_ids = records.loc[
        records["record_id"].duplicated(keep=False), "record_id"
    ].unique().tolist()

    if duplicate_ids:
        st.error("Duplicate record IDs detected: " + ", ".join(duplicate_ids))
        st.stop()

    # Normalize record types using the same convention as traceability analysis.
    records["record_type"] = (
        records["record_type"]
        .apply(clean_value)
        .str.lower()
        .str.replace(r"[\s-]+", "_", regex=True)
    )

    valid_record_types = {
        "requirement", "design", "test_case", "test_result"
    }
    invalid_types = sorted(
        set(records["record_type"]) - valid_record_types
    )

    if invalid_types:
        st.error("Invalid record types: " + ", ".join(invalid_types))
        st.stop()

    report = analyze_traceability(records)
    if not isinstance(report, pd.DataFrame):
        report = pd.DataFrame(report)

    expected_report_columns = [
        "Requirement", "Description", "Design", "Test Cases",
        "Test Results", "Execution Results", "Status", "Issues"
    ]
    missing_report_columns = [
        col for col in expected_report_columns if col not in report.columns
    ]
    if missing_report_columns:
        st.error(
            "Traceability analysis did not return expected columns: "
            + ", ".join(missing_report_columns)
        )
        st.stop()

except Exception as exc:
    st.error(f"Dataset loading or traceability analysis failed: {exc}")
    st.stop()


# -----------------------------------------------------------------------------
# DAY 2 - TASK 11: REQUIREMENT IDENTIFICATION AND CLASSIFICATION
# -----------------------------------------------------------------------------
if uploaded_file is not None and uploaded_file.name.lower().endswith(".pdf"):
    st.divider()
    st.markdown('<div class="ts-section-heading"><span class="ts-section-mark">◇</span>Identify and Classify Engineering Requirements</div>', unsafe_allow_html=True)

    if extracted_pdf_text:
        st.caption(
            "Analyze requirements found in the uploaded PDF. "
            "This does not modify the existing Supabase records or traceability matrix."
        )

        if st.button(
            "Identify & Classify Requirements",
            key="identify_pdf_requirements",
        ):
            if gemini_client is None:
                st.error(
                    "Gemini is not configured. Add GEMINI_API_KEY to Streamlit secrets."
                )
            else:
                requirement_prompt = f"""You are an engineering requirements analyst.
Read the engineering document below and identify every explicit engineering
requirement. Do not invent requirements or IDs.

Return ONLY valid JSON: an array of objects with exactly these keys:
- requirement_id: the exact ID stated in the document, or "Not specified"
- requirement: a concise statement faithful to the document
- category: one of "Functional", "Non-Functional", "Performance",
  "Safety", "Security", "Reliability", "Usability", "Interface",
  "Constraint", or "Other"
- rationale: a short explanation for the category

Rules:
- Separate distinct requirements.
- Do not classify design descriptions, test procedures, or examples as
  requirements unless they state an actual requirement.
- Preserve numeric thresholds and units.
- If no explicit requirements are found, return [].
- Do not include Markdown fences or any text outside the JSON array.

DOCUMENT TEXT:
{extracted_pdf_text[:30000]}
"""
                try:
                    with st.spinner("Analyzing the PDF for engineering requirements..."):
                        ai_response = gemini_client.models.generate_content(
                            model="gemini-3.5-flash-lite",
                            contents=requirement_prompt,
                        )

                    raw_response = (ai_response.text or "").strip()
                    raw_response = re.sub(
                        r"^```(?:json)?\s*|\s*```$",
                        "",
                        raw_response,
                        flags=re.IGNORECASE,
                    ).strip()
                    parsed_requirements = json.loads(raw_response)

                    if not isinstance(parsed_requirements, list):
                        raise ValueError("Gemini returned an unexpected response format.")

                    required_keys = {
                        "requirement_id", "requirement", "category", "rationale"
                    }
                    clean_requirements = []
                    for item in parsed_requirements:
                        if not isinstance(item, dict):
                            continue
                        if not required_keys.issubset(item.keys()):
                            continue
                        clean_requirements.append({
                            "Requirement ID": str(item["requirement_id"]).strip(),
                            "Requirement": str(item["requirement"]).strip(),
                            "Category": str(item["category"]).strip(),
                            "Classification Rationale": str(item["rationale"]).strip(),
                        })

                    st.session_state["identified_pdf_requirements"] = clean_requirements
                    st.session_state["identified_pdf_source"] = uploaded_file.name

                except json.JSONDecodeError:
                    st.error(
                        "Gemini returned an unreadable result. Please try the analysis again."
                    )
                except Exception as exc:
                    st.error(f"Requirement identification failed: {exc}")

        saved_source = st.session_state.get("identified_pdf_source")
        saved_requirements = st.session_state.get("identified_pdf_requirements")
        if saved_source == uploaded_file.name and saved_requirements is not None:
            if saved_requirements:
                st.success(
                    f"Identified {len(saved_requirements)} engineering requirement(s)."
                )
                st.dataframe(
                    pd.DataFrame(saved_requirements),
                    use_container_width=True,
                    hide_index=True,
                )
            else:
                st.info("No explicit engineering requirements were identified.")
    else:
        st.info("Upload a text-based PDF to identify and classify its requirements.")


# -----------------------------------------------------------------------------
# DAY 2 - TASK 12: REQUIREMENT NORMALIZATION
# -----------------------------------------------------------------------------
if uploaded_file is not None and uploaded_file.name.lower().endswith(".pdf"):
    st.divider()
    st.markdown('<div class="ts-section-heading"><span class="ts-section-mark">▤</span>Normalize Extracted Requirements</div>', unsafe_allow_html=True)

    saved_source = st.session_state.get("identified_pdf_source")
    saved_requirements = st.session_state.get("identified_pdf_requirements")

    if saved_source == uploaded_file.name and saved_requirements:
        st.caption(
            "Standardize requirement statements while preserving their original "
            "IDs, classifications, technical values, and meaning."
        )

        if st.button("Normalize Requirements", key="normalize_pdf_requirements"):
            if gemini_client is None:
                st.error("Gemini is not configured.")
            else:
                normalization_prompt = f"""You are an engineering requirements
normalization specialist.

Normalize the requirement statements in the JSON data below.

Rules:
- Return exactly the same number of requirement objects.
- Preserve every requirement_id exactly as provided.
- Preserve the original meaning and intent.
- Preserve all numerical values, thresholds, units, conditions and constraints.
- Correct grammar, capitalization, spacing and formatting.
- Do not add technical details or assumptions.
- Do not combine or split requirements.
- Do not change categories or classification rationales.
- Return ONLY a valid JSON array.
- Each object must contain exactly:
  requirement_id, normalized_requirement

INPUT REQUIREMENTS:
{json.dumps(saved_requirements, ensure_ascii=False, indent=2)}
"""

                try:
                    with st.spinner("Normalizing engineering requirements..."):
                        response = gemini_client.models.generate_content(
                            model="gemini-3.5-flash-lite",
                            contents=normalization_prompt,
                        )

                    raw_response = (response.text or "").strip()
                    raw_response = re.sub(
                        r"^```(?:json)?\s*|\s*```$",
                        "",
                        raw_response,
                        flags=re.IGNORECASE,
                    ).strip()

                    normalized_data = json.loads(raw_response)

                    if not isinstance(normalized_data, list):
                        raise ValueError("Unexpected response format.")

                    if len(normalized_data) != len(saved_requirements):
                        raise ValueError(
                            "The number of requirements changed. "
                            "Normalization was rejected."
                        )

                    normalized_results = []
                    for original, normalized in zip(
                        saved_requirements, normalized_data
                    ):
                        if not isinstance(normalized, dict):
                            raise ValueError("Invalid normalized requirement.")

                        if normalized.get("requirement_id") != original["Requirement ID"]:
                            raise ValueError(
                                "A requirement ID was changed. "
                                "Normalization was rejected."
                            )

                        statement = str(
                            normalized.get("normalized_requirement", "")
                        ).strip()

                        if not statement:
                            raise ValueError(
                                "An empty normalized requirement was returned."
                            )

                        normalized_results.append({
                            "Requirement ID": original["Requirement ID"],
                            "Original Requirement": original["Requirement"],
                            "Normalized Requirement": statement,
                            "Category": original["Category"],
                            "Classification Rationale": original[
                                "Classification Rationale"
                            ],
                        })

                    st.session_state["normalized_pdf_requirements"] = (
                        normalized_results
                    )
                    st.session_state["normalized_pdf_source"] = uploaded_file.name

                except json.JSONDecodeError:
                    st.error("Gemini returned invalid JSON. Please try again.")
                except Exception as exc:
                    st.error(f"Requirement normalization failed: {exc}")

        normalized_source = st.session_state.get("normalized_pdf_source")
        normalized_results = st.session_state.get("normalized_pdf_requirements")

        if normalized_source == uploaded_file.name and normalized_results:
            st.success(
                f"Successfully normalized {len(normalized_results)} requirement(s)."
            )
            st.dataframe(
                pd.DataFrame(normalized_results),
                use_container_width=True,
                hide_index=True,
            )

    elif saved_source == uploaded_file.name:
        st.info("No requirements are available to normalize.")
    else:
        st.info("First identify and classify requirements using Task 11.")


# -----------------------------------------------------------------------------
# DAY 2 - TASK 13: MATCH REQUIREMENTS WITH PROJECT EVIDENCE
# -----------------------------------------------------------------------------
if uploaded_file is not None and uploaded_file.name.lower().endswith(".pdf"):
    st.divider()
    st.markdown('<div class="ts-section-heading"><span class="ts-section-mark">⌁</span>Match Requirements with Project Evidence</div>', unsafe_allow_html=True)

    normalized_source = st.session_state.get("normalized_pdf_source")
    normalized_results = st.session_state.get("normalized_pdf_requirements")

    if normalized_source == uploaded_file.name and normalized_results:
        st.caption(
            "Compare normalized requirements against existing engineering "
            "evidence, including technical values and constraints."
        )

        if st.button("Match Project Evidence", key="match_pdf_evidence"):
            if gemini_client is None:
                st.error("Gemini is not configured.")
            else:
                evidence_types = {"design", "test_case", "test_result"}

                available_records = records.copy()
                available_records["record_id"] = (
                    available_records["record_id"].astype(str).str.strip()
                )
                available_records["record_type"] = (
                    available_records["record_type"]
                    .astype(str).str.strip().str.lower()
                    .str.replace(r"[\s-]+", "_", regex=True)
                )
                available_records["content"] = (
                    available_records["content"].astype(str).str.strip()
                )
                available_records["related_ids"] = (
                    available_records["related_ids"].astype(str).str.strip()
                )

                evidence_records = available_records[
                    available_records["record_type"].isin(evidence_types)
                ]

                evidence_data = evidence_records[
                    ["record_id", "record_type", "content", "related_ids"]
                ].to_dict(orient="records")

                matching_prompt = f"""You are an engineering evidence analyst.

Compare each normalized requirement with the supplied project evidence.

For every requirement:
- Identify evidence that supports the requirement.
- Identify evidence that contradicts its technical values or constraints.
- Identify related evidence that is insufficient to confirm the requirement.
- Do not treat similar wording as proof of compliance.
- Pay close attention to numerical values, units, thresholds and conditions.
- Never invent evidence IDs.
- Do not claim that missing evidence exists.

Assessment must be exactly one of:
SUPPORTS
CONFLICTS
RELATED

Return ONLY a valid JSON array in this format:
[
  {{
    "requirement_id": "REQ-101",
    "matches": [
      {{
        "evidence_id": "DES-01",
        "assessment": "CONFLICTS",
        "rationale": "The evidence specifies 10 seconds, while the requirement specifies 5 seconds."
      }}
    ]
  }}
]

Include every requirement, even when no evidence matches.
Use an empty matches array when no relevant evidence exists.

NORMALIZED REQUIREMENTS:
{json.dumps(normalized_results, ensure_ascii=False, indent=2)}

AVAILABLE PROJECT EVIDENCE:
{json.dumps(evidence_data, ensure_ascii=False, indent=2)}
"""

                try:
                    with st.spinner(
                        "Comparing requirements with project evidence..."
                    ):
                        response = gemini_client.models.generate_content(
                            model="gemini-3.5-flash-lite",
                            contents=matching_prompt,
                        )

                    raw_response = (response.text or "").strip()
                    raw_response = re.sub(
                        r"^```(?:json)?\s*|\s*```$",
                        "",
                        raw_response,
                        flags=re.IGNORECASE,
                    ).strip()

                    ai_matches = json.loads(raw_response)

                    if not isinstance(ai_matches, list):
                        raise ValueError("Unexpected Gemini response format.")

                    valid_evidence = {
                        row["record_id"]: row
                        for row in evidence_data
                    }

                    requirement_lookup = {
                        item["Requirement ID"]: item
                        for item in normalized_results
                    }

                    validated_matches = []

                    for item in ai_matches:
                        if not isinstance(item, dict):
                            continue

                        requirement_id = str(
                            item.get("requirement_id", "")
                        ).strip()

                        if requirement_id not in requirement_lookup:
                            continue

                        matches = item.get("matches", [])
                        if not isinstance(matches, list):
                            continue

                        for match in matches:
                            if not isinstance(match, dict):
                                continue

                            evidence_id = str(
                                match.get("evidence_id", "")
                            ).strip()

                            assessment = str(
                                match.get("assessment", "")
                            ).strip().upper()

                            if evidence_id not in valid_evidence:
                                continue

                            if assessment not in {
                                "SUPPORTS", "CONFLICTS", "RELATED"
                            }:
                                continue

                            evidence = valid_evidence[evidence_id]

                            validated_matches.append({
                                "Requirement ID": requirement_id,
                                "Normalized Requirement": (
                                    requirement_lookup[requirement_id][
                                        "Normalized Requirement"
                                    ]
                                ),
                                "Evidence ID": evidence_id,
                                "Evidence Type": evidence["record_type"],
                                "Evidence Description": evidence["content"],
                                "Assessment": assessment,
                                "Matching Rationale": str(
                                    match.get("rationale", "")
                                ).strip(),
                                "Relationship": (
                                    "Directly linked"
                                    if requirement_id in [
                                        value.strip()
                                        for value in evidence["related_ids"].split(",")
                                        if value.strip()
                                    ]
                                    else "Content-based suggestion"
                                ),
                            })

                    result_rows = []

                    for requirement in normalized_results:
                        requirement_id = requirement["Requirement ID"]

                        matches = [
                            item for item in validated_matches
                            if item["Requirement ID"] == requirement_id
                        ]

                        if any(
                            item["Assessment"] == "CONFLICTS"
                            for item in matches
                        ):
                            status = "CONFLICT DETECTED"
                        elif any(
                            item["Assessment"] == "SUPPORTS"
                            for item in matches
                        ):
                            status = "SUPPORTING EVIDENCE FOUND"
                        elif any(
                            item["Assessment"] == "RELATED"
                            for item in matches
                        ):
                            status = "POTENTIAL EVIDENCE"
                        else:
                            status = "NO RELEVANT EVIDENCE"

                        if matches:
                            for match in matches:
                                result_rows.append({
                                    **match,
                                    "Matching Status": status,
                                })
                        else:
                            result_rows.append({
                                "Requirement ID": requirement_id,
                                "Normalized Requirement": requirement[
                                    "Normalized Requirement"
                                ],
                                "Evidence ID": "None",
                                "Evidence Type": "None",
                                "Evidence Description": "No relevant evidence found.",
                                "Assessment": "NONE",
                                "Matching Rationale": (
                                    "No relevant project evidence was identified."
                                ),
                                "Relationship": "None",
                                "Matching Status": status,
                            })

                    st.session_state["pdf_evidence_matches"] = result_rows
                    st.session_state["pdf_evidence_match_source"] = (
                        uploaded_file.name
                    )

                except json.JSONDecodeError:
                    st.error(
                        "Gemini returned invalid JSON. Please try matching again."
                    )
                except Exception as exc:
                    st.error(f"Evidence matching failed: {exc}")

        saved_matches = st.session_state.get("pdf_evidence_matches")
        match_source = st.session_state.get("pdf_evidence_match_source")

        if match_source == uploaded_file.name and saved_matches is not None:
            st.success(
                "Evidence matching completed. All returned evidence IDs "
                "were validated against the project dataset."
            )
            st.dataframe(
                pd.DataFrame(saved_matches),
                use_container_width=True,
                hide_index=True,
            )

    else:
        st.info("Complete Task 12 normalization before matching evidence.")

# -----------------------------------------------------------------------------
# AUTOMATIC EVIDENCE LINK VALIDATION
# -----------------------------------------------------------------------------
st.markdown('<div class="ts-section-heading"><span class="ts-section-mark">⌕</span>Evidence Link Validation</div>', unsafe_allow_html=True)
known_ids = set(records["record_id"].astype(str).str.strip())
invalid_links = []
valid_links = 0

allowed_types = {
    "requirement": ["design", "test_case", "test_result"],
    "design": ["requirement"],
    "test_case": ["requirement"],
    "test_result": ["test_case"],
}
reciprocal_pairs = {
    ("requirement", "design"),
    ("design", "requirement"),
    ("requirement", "test_case"),
    ("test_case", "requirement"),
}

for _, record in records.iterrows():
    source_id = clean_value(record["record_id"])
    source_type = clean_value(record["record_type"]).lower()
    related_value = clean_value(record["related_ids"])

    if related_value.lower() in {"", "empty", "none", "nan"}:
        continue

    linked_ids = [item.strip() for item in related_value.split(",") if item.strip()]

    for linked_id in linked_ids:
        if linked_id not in known_ids:
            invalid_links.append({
                "Source": source_id,
                "Invalid Link": linked_id,
                "Issue": "Referenced artifact does not exist",
            })
            continue

        matching_target = records.loc[
            records["record_id"].astype(str).str.strip() == linked_id
        ]
        if matching_target.empty:
            continue

        target_type = clean_value(matching_target.iloc[0]["record_type"]).lower()
        if target_type not in allowed_types.get(source_type, []):
            invalid_links.append({
                "Source": source_id,
                "Invalid Link": linked_id,
                "Issue": "Incorrect artifact relationship",
            })
            continue

        if (source_type, target_type) in reciprocal_pairs:
            target_related_value = clean_value(matching_target.iloc[0]["related_ids"])
            target_linked_ids = [
                item.strip() for item in target_related_value.split(",") if item.strip()
            ]
            if source_id not in target_linked_ids:
                invalid_links.append({
                    "Source": source_id,
                    "Invalid Link": linked_id,
                    "Issue": "Missing reverse relationship",
                })
            else:
                valid_links += 1
        else:
            valid_links += 1

col1, col2 = st.columns(2)
col1.metric("Valid Evidence Links", valid_links)
col2.metric("Invalid Evidence Links", len(invalid_links))

if invalid_links:
    st.error("Invalid evidence links detected!")
    st.table(pd.DataFrame(invalid_links).reset_index(drop=True))
else:
    st.success("No invalid evidence links detected!")


# -----------------------------------------------------------------------------
# PROJECT DASHBOARD AND TRACEABILITY
# -----------------------------------------------------------------------------
total = len(records)
requirements = int(
    (records["record_type"].astype(str).str.lower() == "requirement").sum()
)
complete = int((report["Status"].astype(str).str.upper() == "COMPLETE").sum())
gaps = len(report) - complete
flagged = report[report["Status"].astype(str).str.upper() == "GAP DETECTED"]

st.markdown("""
<div style="display:flex; justify-content:space-between; align-items:flex-end; gap:24px; margin: 10px 0 26px 0;">
  <div>
    <div class="ts-eyebrow">TECHSPHERE AI&nbsp;&nbsp; / &nbsp;&nbsp;PROJECT OVERVIEW</div>
    <h1 class="ts-hero-title">Engineering <span>Intelligence.</span></h1>
    <p class="ts-hero-subtitle">Requirements, evidence and testing — connected in one engineering workspace.</p>
  </div>
  <div style="border:1px solid rgba(184,91,121,.35); background:rgba(38,23,31,.72); border-radius:11px; padding:11px 15px; color:#E9DDE2; font-size:13px; white-space:nowrap;">
    <span style="color:#D47A96;">●</span>&nbsp; Traceability workspace
  </div>
</div>
""", unsafe_allow_html=True)

# KPI cards — original calculations and values are intentionally unchanged.
c1, c2, c3, c4 = st.columns(4, gap="medium")
with c1:
    st.metric("Total Records", total)
with c2:
    st.metric("Requirements", requirements)
with c3:
    st.metric("Complete", complete)
with c4:
    st.metric("Requirements with Gaps", gaps)

st.markdown("""
<div style="margin: 28px 0 13px 0;">
  <div class="ts-section-title">Traceability Overview</div>
  <p class="ts-section-subtitle">Requirement completion versus identified traceability gaps.</p>
</div>
""", unsafe_allow_html=True)

chart_data = pd.DataFrame({
    "Status": ["Complete", "Gap Detected"],
    "Count": [complete, gaps],
})

fig = px.pie(
    chart_data,
    names="Status",
    values="Count",
    hole=0.68,
    color="Status",
    color_discrete_map={
        "Complete": "#B85B79",
        "Gap Detected": "#6F2D43",
    },
)
fig.update_layout(
    title=None,
    paper_bgcolor="rgba(0,0,0,0)",
    plot_bgcolor="rgba(0,0,0,0)",
    font=dict(color="#EDE3E8", size=13, family="Arial"),
    legend=dict(
        orientation="h",
        yanchor="bottom",
        y=-0.12,
        xanchor="center",
        x=0.5,
        font=dict(color="#CBBCC3", size=12),
    ),
    margin=dict(t=12, b=48, l=20, r=20),
)
fig.update_traces(
    textposition="inside",
    textinfo="percent+label",
    textfont=dict(color="#FFF7FA", size=12),
    marker=dict(line=dict(color="#170F13", width=3)),
    hovertemplate="%{label}: %{value}<extra></extra>",
)
st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})

# -----------------------------------------------------------------------------
# DAY 3 - TASK 18: DETAILED TRACEABILITY COVERAGE ANALYSIS
# -----------------------------------------------------------------------------
st.divider()
st.markdown('<div class="ts-section-heading"><span class="ts-section-mark">▥</span>Detailed Traceability Coverage</div>', unsafe_allow_html=True)
st.caption(
    "Coverage is calculated from linked evidence shown in the traceability "
    "matrix. It indicates artifact presence, not successful requirement verification."
)

coverage_columns = {
    "Design": "Design",
    "Test Cases": "Test Cases",
    "Test Results": "Test Results",
    "Execution Results": "Execution Results",
}

missing_evidence_values = {
    "", "missing", "none", "nan", "not available", "not applicable",
    "no executions recorded", "not executed", "null"
}

def has_linked_coverage(value):
    """Return True only when the matrix field contains a non-missing value."""
    text = clean_value(value)
    return text.lower() not in missing_evidence_values

coverage_rows = []
total_coverage_requirements = len(report)

for evidence_label, report_column in coverage_columns.items():
    if report_column in report.columns:
        covered_count = int(report[report_column].apply(has_linked_coverage).sum())
    else:
        covered_count = 0

    uncovered_count = total_coverage_requirements - covered_count
    percentage = (
        (covered_count / total_coverage_requirements) * 100
        if total_coverage_requirements else 0.0
    )
    coverage_rows.append({
        "Evidence Type": evidence_label,
        "Covered Requirements": covered_count,
        "Requirements Without Evidence": uncovered_count,
        "Coverage (%)": round(percentage, 1),
    })

coverage_df = pd.DataFrame(coverage_rows)

if total_coverage_requirements == 0:
    st.info("No requirements are available for traceability coverage analysis.")
else:
    st.dataframe(coverage_df, use_container_width=True, hide_index=True)
    wine_chart_palette = ["#A85B77", "#C77F98", "#815064", "#D6A0B2"]
    coverage_chart = px.bar(
        coverage_df,
        x="Evidence Type",
        y="Coverage (%)",
        range_y=[0, 100],
        text="Coverage (%)",
        title="Requirement Evidence Coverage by Artifact Type",
        color="Evidence Type",
        color_discrete_sequence=wine_chart_palette,
    )
    coverage_chart.update_traces(
        texttemplate="%{text:.1f}%",
        textposition="outside",
        marker_line_color="rgba(235, 195, 210, .42)",
        marker_line_width=1,
        hovertemplate="%{x}: %{y:.1f}%<extra></extra>",
    )
    coverage_chart.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color="#EADFE4", family="Arial", size=12),
        title_font=dict(color="#F2E8ED", size=16),
        xaxis=dict(
            title_font=dict(color="#D8C5CE"),
            tickfont=dict(color="#E4D7DD"),
            gridcolor="rgba(220,190,203,.10)",
            linecolor="rgba(196,117,145,.28)",
        ),
        yaxis=dict(
            title_font=dict(color="#D8C5CE"),
            tickfont=dict(color="#D8C5CE"),
            gridcolor="rgba(220,190,203,.14)",
            zerolinecolor="rgba(220,190,203,.18)",
        ),
        legend=dict(font=dict(color="#E4D7DD")),
        margin=dict(t=55, b=55, l=45, r=25),
    )
    st.plotly_chart(coverage_chart, use_container_width=True)

st.markdown('<div class="ts-section-heading"><span class="ts-section-mark">▦</span>Requirement Traceability Matrix</div>', unsafe_allow_html=True)
st.dataframe(report, use_container_width=True, hide_index=True)

# -----------------------------------------------------------------------------
# DAY 3 - TASK 17: BASIC REQUIREMENT QUALITY ANALYSIS
# -----------------------------------------------------------------------------
st.divider()
st.markdown('<div class="ts-section-heading"><span class="ts-section-mark">▤</span>Requirement Quality Analysis</div>', unsafe_allow_html=True)
st.caption(
    "Rule-based preliminary checks for clarity, completeness, measurability "
    "and ambiguity. This analysis does not modify requirement text or "
    "traceability status."
)

AMBIGUOUS_REQUIREMENT_TERMS = [
    "fast", "quick", "easy", "user-friendly", "sufficient",
    "adequate", "appropriate", "efficient", "robust",
    "as soon as possible", "minimal", "maximum", "reliable",
]

REQUIREMENT_ACTION_WORDS = [
    "must", "shall", "should", "will", "provide", "allow", "support",
    "display", "send", "store", "record", "log", "detect", "measure",
    "maintain", "generate", "process", "receive", " transmit",
]


def analyze_requirement_quality(description):
    """Return preliminary quality indicators without changing source data."""
    text = clean_value(description)
    lower_text = text.lower()
    issues = []

    if not text:
        return {
            "Clarity": "Needs Review",
            "Completeness": "Needs Review",
            "Measurability": "Needs Review",
            "Ambiguity": "Needs Review",
            "Quality Issues": "Requirement description is empty.",
        }

    has_action = any(
        re.search(r"\b" + re.escape(word.strip()) + r"\b", lower_text)
        for word in REQUIREMENT_ACTION_WORDS
    )
    clarity = "Good" if len(text.split()) >= 5 and has_action else "Needs Review"
    if clarity == "Needs Review":
        issues.append("Check that the statement is understandable and identifies a clear action.")

    has_subject = bool(re.search(
        r"\b(system|device|user|application|sensor|software|service|"
        r"controller|module|component|platform|the)\b",
        lower_text,
    ))
    completeness = "Good" if has_subject and has_action else "Needs Review"
    if completeness == "Needs Review":
        issues.append("Check that the responsible subject and expected behaviour are specified.")

    measurable_pattern = (
        r"\b\d+(?:\.\d+)?\s*(?:seconds?|secs?|s|minutes?|mins?|hours?|hrs?|"
        r"milliseconds?|ms|degrees?|°c|°f|%|meters?|metres?|mm|cm|kg|grams?|gb|mb)\b"
        r"|\b(pass|fail|equal|greater|less|at least|at most|within|between|"
        r"exactly|every|per)\b"
    )
    measurability = "Good" if re.search(measurable_pattern, lower_text) else "Needs Review"
    if measurability == "Needs Review":
        issues.append("Check for an objectively measurable value, limit, condition or outcome.")

    found_ambiguous = [
        term for term in AMBIGUOUS_REQUIREMENT_TERMS
        if re.search(r"(?<!\w)" + re.escape(term) + r"(?!\w)", lower_text)
    ]
    ambiguity = "Review" if found_ambiguous else "No obvious ambiguity detected"
    if found_ambiguous:
        issues.append("Potentially ambiguous wording: " + ", ".join(found_ambiguous) + ".")

    return {
        "Clarity": clarity,
        "Completeness": completeness,
        "Measurability": measurability,
        "Ambiguity": ambiguity,
        "Quality Issues": " ".join(issues) if issues else "No obvious issues detected by these checks.",
    }


if report.empty:
    st.info("No requirements are available for quality analysis.")
else:
    quality_base = report[["Requirement", "Description"]].copy()
    quality_results = quality_base["Description"].apply(analyze_requirement_quality)
    quality_results_df = pd.DataFrame(quality_results.tolist())
    quality_report = pd.concat(
        [quality_base.reset_index(drop=True), quality_results_df.reset_index(drop=True)],
        axis=1,
    )

    st.dataframe(quality_report, use_container_width=True, hide_index=True)

    flagged_quality = (
        (quality_report["Clarity"] == "Needs Review")
        | (quality_report["Completeness"] == "Needs Review")
        | (quality_report["Measurability"] == "Needs Review")
        | (quality_report["Ambiguity"] == "Review")
    )
    quality_count = int(flagged_quality.sum())
    q1, q2 = st.columns(2)
    q1.metric("Requirements analyzed", len(quality_report))
    q2.metric("Flagged for quality review", quality_count)
    st.caption(
        "A flag indicates that a rule-based check needs human review; it is not "
        "a definitive judgment that the requirement is defective."
    )


# -----------------------------------------------------------------------------
# DAY 3 - TASK 19: BASIC REQUIREMENT RISK ANALYSIS
# -----------------------------------------------------------------------------
st.divider()
st.markdown('<div class="ts-section-heading"><span class="ts-section-mark">△</span>Basic Requirement Risk Analysis</div>', unsafe_allow_html=True)
st.caption(
    "Rule-based preliminary risk indicators derived from linked evidence, "
    "latest recorded test executions and requirement quality checks. "
    "Risk levels support review; they are not a formal safety assessment."
)


def split_record_ids(value):
    """Convert a comma-separated evidence field into clean record IDs."""
    text = clean_value(value)
    if text.lower() in {"", "missing", "none", "nan", "not available"}:
        return []
    return [item.strip() for item in text.split(",") if item.strip()]


def assess_requirement_risk(row, quality_lookup):
    """Assign a conservative risk level using the current project evidence."""
    requirement_id = clean_value(row.get("Requirement", ""))
    risk_factors = []
    high_risk = False
    medium_risk = False

    design_ids = split_record_ids(row.get("Design", ""))
    test_case_ids = split_record_ids(row.get("Test Cases", ""))
    test_result_ids = split_record_ids(row.get("Test Results", ""))

    if not design_ids:
        risk_factors.append("Missing linked design")
        high_risk = True

    if not test_case_ids:
        risk_factors.append("Missing linked test case")
        high_risk = True

    if not test_result_ids:
        risk_factors.append("Missing formal test result")
        medium_risk = True

    latest_execution_statuses = []
    for test_case_id in test_case_ids:
        try:
            recorded_executions = get_test_executions(test_case_id)
        except Exception:
            recorded_executions = []

        if not recorded_executions:
            risk_factors.append(f"No execution recorded for {test_case_id}")
            medium_risk = True
            continue

        # get_test_executions returns newest first; use only the latest outcome.
        latest_status = clean_value(recorded_executions[0][2]).upper()
        latest_execution_statuses.append(latest_status)

        if latest_status == "FAIL":
            risk_factors.append(f"Latest execution failed for {test_case_id}")
            high_risk = True
        elif latest_status != "PASS":
            risk_factors.append(
                f"Unrecognized latest execution status for {test_case_id}"
            )
            medium_risk = True

    quality = quality_lookup.get(requirement_id, {})
    quality_flags = []
    for field, expected in [
        ("Clarity", "Needs Review"),
        ("Completeness", "Needs Review"),
        ("Measurability", "Needs Review"),
        ("Ambiguity", "Review"),
    ]:
        if clean_value(quality.get(field, "")) == expected:
            quality_flags.append(field)

    if quality_flags:
        risk_factors.append(
            "Requirement quality needs review: " + ", ".join(quality_flags)
        )
        medium_risk = True

    if high_risk:
        risk_level = "High"
    elif medium_risk:
        risk_level = "Medium"
    else:
        risk_level = "Low"

    return {
        "Requirement": requirement_id,
        "Description": clean_value(row.get("Description", "")),
        "Risk Level": risk_level,
        "Risk Factors": "; ".join(risk_factors) if risk_factors else "No listed risk indicators",
        "Latest Execution Status": (
            ", ".join(latest_execution_statuses)
            if latest_execution_statuses else "No execution recorded"
        ),
    }


if report.empty:
    st.info("No requirements are available for risk analysis.")
else:
    quality_lookup = {}
    if "quality_report" in locals() and not quality_report.empty:
        quality_lookup = {
            clean_value(item["Requirement"]): item
            for _, item in quality_report.iterrows()
        }

    risk_rows = [
        assess_requirement_risk(row, quality_lookup)
        for _, row in report.iterrows()
    ]
    risk_report = pd.DataFrame(risk_rows)

    high_risk_count = int((risk_report["Risk Level"] == "High").sum())
    medium_risk_count = int((risk_report["Risk Level"] == "Medium").sum())
    low_risk_count = int((risk_report["Risk Level"] == "Low").sum())

    risk_col1, risk_col2, risk_col3 = st.columns(3)
    risk_col1.metric("High Risk", high_risk_count)
    risk_col2.metric("Medium Risk", medium_risk_count)
    risk_col3.metric("Low Risk", low_risk_count)

    st.dataframe(risk_report, use_container_width=True, hide_index=True)
    st.caption(
        "Rules: missing design, missing test case or a latest FAIL execution "
        "results in High risk. Missing formal test result, no recorded execution, "
        "or requirement quality flags result in at least Medium risk. "
        "The highest applicable level is displayed. A PASS execution does not "
        "by itself prove that the requirement is verified."
    )

st.markdown('<div class="ts-section-heading"><span class="ts-section-mark">!</span>Missing Evidence</div>', unsafe_allow_html=True)
if flagged.empty:
    st.success("No traceability gaps detected.")
else:
    for _, row in flagged.iterrows():
        with st.expander(f"{row['Requirement']} - GAP DETECTED"):
            st.write("Description:", row["Description"])
            st.write("Issues:", row["Issues"])
            st.write("Design:", row["Design"])
            st.write("Test Cases:", row["Test Cases"])
            st.write("Test Results:", row["Test Results"])



# -----------------------------------------------------------------------------
# TEST EXECUTION RECORDING
# -----------------------------------------------------------------------------
st.divider()
st.markdown('<div class="ts-section-heading"><span class="ts-section-mark">◉</span>Test Execution Recording</div>', unsafe_allow_html=True)

test_cases = records[
    records["record_type"]
    .astype(str)
    .str.strip()
    .str.lower()
    .str.replace(r"[\s-]+", "_", regex=True)
    == "test_case"
]

test_case_ids = (
    test_cases["record_id"]
    .astype(str)
    .str.strip()
    .drop_duplicates()
    .tolist()
)

if not test_case_ids:
    st.warning("No test cases are available in the current dataset.")
else:
    with st.form("test_execution_form"):
        selected_test_case = st.selectbox(
            "Test Case ID",
            options=test_case_ids
        )

        execution_status = st.selectbox(
            "Execution Status",
            options=["PASS", "FAIL"]
        )

        actual_result = st.text_area(
            "Actual Result",
            placeholder="Describe the actual test execution result..."
        )

        submitted = st.form_submit_button("Save Test Execution")

        if submitted:
            try:
                execution_id = save_test_execution(
                    selected_test_case,
                    execution_status,
                    actual_result
                )
                st.success(
                    f"Execution #{execution_id} recorded successfully!"
                )
                st.rerun()
            except ValueError as exc:
                st.error(str(exc))
            except Exception as exc:
                st.error(f"Could not save execution: {exc}")

st.markdown('<div class="ts-section-heading"><span class="ts-section-mark">▦</span>Recorded Test Executions</div>', unsafe_allow_html=True)

try:
    executions = get_test_executions()

    if executions:
        execution_df = pd.DataFrame(
            executions,
            columns=[
                "Execution ID",
                "Test Case ID",
                "Status",
                "Actual Result",
                "Executed At",
            ],
        )
        st.dataframe(
            execution_df,
            use_container_width=True,
            hide_index=True
        )
    else:
        st.info("No test executions have been recorded yet.")
except Exception as exc:
    st.error(f"Could not retrieve test executions: {exc}")
# -----------------------------------------------------------------------------
# ASK TECHSPHERE AI
# -----------------------------------------------------------------------------
st.markdown('<div class="ts-section-heading"><span class="ts-section-mark">✳</span>Ask TechSphere AI</div>', unsafe_allow_html=True)
question = st.text_input(
    "Ask about your engineering project",
    placeholder="Which requirements have missing test results?"
)

if st.button("Analyze Question", key="analyze_question"):
    if not question.strip():
        st.warning("Please enter a question.")
    else:
        q = question.lower()
        req_match = re.search(r"\bREQ-\d+\b", question, re.IGNORECASE)
        target_req = req_match.group(0).upper() if req_match else None

        # Start from the full traceability matrix, then apply the requested filter.
        result = report.copy()
        normalized_question = re.sub(r"[^a-z0-9\s-]", " ", q)
        normalized_question = re.sub(r"\s+", " ", normalized_question).strip()

        if "missing test result" in normalized_question or "missing test results" in normalized_question:
            result = result[result["Test Results"].astype(str).str.strip().str.lower().isin(["missing", "none", "not available", ""]) ]
            question_scope = "missing test results"
        elif "missing test case" in normalized_question or "missing test cases" in normalized_question:
            result = result[result["Test Cases"].astype(str).str.strip().str.lower().isin(["missing", "none", "not available", ""]) ]
            question_scope = "missing test cases"
        elif "missing design" in normalized_question or "missing designs" in normalized_question:
            result = result[result["Design"].astype(str).str.strip().str.lower().isin(["missing", "none", "not available", ""]) ]
            question_scope = "missing designs"
        elif any(term in normalized_question for term in ["missing evidence", "incomplete", "gaps", "gap detected"]):
            result = result[result["Status"].astype(str).str.upper().str.contains("GAP", na=False)]
            question_scope = "all traceability gaps"
        elif any(term in normalized_question for term in ["verified", "complete", "completed"]):
            result = result[result["Status"].astype(str).str.upper() == "COMPLETE"]
            question_scope = "complete requirements"
        else:
            question_scope = "all requirements"

        if target_req:
            result = result[
                result["Requirement"].astype(str).str.strip().str.upper() == target_req
            ]

        # The traceability matrix is authoritative for factual status. Build the
        # answer in Python so an LLM cannot accidentally reuse an older REQ answer.
        st.markdown('<div class="ts-section-heading"><span class="ts-section-mark">▥</span>Analysis Results</div>', unsafe_allow_html=True)
        if result.empty:
            st.info(
                f"No requirements matched {target_req if target_req else 'the requested filter'}. "
                "Check the requirement ID and uploaded/Supabase dataset."
            )
            deterministic_answer = "No matching requirement rows were found in the current traceability matrix."
        else:
            st.table(result.reset_index(drop=True))
            answer_lines = []
            for _, row in result.iterrows():
                req_id = clean_value(row["Requirement"])
                missing_items = []
                for column, label in [
                    ("Design", "Design"),
                    ("Test Cases", "Test case"),
                    ("Test Results", "Test result"),
                ]:
                    value = clean_value(row[column])
                    if value.lower() in {"missing", "none", "not available", ""}:
                        missing_items.append(label)
                if missing_items:
                    answer_lines.append(
                        f"**{req_id}:** Missing {', '.join(missing_items)}. "
                        f"Current status: {clean_value(row['Status'])}."
                    )
                else:
                    answer_lines.append(
                        f"**{req_id}:** Design, test case and test result are linked. "
                        f"Current status: {clean_value(row['Status'])}."
                    )
            deterministic_answer = "\n\n".join(answer_lines)

        st.markdown('<div class="ts-section-heading"><span class="ts-section-mark">✓</span>Evidence-based Answer</div>', unsafe_allow_html=True)
        st.markdown(deterministic_answer)

        st.markdown('<div class="ts-section-heading"><span class="ts-section-mark">▥</span>Retrieved Project Evidence</div>', unsafe_allow_html=True)
        try:
            artifact_ids = set()
            for _, target in result.iterrows():
                for column in ["Requirement", "Design", "Test Cases", "Test Results"]:
                    value = clean_value(target[column])
                    if value and value.lower() not in {"missing", "none", "not available"}:
                        artifact_ids.add(value)

            evidence_by_id = {}
            for artifact_id in sorted(artifact_ids):
                for item in retrieve_evidence(artifact_id):
                    evidence_by_id[item["record_id"]] = item
            evidence = list(evidence_by_id.values())

            # Deterministic engineering execution verification.
            verification_findings = []

            for _, target in result.iterrows():
                req_id = clean_value(target["Requirement"])
                requirement_record = evidence_by_id.get(req_id)

                if not requirement_record:
                    continue

                requirement_text = requirement_record["content"]
                test_case_ids = [
                    item.strip()
                    for item in clean_value(target["Test Cases"]).split(",")
                    if item.strip()
                ]

                if not test_case_ids:
                    verification_findings.append({
                        "Requirement": req_id,
                        "Verification": "NOT VERIFIED",
                        "Reason": "No linked test case is available."
                    })
                    continue

                for test_case_id in test_case_ids:
                    test_record = evidence_by_id.get(test_case_id)

                    if not test_record:
                        verification_findings.append({
                            "Requirement": req_id,
                            "Test Case": test_case_id,
                            "Verification": "NOT VERIFIED",
                            "Reason": "Test case evidence could not be retrieved."
                        })
                        continue

                    executions = get_test_executions(test_case_id)

                    if not executions:
                        verification_findings.append({
                            "Requirement": req_id,
                            "Test Case": test_case_id,
                            "Verification": "NOT VERIFIED",
                            "Reason": "No execution has been recorded."
                        })
                        continue

                    latest_execution = executions[0]

                    verification, reason = assess_execution_coverage(
                        requirement_text,
                        test_record["content"],
                        latest_execution[3],
                        latest_execution[2]
                    )

                    verification_findings.append({
                        "Requirement": req_id,
                        "Test Case": test_case_id,
                        "Verification": verification,
                        "Reason": reason
                    })

            st.markdown('<div class="ts-section-heading"><span class="ts-section-mark">⌕</span>Deterministic Execution Verification</div>', unsafe_allow_html=True)

            if verification_findings:
                verification_df = pd.DataFrame(verification_findings)
                st.dataframe(
                    verification_df,
                    use_container_width=True,
                    hide_index=True
                )
            else:
                st.info("No execution verification findings are available.")


            if evidence:
                st.success(f"Retrieved {len(evidence)} evidence records.")
                for item in evidence:
                    with st.expander(f"{item['record_id']} - {item['record_type']}"):
                        st.write(item["content"])
                        st.caption(f"Related IDs: {item['related_ids']}")
            else:
                st.warning("No matching evidence records were found for these report rows.")

            # Task 15: Evidence-grounded project question answering.
            st.markdown('<div class="ts-section-heading"><span class="ts-section-mark">◈</span>Gemini Evidence-Grounded Answer</div>', unsafe_allow_html=True)
            if gemini_client is None:
                st.info(
                    "Gemini is not configured. "
                    "The deterministic evidence-based answer is still available."
                )
            else:
                answer_prompt = f"""You are TechSphere AI, an engineering lifecycle management assistant.

Answer the user's engineering question directly using only the supplied project information.

USER QUESTION:
{question}

QUESTION CATEGORY:
{question_scope}

AUTHORITATIVE TRACEABILITY RESULTS:
{result.to_string(index=False) if not result.empty else 'No matching rows.'}

RETRIEVED PROJECT EVIDENCE:
{chr(10).join(
    f"{item['record_id']} ({item['record_type']}): {item['content']}"
    for item in evidence
) if evidence else 'No linked evidence records retrieved.'}

DETERMINISTIC EXECUTION VERIFICATION:
{pd.DataFrame(verification_findings).to_string(index=False) if verification_findings else 'No deterministic execution findings available.'}

STRICT ANALYSIS RULES:
1. Treat the supplied traceability results as the source of truth for linked and missing artifact status.
2. Recommend actions only for artifact types genuinely marked missing or incomplete in the supplied results.
3. Do not recommend creating an artifact that is already linked in the traceability results.
4. Use retrieved evidence only to explain or contextualize recommendations; never override the traceability results.
5. Do not claim that an artifact proves compliance unless its content explicitly demonstrates the required behavior, value, condition, or test outcome.
6. Pay attention to engineering constraints, thresholds, units, conditions, and test outcomes.
7. Never invent requirement IDs, evidence IDs, technical values, test outcomes, documents, or project facts.
8. If the supplied data is insufficient to recommend a specific technical action, state what information is missing instead of guessing.
9. Keep recommendations relevant to the user's question and the supplied results only.
10. Do not repeat factual traceability statuses or reproduce the traceability table.
11. If no corrective action is justified by the supplied results, clearly state that no additional action can be recommended.
12. Never describe a test result as PASS, successful, or compliant unless the supplied traceability results or retrieved evidence explicitly states that outcome. A COMPLETE status or the presence of a linked test-result record alone does not prove that the test passed.
13. When a requirement is COMPLETE and no corrective action is needed, state that no corrective action is required. Do not add unnecessary verification or monitoring actions unless the supplied data identifies a specific reason.
14. Before treating a PASS execution as evidence that a requirement is satisfied, compare the test case and actual execution result with the exact behavior, values, conditions, and constraints stated in the requirement. A PASS only confirms that the recorded test case passed; it does not automatically prove that the requirement was tested. If the test case or execution description checks a different behavior, or does not explicitly cover the requirement, state that the PASS result does not demonstrate compliance and identify the specific evidence gap. Do not infer coverage from a shared topic or component name.
15. Always distinguish traceability status from engineering verification status. COMPLETE means the required artifacts are linked according to the traceability results; it does not by itself mean the requirement has been successfully verified or is compliant. If Execution Results says 'No executions recorded', explicitly state that no execution evidence is available and successful verification cannot be confirmed. Do not describe the requirement as 'fully complete', 'verified', 'validated', 'satisfied', or 'compliant' unless the supplied test case and recorded execution result explicitly demonstrate the exact required behavior and constraints. Preserve the authoritative COMPLETE traceability status; do not change it.

RESPONSE FORMAT:
### Answer
Provide a direct, concise answer to the user's question.

### Supporting Project Evidence
List relevant record IDs, record types, and what their contents establish.

### Evidence Limitations
State missing information, conflicts, or verification limitations relevant to the answer. If none apply, say so.
"""
                response = gemini_client.models.generate_content(
                    model="gemini-3.5-flash-lite",
                    contents=answer_prompt,
                )
                answer = response.text or "No evidence-grounded answer was returned."
                st.markdown(answer, unsafe_allow_html=False)
                st.session_state["gemini_analysis"] = answer
                st.session_state["gemini_question"] = question

                # Task 16: Generate actionable recommendations separately from Q&A.
                st.markdown('<div class="ts-section-heading"><span class="ts-section-mark">↗</span>Gemini Actionable Recommendations</div>', unsafe_allow_html=True)
                recommendation_prompt = f"""You are TechSphere AI, an engineering lifecycle management assistant.

Generate concise, practical engineering actions using only the supplied project data.

USER QUESTION:
{question}

AUTHORITATIVE TRACEABILITY RESULTS:
{result.to_string(index=False) if not result.empty else 'No matching rows.'}

RETRIEVED PROJECT EVIDENCE:
{chr(10).join(
    f"{item['record_id']} ({item['record_type']}): {item['content']}"
    for item in evidence
) if evidence else 'No linked evidence records retrieved.'}

DETERMINISTIC EXECUTION VERIFICATION:
{pd.DataFrame(verification_findings).to_string(index=False) if verification_findings else 'No deterministic execution findings available.'}

RECOMMENDATION RULES:
1. Recommend an action only when a specific traceability gap, evidence conflict, or deterministic NOT VERIFIED finding justifies it.
2. Base every action on the supplied records. Identify the exact requirement and evidence IDs when available.
3. Do not recommend creating an artifact that is already linked in the traceability results.
4. If an existing linked test case or its recorded execution does not explicitly demonstrate the exact requirement behavior, recommend executing that existing test case with an actual result covering the required behavior, values, conditions, and constraints. This rule applies even when the traceability status is COMPLETE. Generate a separate recommendation for every such requirement and never skip it merely because a test result has PASS status.
5. Do not treat a PASS status, COMPLETE traceability status, or shared topic as proof of requirement verification.
6. Preserve authoritative traceability statuses. Never change COMPLETE or GAP DETECTED.
7. Never invent IDs, measurements, thresholds, outcomes, technical procedures, or project facts.
8. Do not recommend generic monitoring, documentation, redesign, or extra testing unless the supplied evidence identifies a specific reason.
9. If evidence is insufficient to specify a technical correction, state exactly what information is missing rather than guessing.
10. If no corrective or verification action is justified by the supplied evidence, explicitly state: 'No additional action is justified by the available project evidence.'
11. Keep recommendations limited to the current project data and do not answer a different question.

RESPONSE FORMAT:
### Recommended Actions
For each justified action, provide:
- **Action:** The specific engineering step.
- **Reason:** The exact gap or conflict that makes it necessary.
- **Expected Evidence:** The project record or result needed to demonstrate completion.
- **Verification:** How to check that the new evidence addresses the requirement.

If no action is justified, state that clearly. Do not fabricate actions to fill the response.
"""
                try:
                    recommendation_response = gemini_client.models.generate_content(
                        model="gemini-3.5-flash-lite",
                        contents=recommendation_prompt,
                    )
                    recommendations = (
                        recommendation_response.text
                        or "No actionable recommendations were returned."
                    )
                    st.markdown(recommendations, unsafe_allow_html=False)
                    st.session_state["gemini_recommendations"] = recommendations
                except Exception as recommendation_exc:
                    st.warning(
                        "Actionable recommendation generation failed: "
                        f"{recommendation_exc}"
                    )

        except Exception as exc:
            st.error(f"Evidence retrieval or Gemini question answering failed: {exc}")


# -----------------------------------------------------------------------------
# CSV AND PDF REPORT DOWNLOADS
# -----------------------------------------------------------------------------
st.divider()
st.markdown('<div class="ts-section-heading"><span class="ts-section-mark">↓</span>Download Project Analysis</div>', unsafe_allow_html=True)
csv_report = report.to_csv(index=False).encode("utf-8")
st.download_button(
    label="Download Traceability Report",
    data=csv_report,
    file_name="TechSphere_Traceability_Report.csv",
    mime="text/csv",
)

# Export the supporting engineering analyses when they are available.
if "coverage_df" in locals() and not coverage_df.empty:
    st.download_button(
        label="Download Coverage Report",
        data=coverage_df.to_csv(index=False).encode("utf-8"),
        file_name="TechSphere_Coverage_Report.csv",
        mime="text/csv",
    )

if "quality_report" in locals() and not quality_report.empty:
    st.download_button(
        label="Download Requirement Quality Report",
        data=quality_report.to_csv(index=False).encode("utf-8"),
        file_name="TechSphere_Requirement_Quality_Report.csv",
        mime="text/csv",
    )

if "risk_report" in locals() and not risk_report.empty:
    st.download_button(
        label="Download Requirement Risk Report",
        data=risk_report.to_csv(index=False).encode("utf-8"),
        file_name="TechSphere_Requirement_Risk_Report.csv",
        mime="text/csv",
    )


def generate_pdf_report() -> bytes:
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=landscape(A4),
        rightMargin=30,
        leftMargin=30,
        topMargin=30,
        bottomMargin=30,
    )
    styles = getSampleStyleSheet()
    elements = [
        Paragraph("TechSphere AI", styles["Title"]),
        Paragraph("Engineering Project Analysis Report", styles["Heading2"]),
        Spacer(1, 15),
        Paragraph(
            f"Total Records: {total} | Requirements: {requirements} | "
            f"Complete: {complete} | Gaps: {gaps}",
            styles["Normal"],
        ),
        Spacer(1, 15),
        Paragraph("Requirement Traceability Matrix", styles["Heading2"]),
    ]

    columns = [
        "Requirement", "Description", "Design", "Test Cases",
        "Test Results", "Execution Results", "Status", "Issues",
    ]
    header_style = ParagraphStyle(
        "TableHeader", parent=styles["Normal"], textColor=colors.white,
        fontSize=7, leading=9,
    )
    cell_style = ParagraphStyle(
        "TableCell", parent=styles["Normal"], fontSize=7, leading=9,
        wordWrap="CJK",
    )
    table_data = [[Paragraph(escape(str(col)), header_style) for col in columns]]
    for _, row in report.iterrows():
        table_data.append([
            Paragraph(escape(clean_value(row[col])), cell_style)
            for col in columns
        ])

    table = Table(
        table_data, repeatRows=1,
        colWidths=[55, 125, 60, 65, 65, 150, 60, 100],
    )
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#6F2D43")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
        ("FONTSIZE", (0, 0), (-1, -1), 7),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1),
         [colors.HexColor("#F2E7EC"), colors.HexColor("#E8D8E0")]),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
    ]))
    elements.extend([table, Spacer(1, 15)])

    # Requirement evidence coverage summary.
    elements.append(Paragraph("Requirement Evidence Coverage", styles["Heading2"]))
    if "coverage_df" in globals() and not coverage_df.empty:
        coverage_data = [[
            Paragraph(escape(str(col)), header_style)
            for col in coverage_df.columns
        ]]
        for _, coverage_row in coverage_df.iterrows():
            coverage_data.append([
                Paragraph(escape(clean_value(coverage_row[col])), cell_style)
                for col in coverage_df.columns
            ])
        coverage_table = Table(coverage_data, repeatRows=1)
        coverage_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#6F2D43")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
            ("FONTSIZE", (0, 0), (-1, -1), 7),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ]))
        elements.extend([coverage_table, Spacer(1, 15)])
        elements.append(Paragraph(
            "Coverage measures linked evidence presence, not successful verification.",
            styles["Normal"],
        ))
    else:
        elements.append(Paragraph(
            "No requirement coverage data is available.",
            styles["Normal"],
        ))

    # Requirement quality analysis summary.
    elements.append(Paragraph("Requirement Quality Analysis", styles["Heading2"]))
    if "quality_report" in globals() and not quality_report.empty:
        quality_columns = [
            "Requirement", "Clarity", "Completeness",
            "Measurability", "Ambiguity", "Quality Issues",
        ]
        quality_data = [[
            Paragraph(escape(col), header_style) for col in quality_columns
        ]]
        for _, quality_row in quality_report.iterrows():
            quality_data.append([
                Paragraph(escape(clean_value(quality_row.get(col, ""))), cell_style)
                for col in quality_columns
            ])
        quality_table = Table(quality_data, repeatRows=1)
        quality_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#6F2D43")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
            ("FONTSIZE", (0, 0), (-1, -1), 7),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ]))
        elements.extend([quality_table, Spacer(1, 15)])
        elements.append(Paragraph(
            "Rule-based quality flags indicate items for human review; they are not definitive judgments.",
            styles["Normal"],
        ))
    else:
        elements.append(Paragraph(
            "No requirement quality data is available.",
            styles["Normal"],
        ))

    # Requirement risk analysis summary.
    elements.append(Paragraph("Basic Requirement Risk Analysis", styles["Heading2"]))
    if "risk_report" in globals() and not risk_report.empty:
        risk_columns = [
            "Requirement", "Risk Level", "Risk Factors",
            "Latest Execution Status",
        ]
        risk_data = [[
            Paragraph(escape(col), header_style) for col in risk_columns
        ]]
        for _, risk_row in risk_report.iterrows():
            risk_data.append([
                Paragraph(escape(clean_value(risk_row.get(col, ""))), cell_style)
                for col in risk_columns
            ])
        risk_table = Table(risk_data, repeatRows=1)
        risk_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#6F2D43")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
            ("FONTSIZE", (0, 0), (-1, -1), 7),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ]))
        elements.extend([risk_table, Spacer(1, 15)])
        elements.append(Paragraph(
            "Risk levels are preliminary rule-based indicators, not a formal safety assessment.",
            styles["Normal"],
        ))
    else:
        elements.append(Paragraph(
            "No requirement risk data is available.",
            styles["Normal"],
        ))

    elements.append(Paragraph("Missing Evidence Summary", styles["Heading2"]))

    if flagged.empty:
        elements.append(Paragraph("No traceability gaps detected.", styles["Normal"]))
    else:
        for _, row in flagged.iterrows():
            summary = (
                f"<b>{escape(clean_value(row['Requirement']))}</b>: "
                f"{escape(clean_value(row['Issues']))}"
            )
            elements.append(Paragraph(summary, styles["Normal"]))
            elements.append(Spacer(1, 5))

    gemini_analysis = st.session_state.get("gemini_analysis", "")
    elements.extend([
        Spacer(1, 15),
        Paragraph("Gemini AI Analysis", styles["Heading2"]),
    ])
    pdf_ai_style = ParagraphStyle(
        "AIAnalysis", parent=styles["Normal"], fontSize=8,
        leading=12, alignment=TA_LEFT, wordWrap="CJK",
    )

    if gemini_analysis.strip():
        for line in gemini_analysis.splitlines():
            clean_line = line.strip()
            if clean_line:
                clean_line = clean_line.replace("**", "")
                clean_line = clean_line.replace("### ", "")
                clean_line = clean_line.replace("## ", "")
                clean_line = clean_line.replace("# ", "")
                clean_line = clean_line.replace("* ", "• ")
                elements.append(Paragraph(escape(clean_line), pdf_ai_style))
                elements.append(Spacer(1, 4))
    else:
        elements.append(Paragraph(
            "No Gemini analysis available. Run Ask TechSphere AI first.",
            styles["Normal"],
        ))

    doc.build(elements)
    buffer.seek(0)
    return buffer.getvalue()


st.markdown('<div class="ts-section-heading"><span class="ts-section-mark">▤</span>PDF Project Analysis Report</div>', unsafe_allow_html=True)
try:
    pdf_data = generate_pdf_report()
    st.download_button(
        label="Download PDF Analysis Report",
        data=pdf_data,
        file_name="TechSphere_Project_Analysis.pdf",
        mime="application/pdf",
    )
except Exception as exc:
    st.error(f"PDF generation error: {exc}")


# -----------------------------------------------------------------------------
# KNOWLEDGE BASE SEARCH
# -----------------------------------------------------------------------------
st.divider()
st.header("📚 Knowledge Base")
st.write("Search project requirements, designs, test cases and results.")
keyword = st.text_input(
    "Search Knowledge Base",
    placeholder="Enter a keyword (e.g. temperature)",
)

if st.button("🔍 Search Records"):
    if keyword.strip():
        try:
            search_term = keyword.strip().replace("%", "")
            response = (
                supabase.table("records")
                .select("record_id, record_type, content, related_ids")
                .or_(
                    f"record_id.ilike.%{search_term}%,"
                    f"record_type.ilike.%{search_term}%,"
                    f"content.ilike.%{search_term}%,"
                    f"related_ids.ilike.%{search_term}%"
                )
                .execute()
            )
            results = response.data or []
            if results:
                st.success(f"Found {len(results)} records")
                for item in results:
                    with st.expander(f"{item['record_id']} - {item['record_type']}"):
                        st.write(item["content"])
                        st.caption(f"Related IDs: {item['related_ids']}")
            else:
                st.warning("No matching records found.")
        except Exception as exc:
            st.error(f"Supabase search failed: {exc}")
    else:
        st.warning("Please enter a search keyword.")
