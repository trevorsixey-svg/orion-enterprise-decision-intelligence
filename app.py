"""ORION AI Streamlit decision intelligence workbench."""

import copy
import json
import os
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import plotly.io as pio
import streamlit as st

from orion.bayesian import compare_conversion_rates
from orion.causal import COVARIATES, estimate_treatment_effect
from orion.data import generate_enterprise_data, generate_monthly_revenue
from orion.datasets import DatasetStore, read_customer_upload
from orion.forecasting import forecast_revenue
from orion.governance import GovernanceStore
from orion.optimisation import optimise_budget
from orion.predictive import compare_churn_models, evaluate_churn_model
from orion.reporting import (
    build_analysis_workbook,
    build_decision_archive_html_report,
    build_decision_archive_workbook,
    build_executive_html_report,
    decision_optimisation_rows,
    decision_scenario_comparison_rows,
    summarise_decision_runs,
)
from orion.scenarios import simulate_scenario
from orion.storage import DecisionStore

# Branded Plotly template used by all analytical charts.
_modern_template = copy.deepcopy(pio.templates["plotly_white"])
_modern_template.layout.update(
    paper_bgcolor="rgba(255,255,255,0)",
    plot_bgcolor="rgba(255,255,255,0)",
    font={"family": "DM Sans, Inter, sans-serif", "size": 12, "color": "#526176"},
    colorway=["#20B98B", "#1E3A5F", "#27A9C0", "#D8AC58", "#9278D6", "#5E9F84"],
    title={
        "font": {"family": "Manrope, DM Sans, sans-serif", "size": 16, "color": "#17243A"},
        "x": 0.025,
        "xanchor": "left",
    },
    xaxis={
        "showgrid": True,
        "gridcolor": "#E8EEF5",
        "zeroline": False,
        "linecolor": "#DCE5EE",
        "ticks": "outside",
        "tickfont": {"color": "#718096", "size": 11},
    },
    yaxis={
        "showgrid": True,
        "gridcolor": "#E8EEF5",
        "zeroline": False,
        "linecolor": "#DCE5EE",
        "ticks": "outside",
        "tickfont": {"color": "#718096", "size": 11},
    },
    legend={"bgcolor": "rgba(255,255,255,0)", "font": {"size": 11, "color": "#526176"}},
    hoverlabel={
        "bgcolor": "#14243A",
        "bordercolor": "#20B98B",
        "font": {"color": "#F8FAFC", "family": "DM Sans, sans-serif", "size": 12},
    },
    margin={"l": 48, "r": 24, "t": 62, "b": 46},
)
pio.templates["portfolio_modern"] = _modern_template
pio.templates.default = "portfolio_modern"

st.set_page_config(
    page_title="ORION AI | Decision Intelligence",
    page_icon="◈",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
@import url("https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700;800&family=Manrope:wght@500;600;700&display=swap");

    :root{--ink:#17243a;--muted:#65758b;--line:#dce5ee;--navy:#101d31;--teal:#0d9488;--cyan:#42b7c8;--canvas:#f3f6fa}
    .stApp,[data-testid="stAppViewContainer"],[data-testid="stMain"]{background:var(--canvas);color:var(--ink)}
    .block-container{max-width:1550px;padding:1.2rem 2rem 3rem}
    [data-testid="stSidebar"]{background:#fff;border-right:1px solid var(--line)}
    [data-testid="stMarkdownContainer"] h1,[data-testid="stMarkdownContainer"] h2,[data-testid="stMarkdownContainer"] h3,[data-testid="stMarkdownContainer"] p{color:var(--ink)}
    [data-testid="stCaptionContainer"],[data-testid="stCaptionContainer"] p{color:var(--muted)}
    .hero{padding:2.1rem 2.4rem;border-radius:24px;background:linear-gradient(118deg,#101d31 0%,#173c56 58%,#087b78 100%);color:#fff;margin-bottom:1.2rem;box-shadow:0 18px 44px rgba(16,29,49,.14)}
    .hero .eyebrow{font-size:.7rem;letter-spacing:.18em;text-transform:uppercase;font-weight:850;color:#bce9e6}
    .hero h1{font-size:clamp(2.2rem,4vw,3.3rem);line-height:1.04;letter-spacing:-.05em;color:#fff;margin:.55rem 0}
    .hero p{color:#e1edf3;max-width:920px;line-height:1.65;margin:0}
    .hero .chips{display:flex;gap:8px;flex-wrap:wrap;margin-top:1.1rem}
    .hero .chips span{font-size:.72rem;color:#eaf8f7;border:1px solid rgba(255,255,255,.22);background:rgba(255,255,255,.08);border-radius:999px;padding:6px 10px}
    .kicker{font-size:.68rem;letter-spacing:.16em;text-transform:uppercase;color:var(--teal);font-weight:850;margin:.35rem 0 .2rem}
    .section-title{font-size:1.45rem;letter-spacing:-.03em;font-weight:780;color:var(--ink);margin:0}
    .section-copy{font-size:.9rem;color:var(--muted);margin:.2rem 0 1rem}
    [data-testid="stMetric"]{background:#fff;border:1px solid var(--line);border-radius:15px;padding:13px 15px;box-shadow:0 5px 18px rgba(24,48,74,.04)}
    [data-testid="stPlotlyChart"],[data-testid="stDataFrame"]{background:#fff;border:1px solid var(--line);border-radius:15px;padding:7px}
    .notice{border:1px solid #d5e5ec;background:#eaf3f7;border-radius:12px;padding:.85rem 1rem;color:#31516a;font-size:.84rem;line-height:1.55;margin:.55rem 0 1rem}
    .footer{border-top:1px solid var(--line);margin-top:2rem;padding-top:1rem;color:#748399;font-size:.78rem}
    .stButton>button,.stDownloadButton>button{border-radius:10px;font-weight:700;min-height:2.55rem}
    @media(max-width:800px){.block-container{padding:1rem}.hero{padding:1.5rem}}
    
/* Premium product-shell design system */
:root{--brand-accent:#20B98B;--brand-accent-rgb:32,185,139;--brand-dark:#0D1B2D;--brand-mid:#174456;--brand-deep:#8A6A36}
.stApp,[data-testid="stAppViewContainer"],[data-testid="stMain"]{background:radial-gradient(ellipse at 92% 0%,rgba(32,185,139,.075),transparent 31%),linear-gradient(180deg,#f8faff 0%,#f2f5fa 100%)!important}
[data-testid="stHeader"]{background:rgba(248,250,255,.78)!important;backdrop-filter:blur(14px)}
.block-container{max-width:1580px!important;padding-top:1.15rem!important;padding-bottom:3.2rem!important}
[data-testid="stSidebar"]{background:linear-gradient(180deg,#0D1B2D 0%,#174456 58%,#8A6A36 100%)!important;border-right:1px solid rgba(255,255,255,.08)!important}
[data-testid="stSidebar"] [data-testid="stSidebarContent"]{background:transparent!important}
[data-testid="stSidebar"] [data-testid="stMarkdownContainer"],[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p,[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] strong,[data-testid="stSidebar"] label,[data-testid="stSidebar"] [data-testid="stWidgetLabel"],[data-testid="stSidebar"] [data-testid="stCaptionContainer"],[data-testid="stSidebar"] [data-testid="stCaptionContainer"] p{color:#d9e4f2!important}
[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] strong{color:#fff!important}
[data-testid="stSidebar"] hr{border-color:rgba(255,255,255,.12)!important}
.product-brand{display:flex;align-items:center;gap:12px;padding:13px 12px;margin:0 0 15px;border:1px solid rgba(255,255,255,.13);border-radius:16px;background:linear-gradient(135deg,rgba(255,255,255,.11),rgba(255,255,255,.035));box-shadow:0 12px 28px rgba(0,0,0,.12)}
.product-mark{display:grid;place-items:center;flex:0 0 42px;height:42px;border-radius:13px;color:#fff;font-size:22px;font-weight:800;background:linear-gradient(145deg,var(--brand-accent),var(--brand-deep));box-shadow:0 7px 18px rgba(32,185,139,.25)}
.product-copy{display:flex;flex:1;min-width:0;flex-direction:column;gap:3px}.product-copy strong{font-size:.78rem;letter-spacing:.09em;line-height:1.2;color:#fff}.product-copy span{font-size:.62rem;letter-spacing:.12em;text-transform:uppercase;color:#aebed1}.product-index{font-size:.7rem;font-weight:800;color:#cbd8e8;border-left:1px solid rgba(255,255,255,.14);padding-left:10px}
[data-testid="stSidebar"] [data-testid="stRadio"] div[role="radiogroup"]{gap:6px}
[data-testid="stSidebar"] [data-testid="stRadio"] div[role="radiogroup"]>label{width:100%;padding:9px 11px;border:1px solid transparent;border-radius:11px;background:rgba(255,255,255,.035);transition:all .16s ease}
[data-testid="stSidebar"] [data-testid="stRadio"] div[role="radiogroup"]>label:hover{background:rgba(255,255,255,.09);border-color:rgba(255,255,255,.1)}
[data-testid="stSidebar"] [data-testid="stRadio"] div[role="radiogroup"]>label:has(input:checked){background:linear-gradient(100deg,rgba(32,185,139,.28),rgba(255,255,255,.075));border-color:rgba(32,185,139,.48);box-shadow:inset 3px 0 0 var(--brand-accent)}
[data-testid="stSidebar"] [data-testid="stRadio"] label p{font-size:.84rem;font-weight:620;color:#dce8f5!important}
[data-testid="stSidebar"] [data-testid="stRadio"] label:has(input:checked) p{color:#fff!important}
[data-testid="stSidebar"] [data-baseweb="select"]>div{background:rgba(255,255,255,.09)!important;border-color:rgba(255,255,255,.18)!important;color:#fff!important}
[data-testid="stSidebar"] [data-baseweb="select"] input{color:#fff!important}
[data-testid="stSidebar"] .stButton>button{border:1px solid rgba(255,255,255,.18)!important;border-radius:11px!important;background:rgba(255,255,255,.085)!important;color:#f7fbff!important;font-weight:680;transition:all .16s ease}
[data-testid="stSidebar"] .stButton>button:hover{background:rgba(32,185,139,.22)!important;border-color:rgba(32,185,139,.48)!important;transform:translateY(-1px)}
.hero{position:relative;isolation:isolate;overflow:hidden;border:1px solid rgba(255,255,255,.12)!important;border-radius:25px!important;padding:2.35rem 2.55rem!important;background:radial-gradient(circle at 83% 22%,rgba(32,185,139,.34),transparent 27%),linear-gradient(118deg,#0D1B2D 0%,#174456 58%,#8A6A36 100%)!important;box-shadow:0 22px 55px rgba(17,31,53,.18)!important}
.hero:before{content:"";position:absolute;inset:0;z-index:-1;pointer-events:none;opacity:.18;background-image:linear-gradient(rgba(255,255,255,.22) 1px,transparent 1px),linear-gradient(90deg,rgba(255,255,255,.22) 1px,transparent 1px);background-size:34px 34px;mask-image:linear-gradient(90deg,transparent 5%,#000 100%)}
.hero:after{content:"";position:absolute;z-index:-1;width:310px;height:310px;right:-95px;top:-180px;border:1px solid rgba(255,255,255,.23);border-radius:50%;box-shadow:0 0 0 32px rgba(255,255,255,.045),0 0 0 70px rgba(255,255,255,.025)}
.hero h1{font-size:clamp(2.25rem,4.5vw,3.55rem)!important;letter-spacing:-.055em!important;line-height:1.02!important;color:#fff!important}
.hero p{font-size:.98rem!important;max-width:900px!important;color:#e5eef8!important}
.hero .eyebrow{font-size:.68rem!important;letter-spacing:.19em!important;color:#c8dcf3!important}
.section-title{font-size:1.5rem!important;letter-spacing:-.04em!important;font-weight:790!important}
.section-copy{font-size:.92rem!important;line-height:1.55!important;color:#697b91!important}
.section-kicker{letter-spacing:.17em!important;font-size:.67rem!important;color:var(--brand-accent)!important}
[data-testid="stMetric"]{position:relative;overflow:hidden;background:linear-gradient(180deg,#fff 0%,#fbfcff 100%)!important;border:1px solid #e1e8f1!important;border-radius:17px!important;padding:17px 18px!important;box-shadow:0 8px 22px rgba(22,42,70,.055)!important;transition:transform .18s ease,box-shadow .18s ease,border-color .18s ease}
[data-testid="stMetric"]:before{content:"";position:absolute;left:0;top:0;bottom:0;width:3px;background:linear-gradient(180deg,var(--brand-accent),var(--brand-deep))}
[data-testid="stMetric"]:hover{transform:translateY(-2px);box-shadow:0 15px 30px rgba(22,42,70,.1)!important;border-color:#cbd8e8!important}
[data-testid="stMetricLabel"] p{font-size:.76rem!important;font-weight:680!important;color:#708096!important}
[data-testid="stMetricValue"]{font-size:1.65rem!important;font-weight:790!important;letter-spacing:-.04em;color:#15263d!important}
[data-testid="stPlotlyChart"],[data-testid="stDataFrame"]{background:#fff!important;border:1px solid #e2e9f1!important;border-radius:17px!important;padding:9px!important;box-shadow:0 7px 20px rgba(22,42,70,.04)!important}
[data-testid="stTabs"] [data-baseweb="tab-list"]{gap:7px;border-bottom:1px solid #e3eaf2}
[data-testid="stTabs"] button[role="tab"]{border-radius:10px 10px 0 0;font-weight:680;padding:.75rem 1rem}
[data-testid="stTabs"] button[role="tab"][aria-selected="true"]{color:var(--brand-accent)!important;border-bottom-color:var(--brand-accent)!important}
div[data-testid="stExpander"]{background:#fff;border:1px solid #e2e9f1;border-radius:13px;overflow:hidden}
[data-testid="stTextInput"] input,[data-testid="stNumberInput"] input,[data-testid="stTextArea"] textarea{border-radius:10px!important;border-color:#dbe4ee!important;background:#fff!important}
[data-baseweb="select"]>div{border-radius:10px!important;border-color:#dbe4ee!important}
.stButton>button,.stDownloadButton>button{min-height:2.65rem;border-radius:11px!important;font-weight:720!important;transition:transform .16s ease,box-shadow .16s ease,filter .16s ease}
.stButton>button[kind="primary"],.stButton>button[data-testid="stBaseButton-primary"]{background:linear-gradient(110deg,var(--brand-accent),var(--brand-deep))!important;color:#fff!important;border:0!important;box-shadow:0 7px 18px rgba(32,185,139,.2)!important}
.stButton>button[kind="primary"]:hover,.stButton>button[data-testid="stBaseButton-primary"]:hover{filter:brightness(1.06);transform:translateY(-1px);box-shadow:0 11px 24px rgba(32,185,139,.26)!important}
.stDownloadButton>button{background:#fff!important;border:1px solid #d9e3ee!important;color:#304761!important}
.stDownloadButton>button:hover{border-color:var(--brand-accent)!important;transform:translateY(-1px)}
[data-testid="stAlert"]{border-radius:13px!important}
[data-testid="stProgressBar"]>div>div{background:linear-gradient(90deg,var(--brand-accent),var(--brand-deep))!important}
.footer{border-top:1px solid #e0e7f0;margin-top:2.2rem;padding-top:1.15rem;color:#75849a;font-size:.78rem}
button:focus-visible,input:focus-visible,textarea:focus-visible{outline:3px solid rgba(32,185,139,.34)!important;outline-offset:2px}
@media(max-width:900px){.block-container{padding-left:1rem!important;padding-right:1rem!important}.hero{padding:1.65rem!important}}
@media(max-width:600px){.block-container{padding-top:.75rem!important}.hero{border-radius:17px!important;padding:1.35rem!important}.hero h1{font-size:2rem!important}.section-title{font-size:1.2rem!important}[data-testid="stMetric"]{padding:11px!important}}


/* Modern product refinement: typography, surfaces, motion and responsive spacing */
html,body,[class*="css"]{font-family:"DM Sans","Inter",system-ui,-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif!important}
h1,h2,h3,h4,[data-testid="stMetricValue"]{font-family:"Manrope","DM Sans",sans-serif!important}
[data-testid="stMain"]{background-image:radial-gradient(ellipse at 5% 18%,rgba(32,185,139,.045),transparent 28%)}
.product-topbar{
  position:relative;display:flex;align-items:center;justify-content:space-between;gap:14px;
  overflow:hidden;padding:11px 15px;margin:0 0 15px;border:1px solid rgba(218,228,240,.92);
  border-radius:16px;background:rgba(255,255,255,.78);
  box-shadow:0 8px 24px rgba(18,38,63,.045);backdrop-filter:blur(18px)
}
.product-topbar:after{content:"";position:absolute;right:-45px;top:-85px;width:180px;height:180px;border-radius:50%;background:radial-gradient(circle,rgba(32,185,139,.12),transparent 68%);pointer-events:none}
.product-topbar__left{display:flex;align-items:center;gap:11px;min-width:0}
.product-topbar__mark{display:grid;place-items:center;width:34px;height:34px;flex:0 0 34px;border-radius:11px;color:#fff;font-size:18px;font-weight:800;background:linear-gradient(145deg,#20B98B,#20B98B99);box-shadow:0 5px 14px rgba(32,185,139,.22)}
.product-topbar__identity{display:flex;flex-direction:column;gap:2px;min-width:0}
.product-topbar__identity strong{font-size:.72rem;letter-spacing:.1em;color:#182b43;line-height:1.2}
.product-topbar__identity small{font-size:.62rem;letter-spacing:.105em;text-transform:uppercase;color:#8290a3;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.product-topbar__right{display:flex;align-items:center;gap:10px;z-index:1}
.product-topbar__tag{display:inline-flex;align-items:center;gap:7px;border:1px solid rgba(32,185,139,.2);border-radius:999px;padding:6px 10px;background:rgba(32,185,139,.07);font-size:.61rem;font-weight:800;letter-spacing:.1em;color:#3d526b;white-space:nowrap}
.product-topbar__dot{width:6px;height:6px;border-radius:50%;background:#20B98B;box-shadow:0 0 0 4px rgba(32,185,139,.12)}
.product-topbar__index{font-size:.62rem;font-weight:800;letter-spacing:.1em;color:#8a97a8;white-space:nowrap}
.hero{transition:box-shadow .22s ease,transform .22s ease}
.hero:hover{box-shadow:0 25px 62px rgba(17,31,53,.21)!important}
.hero h1{font-family:"Manrope","DM Sans",sans-serif!important}
.hero .chips span,.hero .hero-chip{backdrop-filter:blur(10px);transition:background .16s ease,border-color .16s ease,transform .16s ease}
.hero .chips span:hover,.hero .hero-chip:hover{background:rgba(255,255,255,.16);border-color:rgba(255,255,255,.36);transform:translateY(-1px)}
.section-title{font-family:"Manrope","DM Sans",sans-serif!important}
[data-testid="stVerticalBlockBorderWrapper"]{border-radius:17px!important;border-color:#e1e8f1!important;background:rgba(255,255,255,.7)!important}
[data-testid="stForm"]{padding:16px 17px!important;border:1px solid #e2e9f1!important;border-radius:17px!important;background:rgba(255,255,255,.76)!important;box-shadow:0 7px 22px rgba(22,42,70,.035)!important}
[data-testid="stPlotlyChart"]{transition:transform .18s ease,box-shadow .18s ease}
[data-testid="stPlotlyChart"]:hover{transform:translateY(-1px);box-shadow:0 13px 28px rgba(22,42,70,.075)!important}
[data-testid="stDataFrame"]{overflow:hidden}
[data-testid="stDataFrame"] iframe{border-radius:11px}
[data-testid="stTabs"] button[role="tab"]{transition:color .16s ease,background .16s ease}
[data-testid="stTabs"] button[role="tab"]:hover{background:rgba(32,185,139,.055)}
[data-testid="stExpander"] summary{font-weight:650}
.stButton>button,.stDownloadButton>button{letter-spacing:.005em}
.stButton>button:active,.stDownloadButton>button:active{transform:translateY(1px) scale(.995)}
[data-testid="stFileUploader"] section{border-radius:14px;border-color:#d7e2ed;background:rgba(255,255,255,.72)}
[data-testid="stAlert"]{box-shadow:0 4px 14px rgba(22,42,70,.035)}
[data-testid="stCaptionContainer"] p{letter-spacing:.005em}
@media(max-width:760px){
 .product-topbar{align-items:flex-start;padding:10px 11px}
 .product-topbar__right{flex-direction:column;align-items:flex-end;gap:5px}
 .product-topbar__index{font-size:.55rem}
 .product-topbar__tag{font-size:.55rem;padding:5px 8px}
 .product-topbar__identity small{max-width:180px}
}
@media(prefers-reduced-motion:reduce){
 *,*::before,*::after{scroll-behavior:auto!important;transition:none!important;animation:none!important}
}


/* GradeHelperAI-inspired premium product experience */
:root{
  --gh-navy:#123B70;
  --gh-blue:#2878D0;
  --gh-blue-deep:#1E5FA8;
  --gh-gold:#F4A62A;
  --gh-ink:#26384D;
  --gh-muted:#697B90;
  --gh-line:#E3EBF4;
  --gh-canvas:#F4F7FB;
}
html,body,[class*="css"]{font-family:"DM Sans",Inter,Arial,sans-serif!important}
h1,h2,h3,h4,[data-testid="stMarkdownContainer"] h1,[data-testid="stMarkdownContainer"] h2,[data-testid="stMarkdownContainer"] h3{font-family:"Manrope","DM Sans",sans-serif!important;letter-spacing:-.025em}
.stApp,[data-testid="stAppViewContainer"],[data-testid="stMain"]{
  background:radial-gradient(ellipse at 92% 0%,rgba(40,120,208,.055),transparent 30%),linear-gradient(180deg,#F8FBFF 0%,var(--gh-canvas) 100%)!important;
  color:var(--gh-ink)!important;
}
[data-testid="stHeader"]{background:rgba(248,251,255,.88)!important;border-bottom:1px solid rgba(227,235,244,.72)!important;backdrop-filter:blur(14px)}
.block-container{max-width:1560px!important;padding:1.25rem clamp(1rem,2.2vw,2.15rem) 3.2rem!important}
[data-testid="stSidebar"]{
  background:#FFFFFF!important;
  border-right:1px solid var(--gh-line)!important;
  box-shadow:8px 0 24px rgba(18,59,112,.035)!important;
}
[data-testid="stSidebar"] [data-testid="stSidebarContent"]{background:#FFFFFF!important}
[data-testid="stSidebar"] [data-testid="stMarkdownContainer"],
[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p,
[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] strong,
[data-testid="stSidebar"] [data-testid="stWidgetLabel"],
[data-testid="stSidebar"] label,
[data-testid="stSidebar"] [data-testid="stCaptionContainer"],
[data-testid="stSidebar"] [data-testid="stCaptionContainer"] p,
[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] li{
  color:var(--gh-ink)!important;
}
[data-testid="stSidebar"] [data-testid="stCaptionContainer"],
[data-testid="stSidebar"] [data-testid="stCaptionContainer"] p{color:var(--gh-muted)!important}
[data-testid="stSidebar"] hr{border-color:var(--gh-line)!important}
[data-testid="stSidebar"] .product-brand{
  background:linear-gradient(135deg,#FFFFFF 0%,#F4F8FD 100%)!important;
  border:1px solid var(--gh-line)!important;
  border-radius:16px!important;
  box-shadow:0 8px 22px rgba(18,59,112,.055)!important;
}
[data-testid="stSidebar"] .product-mark{
  background:linear-gradient(145deg,var(--gh-blue),var(--gh-navy))!important;
  color:#FFFFFF!important;
  box-shadow:0 7px 18px rgba(40,120,208,.22)!important;
}
[data-testid="stSidebar"] .product-copy strong{color:var(--gh-navy)!important;font-family:"Manrope","DM Sans",sans-serif!important}
[data-testid="stSidebar"] .product-copy span{color:var(--gh-muted)!important}
[data-testid="stSidebar"] .product-index{color:var(--gh-blue)!important;border-left-color:var(--gh-line)!important}
[data-testid="stSidebar"] [data-testid="stRadio"] div[role="radiogroup"]{gap:5px!important}
[data-testid="stSidebar"] [data-testid="stRadio"] div[role="radiogroup"]>label{
  width:100%!important;
  padding:9px 11px!important;
  margin:1px 0!important;
  border:1px solid transparent!important;
  border-radius:11px!important;
  background:transparent!important;
  transition:background .16s ease,border-color .16s ease,transform .16s ease!important;
}
[data-testid="stSidebar"] [data-testid="stRadio"] div[role="radiogroup"]>label:hover{
  background:#F4F8FD!important;border-color:#E5EEF8!important;transform:translateX(1px)
}
[data-testid="stSidebar"] [data-testid="stRadio"] div[role="radiogroup"]>label:has(input:checked){
  background:#EAF3FF!important;
  border-color:#D7E8FA!important;
  box-shadow:inset 3px 0 0 var(--gh-blue)!important;
}
[data-testid="stSidebar"] [data-testid="stRadio"] label p{color:#52677F!important;font-size:.84rem!important;font-weight:620!important}
[data-testid="stSidebar"] [data-testid="stRadio"] label:has(input:checked) p{color:var(--gh-navy)!important;font-weight:760!important}
[data-testid="stSidebar"] [data-baseweb="select"]>div{
  background:#FFFFFF!important;border:1px solid #DCE6F0!important;border-radius:10px!important;color:var(--gh-ink)!important
}
[data-testid="stSidebar"] .stButton>button,
[data-testid="stSidebar"] .stDownloadButton>button{
  background:#F1F6FC!important;color:var(--gh-navy)!important;border:1px solid #D7E5F4!important;border-radius:11px!important;font-weight:700!important
}
[data-testid="stSidebar"] .stButton>button:hover,
[data-testid="stSidebar"] .stDownloadButton>button:hover{
  background:#E6F1FD!important;border-color:#BFD7F1!important;box-shadow:0 6px 16px rgba(40,120,208,.10)!important
}
.hero{
  position:relative!important;isolation:isolate!important;overflow:hidden!important;
  border:1px solid rgba(255,255,255,.22)!important;border-radius:24px!important;
  padding:2.15rem 2.35rem!important;margin-bottom:1.15rem!important;
  background:radial-gradient(circle at 88% 18%,rgba(244,166,42,.22),transparent 24%),linear-gradient(118deg,#123B70 0%,#1D5794 66%,#2878D0 115%)!important;
  box-shadow:0 18px 42px rgba(18,59,112,.15)!important;
}
.hero .eyebrow{color:#F8D99F!important;font-weight:800!important;letter-spacing:.16em!important}
.hero h1{font-family:"Manrope","DM Sans",sans-serif!important;color:#FFFFFF!important;letter-spacing:-.045em!important;line-height:1.08!important}
.hero p{color:#E5EFFA!important;line-height:1.68!important}
.hero .chips span,.hero .hero-chip{border-color:rgba(255,255,255,.25)!important;background:rgba(255,255,255,.09)!important;backdrop-filter:blur(10px)}
.product-topbar{
  background:rgba(255,255,255,.94)!important;border:1px solid var(--gh-line)!important;border-radius:15px!important;
  box-shadow:0 7px 20px rgba(18,59,112,.045)!important;
}
.product-topbar__mark{background:linear-gradient(145deg,var(--gh-blue),var(--gh-navy))!important;color:#FFFFFF!important}
.product-topbar__identity strong{color:var(--gh-navy)!important}
.product-topbar__identity small{color:var(--gh-muted)!important}
.section-kicker,.kicker{color:var(--gh-blue)!important;letter-spacing:.14em!important}
.section-title{font-family:"Manrope","DM Sans",sans-serif!important;color:var(--gh-navy)!important}
.section-copy{color:var(--gh-muted)!important}
[data-testid="stMetric"]{
  background:#FFFFFF!important;border:1px solid var(--gh-line)!important;border-radius:17px!important;
  padding:15px 17px!important;box-shadow:0 5px 17px rgba(18,59,112,.045)!important;
  transition:transform .18s ease,box-shadow .18s ease,border-color .18s ease!important;
}
[data-testid="stMetric"]:hover{
  transform:translateY(-2px);border-color:#C9DDF2!important;box-shadow:0 12px 26px rgba(18,59,112,.085)!important
}
[data-testid="stMetricLabel"],[data-testid="stMetricLabel"] p{color:var(--gh-muted)!important;font-weight:650!important}
[data-testid="stMetricValue"]{color:var(--gh-navy)!important;font-family:"Manrope","DM Sans",sans-serif!important;font-weight:800!important}
[data-testid="stPlotlyChart"],[data-testid="stDataFrame"],[data-testid="stTable"]{
  background:#FFFFFF!important;border:1px solid var(--gh-line)!important;border-radius:16px!important;
  box-shadow:0 5px 18px rgba(18,59,112,.035)!important;
}
[data-testid="stTabs"] [data-baseweb="tab-list"]{
  gap:6px!important;padding:5px!important;background:#EAF1F8!important;border:0!important;border-radius:13px!important
}
[data-testid="stTabs"] button[role="tab"]{
  border:0!important;border-radius:9px!important;padding:.62rem .95rem!important;
  color:#60758C!important;font-weight:680!important;transition:background .16s ease,color .16s ease!important
}
[data-testid="stTabs"] button[role="tab"][aria-selected="true"]{
  background:#FFFFFF!important;color:var(--gh-navy)!important;box-shadow:0 2px 8px rgba(18,59,112,.09)!important
}
.stButton>button,.stDownloadButton>button{
  min-height:2.55rem!important;border-radius:11px!important;font-weight:700!important;
  border:1px solid #D5E4F3!important;background:#F1F6FC!important;color:var(--gh-navy)!important;
  transition:transform .16s ease,box-shadow .16s ease,background .16s ease!important
}
.stButton>button[kind="primary"],.stButton>button[data-testid="stBaseButton-primary"]{
  background:linear-gradient(110deg,#2878D0,#1F5FA8)!important;color:#FFFFFF!important;border:0!important;
  box-shadow:0 7px 18px rgba(40,120,208,.19)!important
}
.stButton>button:hover,.stDownloadButton>button:hover{
  transform:translateY(-1px)!important;box-shadow:0 8px 19px rgba(18,59,112,.12)!important;border-color:#BFD6EE!important
}
.stButton>button[kind="primary"]:hover,.stButton>button[data-testid="stBaseButton-primary"]:hover{
  background:linear-gradient(110deg,#1F6CBF,#174F91)!important;color:#FFFFFF!important
}
[data-testid="stTextInput"] input,[data-testid="stTextArea"] textarea,[data-testid="stNumberInput"] input,
[data-testid="stDateInput"] input,[data-baseweb="select"]>div{
  border-radius:10px!important;border-color:#D9E4EF!important;background:#FFFFFF!important
}
[data-testid="stTextInput"] input:focus,[data-testid="stTextArea"] textarea:focus,[data-testid="stNumberInput"] input:focus{
  border-color:var(--gh-blue)!important;box-shadow:0 0 0 3px rgba(40,120,208,.12)!important
}
div[data-testid="stExpander"],[data-testid="stForm"]{
  background:#FFFFFF!important;border:1px solid var(--gh-line)!important;border-radius:14px!important
}
.notice,.callout{
  border:1px solid #D7E7F7!important;background:#EEF6FF!important;color:#31516F!important;border-radius:13px!important
}
.footer{border-top:1px solid var(--gh-line)!important;color:var(--gh-muted)!important}
button:focus-visible,input:focus-visible,textarea:focus-visible{outline:3px solid rgba(40,120,208,.30)!important;outline-offset:2px}
@media(max-width:900px){
  .block-container{padding-left:1rem!important;padding-right:1rem!important}
  .hero{padding:1.55rem!important;border-radius:18px!important}
}
@media(max-width:600px){
  .block-container{padding-top:.8rem!important}
  .hero h1{font-size:1.95rem!important}
  .section-title{font-size:1.2rem!important}
  [data-testid="stMetric"]{padding:11px!important}
  [data-testid="stTabs"] [data-baseweb="tab-list"]{overflow-x:auto!important}
}
@media(prefers-reduced-motion:reduce){
  *,*::before,*::after{scroll-behavior:auto!important;transition:none!important;animation:none!important}
}


/* Accessibility contrast repair: keep every label readable on the light workspace. */
:root{
  --gh-ink:#1f2f43;
  --gh-muted:#53657a;
  --gh-subtle:#5d6f83;
}
.stApp,[data-testid="stAppViewContainer"],[data-testid="stMain"]{
  color:#26384d!important;
}
[data-testid="stCaptionContainer"],
[data-testid="stCaptionContainer"] *,
[data-testid="stSidebar"] [data-testid="stCaptionContainer"],
[data-testid="stSidebar"] [data-testid="stCaptionContainer"] *{
  color:#53657a!important;
  opacity:1!important;
  filter:none!important;
}
[data-testid="stSidebar"]{
  background:#ffffff!important;
  color:#26384d!important;
}
[data-testid="stSidebar"] [data-testid="stMarkdownContainer"],
[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p,
[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] li,
[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] a,
[data-testid="stSidebar"] [data-testid="stWidgetLabel"],
[data-testid="stSidebar"] [data-testid="stWidgetLabel"] *,
[data-testid="stSidebar"] label,
[data-testid="stSidebar"] label p,
[data-testid="stSidebar"] [data-testid="stRadio"] label p,
[data-testid="stSidebar"] [data-testid="stSlider"] label,
[data-testid="stSidebar"] [data-testid="stNumberInput"] label,
[data-testid="stSidebar"] [data-testid="stSelectbox"] label,
[data-testid="stSidebar"] [data-testid="stTextInput"] label{
  color:#33465c!important;
  opacity:1!important;
}
[data-testid="stSidebar"] .product-copy strong{
  color:#123b70!important;
}
[data-testid="stSidebar"] .product-copy span{
  color:#53657a!important;
  opacity:1!important;
}
[data-testid="stSidebar"] .product-index{
  color:#2878d0!important;
}
[data-testid="stSidebar"] .product-mark{
  color:#ffffff!important;
}
[data-testid="stSidebar"] [data-baseweb="select"]>div{
  background:#ffffff!important;
  border-color:#d6e1ec!important;
  color:#26384d!important;
}
[data-testid="stSidebar"] [data-baseweb="select"] *{
  color:#26384d!important;
}
[data-testid="stSidebar"] input,
[data-testid="stSidebar"] textarea{
  color:#26384d!important;
  -webkit-text-fill-color:#26384d!important;
}
[data-testid="stSidebar"] input::placeholder,
[data-testid="stSidebar"] textarea::placeholder{
  color:#718096!important;
  -webkit-text-fill-color:#718096!important;
  opacity:1!important;
}
/* Primary actions always use white text on a saturated blue surface. */
.stButton>button[kind="primary"],
.stButton>button[data-testid*="primary"],
.stFormSubmitButton>button[kind="primary"],
.stFormSubmitButton>button[data-testid*="primary"],
[data-testid="stBaseButton-primary"],
button[data-testid*="BaseButton-primary"],
[data-testid="stSidebar"] .stButton>button[kind="primary"],
[data-testid="stSidebar"] .stButton>button[data-testid*="primary"]{
  background:linear-gradient(110deg,#2878d0,#174f91)!important;
  color:#ffffff!important;
  -webkit-text-fill-color:#ffffff!important;
  border:1px solid transparent!important;
  font-weight:750!important;
}
.stButton>button[kind="primary"] *,
.stButton>button[data-testid*="primary"] *,
.stFormSubmitButton>button[kind="primary"] *,
[data-testid="stBaseButton-primary"] *,
button[data-testid*="BaseButton-primary"] *{
  color:inherit!important;
  -webkit-text-fill-color:inherit!important;
}
.stButton>button[kind="primary"]:hover,
.stButton>button[data-testid*="primary"]:hover,
[data-testid="stBaseButton-primary"]:hover{
  background:linear-gradient(110deg,#1f6bbd,#123f78)!important;
  color:#ffffff!important;
}
/* Secondary buttons remain pale with dark, readable labels. */
.stButton>button:not([kind="primary"]):not([data-testid*="primary"]),
.stDownloadButton>button,
.stFormSubmitButton>button:not([kind="primary"]):not([data-testid*="primary"]){
  color:#23466b!important;
  -webkit-text-fill-color:#23466b!important;
}
.stButton>button:not([kind="primary"]):not([data-testid*="primary"]) *,
.stDownloadButton>button *,
.stFormSubmitButton>button:not([kind="primary"]):not([data-testid*="primary"]) *{
  color:inherit!important;
  -webkit-text-fill-color:inherit!important;
}
/* Form values, placeholders, dropdowns, radios and checkboxes. */
[data-testid="stTextInput"] input,
[data-testid="stTextArea"] textarea,
[data-testid="stNumberInput"] input,
[data-testid="stDateInput"] input,
[data-testid="stTimeInput"] input,
[data-baseweb="select"]>div{
  color:#26384d!important;
  -webkit-text-fill-color:#26384d!important;
  opacity:1!important;
}
[data-testid="stTextInput"] input::placeholder,
[data-testid="stTextArea"] textarea::placeholder,
[data-testid="stNumberInput"] input::placeholder{
  color:#718096!important;
  -webkit-text-fill-color:#718096!important;
  opacity:1!important;
}
[data-testid="stRadio"] label,
[data-testid="stRadio"] label p,
[data-testid="stCheckbox"] label,
[data-testid="stCheckbox"] label p,
[data-testid="stSelectbox"] label,
[data-testid="stMultiSelect"] label,
[data-testid="stSlider"] label,
[data-testid="stNumberInput"] label,
[data-testid="stTextInput"] label,
[data-testid="stTextArea"] label{
  color:#33465c!important;
  opacity:1!important;
}
/* Tables and dataframe cells use dark text on light surfaces. */
[data-testid="stDataFrame"],
[data-testid="stTable"]{
  color:#26384d!important;
  --gdg-text-dark:#26384d;
  --gdg-text-medium:#53657a;
  --gdg-bg-cell:#ffffff;
  --gdg-bg-header:#edf3f9;
  --gdg-accent-color:#2878d0;
}
/* Alerts, expanders and code blocks have explicit foreground colours. */
[data-testid="stAlert"] [data-testid="stMarkdownContainer"],
[data-testid="stAlert"] [data-testid="stMarkdownContainer"] *{
  color:#33465c!important;
  opacity:1!important;
}
[data-testid="stExpander"] summary,
[data-testid="stExpander"] summary *{
  color:#26384d!important;
}
[data-testid="stCode"] pre,
[data-testid="stCode"] code{
  color:#e7eff8!important;
}
[data-testid="stMarkdownContainer"] a{
  color:#1f65ad!important;
  text-decoration-color:rgba(31,101,173,.45);
}
[data-testid="stMarkdownContainer"] a:hover{
  color:#12477f!important;
}
[data-testid="stTabs"] button[role="tab"]{
  color:#53657a!important;
  opacity:1!important;
}
[data-testid="stTabs"] button[role="tab"][aria-selected="true"]{
  color:#123b70!important;
}


/* Final portfolio accessibility layer: explicit light-surface contrast for Streamlit widgets. */
:root{color-scheme:light}
.stApp,[data-testid="stAppViewContainer"],[data-testid="stMain"]{color:#26384D!important}
[data-testid="stMain"] [data-testid="stMarkdownContainer"] p,[data-testid="stMain"] [data-testid="stMarkdownContainer"] li,[data-testid="stMain"] [data-testid="stWidgetLabel"],[data-testid="stMain"] [data-testid="stCaptionContainer"],[data-testid="stMain"] [data-testid="stCaptionContainer"] *,[data-testid="stMain"] label{color:#33465C!important;opacity:1!important}
[data-testid="stMain"] .hero h1,[data-testid="stMain"] .hero h2,[data-testid="stMain"] .hero h3,[data-testid="stMain"] .hero p,[data-testid="stMain"] .hero span,[data-testid="stMain"] .hero strong,[data-testid="stMain"] .hero small{color:#FFFFFF!important}
[data-testid="stSidebar"],[data-testid="stSidebar"] [data-testid="stSidebarContent"]{background:#FFFFFF!important;color:#26384D!important}
[data-testid="stSidebar"] [data-testid="stMarkdownContainer"],[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] *,[data-testid="stSidebar"] [data-testid="stWidgetLabel"],[data-testid="stSidebar"] [data-testid="stWidgetLabel"] *,[data-testid="stSidebar"] label,[data-testid="stSidebar"] label *,[data-testid="stSidebar"] [data-testid="stCaptionContainer"],[data-testid="stSidebar"] [data-testid="stCaptionContainer"] *{color:#33465C!important;opacity:1!important}
[data-baseweb="select"]>div{background:#FFFFFF!important;color:#26384D!important;border-color:#D6E1EC!important}
[data-baseweb="select"] input,[data-baseweb="select"] [role="combobox"],[data-baseweb="select"] span,[data-baseweb="select"] div{color:#26384D!important;-webkit-text-fill-color:#26384D!important;opacity:1!important}
[data-baseweb="select"] svg{fill:#53657A!important;color:#53657A!important}
[data-baseweb="popover"],[data-baseweb="popover"]>div,[data-baseweb="menu"],[role="listbox"]{background:#FFFFFF!important;color:#26384D!important}
[role="option"],[role="listbox"] [role="option"]{background:#FFFFFF!important;color:#26384D!important;-webkit-text-fill-color:#26384D!important;opacity:1!important}
[role="option"]:hover,[role="option"][aria-selected="true"],[role="option"][data-highlighted="true"]{background:#EAF3FF!important;color:#123B70!important;-webkit-text-fill-color:#123B70!important}
[role="option"] *{color:inherit!important;-webkit-text-fill-color:inherit!important}
[data-testid="stTextInput"] input,[data-testid="stNumberInput"] input,[data-testid="stTextArea"] textarea,[data-testid="stDateInput"] input{background:#FFFFFF!important;color:#26384D!important;-webkit-text-fill-color:#26384D!important;border-color:#D6E1EC!important}
[data-testid="stTextInput"] input::placeholder,[data-testid="stNumberInput"] input::placeholder,[data-testid="stTextArea"] textarea::placeholder{color:#718096!important;-webkit-text-fill-color:#718096!important;opacity:1!important}
[data-testid="stAlert"],[data-testid="stAlert"]>div{background:#EEF6FF!important;color:#24425E!important;border-color:#CFE0F2!important}
[data-testid="stAlert"] [data-testid="stMarkdownContainer"],[data-testid="stAlert"] [data-testid="stMarkdownContainer"] *,[data-testid="stAlert"] p,[data-testid="stAlert"] span{color:#24425E!important;-webkit-text-fill-color:#24425E!important;opacity:1!important}
.notice,.callout{background:#EEF6FF!important;color:#31516F!important;border:1px solid #D7E7F7!important}.notice *,.callout *{color:#31516F!important;opacity:1!important}
[data-testid="stExpander"],[data-testid="stExpander"] details,[data-testid="stForm"]{background:#FFFFFF!important;color:#26384D!important}
[data-testid="stExpander"] summary,[data-testid="stExpander"] summary *,[data-testid="stExpander"] [data-testid="stMarkdownContainer"],[data-testid="stExpander"] [data-testid="stMarkdownContainer"] *{color:#26384D!important;opacity:1!important}
.stButton>button[kind="primary"],.stButton>button[data-testid*="primary"],.stFormSubmitButton>button[kind="primary"],[data-testid="stBaseButton-primary"]{background:#2878D0!important;color:#FFFFFF!important;-webkit-text-fill-color:#FFFFFF!important;border-color:#2878D0!important}
.stButton>button:not([kind="primary"]),.stDownloadButton>button,.stFormSubmitButton>button:not([kind="primary"]){background:#F1F6FC!important;color:#23466B!important;-webkit-text-fill-color:#23466B!important;border-color:#D5E4F3!important}
.stButton>button:disabled,.stDownloadButton>button:disabled{background:#F1F4F7!important;color:#718096!important;-webkit-text-fill-color:#718096!important}
[data-testid="stDataFrame"],[data-testid="stTable"]{--gdg-text-dark:#26384D;--gdg-text-medium:#53657A;--gdg-bg-cell:#FFFFFF;--gdg-bg-header:#EDF3F9;--gdg-accent-color:#2878D0}


/* Portfolio-wide accessibility repair: explicit contrast for Streamlit and BaseWeb widgets. */
:root { color-scheme: light; --portfolio-ink:#26384D; --portfolio-muted:#53657A; --portfolio-border:#D9E4EF; }
html,body,[data-testid="stAppViewContainer"],[data-testid="stMain"],.stApp{color:var(--portfolio-ink)!important}
[data-testid="stMarkdownContainer"],[data-testid="stMarkdownContainer"] p,[data-testid="stMarkdownContainer"] li,[data-testid="stWidgetLabel"],[data-testid="stWidgetLabel"] *,[data-testid="stCaptionContainer"],[data-testid="stCaptionContainer"] p,[data-testid="stMetricLabel"],[data-testid="stMetricValue"],label{color:var(--portfolio-ink)!important;opacity:1!important}
.hero,.hero *{color:#FFFFFF}.hero p{color:#E5EFFA!important}.hero .eyebrow{color:#F8D99F!important}
[data-testid="stSidebar"],[data-testid="stSidebar"] [data-testid="stSidebarContent"]{background:#FFFFFF!important;color:var(--portfolio-ink)!important}
[data-testid="stSidebar"] [data-testid="stMarkdownContainer"],[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] *,[data-testid="stSidebar"] [data-testid="stWidgetLabel"],[data-testid="stSidebar"] [data-testid="stWidgetLabel"] *,[data-testid="stSidebar"] label,[data-testid="stSidebar"] label *,[data-testid="stSidebar"] [data-testid="stCaptionContainer"],[data-testid="stSidebar"] [data-testid="stCaptionContainer"] *{color:var(--portfolio-ink)!important;opacity:1!important}
[data-testid="stSidebar"] [data-testid="stCaptionContainer"],[data-testid="stSidebar"] [data-testid="stCaptionContainer"] *{color:var(--portfolio-muted)!important}
[data-testid="stSidebar"] .product-copy strong{color:#123B70!important}[data-testid="stSidebar"] .product-copy span{color:#53657A!important}[data-testid="stSidebar"] .product-index{color:#2878D0!important}
[data-testid="stSidebar"] [data-testid="stRadio"] label p{color:#33465C!important}[data-testid="stSidebar"] [data-testid="stRadio"] label:has(input:checked) p{color:#123B70!important}
[data-testid="stSelectbox"] [data-baseweb="select"]>div,[data-testid="stMultiSelect"] [data-baseweb="select"]>div,[data-baseweb="select"]>div{background:#FFFFFF!important;color:var(--portfolio-ink)!important;border-color:var(--portfolio-border)!important}
[data-testid="stSelectbox"] [data-baseweb="select"] *,[data-testid="stMultiSelect"] [data-baseweb="select"] *,[data-baseweb="select"] input,[data-baseweb="select"] [role="combobox"]{color:var(--portfolio-ink)!important;-webkit-text-fill-color:var(--portfolio-ink)!important}
[data-baseweb="popover"],[data-baseweb="popover"]>div,[data-baseweb="menu"],ul[role="listbox"]{background:#FFFFFF!important;color:var(--portfolio-ink)!important}
[data-baseweb="popover"] *,[data-baseweb="menu"] *,[role="listbox"] *,[role="option"]{color:var(--portfolio-ink)!important;-webkit-text-fill-color:var(--portfolio-ink)!important}
[role="option"]:hover,[role="option"][aria-selected="true"]{background:#EAF3FF!important;color:#123B70!important}
[data-testid="stTextInput"] input,[data-testid="stNumberInput"] input,[data-testid="stTextArea"] textarea,[data-testid="stDateInput"] input{background:#FFFFFF!important;color:var(--portfolio-ink)!important;-webkit-text-fill-color:var(--portfolio-ink)!important;border-color:var(--portfolio-border)!important}
[data-testid="stTextInput"] input::placeholder,[data-testid="stNumberInput"] input::placeholder,[data-testid="stTextArea"] textarea::placeholder{color:#718096!important;-webkit-text-fill-color:#718096!important;opacity:1!important}
[data-testid="stAlert"]{background:#EEF6FF!important;border:1px solid #CFE0F2!important;color:#294967!important}
[data-testid="stAlert"] [data-testid="stMarkdownContainer"],[data-testid="stAlert"] [data-testid="stMarkdownContainer"] *,[data-testid="stAlert"] p,[data-testid="stAlert"] span{color:#294967!important;-webkit-text-fill-color:#294967!important;opacity:1!important}
.notice,.callout{background:#EEF6FF!important;color:#294967!important;border:1px solid #CFE0F2!important}.notice *,.callout *{color:#294967!important}
.stButton>button,.stDownloadButton>button,.stFormSubmitButton>button{background:#F1F6FC!important;color:#123B70!important;-webkit-text-fill-color:#123B70!important;border:1px solid #D5E4F3!important}
.stButton>button[kind="primary"],.stButton>button[data-testid*="primary"],.stFormSubmitButton>button[kind="primary"],[data-testid="stBaseButton-primary"]{background:#2878D0!important;color:#FFFFFF!important;-webkit-text-fill-color:#FFFFFF!important;border-color:#2878D0!important}
.stButton>button:disabled,.stDownloadButton>button:disabled{background:#F1F4F7!important;color:#7A8796!important;-webkit-text-fill-color:#7A8796!important}
[data-testid="stExpander"] summary,[data-testid="stExpander"] summary *,[data-testid="stTabs"] button[role="tab"]{color:#33465C!important;opacity:1!important}
[data-testid="stTabs"] button[role="tab"][aria-selected="true"]{color:#123B70!important}
[data-testid="stDataFrame"],[data-testid="stTable"]{--gdg-text-dark:#26384D;--gdg-text-medium:#53657A;--gdg-bg-cell:#FFFFFF;--gdg-bg-header:#EDF3F9;--gdg-accent-color:#2878D0}
[data-testid="stCode"] pre,[data-testid="stCode"] code{background:#14243A!important;color:#E7EFF8!important}

</style>
    """,
    unsafe_allow_html=True,
)

PALETTE = {"navy": "#15263d", "teal": "#0d9488", "cyan": "#42b7c8", "gold": "#d79a32", "red": "#c65a64"}
DATA = generate_enterprise_data(n=4000, seed=42)
REVENUE = generate_monthly_revenue(periods=72, seed=42)
STORE = DecisionStore()
GOVERNANCE = GovernanceStore()


def section(kicker: str, title: str, copy: str) -> None:
    st.markdown(
        f'<div class="kicker">{kicker}</div><div class="section-title">{title}</div>'
        f'<div class="section-copy">{copy}</div>',
        unsafe_allow_html=True,
    )


def money(value: float, compact: bool = False) -> str:
    if compact and abs(value) >= 1_000_000:
        return "$" + f"{value / 1_000_000:,.2f}M"
    if compact and abs(value) >= 1000:
        return "$" + f"{value / 1000:,.1f}K"
    return "$" + f"{value:,.0f}"


def render_overview() -> None:
    section("01 / EXECUTIVE INTELLIGENCE", "Enterprise performance overview", "A synthetic operating dataset used to demonstrate integrated decision analytics.")
    latest_revenue = float(REVENUE["revenue"].iloc[-1])
    columns = st.columns(5)
    columns[0].metric("Customer records", f"{len(DATA):,}")
    columns[1].metric("Average monthly spend", money(DATA["monthly_spend"].mean()))
    columns[2].metric("Average 12-month profit", money(DATA["profit_12m"].mean()))
    columns[3].metric("Observed churn rate", f"{DATA['churn'].mean():.1%}")
    columns[4].metric("Latest monthly revenue", money(latest_revenue, compact=True))

    st.markdown("### Executive decision scorecard")
    governance_summary = GOVERNANCE.summary()
    decision_records = STORE.list_runs(limit=200)
    decision_counts = pd.Series(
        [record["run_type"] for record in decision_records], dtype="object"
    ).value_counts()
    scorecards = st.columns(5)
    scorecards[0].metric("Saved decisions", f"{len(decision_records):,}")
    scorecards[1].metric("Awaiting review", f"{governance_summary['submitted']:,}")
    scorecards[2].metric("Approved", f"{governance_summary['approved']:,}")
    scorecards[3].metric("Rejected", f"{governance_summary['rejected']:,}")
    scorecards[4].metric("Governance coverage", f"{governance_summary['total'] / max(len(decision_records), 1):.0%}")
    scorecard_left, scorecard_right = st.columns([1.2, 1])
    with scorecard_left:
        if not decision_counts.empty:
            run_mix = decision_counts.rename_axis("Decision workflow").reset_index(name="Saved runs")
            chart = px.bar(
                run_mix,
                x="Decision workflow",
                y="Saved runs",
                color="Decision workflow",
                title="Decision activity by workflow",
            )
            chart.update_layout(template="portfolio_modern", height=290, showlegend=False, xaxis_title=None)
            st.plotly_chart(chart, use_container_width=True)
        else:
            st.info("No saved decision runs yet. Complete a scenario or optimisation to begin the decision register.")
    with scorecard_right:
        status_frame = pd.DataFrame(
            [{"Review status": status.title(), "Decisions": governance_summary[status]}
             for status in ["draft", "submitted", "approved", "rejected"]]
        )
        chart = px.bar(
            status_frame,
            x="Review status",
            y="Decisions",
            color="Review status",
            title="Decision approval pipeline",
        )
        chart.update_layout(template="portfolio_modern", height=290, showlegend=False, xaxis_title=None)
        st.plotly_chart(chart, use_container_width=True)
    st.caption(
        "Operating KPIs above are generated from a seeded synthetic cohort. "
        "Decision and approval indicators reflect records saved in this application's SQLite database. "
        "Governance coverage is the share of the latest 200 saved decisions with a governance record."
    )

    left, right = st.columns([1.5, 1])
    with left:
        chart = px.line(REVENUE, x="date", y="revenue", title="Monthly revenue trajectory")
        chart.update_traces(line={"color": PALETTE["teal"], "width": 3})
        chart.update_layout(template="portfolio_modern", height=360, yaxis_title="Revenue ($)", xaxis_title=None)
        st.plotly_chart(chart, use_container_width=True)
    with right:
        churn = DATA["churn"].value_counts().rename(index={0: "Retained", 1: "Churned"}).reset_index()
        churn.columns = ["Customer outcome", "Customers"]
        chart = px.pie(
            churn,
            names="Customer outcome",
            values="Customers",
            hole=0.62,
            title="Customer outcome mix",
            color="Customer outcome",
            color_discrete_map={"Retained": PALETTE["teal"], "Churned": PALETTE["gold"]},
        )
        chart.update_layout(template="portfolio_modern", height=360, legend_title=None)
        st.plotly_chart(chart, use_container_width=True)

    st.markdown("### Decision signals")
    signal_left, signal_right = st.columns(2)
    with signal_left:
        high_risk = DATA.loc[DATA["churn"] == 1, "support_tickets"].mean()
        low_risk = DATA.loc[DATA["churn"] == 0, "support_tickets"].mean()
        st.info(
            f"Churned customers averaged {high_risk:.2f} support tickets, compared with "
            f"{low_risk:.2f} among retained customers. This is an association, not a causal effect."
        )
    with signal_right:
        treatment = DATA.groupby("campaign_treatment")["profit_12m"].mean()
        st.info(
            f"Observed mean profit was {money(treatment.loc[1])} for treated customers and "
            f"{money(treatment.loc[0])} for controls. Adjusted causal analysis is available separately."
        )
    st.caption("All records and outcomes shown here are synthetic and generated with a fixed seed.")


def render_predictive() -> None:
    section("02 / PREDICTIVE INTELLIGENCE", "Customer churn risk modelling", "Train a reproducible classifier and inspect holdout performance and permutation-based feature importance.")
    st.markdown('<div class="notice">The model estimates predictive risk, not the effect of intervening on a customer. The test partition is held out from model fitting.</div>', unsafe_allow_html=True)
    if st.button("Run churn model evaluation", type="primary", use_container_width=False):
        with st.spinner("Training random forest and calculating holdout diagnostics..."):
            st.session_state["prediction_result"] = evaluate_churn_model(DATA)
    result = st.session_state.get("prediction_result")
    if not result:
        st.info("Run the model to display evaluation metrics.")
        return

    metrics = result["metrics"]
    cols = st.columns(5)
    cols[0].metric("ROC-AUC", f"{metrics['roc_auc']:.3f}")
    cols[1].metric("PR-AUC", f"{metrics['average_precision']:.3f}")
    cols[2].metric("F1 score", f"{metrics['f1']:.3f}")
    cols[3].metric("Recall", f"{metrics['recall']:.3f}")
    cols[4].metric("Brier score", f"{metrics['brier_score']:.3f}")

    left, right = st.columns([1.1, 1.2])
    with left:
        matrix = pd.DataFrame(
            result["confusion_matrix"],
            index=["Actual retained", "Actual churned"],
            columns=["Predicted retained", "Predicted churned"],
        )
        st.markdown("### Confusion matrix")
        st.dataframe(matrix, use_container_width=True)
        st.caption(f"Holdout rows: {metrics['test_rows']:,} · Threshold: 0.50")
    with right:
        st.markdown("### Permutation importance")
        chart = px.bar(
            result["feature_importance"].sort_values("importance_mean"),
            x="importance_mean",
            y="feature",
            orientation="h",
            error_x="importance_std",
        )
        chart.update_traces(marker_color=PALETTE["teal"])
        chart.update_layout(template="portfolio_modern", height=330, xaxis_title="ROC-AUC decrease", yaxis_title=None)
        st.plotly_chart(chart, use_container_width=True)

    st.download_button(
        "Download holdout predictions (CSV)",
        result["predictions"].to_csv(index=True).encode("utf-8"),
        file_name="orion_churn_holdout_predictions.csv",
        mime="text/csv",
    )


def render_causal() -> None:
    section("03 / CAUSAL INTELLIGENCE", "Campaign treatment-effect analysis", "Estimate the average treatment effect with cross-fitted AIPW and inspect overlap and covariate balance.")
    st.markdown('<div class="notice">Interpretation assumes measured pre-treatment confounders are sufficient, treatment overlap is adequate, and treatment/outcome definitions are consistent. The synthetic data are observational by construction.</div>', unsafe_allow_html=True)
    if st.button("Estimate adjusted treatment effect", type="primary"):
        with st.spinner("Cross-fitting propensity and outcome models..."):
            st.session_state["causal_result"] = estimate_treatment_effect(DATA)
    result = st.session_state.get("causal_result")
    if not result:
        st.info("Run the causal estimator to display the adjusted treatment effect.")
        return

    a, b, c, d = st.columns(4)
    a.metric("AIPW estimate", money(result["estimate"]))
    b.metric("95% interval", f"{money(result['ci_lower'])} to {money(result['ci_upper'])}")
    c.metric("Naive difference", money(result["naive_difference"]))
    d.metric("Maximum SMD after IPW", f"{result['max_abs_smd_after_ipw']:.3f}")

    balance = pd.DataFrame(
        {
            "Covariate": list(result["smd_before"]),
            "Before weighting": list(result["smd_before"].values()),
            "After IPW": [result["smd_after_ipw"][name] for name in result["smd_before"]],
        }
    ).melt(id_vars="Covariate", var_name="Adjustment", value_name="Absolute SMD")
    chart = px.bar(
        balance,
        x="Covariate",
        y="Absolute SMD",
        color="Adjustment",
        barmode="group",
        color_discrete_map={"Before weighting": PALETTE["gold"], "After IPW": PALETTE["teal"]},
        title="Covariate balance before and after inverse-probability weighting",
    )
    chart.add_hline(y=0.1, line_dash="dash", line_color=PALETTE["red"], annotation_text="0.10 reference")
    chart.update_layout(template="portfolio_modern", height=390)
    st.plotly_chart(chart, use_container_width=True)
    st.caption(
        f"Sample: {result['sample_size']:,} · Treated: {result['treated_count']:,} · "
        f"Control: {result['control_count']:,} · Propensity clipping: {result['share_clipped']:.1%}"
    )


def render_forecasting() -> None:
    section("04 / FORECASTING", "Revenue outlook", "Fit a lag-based ridge forecasting model, validate against the last 12 observed months, and inspect forecast uncertainty bands.")
    horizon = st.slider("Forecast horizon (months)", 3, 24, 12)
    if st.button("Generate revenue forecast", type="primary"):
        with st.spinner("Running chronological validation and forecasting..."):
            st.session_state["forecast_result"] = forecast_revenue(REVENUE, horizon=horizon)
    result = st.session_state.get("forecast_result")
    if not result:
        st.info("Generate a forecast to view the projection and validation metrics.")
        return

    m = result["metrics"]
    cols = st.columns(4)
    cols[0].metric("Holdout MAE", money(m["holdout_mae"]))
    cols[1].metric("Holdout RMSE", money(m["holdout_rmse"]))
    cols[2].metric("Holdout MAPE", f"{m['holdout_mape_percent']:.1f}%")
    cols[3].metric("Seasonal-naive MAE", money(m["seasonal_naive_mae"]))

    history = result["history"].tail(30)
    forecast = result["forecast"]
    chart = go.Figure()
    chart.add_trace(go.Scatter(x=history["date"], y=history["revenue"], name="Observed", line={"color": PALETTE["navy"], "width": 2.5}))
    chart.add_trace(go.Scatter(x=forecast["date"], y=forecast["upper"], mode="lines", line={"width": 0}, showlegend=False, hoverinfo="skip"))
    chart.add_trace(go.Scatter(x=forecast["date"], y=forecast["lower"], mode="lines", line={"width": 0}, fill="tonexty", fillcolor="rgba(13,148,136,0.16)", name="Approx. prediction band"))
    chart.add_trace(go.Scatter(x=forecast["date"], y=forecast["forecast"], name="Forecast", line={"color": PALETTE["teal"], "width": 3, "dash": "dash"}))
    chart.update_layout(template="portfolio_modern", title="Observed revenue and forward projection", height=430, yaxis_title="Revenue ($)")
    st.plotly_chart(chart, use_container_width=True)
    st.dataframe(forecast, use_container_width=True, hide_index=True)
    st.caption("Prediction bands are approximate residual-based intervals and are not calibrated guarantees.")


def render_bayesian() -> None:
    section("05 / BAYESIAN LAB", "Conversion experiment analysis", "Compare two conversion rates using independent Beta-Binomial posteriors and quantify the probability that variant B performs better.")
    left, right = st.columns(2)
    with left:
        st.markdown("### Control · A")
        trials_a = st.number_input("A trials", min_value=100, max_value=1_000_000, value=5000, step=100, key="trials_a")
        conversions_a = st.number_input("A conversions", min_value=0, max_value=1_000_000, value=510, step=10, key="conv_a")
    with right:
        st.markdown("### Variant · B")
        trials_b = st.number_input("B trials", min_value=100, max_value=1_000_000, value=5000, step=100, key="trials_b")
        conversions_b = st.number_input("B conversions", min_value=0, max_value=1_000_000, value=565, step=10, key="conv_b")
    if conversions_a > trials_a or conversions_b > trials_b:
        st.error("Conversions cannot exceed trials.")
        return
    result = compare_conversion_rates(int(conversions_a), int(trials_a), int(conversions_b), int(trials_b))
    a, b, c = st.columns(3)
    a.metric("Posterior conversion · A", f"{result['posterior_mean_a']:.2%}")
    b.metric("Posterior conversion · B", f"{result['posterior_mean_b']:.2%}")
    c.metric("Probability B is better", f"{result['probability_b_better']:.1%}")
    st.metric("Posterior relative lift", f"{result['relative_lift_percent']:+.2f}%")
    st.write(
        f"Posterior difference (B − A): {result['posterior_difference']:+.3%}; "
        f"95% credible interval: [{result['difference_ci_lower']:+.3%}, "
        f"{result['difference_ci_upper']:+.3%}]."
    )
    st.caption("Default prior: independent Beta(1, 1) distributions. Results depend on prior and experiment design.")


def render_scenarios() -> None:
    section("06 / SCENARIO STUDIO", "Monte Carlo operating scenarios", "Stress-test revenue and operating profit under uncertainty in growth, marketing lift, gross margin and cost inflation.")
    with st.form("scenario_form"):
        left, middle, right = st.columns(3)
        with left:
            revenue = st.number_input("Starting monthly revenue ($)", min_value=10_000, max_value=10_000_000, value=250_000, step=10_000)
            margin = st.slider("Gross margin", 0.05, 0.85, 0.34, 0.01)
        with middle:
            fixed_cost = st.number_input("Fixed monthly cost ($)", min_value=0, max_value=10_000_000, value=120_000, step=5_000)
            growth = st.slider("Expected monthly growth", -0.05, 0.08, 0.012, 0.001, format="%.3f")
        with right:
            marketing = st.slider("Marketing lift", -0.02, 0.04, 0.003, 0.001, format="%.3f")
            months = st.slider("Simulation horizon", 3, 36, 12)
        submitted = st.form_submit_button("Run 5,000 Monte Carlo simulations", type="primary")
    if submitted:
        with st.spinner("Simulating revenue and profit distributions..."):
            result = simulate_scenario(
                base_monthly_revenue=revenue,
                gross_margin=margin,
                fixed_monthly_cost=fixed_cost,
                monthly_growth_rate=growth,
                marketing_lift=marketing,
                months=months,
                simulations=5000,
            )
            st.session_state["scenario_result"] = result
            STORE.save_run("scenario", f"{months}-month Monte Carlo scenario", {"assumptions": result["assumptions"], "totals": result["totals"]})
    result = st.session_state.get("scenario_result")
    if not result:
        st.info("Configure the assumptions and run a scenario.")
        return
    totals = result["totals"]
    a, b, c = st.columns(3)
    a.metric("Median cumulative revenue", money(totals["revenue_median"], compact=True))
    b.metric("Median cumulative operating profit", money(totals["profit_median"], compact=True))
    c.metric("Probability of positive cumulative profit", f"{totals['probability_positive_profit']:.1%}")
    summary = result["summary"]
    chart = go.Figure()
    chart.add_trace(go.Scatter(x=summary["month"], y=summary["revenue_p90"], mode="lines", line={"width": 0}, showlegend=False, hoverinfo="skip"))
    chart.add_trace(go.Scatter(x=summary["month"], y=summary["revenue_p10"], mode="lines", line={"width": 0}, fill="tonexty", fillcolor="rgba(13,148,136,0.16)", name="80% simulation range"))
    chart.add_trace(go.Scatter(x=summary["month"], y=summary["revenue_median"], name="Median revenue", line={"color": PALETTE["teal"], "width": 3}))
    chart.update_layout(template="portfolio_modern", title="Monthly revenue simulation distribution", height=380, xaxis_title="Month", yaxis_title="Revenue ($)")
    st.plotly_chart(chart, use_container_width=True)
    st.dataframe(summary, use_container_width=True, hide_index=True)
    st.download_button("Download scenario summary (CSV)", summary.to_csv(index=False).encode("utf-8"), "orion_scenario_summary.csv", "text/csv")


def render_optimisation() -> None:
    section("07 / OPTIMISATION ENGINE", "Constrained resource allocation", "Allocate a fixed budget to channels to maximise expected incremental contribution subject to minimum and maximum channel shares.")
    budget = st.number_input("Available budget ($)", min_value=10_000, max_value=100_000_000, value=500_000, step=25_000)
    if st.button("Optimise allocation", type="primary"):
        with st.spinner("Solving constrained linear programme..."):
            result = optimise_budget(float(budget))
            st.session_state["optimisation_result"] = result
            STORE.save_run(
                "optimisation",
                f"Budget allocation {money(budget)}",
                {
                    "budget": result["budget"],
                    "allocated": result["allocated"],
                    "expected_contribution": result["expected_contribution"],
                    "allocation": result["allocation"].to_dict(orient="records"),
                },
            )
    result = st.session_state.get("optimisation_result")
    if not result:
        st.info("Set the available budget and run the optimiser.")
        return
    a, b, c = st.columns(3)
    a.metric("Allocated budget", money(result["allocated"], compact=True))
    b.metric("Expected contribution", money(result["expected_contribution"], compact=True))
    c.metric("Expected net contribution", money(result["expected_net_contribution"], compact=True))
    chart = px.bar(result["allocation"], x="channel", y="allocation", color="channel", title="Recommended budget allocation")
    chart.update_layout(template="portfolio_modern", height=380, showlegend=False, yaxis_title="Allocation ($)", xaxis_title=None)
    st.plotly_chart(chart, use_container_width=True)
    st.dataframe(result["allocation"], use_container_width=True, hide_index=True)
    st.caption(f"Solver: {result['solver']} · {result['solver_status']}")



def render_governance() -> None:
    section(
        "09 / ACCOUNTABILITY & APPROVAL",
        "Decision governance",
        "Assign decision ownership, submit analytical decisions for review, record approval outcomes and inspect the governance audit trail.",
    )
    st.markdown(
        '<div class="notice">This portfolio workflow records names entered by users; it does not authenticate identities or enforce organisation-wide permissions. Do not treat these entries as legally binding approvals until authentication, role-based access and protected audit storage are deployed.</div>',
        unsafe_allow_html=True,
    )
    decision_records = STORE.list_runs(limit=200)
    existing = GOVERNANCE.list_records(limit=500)
    governed_run_ids = {record["run_id"] for record in existing}
    available = [record for record in decision_records if record["run_id"] not in governed_run_ids]

    with st.expander("Register a decision for ownership and review", expanded=bool(available)):
        if not available:
            st.info("Every saved decision in the latest 200 records already has a governance entry, or there are no saved decisions yet. Create a scenario or optimisation first.")
        else:
            run_options = {record["run_id"]: record for record in available}
            run_id = st.selectbox(
                "Decision to register",
                options=list(run_options),
                format_func=lambda key: (
                    f"{run_options[key]['title']} · {run_options[key]['run_type']} · "
                    f"{run_options[key]['created_at'][:10]}"
                ),
                key="orion_governance_new_run",
            )
            owner_col, dept_col = st.columns(2)
            with owner_col:
                owner = st.text_input("Decision owner", placeholder="Responsible analyst or manager", key="orion_governance_new_owner")
            with dept_col:
                department = st.text_input("Department / business unit", placeholder="e.g. Finance, Marketing, Operations", key="orion_governance_new_department")
            if st.button("Create governance record", type="primary", key="orion_governance_create"):
                try:
                    record = GOVERNANCE.create(run_id, owner, department)
                    st.success(f"Governance record created for {record['run_id'][:8]}.")
                    st.rerun()
                except ValueError as exc:
                    st.error(str(exc))

    records = GOVERNANCE.list_records(limit=500)
    summary = GOVERNANCE.summary()
    metrics = st.columns(5)
    metrics[0].metric("Governed decisions", summary["total"])
    metrics[1].metric("Draft", summary["draft"])
    metrics[2].metric("Awaiting review", summary["submitted"])
    metrics[3].metric("Approved", summary["approved"])
    metrics[4].metric("Rejected", summary["rejected"])

    st.markdown("#### Decision register")
    if not records:
        st.info("No governance records yet. Register a saved scenario or optimisation above.")
        return

    status_filter = st.selectbox(
        "Filter approval status",
        ["All", "draft", "submitted", "approved", "rejected"],
        key="orion_governance_status_filter",
    )
    visible = records if status_filter == "All" else [
        record for record in records if record["status"] == status_filter
    ]
    st.dataframe(
        pd.DataFrame(
            [
                {
                    "Decision": item["decision_title"],
                    "Workflow": item["run_type"],
                    "Owner": item["owner"],
                    "Department": item["department"],
                    "Status": item["status"].title(),
                    "Submitted by": item["submitted_by"] or "—",
                    "Reviewer": item["reviewer"] or "—",
                    "Last updated (UTC)": item["updated_at"],
                }
                for item in visible
            ]
        ),
        use_container_width=True,
        hide_index=True,
    )

    record_options = {item["governance_id"]: item for item in visible}
    if not record_options:
        st.info("No records match this status filter.")
        return
    selected_id = st.selectbox(
        "Inspect a decision",
        options=list(record_options),
        format_func=lambda key: (
            f"{record_options[key]['decision_title']} · "
            f"{record_options[key]['status'].upper()} · "
            f"{record_options[key]['owner']}"
        ),
        key="orion_governance_selected",
    )
    selected = record_options[selected_id]
    st.markdown("#### Ownership and review actions")
    st.caption(f"Decision run: {selected['run_id']} · Created: {selected['created_at']}")
    with st.expander("Update owner or department", expanded=False):
        assign_left, assign_right = st.columns(2)
        with assign_left:
            new_owner = st.text_input("Owner", value=selected["owner"], key=f"orion_owner_{selected_id}")
        with assign_right:
            new_department = st.text_input("Department", value=selected["department"], key=f"orion_dept_{selected_id}")
        assignment_actor = st.text_input("Updated by", placeholder="Your name", key=f"orion_assignment_actor_{selected_id}")
        if st.button("Save assignment", key=f"orion_assignment_save_{selected_id}"):
            try:
                GOVERNANCE.update_assignment(selected_id, new_owner, new_department, assignment_actor)
                st.success("Decision assignment updated.")
                st.rerun()
            except ValueError as exc:
                st.error(str(exc))

    action_options = {
        "draft": ["submitted"],
        "submitted": ["approved", "rejected"],
        "rejected": ["draft"],
        "approved": [],
    }[selected["status"]]
    if action_options:
        target = st.selectbox(
            "Next workflow status",
            action_options,
            format_func=lambda value: value.title(),
            key=f"orion_governance_target_{selected_id}",
        )
        actor = st.text_input(
            "Action performed by",
            placeholder="Enter reviewer / submitter name",
            key=f"orion_governance_actor_{selected_id}",
        )
        review_note = st.text_area(
            "Review note / rationale",
            placeholder="Record why the decision is being submitted, approved, rejected or returned for revision.",
            max_chars=1000,
            key=f"orion_governance_note_{selected_id}",
        )
        if st.button(
            f"Record {target.title()}",
            type="primary",
            key=f"orion_governance_transition_{selected_id}",
        ):
            try:
                GOVERNANCE.transition(selected_id, target, actor, review_note)
                st.success(f"Decision status updated to {target}.")
                st.rerun()
            except ValueError as exc:
                st.error(str(exc))
    else:
        st.success("This decision is approved and locked against reassignment or further status changes.")

    if selected["review_note"]:
        st.markdown("#### Latest review rationale")
        st.info(selected["review_note"])

    st.markdown("#### Governance audit trail")
    events = GOVERNANCE.list_events(selected_id, limit=200)
    if events:
        st.dataframe(
            pd.DataFrame(
                [
                    {
                        "Action": event["action"].replace("_", " ").title(),
                        "Actor (self-reported)": event["actor"],
                        "Occurred (UTC)": event["occurred_at"],
                        "Details": json.dumps(event["details"], sort_keys=True),
                    }
                    for event in events
                ]
            ),
            use_container_width=True,
            hide_index=True,
        )
    else:
        st.info("No audit events are recorded for this decision.")


def render_archive() -> None:
    section(
        "08 / DECISION GOVERNANCE",
        "Decision archive",
        "Search, compare and export historical scenario simulations, optimisation runs and analytical decisions.",
    )
    records = STORE.list_runs(limit=200)
    if not records:
        st.markdown(
            """
            <div class="panel" style="padding:26px 24px;border:1px solid #dce6ee;border-radius:16px;background:linear-gradient(135deg,#ffffff,#f1f7f8)">
              <div style="font-size:11px;letter-spacing:.16em;font-weight:800;color:#087b78">YOUR DECISION HISTORY STARTS HERE</div>
              <h3 style="margin:10px 0 8px;color:#17243a;font-size:23px">No saved decisions yet</h3>
              <p style="margin:0;color:#607286;line-height:1.7">Run a Monte Carlo scenario or optimise a resource allocation. ORION will save the assumptions and results here so you can review, compare and export them later.</p>
              <div style="display:flex;flex-wrap:wrap;gap:9px;margin-top:17px">
                <span style="padding:7px 10px;border-radius:20px;background:#e8f4f2;color:#176d69;font-size:11px">Searchable history</span>
                <span style="padding:7px 10px;border-radius:20px;background:#e8f4f2;color:#176d69;font-size:11px">Scenario comparisons</span>
                <span style="padding:7px 10px;border-radius:20px;background:#e8f4f2;color:#176d69;font-size:11px">Excel exports</span>
                <span style="padding:7px 10px;border-radius:20px;background:#e8f4f2;color:#176d69;font-size:11px">Executive reports</span>
              </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        st.markdown("#### Create your first archived decision")
        st.caption("Choose a workflow below. When you complete a run, return here to inspect and export its saved results.")
        empty_left, empty_right = st.columns(2)
        with empty_left:
            st.markdown("**Monte Carlo scenario**")
            st.caption("Test revenue, margin, growth and cost assumptions across simulated outcomes.")
            st.button(
                "Open Scenario Studio",
                type="primary",
                use_container_width=True,
                key="orion_archive_empty_scenario",
                on_click=lambda: st.session_state.update({"orion_workspace_page": "Scenario Studio"}),
            )
        with empty_right:
            st.markdown("**Resource optimisation**")
            st.caption("Allocate a budget under explicit channel constraints and save the resulting decision.")
            st.button(
                "Open Optimisation Engine",
                use_container_width=True,
                key="orion_archive_empty_optimisation",
                on_click=lambda: st.session_state.update({"orion_workspace_page": "Optimisation Engine"}),
            )
        st.divider()
        empty_metrics = st.columns(3)
        empty_metrics[0].metric("Archived decisions", "0")
        empty_metrics[1].metric("Scenario comparisons", "0")
        empty_metrics[2].metric("Optimisation runs", "0")
        st.info("The archive is empty because no scenario or optimisation has been saved in this application's current SQLite database. No sample or fabricated decision records have been inserted.")
        return

    all_types = sorted({str(record["run_type"]) for record in records})
    filter_left, filter_middle, filter_right = st.columns([1.2, 1, 1.4])
    with filter_left:
        search = st.text_input(
            "Search title or run ID",
            placeholder="Search decision history...",
            key="orion_archive_search",
        )
    with filter_middle:
        selected_type = st.selectbox(
            "Run type",
            ["All"] + all_types,
            key="orion_archive_type",
        )
    dates = pd.to_datetime([record["created_at"] for record in records], utc=True).date
    with filter_right:
        selected_dates = st.date_input(
            "Created between",
            value=(min(dates), max(dates)),
            key="orion_archive_dates",
        )

    filtered = records
    if selected_type != "All":
        filtered = [record for record in filtered if record["run_type"] == selected_type]
    if search.strip():
        term = search.strip().lower()
        filtered = [
            record for record in filtered
            if term in str(record["title"]).lower() or term in str(record["run_id"]).lower()
        ]
    if isinstance(selected_dates, tuple) and len(selected_dates) == 2:
        start_date, end_date = selected_dates
        filtered = [
            record for record in filtered
            if start_date <= pd.to_datetime(record["created_at"], utc=True).date() <= end_date
        ]

    filtered_details = [
        detail for detail in (STORE.get_run(record["run_id"]) for record in filtered)
        if detail is not None
    ]
    summary = summarise_decision_runs(filtered_details)
    scenario_rows = decision_scenario_comparison_rows(filtered_details)
    optimisation_rows = decision_optimisation_rows(filtered_details)

    kpis = st.columns(4)
    kpis[0].metric("Matching decisions", f"{len(filtered_details):,}")
    kpis[1].metric("Scenario records", f"{sum(record['run_type'] in {'scenario', 'scenario_comparison'} for record in filtered_details):,}")
    kpis[2].metric("Optimisation runs", f"{sum(record['run_type'] == 'optimisation' for record in filtered_details):,}")
    kpis[3].metric("Available history", f"{len(records):,}")

    if not filtered_details:
        st.warning("No decision runs match these filters. Adjust the search, type or date range.")
        return

    st.markdown("#### Historical decision register")
    st.dataframe(summary, use_container_width=True, hide_index=True)
    st.caption("The archive stores run metadata and analytical outputs. It does not contain uploaded raw customer records unless explicitly included in a separate report export.")

    if not scenario_rows.empty:
        st.markdown("#### Scenario comparison")
        st.caption("Compare median outcomes and uncertainty ranges. Compare runs only when their horizons, simulation counts, data and assumptions are sufficiently aligned.")
        st.dataframe(scenario_rows, use_container_width=True, hide_index=True)
        if len(scenario_rows) > 1:
            comparison_chart = px.bar(
                scenario_rows,
                x="Scenario",
                y="Median profit",
                color="Scenario",
                error_y=scenario_rows["P90 profit"] - scenario_rows["Median profit"],
                error_y_minus=scenario_rows["Median profit"] - scenario_rows["P10 profit"],
                title="Scenario cumulative profit · median and 10th–90th percentile",
            )
            comparison_chart.update_layout(
                template="portfolio_modern",
                height=390,
                showlegend=False,
                xaxis_title=None,
                yaxis_title="Cumulative profit ($)",
            )
            st.plotly_chart(comparison_chart, use_container_width=True)

    if not optimisation_rows.empty:
        st.markdown("#### Optimisation allocation history")
        st.dataframe(optimisation_rows, use_container_width=True, hide_index=True)

    st.markdown("#### Export selected decision history")
    selected_ids = st.multiselect(
        "Choose decision runs to include",
        options=[record["run_id"] for record in filtered_details],
        format_func=lambda run_id: next(
            f"{record['title']} · {record['run_type']} · {record['created_at'][:10]}"
            for record in filtered_details if record["run_id"] == run_id
        ),
        key="orion_archive_export_selection",
    )
    if selected_ids:
        selected_details = [
            detail for detail in (STORE.get_run(run_id) for run_id in selected_ids)
            if detail is not None
        ]
        workbook = build_decision_archive_workbook(selected_details)
        html_report = build_decision_archive_html_report(selected_details)
        export_left, export_right = st.columns(2)
        with export_left:
            st.download_button(
                "Download archive Excel workbook",
                workbook,
                file_name="orion_decision_archive.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                use_container_width=True,
                key="orion_archive_download_xlsx",
            )
        with export_right:
            st.download_button(
                "Download executive archive report",
                html_report.encode("utf-8"),
                file_name="orion_decision_archive_report.html",
                mime="text/html",
                use_container_width=True,
                key="orion_archive_download_html",
            )
        detail_ids = [record["run_id"] for record in selected_details]
        selected_detail_id = st.selectbox(
            "Inspect selected run details",
            options=detail_ids,
            format_func=lambda run_id: next(
                record["title"] for record in selected_details if record["run_id"] == run_id
            ),
            key="orion_archive_detail_selection",
        )
        with st.expander("Open full saved decision payload"):
            st.json(STORE.get_run(selected_detail_id))
    else:
        st.info("Select one or more records to generate an Excel workbook and executive archive report.")


def render_data_workbench() -> None:
    """Interactive data-quality, predictive benchmarking and causal-analysis workspace."""
    section(
        "09 / DATA & MODEL STUDIO",
        "Customer data workbench",
        "Inspect a customer cohort, review data quality, compare predictive models and run causal analysis when the required fields are available.",
    )
    st.markdown(
        '<div class="notice">Uploads stay in the current session unless you explicitly save them to the local SQLite dataset library. The reference database is not encrypted; use synthetic or authorised non-sensitive data only. Required fields are validated; no missing values are silently imputed and no outliers are automatically removed.</div>',
        unsafe_allow_html=True,
    )

    dataset_store = DatasetStore()
    source = st.radio(
        "Dataset source",
        ["Built-in synthetic cohort", "Upload CSV / XLSX", "Saved dataset library"],
        horizontal=True,
        key="orion_workbench_source",
    )
    selected_saved_dataset_id = None
    if source == "Upload CSV / XLSX":
        uploaded = st.file_uploader(
            "Choose a customer dataset",
            type=["csv", "xlsx"],
            help="Maximum 10 MB, 25,000 rows and 60 columns.",
            key="orion_workbench_upload",
        )
        if uploaded is None and "orion_uploaded_customer_data" not in st.session_state:
            st.info("Upload a CSV or XLSX customer cohort to begin. You can also switch to the built-in synthetic cohort.")
            return
        if uploaded is not None:
            try:
                uploaded_frame = read_customer_upload(uploaded.name, uploaded.getvalue())
                st.session_state["orion_uploaded_customer_data"] = uploaded_frame
                st.session_state["orion_uploaded_customer_name"] = uploaded.name
            except (ValueError, UnicodeDecodeError, OSError, ImportError) as exc:
                st.error(f"Dataset validation failed: {exc}")
                return
        frame = st.session_state.get("orion_uploaded_customer_data")
        if frame is None:
            st.info("Upload a valid customer cohort to continue.")
            return
        data = frame.copy()
        dataset_name = str(st.session_state.get("orion_uploaded_customer_name", "Uploaded cohort"))
    elif source == "Saved dataset library":
        saved_datasets = dataset_store.list_datasets(limit=50)
        if not saved_datasets:
            st.info("Your local dataset library is empty. Upload a validated CSV/XLSX dataset and save it to the library first.")
            return
        dataset_options = {item["dataset_id"]: item for item in saved_datasets}
        selected_saved_dataset_id = st.selectbox(
            "Choose a saved dataset",
            options=list(dataset_options),
            format_func=lambda dataset_id: (
                f"{dataset_options[dataset_id]['filename']} · "
                f"v{dataset_options[dataset_id]['version_number']} · "
                f"{dataset_options[dataset_id]['row_count']:,} rows · "
                f"{dataset_options[dataset_id]['created_at'][:10]}"
            ),
            key="orion_saved_dataset_selection",
        )
        saved_record = dataset_store.get_dataset(selected_saved_dataset_id)
        if saved_record is None:
            st.error("The selected dataset is no longer available in the local library.")
            return
        metadata, data = saved_record
        dataset_name = str(metadata["filename"])
    else:
        data = DATA.copy()
        dataset_name = "Built-in synthetic cohort"

    if source == "Upload CSV / XLSX":
        st.markdown("#### Save and version this dataset")
        saved_groups_for_upload = dataset_store.list_dataset_groups(limit=100)
        version_mode = st.radio(
            "Dataset collection",
            ["Create a new collection", "Add a new version to an existing collection"],
            horizontal=True,
            key="orion_dataset_version_mode",
        )
        selected_group_id = None
        if version_mode == "Add a new version to an existing collection":
            if not saved_groups_for_upload:
                st.info("There are no existing dataset collections. Create a new collection first.")
            else:
                group_options = {item["dataset_group_id"]: item for item in saved_groups_for_upload}
                selected_group_id = st.selectbox(
                    "Choose the dataset collection",
                    options=list(group_options),
                    format_func=lambda group_id: (
                        f"{group_options[group_id]['filename']} · "
                        f"latest v{group_options[group_id]['version_number']} · "
                        f"{group_options[group_id]['version_count']} versions"
                    ),
                    key="orion_dataset_version_group",
                )
        version_description = st.text_input(
            "Version description",
            placeholder="e.g. December refresh, corrected customer segments, new reporting period",
            max_chars=500,
            key="orion_dataset_version_description",
        )
        if st.button(
            "Save dataset version",
            type="secondary",
            key="orion_save_uploaded_dataset",
            disabled=version_mode == "Add a new version to an existing collection" and not saved_groups_for_upload,
        ):
            try:
                saved_metadata = dataset_store.save_dataset(
                    dataset_name,
                    data,
                    dataset_group_id=selected_group_id,
                    description=version_description,
                    source_type=Path(dataset_name).suffix.lower().lstrip(".") or "upload",
                )
                st.session_state["orion_saved_upload_signature"] = str(pd.util.hash_pandas_object(data, index=True).sum())
                st.session_state["orion_saved_upload_id"] = saved_metadata["dataset_id"]
                st.success(
                    f"Saved {saved_metadata['filename']} as version "
                    f"v{saved_metadata['version_number']} "
                    f"({saved_metadata['dataset_id'][:8]})."
                )
            except ValueError as exc:
                st.warning(str(exc))

    signature = str(pd.util.hash_pandas_object(data, index=True).sum())
    if st.session_state.get("orion_workbench_signature") != signature:
        st.session_state["orion_workbench_signature"] = signature
        st.session_state.pop("orion_workbench_models", None)
        st.session_state.pop("orion_workbench_causal", None)

    st.caption(f"Active dataset: **{dataset_name}** · {len(data):,} records · {len(data.columns)} columns")
    numeric_columns = [
        column for column in data.select_dtypes(include="number").columns
        if column not in {"churn"}
    ]
    numeric_summary = []
    for column in numeric_columns:
        values = data[column].astype(float)
        q1 = float(values.quantile(0.25))
        q3 = float(values.quantile(0.75))
        iqr = q3 - q1
        outlier_count = int(((values < q1 - 1.5 * iqr) | (values > q3 + 1.5 * iqr)).sum())
        numeric_summary.append(
            {
                "Field": column,
                "Minimum": float(values.min()),
                "Median": float(values.median()),
                "Mean": float(values.mean()),
                "Maximum": float(values.max()),
                "Missing values": int(data[column].isna().sum()),
                "IQR outlier flags": outlier_count,
            }
        )

    missing = data.isna().sum()
    missing_total = int(missing.sum())
    duplicate_ids = (
        int(data["customer_id"].duplicated().sum())
        if "customer_id" in data.columns else 0
    )
    churn_counts = data["churn"].value_counts().sort_index()
    minority_share = float(churn_counts.min() / len(data))
    outlier_total = sum(item["IQR outlier flags"] for item in numeric_summary)

    metrics = st.columns(4)
    metrics[0].metric("Customer records", f"{len(data):,}")
    metrics[1].metric("Observed churn rate", f"{data['churn'].mean():.1%}")
    metrics[2].metric("Missing values", f"{missing_total:,}")
    metrics[3].metric("IQR outlier flags", f"{outlier_total:,}")

    analytics_tab, quality_tab, model_tab, causal_tab, preview_tab, library_tab, report_tab = st.tabs(
        [
            "Analytics explorer",
            "Data quality",
            "Model comparison",
            "Causal analysis",
            "Preview & export",
            "Dataset library",
            "Executive reporting",
        ]
    )
    with analytics_tab:
        st.markdown("#### Interactive cohort explorer")
        st.caption("Explore relationships in the active dataset. Charts use the selected dataset directly; large cohorts are sampled for browser responsiveness.")
        available_numeric = [
            column for column in data.select_dtypes(include="number").columns
            if column != "customer_id"
        ]
        if len(available_numeric) >= 2:
            left, right, third = st.columns(3)
            with left:
                x_field = st.selectbox("X-axis", available_numeric, index=available_numeric.index("tenure_months") if "tenure_months" in available_numeric else 0, key="orion_explorer_x")
            with right:
                y_default = available_numeric.index("monthly_spend") if "monthly_spend" in available_numeric else min(1, len(available_numeric) - 1)
                y_field = st.selectbox("Y-axis", available_numeric, index=y_default, key="orion_explorer_y")
            with third:
                colour_options = [column for column in ["churn", "campaign_treatment", "discount_exposure"] if column in data.columns]
                colour_field = st.selectbox("Colour by", ["None"] + colour_options, key="orion_explorer_colour")
            chart_data = data
            if len(chart_data) > 5000:
                chart_data = chart_data.sample(n=5000, random_state=42)
                st.caption("Showing a reproducible 5,000-record sample for the scatter plot.")
            chart = px.scatter(
                chart_data,
                x=x_field,
                y=y_field,
                color=None if colour_field == "None" else colour_field,
                opacity=0.62,
                title=f"{y_field} by {x_field}",
                color_discrete_sequence=[PALETTE["teal"], PALETTE["gold"], PALETTE["cyan"]],
                hover_data=[column for column in ["customer_id", "churn"] if column in chart_data.columns],
            )
            chart.update_layout(template="portfolio_modern", height=420)
            st.plotly_chart(chart, use_container_width=True)
            segment_candidates = [
                column for column in ["churn", "campaign_treatment", "discount_exposure"]
                if column in data.columns
            ]
            if segment_candidates:
                segment_field = st.selectbox(
                    "Segment summary",
                    segment_candidates,
                    key="orion_explorer_segment",
                )
                aggregations = {"Customers": ("customer_id", "count")}
                if "monthly_spend" in data.columns:
                    aggregations["Average monthly spend"] = ("monthly_spend", "mean")
                if "churn" in data.columns:
                    aggregations["Churn rate"] = ("churn", "mean")
                segment_summary = data.groupby(segment_field, dropna=False).agg(**aggregations).reset_index()
                st.dataframe(segment_summary, use_container_width=True, hide_index=True)
        else:
            st.info("At least two numeric fields are required for the interactive scatter explorer.")

    with quality_tab:
        left, right = st.columns([1, 1.35])
        with left:
            outcomes = churn_counts.rename(index={0: "Retained", 1: "Churned"}).rename_axis("Customer outcome").reset_index(name="Customers")
            chart = px.pie(
                outcomes,
                names="Customer outcome",
                values="Customers",
                hole=0.62,
                title="Customer class balance",
                color="Customer outcome",
                color_discrete_map={"Retained": PALETTE["teal"], "Churned": PALETTE["gold"]},
            )
            chart.update_layout(template="portfolio_modern", height=330, legend_title=None)
            st.plotly_chart(chart, use_container_width=True)
            st.metric("Duplicate customer IDs", f"{duplicate_ids:,}")
        with right:
            st.markdown("#### Numeric field diagnostics")
            st.dataframe(
                pd.DataFrame(numeric_summary),
                use_container_width=True,
                hide_index=True,
            )
            if missing_total:
                st.warning("Missing values were detected. Review the field-level counts below; the workbench does not impute them.")
                st.dataframe(
                    missing[missing > 0].rename("Missing values").reset_index(names="Field"),
                    use_container_width=True,
                    hide_index=True,
                )
            else:
                st.success("No missing values detected in the active dataset.")
        if minority_share < 0.10:
            st.warning("The minority target class is below 10%. Review class-sensitive metrics and the reliability of stratified evaluation.")
        if outlier_total:
            st.info(f"{outlier_total:,} IQR outlier flags were detected across numeric fields. These are review flags, not automatic exclusion rules.")
        st.caption("IQR flags may overlap across fields. No records have been removed or winsorised.")

    with model_tab:
        st.markdown("#### Predictive model benchmark")
        st.caption("Three classifiers use the same stratified holdout. ROC-AUC is the selection criterion; inspect precision, recall and Brier score as complementary measures.")
        if st.button("Run three-model comparison", type="primary", key="orion_workbench_run_models"):
            with st.spinner("Training logistic regression, random forest and gradient boosting..."):
                try:
                    st.session_state["orion_workbench_models"] = compare_churn_models(data)
                except ValueError as exc:
                    st.error(f"Model comparison could not run: {exc}")
        result = st.session_state.get("orion_workbench_models")
        if result:
            st.success(f"Best holdout model by ROC-AUC: {result['best_model']}")
            st.dataframe(pd.DataFrame(result["models"]), use_container_width=True, hide_index=True)
            left, right = st.columns([1.15, 1])
            with left:
                chart = px.bar(
                    result["feature_importance"].sort_values("importance_mean"),
                    x="importance_mean",
                    y="feature",
                    orientation="h",
                    error_x="importance_std",
                    title="Permutation feature importance",
                )
                chart.update_traces(marker_color=PALETTE["teal"])
                chart.update_layout(template="portfolio_modern", height=340, xaxis_title="ROC-AUC decrease", yaxis_title=None)
                st.plotly_chart(chart, use_container_width=True)
            with right:
                matrix = pd.DataFrame(
                    result["confusion_matrix"],
                    index=["Actual retained", "Actual churned"],
                    columns=["Predicted retained", "Predicted churned"],
                )
                st.markdown("#### Confusion matrix")
                st.dataframe(matrix, use_container_width=True)
                st.metric("Holdout records", f"{result['holdout_rows']:,}")
            st.download_button(
                "Download customer-level holdout risk (CSV)",
                result["predictions"].to_csv(index=False).encode("utf-8"),
                file_name="orion_customer_churn_risk.csv",
                mime="text/csv",
                key="orion_workbench_download_predictions",
            )
            st.caption("Holdout predictions are model-evaluation outputs, not guaranteed future outcomes or a basis for automated adverse decisions.")
        else:
            st.info("Run the comparison to evaluate all three classifiers on the active cohort.")

    with causal_tab:
        st.markdown("#### Adjusted campaign treatment effect")
        causal_required = set(COVARIATES + ["profit_12m", "campaign_treatment"])
        missing_causal = sorted(causal_required - set(data.columns))
        if missing_causal:
            st.warning(f"Causal analysis is unavailable because these fields are missing: {', '.join(missing_causal)}.")
        else:
            st.markdown(
                '<div class="notice">AIPW estimates require conditional exchangeability, positivity, consistency and correctly measured pre-treatment covariates. Observational data cannot establish these assumptions by itself.</div>',
                unsafe_allow_html=True,
            )
            if st.button("Run cross-fitted AIPW analysis", type="primary", key="orion_workbench_run_causal"):
                with st.spinner("Estimating treatment and outcome models and bootstrapping the interval..."):
                    try:
                        st.session_state["orion_workbench_causal"] = estimate_treatment_effect(data)
                    except ValueError as exc:
                        st.error(f"Causal analysis could not run: {exc}")
            causal_result = st.session_state.get("orion_workbench_causal")
            if causal_result:
                cols = st.columns(4)
                cols[0].metric("AIPW estimate", money(causal_result["estimate"]))
                cols[1].metric("95% interval", f"{causal_result['ci_lower']:,.1f} to {causal_result['ci_upper']:,.1f}")
                cols[2].metric("Naive difference", money(causal_result["naive_difference"]))
                cols[3].metric("Maximum SMD after IPW", f"{causal_result['max_abs_smd_after_ipw']:.3f}")
                balance = pd.DataFrame(
                    {
                        "Covariate": list(causal_result["smd_before"].keys()),
                        "Before weighting": list(causal_result["smd_before"].values()),
                        "After IPW": list(causal_result["smd_after_ipw"].values()),
                    }
                ).melt(id_vars="Covariate", var_name="Adjustment", value_name="Absolute SMD")
                chart = px.bar(
                    balance,
                    x="Covariate",
                    y="Absolute SMD",
                    color="Adjustment",
                    barmode="group",
                    title="Covariate balance before and after weighting",
                )
                chart.update_layout(template="portfolio_modern", height=360)
                st.plotly_chart(chart, use_container_width=True)
                st.caption(
                    f"Sample: {causal_result['sample_size']:,} · Treated: {causal_result['treated_count']:,} · "
                    f"Control: {causal_result['control_count']:,} · Propensity clipping: {causal_result['share_clipped']:.1%}"
                )

    with library_tab:
        st.markdown("#### Versioned dataset library")
        st.caption(
            "Each collection retains immutable versions, SHA-256 content and schema fingerprints, "
            "descriptions and a dataset activity log. The local SQLite reference database is not encrypted; "
            "use synthetic or authorised non-sensitive data only."
        )
        library_groups = dataset_store.list_dataset_groups(limit=100)
        if library_groups:
            library_frame = pd.DataFrame(
                [
                    {
                        "Collection": item["filename"],
                        "Latest version": f"v{item['version_number']}",
                        "Versions": item["version_count"],
                        "Rows": item["row_count"],
                        "Columns": len(item["columns"]),
                        "Source": item["source_type"],
                        "Latest update (UTC)": item["created_at"],
                        "Content SHA-256": item["content_sha256"][:16] + "…",
                    }
                    for item in library_groups
                ]
            )
            st.dataframe(library_frame, use_container_width=True, hide_index=True)

            group_options = {item["dataset_group_id"]: item for item in library_groups}
            selected_group_id = st.selectbox(
                "Inspect dataset collection",
                options=list(group_options),
                format_func=lambda group_id: (
                    f"{group_options[group_id]['filename']} · "
                    f"{group_options[group_id]['version_count']} versions"
                ),
                key="orion_dataset_history_group",
            )
            version_history = dataset_store.list_dataset_versions(selected_group_id)
            history_frame = pd.DataFrame(
                [
                    {
                        "Version": f"v{item['version_number']}",
                        "Dataset ID": item["dataset_id"],
                        "Saved (UTC)": item["created_at"],
                        "Rows": item["row_count"],
                        "Columns": len(item["columns"]),
                        "Description": item["description"],
                        "Content SHA-256": item["content_sha256"],
                        "Schema SHA-256": item["schema_sha256"],
                    }
                    for item in version_history
                ]
            )
            st.markdown("#### Immutable version history")
            st.dataframe(history_frame, use_container_width=True, hide_index=True)

            if len(version_history) >= 2:
                version_labels = {
                    item["dataset_id"]: f"v{item['version_number']} · {item['created_at']}"
                    for item in version_history
                }
                compare_ids = st.multiselect(
                    "Select two versions to compare",
                    options=list(version_labels),
                    default=[item["dataset_id"] for item in version_history[:2]],
                    format_func=lambda dataset_id: version_labels[dataset_id],
                    max_selections=2,
                    key="orion_dataset_version_compare",
                )
                if len(compare_ids) == 2:
                    selected_versions = [
                        next(item for item in version_history if item["dataset_id"] == dataset_id)
                        for dataset_id in compare_ids
                    ]
                    older, newer = sorted(selected_versions, key=lambda item: item["version_number"])
                    delta = int(newer["row_count"]) - int(older["row_count"])
                    comparison = pd.DataFrame(
                        [
                            {"Check": "Version sequence", "Earlier": f"v{older['version_number']}", "Later": f"v{newer['version_number']}", "Result": "Compared"},
                            {"Check": "Record count", "Earlier": older["row_count"], "Later": newer["row_count"], "Result": f"{delta:+,} rows"},
                            {"Check": "Schema fingerprint", "Earlier": older["schema_sha256"][:16], "Later": newer["schema_sha256"][:16], "Result": "Unchanged" if older["schema_sha256"] == newer["schema_sha256"] else "Schema changed"},
                            {"Check": "Content fingerprint", "Earlier": older["content_sha256"][:16], "Later": newer["content_sha256"][:16], "Result": "Identical" if older["content_sha256"] == newer["content_sha256"] else "Content changed"},
                        ]
                    )
                    st.markdown("#### Version comparison")
                    st.dataframe(comparison, use_container_width=True, hide_index=True)

            st.markdown("#### Dataset activity log")
            audit_events = dataset_store.list_audit_events(selected_group_id, limit=100)
            if audit_events:
                st.dataframe(
                    pd.DataFrame(
                        [
                            {
                                "Activity": event["action"],
                                "Occurred (UTC)": event["occurred_at"],
                                "Version details": json.dumps(event["details"], sort_keys=True),
                            }
                            for event in audit_events
                        ]
                    ),
                    use_container_width=True,
                    hide_index=True,
                )
            else:
                st.info("No dataset activity events are recorded for this collection.")

            st.markdown("#### Version retention")
            delete_options = {
                item["dataset_id"]: item
                for item in version_history
            }
            delete_id = st.selectbox(
                "Select a version to delete",
                options=list(delete_options),
                format_func=lambda dataset_id: (
                    f"v{delete_options[dataset_id]['version_number']} · "
                    f"{delete_options[dataset_id]['filename']}"
                ),
                key="orion_delete_dataset_selection",
            )
            confirm_delete = st.checkbox(
                "I understand this permanently deletes the selected dataset version.",
                key="orion_confirm_delete_dataset",
            )
            if st.button(
                "Delete selected version",
                type="secondary",
                disabled=not confirm_delete,
                key="orion_delete_saved_dataset",
            ):
                if dataset_store.delete_dataset(delete_id):
                    st.success("Dataset version deleted. Its deletion event remains in the activity log.")
                    st.rerun()
                else:
                    st.warning("The selected version was not found.")
        else:
            st.info(
                "No dataset collections yet. Upload a validated CSV/XLSX file in Data Workbench, "
                "then save it as a new collection to start version history."
            )

    with report_tab:
        st.markdown("#### Executive analytics report")
        st.caption("Create a print-friendly report or a multi-sheet Excel workbook from the active dataset and any completed model or causal analysis.")
        quality_report = pd.DataFrame(
            {
                "Field": list(data.columns),
                "Data type": [str(data[column].dtype) for column in data.columns],
                "Missing values": [int(data[column].isna().sum()) for column in data.columns],
                "Unique values": [int(data[column].nunique(dropna=True)) for column in data.columns],
            }
        )
        headline_metrics = {
            "Dataset": dataset_name,
            "Customer records": f"{len(data):,}",
            "Fields": f"{len(data.columns):,}",
            "Observed churn rate": f"{data['churn'].mean():.1%}",
            "Missing values": f"{missing_total:,}",
            "Duplicate customer IDs": f"{duplicate_ids:,}",
            "IQR outlier flags": f"{outlier_total:,}",
            "Causal analysis available": "Yes" if set(COVARIATES + ["profit_12m", "campaign_treatment"]).issubset(data.columns) else "No",
        }
        model_report = st.session_state.get("orion_workbench_models")
        causal_report = st.session_state.get("orion_workbench_causal")
        st.write("**Report contents**")
        st.markdown(
            "- Executive summary and dataset metadata\n"
            "- Field-level missing-value and uniqueness checks\n"
            "- Numeric distributions and IQR outlier flags\n"
            "- Predictive benchmark and feature importance, if run\n"
            "- Customer-level holdout risk, if run\n"
            "- AIPW estimate and covariate balance, if run"
        )
        include_raw = st.checkbox(
            "Include the full customer-level dataset in the Excel workbook",
            value=False,
            help="Off by default. Only include raw records if you are authorised to export them and can store the file securely.",
            key="orion_report_include_raw_data",
        )
        if include_raw:
            st.warning("The Excel workbook will contain customer-level records. Confirm you have permission to export and protect this file.")
        report_html = build_executive_html_report(
            dataset_name=dataset_name,
            headline_metrics=headline_metrics,
            quality_summary=quality_report,
            model_result=model_report,
            causal_result=causal_report,
        )
        workbook_bytes = build_analysis_workbook(
            dataset_name=dataset_name,
            dataset=data,
            quality_summary=quality_report,
            headline_metrics=headline_metrics,
            model_result=model_report,
            causal_result=causal_report,
            include_customer_data=include_raw,
        )
        left, right = st.columns(2)
        with left:
            st.download_button(
                "Download executive HTML report",
                report_html.encode("utf-8"),
                file_name="orion_executive_analytics_report.html",
                mime="text/html",
                use_container_width=True,
                key="orion_download_html_report",
            )
        with right:
            st.download_button(
                "Download Excel analysis workbook",
                workbook_bytes,
                file_name="orion_analysis_workbook.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                use_container_width=True,
                key="orion_download_excel_report",
            )
        st.caption("Open the HTML report in a browser and use Print → Save as PDF if a PDF copy is required. The HTML report never includes raw customer-level records.")

    with preview_tab:
        st.markdown("#### Customer cohort preview")
        st.dataframe(data.head(100), use_container_width=True, hide_index=True)
        st.download_button(
            "Download active dataset (CSV)",
            data.to_csv(index=False).encode("utf-8"),
            file_name="orion_active_customer_dataset.csv",
            mime="text/csv",
            key="orion_workbench_download_dataset",
        )
        st.caption("Only the first 100 records are displayed. CSV export contains the active in-session dataset.")


# Optional OIDC sign-in and role-based navigation.
# Enable only after configuring Streamlit's [auth] secrets and [orion.users] allowlist.
ORION_CONFIG = st.secrets.get("orion", {})
AUTH_REQUIRED = str(
    os.getenv("ORION_REQUIRE_LOGIN", ORION_CONFIG.get("require_login", False))
).strip().lower() in {"1", "true", "yes"}
ALL_PAGES = [
    "Executive Overview",
    "Predictive Intelligence",
    "Data Workbench",
    "Causal Intelligence",
    "Forecasting",
    "Bayesian Lab",
    "Scenario Studio",
    "Optimisation Engine",
    "Decision Archive",
    "Decision Governance",
]
ROLE_PAGES = {
    "admin": ALL_PAGES,
    "analyst": [
        "Executive Overview", "Predictive Intelligence", "Data Workbench",
        "Causal Intelligence", "Forecasting", "Bayesian Lab",
        "Scenario Studio", "Optimisation Engine", "Decision Archive",
    ],
    "approver": [
        "Executive Overview", "Decision Archive", "Decision Governance",
    ],
    "viewer": ["Executive Overview", "Decision Archive"],
}

CURRENT_IDENTITY = {
    "email": "portfolio-demo@orion.local",
    "role": "admin",
    "organization": "Portfolio demonstration",
}

if AUTH_REQUIRED:
    if not st.user.is_logged_in:
        st.markdown(
            """
            <div class="hero">
              <div class="eyebrow">SECURE WORKSPACE · ORION AI</div>
              <h1>Sign in to your decision workspace</h1>
              <p>Use your organisation's configured identity provider to access authorised analytics and governance workspaces.</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        st.button("Continue with organisation sign-in", type="primary", on_click=st.login)
        st.caption("Access is restricted to email addresses explicitly assigned in the ORION user allowlist.")
        st.stop()

    signed_in_email = str(st.user.get("email", "")).strip().lower()
    user_directory = ORION_CONFIG.get("users", {})
    configured_user = user_directory.get(signed_in_email)
    if not isinstance(configured_user, dict):
        st.error("Your identity is authenticated, but this account has not been assigned access to ORION AI.")
        st.button("Sign out", on_click=st.logout)
        st.stop()

    assigned_role = str(configured_user.get("role", "")).strip().lower()
    if assigned_role not in ROLE_PAGES:
        st.error("Your ORION account has an invalid role assignment. Contact the workspace administrator.")
        st.button("Sign out", on_click=st.logout)
        st.stop()

    CURRENT_IDENTITY = {
        "email": signed_in_email,
        "role": assigned_role,
        "organization": str(configured_user.get("organization", "Unassigned organisation")),
    }
    VISIBLE_PAGES = ROLE_PAGES[assigned_role]
else:
    VISIBLE_PAGES = ALL_PAGES

if st.session_state.get("orion_workspace_page") not in VISIBLE_PAGES:
    st.session_state["orion_workspace_page"] = VISIBLE_PAGES[0]


with st.sidebar:
    st.markdown(
        """<div class="product-brand"><div class="product-mark">◇</div><div class="product-copy"><strong>ORION AI</strong><span>ENTERPRISE DECISION INTELLIGENCE</span></div><div class="product-index">10</div></div>""",
        unsafe_allow_html=True,
    )
    st.caption("ENTERPRISE DECISION INTELLIGENCE")
    st.divider()
    page = st.radio(
        "Workspace",
        VISIBLE_PAGES,
        label_visibility="collapsed",
        key="orion_workspace_page",
    )
    st.divider()
    st.caption("PLATFORM STATUS")
    st.markdown("**Data:** synthetic · seeded")
    st.markdown("**Analytics:** local execution")
    st.markdown("**Persistence:** SQLite")
    st.caption("No paid API key required.")
    if AUTH_REQUIRED:
        st.divider()
        st.caption("SIGNED-IN WORKSPACE")
        st.markdown(f"**{CURRENT_IDENTITY['email']}**")
        st.caption(f"{CURRENT_IDENTITY['organization']} · {CURRENT_IDENTITY['role'].title()}")
        st.button("Sign out", use_container_width=True, on_click=st.logout, key="orion_sign_out")

st.markdown(
    """<div class="product-topbar">
      <div class="product-topbar__left">
        <span class="product-topbar__mark">◇</span>
        <span class="product-topbar__identity">
          <strong>ORION AI</strong>
          <small>ENTERPRISE DECISION INTELLIGENCE</small>
        </span>
      </div>
      <div class="product-topbar__right">
        <span class="product-topbar__tag"><span class="product-topbar__dot"></span> INTERACTIVE WORKSPACE</span>
        <span class="product-topbar__index">PORTFOLIO / 10 OF 10</span>
      </div>
    </div>""",
    unsafe_allow_html=True,
)

st.markdown(
    """
    <section class="hero">
      <div class="eyebrow">ENTERPRISE DECISION INTELLIGENCE · CAUSAL ANALYTICS</div>
      <h1>ORION AI</h1>
      <p>Turn operating data into defensible decisions through predictive modelling, treatment-effect
      estimation, Bayesian uncertainty, scenario simulation and constrained optimisation.</p>
      <div class="chips"><span>Predictive intelligence</span><span>Causal inference</span><span>Bayesian analytics</span>
      <span>Monte Carlo simulation</span><span>Resource optimisation</span></div>
    </section>
    """,
    unsafe_allow_html=True,
)

PAGES = {
    "Executive Overview": render_overview,
    "Predictive Intelligence": render_predictive,
    "Data Workbench": render_data_workbench,
    "Causal Intelligence": render_causal,
    "Forecasting": render_forecasting,
    "Bayesian Lab": render_bayesian,
    "Scenario Studio": render_scenarios,
    "Optimisation Engine": render_optimisation,
    "Decision Archive": render_archive,
    "Decision Governance": render_governance,
}
PAGES[page]()

st.markdown(
    '<div class="footer"><strong>ORION AI</strong> · Enterprise Decision Intelligence · v1.0.0<br>'
    "Reproducible analytics · Explicit uncertainty · Human-led decisions</div>",
    unsafe_allow_html=True,
)
