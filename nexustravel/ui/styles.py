"""Premium dark-theme CSS for NexusTravel — glassmorphism, agent colors, thought stream."""

AGENT_COLORS: dict[str, str] = {
    "flights": "#58A6FF",
    "hotels": "#BC8CFF",
    "activities": "#3FB950",
    "coordinator": "#D29922",
    "budget": "#F85149",
    "validator": "#39D2C0",
    "critic": "#39D2C0",
    "logistics": "#F97316",
}

AGENT_NAMES: dict[str, str] = {
    "flights": "SkyScan",
    "hotels": "StayFinder",
    "activities": "Places",
    "coordinator": "Coordinator",
    "budget": "Budget",
    "validator": "Validator",
    "critic": "Critic",
    "logistics": "Logistics",
}

PHASE_META: dict[str, tuple[str, str]] = {
    "data_gathering": ("Phase 1", "Retrieval"),
    "planning": ("Phase 2", "Drafting"),
    "validation": ("Phase 3", "Validation"),
    "compromise": ("Phase 4", "Resolution"),
}

CUSTOM_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700;800&display=swap');
@import url('https://fonts.googleapis.com/css2?family=Fira+Code:wght@400;500;600&display=swap');
@import url('https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;500;600&display=swap');

/* ── Hide Streamlit Chrome ────────────────────────────────── */
#MainMenu {visibility: hidden !important;}
footer {visibility: hidden !important;}
header[data-testid="stHeader"] {display: none !important; height: 0 !important;}
div[data-testid="stDecoration"] {display: none !important;}
div[data-testid="stToolbar"] {display: none !important;}

/* Hide Material icon text that leaks through (keyboard_double, arrow, etc.) */
button[data-testid="stBaseButton-headerNoPadding"] {display: none !important;}
button[kind="header"] {display: none !important;}
.stDeployButton {display: none !important;}

/* Fix sidebar collapse button icon leaking as text */
section[data-testid="stSidebar"] button[data-testid="stSidebarNavCollapseButton"],
section[data-testid="stSidebar"] button[data-testid="stSidebarCollapseButton"] {
    font-size: 0 !important;
    color: transparent !important;
}
section[data-testid="stSidebar"] button[data-testid="stSidebarNavCollapseButton"] svg,
section[data-testid="stSidebar"] button[data-testid="stSidebarCollapseButton"] svg {
    font-size: 1rem !important;
    color: var(--text-muted) !important;
}

/* Hide any raw icon text that appears as material symbol names */
[data-testid="stSidebar"] [data-testid="collapsedControl"] {
    font-size: 0 !important;
    color: transparent !important;
}
[data-testid="collapsedControl"] span {
    font-size: 0 !important;
}
[data-testid="collapsedControl"] svg {
    width: 20px !important;
    height: 20px !important;
}

/* Hide Streamlit error action links (Ask ChatGPT, Ask Google, Copy) */
.stException [data-testid="stNotificationContentActions"] {display: none !important;}
div[data-testid="stException"] a {display: none !important;}
.stAlert a[href*="chatgpt"], .stAlert a[href*="google"] {display: none !important;}

/* ── CSS Variables ─────────────────────────────────────────── */
:root {
    --bg-base: #09090b;
    --bg-elevated: #111114;
    --bg-surface: #16161a;
    --bg-card: rgba(255, 255, 255, 0.03);
    --bg-card-hover: rgba(255, 255, 255, 0.055);
    --border-subtle: rgba(255, 255, 255, 0.06);
    --border-default: rgba(255, 255, 255, 0.1);
    --border-hover: rgba(255, 255, 255, 0.18);
    --text-primary: #ECECEF;
    --text-secondary: #A0A0AB;
    --text-muted: #63636e;
    --accent-blue: #58A6FF;
    --accent-green: #3FB950;
    --accent-red: #F85149;
    --accent-amber: #D29922;
    --accent-purple: #BC8CFF;
    --accent-teal: #39D2C0;
    --glass-bg: rgba(255, 255, 255, 0.03);
    --glass-border: rgba(255, 255, 255, 0.1);
    --glass-blur: blur(12px);
    --radius-sm: 8px;
    --radius-md: 12px;
    --radius-lg: 16px;
    --radius-xl: 20px;
    --font-sans: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', system-ui, sans-serif;
    --font-mono: 'Fira Code', 'JetBrains Mono', 'Cascadia Code', 'SF Mono', monospace;
}

/* ── Global ────────────────────────────────────────────────── */
.stApp {
    background: var(--bg-base) !important;
    background-image:
        radial-gradient(ellipse 80% 60% at 50% -20%, rgba(88, 166, 255, 0.08), transparent),
        radial-gradient(ellipse 60% 50% at 80% 50%, rgba(188, 140, 255, 0.05), transparent),
        radial-gradient(ellipse 50% 40% at 20% 80%, rgba(63, 185, 80, 0.04), transparent) !important;
    background-attachment: fixed !important;
    font-family: var(--font-sans) !important;
    color: var(--text-primary) !important;
}

.stApp *, .stApp p, .stApp li, .stApp span, .stApp div, .stApp label {
    font-family: var(--font-sans) !important;
}

h1, h2, h3, h4, h5, h6 {
    font-family: var(--font-sans) !important;
    color: var(--text-primary) !important;
    letter-spacing: -0.03em;
    font-weight: 600;
}

/* ── Sidebar ───────────────────────────────────────────────── */
section[data-testid="stSidebar"] {
    background: linear-gradient(180deg, #0d0d10 0%, #111116 100%) !important;
    border-right: 1px solid rgba(255, 255, 255, 0.06) !important;
    padding-top: 0 !important;
    width: 380px !important;
    min-width: 380px !important;
}

section[data-testid="stSidebar"] > div:first-child {
    background: transparent !important;
    padding-top: 0 !important;
    width: 380px !important;
}

/* ── Sidebar Brand ─────────────────────────────────────────── */
.sidebar-brand {
    padding: 28px 24px 20px 24px;
    border-bottom: 1px solid rgba(255, 255, 255, 0.06);
    margin-bottom: 24px;
    position: relative;
}

.sidebar-brand::after {
    content: '';
    position: absolute;
    bottom: -1px;
    left: 20px;
    width: 40px;
    height: 2px;
    background: linear-gradient(90deg, var(--accent-blue), var(--accent-purple));
    border-radius: 1px;
}

.sidebar-brand-title {
    font-size: 1.3rem;
    font-weight: 800;
    letter-spacing: -0.04em;
    background: linear-gradient(135deg, #58A6FF, #BC8CFF);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
    background-clip: text;
    line-height: 1.2;
}

.sidebar-brand-sub {
    font-family: var(--font-mono);
    font-size: 0.65rem;
    color: var(--text-muted);
    letter-spacing: 0.06em;
    margin-top: 4px;
    text-transform: uppercase;
}

/* ── Sidebar Section Labels ────────────────────────────────── */
.sidebar-section-label {
    font-family: var(--font-mono);
    font-size: 0.65rem;
    font-weight: 600;
    color: var(--text-muted);
    text-transform: uppercase;
    letter-spacing: 0.12em;
    padding: 18px 0 8px 0;
    margin-top: 6px;
}

/* ── Sidebar Route Visual ──────────────────────────────────── */
.sidebar-route-labels {
    display: none;
}

/* ── Sidebar Inputs ────────────────────────────────────────── */
section[data-testid="stSidebar"] label {
    color: var(--text-muted) !important;
    font-family: var(--font-mono) !important;
    font-weight: 600 !important;
    font-size: 0.62rem !important;
    text-transform: uppercase !important;
    letter-spacing: 0.1em !important;
}

section[data-testid="stSidebar"] .stTextInput > div > div {
    background: rgba(255, 255, 255, 0.04) !important;
    border: 1px solid rgba(255, 255, 255, 0.08) !important;
    border-radius: 10px !important;
    color: var(--text-primary) !important;
    transition: all 0.2s cubic-bezier(0.4, 0, 0.2, 1) !important;
}

section[data-testid="stSidebar"] .stTextInput > div > div:focus-within {
    border-color: rgba(88, 166, 255, 0.4) !important;
    box-shadow: 0 0 0 3px rgba(88, 166, 255, 0.08) !important;
    background: rgba(255, 255, 255, 0.06) !important;
}

section[data-testid="stSidebar"] .stNumberInput > div > div {
    background: rgba(255, 255, 255, 0.04) !important;
    border: 1px solid rgba(255, 255, 255, 0.08) !important;
    border-radius: 10px !important;
    color: var(--text-primary) !important;
    transition: all 0.2s cubic-bezier(0.4, 0, 0.2, 1) !important;
}

section[data-testid="stSidebar"] .stNumberInput > div > div:focus-within {
    border-color: rgba(88, 166, 255, 0.4) !important;
    box-shadow: 0 0 0 3px rgba(88, 166, 255, 0.08) !important;
}

section[data-testid="stSidebar"] .stSelectbox > div > div {
    background: rgba(255, 255, 255, 0.04) !important;
    border: 1px solid rgba(255, 255, 255, 0.08) !important;
    border-radius: 10px !important;
    color: var(--text-primary) !important;
    transition: all 0.2s cubic-bezier(0.4, 0, 0.2, 1) !important;
}

section[data-testid="stSidebar"] .stSelectbox > div > div:focus-within {
    border-color: rgba(88, 166, 255, 0.4) !important;
    box-shadow: 0 0 0 3px rgba(88, 166, 255, 0.08) !important;
}

section[data-testid="stSidebar"] .stDateInput > div > div {
    background: rgba(255, 255, 255, 0.04) !important;
    border: 1px solid rgba(255, 255, 255, 0.08) !important;
    border-radius: 10px !important;
    color: var(--text-primary) !important;
    transition: all 0.2s cubic-bezier(0.4, 0, 0.2, 1) !important;
}

section[data-testid="stSidebar"] .stDateInput > div > div:focus-within {
    border-color: rgba(88, 166, 255, 0.4) !important;
    box-shadow: 0 0 0 3px rgba(88, 166, 255, 0.08) !important;
}

section[data-testid="stSidebar"] input {
    color: var(--text-primary) !important;
    font-size: 0.88rem !important;
}

section[data-testid="stSidebar"] input::placeholder {
    color: var(--text-muted) !important;
    font-style: italic !important;
}

section[data-testid="stSidebar"] hr {
    border-color: rgba(255, 255, 255, 0.04) !important;
    margin: 12px 0 !important;
}

/* ── Sidebar Slider ────────────────────────────────────────── */
section[data-testid="stSidebar"] div[data-testid="stSlider"] > div > div > div > div {
    background: linear-gradient(90deg, var(--accent-blue), var(--accent-purple)) !important;
}

section[data-testid="stSidebar"] div[data-testid="stSlider"] [role="slider"] {
    background: #fff !important;
    border: 2px solid var(--accent-blue) !important;
    box-shadow: 0 0 10px rgba(88, 166, 255, 0.3) !important;
    width: 18px !important;
    height: 18px !important;
    top: -6px !important;
}

section[data-testid="stSidebar"] div[data-testid="stSlider"] > div > div > div {
    background: rgba(255, 255, 255, 0.1) !important;
    height: 6px !important;
    border-radius: 3px !important;
}

section[data-testid="stSidebar"] .stSlider [data-testid="stTickBarMin"],
section[data-testid="stSidebar"] .stSlider [data-testid="stTickBarMax"] {
    color: var(--text-muted) !important;
    font-family: var(--font-mono) !important;
    font-size: 0.7rem !important;
}

/* ── Sidebar Multiselect ───────────────────────────────────── */
section[data-testid="stSidebar"] .stMultiSelect > div > div {
    background: rgba(255, 255, 255, 0.04) !important;
    border: 1px solid rgba(255, 255, 255, 0.08) !important;
    border-radius: 10px !important;
}

section[data-testid="stSidebar"] .stMultiSelect > div > div:focus-within {
    border-color: rgba(88, 166, 255, 0.4) !important;
    box-shadow: 0 0 0 3px rgba(88, 166, 255, 0.08) !important;
}

section[data-testid="stSidebar"] span[data-baseweb="tag"] {
    background: rgba(88, 166, 255, 0.12) !important;
    border: 1px solid rgba(88, 166, 255, 0.2) !important;
    color: var(--accent-blue) !important;
    border-radius: 6px !important;
    font-family: var(--font-mono) !important;
    font-size: 0.7rem !important;
}

/* ── Sidebar Submit Button ─────────────────────────────────── */
section[data-testid="stSidebar"] button[kind="primaryFormSubmit"],
section[data-testid="stSidebar"] [data-testid="stFormSubmitButton"] button {
    background: linear-gradient(135deg, #58A6FF 0%, #BC8CFF 100%) !important;
    border: none !important;
    border-radius: 12px !important;
    color: #FFFFFF !important;
    font-weight: 700 !important;
    font-size: 0.88rem !important;
    letter-spacing: 0.03em !important;
    padding: 12px 24px !important;
    margin-top: 8px !important;
    transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1) !important;
    box-shadow: 0 4px 20px rgba(88, 166, 255, 0.25),
                0 0 0 0 rgba(88, 166, 255, 0) !important;
    position: relative !important;
    overflow: hidden !important;
}

section[data-testid="stSidebar"] button[kind="primaryFormSubmit"]:hover,
section[data-testid="stSidebar"] [data-testid="stFormSubmitButton"] button:hover {
    box-shadow: 0 6px 30px rgba(88, 166, 255, 0.4),
                0 0 0 2px rgba(88, 166, 255, 0.15) !important;
    transform: translateY(-2px) !important;
}

section[data-testid="stSidebar"] button[kind="primaryFormSubmit"]:active,
section[data-testid="stSidebar"] [data-testid="stFormSubmitButton"] button:active {
    transform: translateY(0px) !important;
    box-shadow: 0 2px 12px rgba(88, 166, 255, 0.3) !important;
}

/* ── Sidebar Footer ────────────────────────────────────────── */
.sidebar-footer {
    padding: 16px 20px;
    margin-top: 24px;
    border-top: 1px solid rgba(255, 255, 255, 0.04);
}

.sidebar-footer-text {
    font-family: var(--font-mono);
    font-size: 0.58rem;
    color: rgba(255, 255, 255, 0.15);
    letter-spacing: 0.04em;
    line-height: 1.6;
    text-align: center;
}

/* ── Sidebar Form Border ───────────────────────────────────── */
section[data-testid="stSidebar"] [data-testid="stForm"] {
    border: none !important;
    padding: 0 12px !important;
}

/* ── Sidebar element spacing ──────────────────────────────── */
section[data-testid="stSidebar"] .stTextInput,
section[data-testid="stSidebar"] .stNumberInput,
section[data-testid="stSidebar"] .stSelectbox,
section[data-testid="stSidebar"] .stDateInput,
section[data-testid="stSidebar"] .stSlider,
section[data-testid="stSidebar"] .stMultiSelect {
    margin-bottom: 4px !important;
}

/* ── Fix Expander Arrow Overlap ───────────────────────────── */
details[data-testid="stExpander"] summary {
    gap: 8px !important;
    display: flex !important;
    align-items: center !important;
    color: var(--text-secondary) !important;
    font-weight: 500 !important;
    padding: 10px 16px !important;
}

details[data-testid="stExpander"] summary span[data-testid="stMarkdownContainer"] {
    flex: 1 !important;
    min-width: 0 !important;
    overflow: hidden !important;
}

details[data-testid="stExpander"] summary svg {
    flex-shrink: 0 !important;
    width: 16px !important;
    height: 16px !important;
    min-width: 16px !important;
}

details[data-testid="stExpander"] summary > span:first-child {
    font-size: 0 !important;
    color: transparent !important;
    width: 16px !important;
    height: 16px !important;
    overflow: hidden !important;
    flex-shrink: 0 !important;
    display: inline-flex !important;
    align-items: center !important;
    justify-content: center !important;
}
details[data-testid="stExpander"] summary > span:first-child svg {
    font-size: 16px !important;
    width: 16px !important;
    height: 16px !important;
    color: var(--text-muted) !important;
}

details[data-testid="stExpander"] {
    background: rgba(255, 255, 255, 0.03) !important;
    border: 1px solid rgba(255, 255, 255, 0.06) !important;
    border-radius: 10px !important;
}

details[data-testid="stExpander"] > div {
    background: rgba(255, 255, 255, 0.02) !important;
    border-top: 1px solid rgba(255, 255, 255, 0.04) !important;
}

/* ── Glassmorphism Card ───────────────────────────────────── */
.glass-card {
    background: var(--glass-bg);
    backdrop-filter: var(--glass-blur);
    -webkit-backdrop-filter: var(--glass-blur);
    border: 1px solid var(--glass-border);
    border-radius: var(--radius-lg);
    padding: 22px 26px;
    margin: 10px 0;
    transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
}

.glass-card:hover {
    background: var(--bg-card-hover);
    border-color: var(--border-hover);
    box-shadow: 0 8px 32px rgba(0, 0, 0, 0.3);
    transform: translateY(-1px);
}

.glass-card h4 {
    margin: 0 0 10px 0;
    color: var(--text-primary);
    font-weight: 600;
    font-size: 1.05rem;
}

.glass-card .card-price {
    font-size: 1.4rem;
    font-weight: 700;
    font-variant-numeric: tabular-nums;
}

.glass-card .card-meta {
    color: var(--text-secondary);
    font-size: 0.82rem;
    line-height: 1.6;
}

.glass-card .card-row {
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 16px;
}

/* ── Phase Tracker ─────────────────────────────────────────── */
.phase-tracker {
    display: flex;
    align-items: center;
    justify-content: center;
    gap: 0;
    padding: 24px 16px 28px 16px;
    width: 100%;
    background: var(--glass-bg);
    backdrop-filter: var(--glass-blur);
    -webkit-backdrop-filter: var(--glass-blur);
    border: 1px solid var(--glass-border);
    border-radius: var(--radius-lg);
}

.phase-step {
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 8px;
    min-width: 110px;
    position: relative;
}

.phase-dot {
    width: 16px;
    height: 16px;
    border-radius: 50%;
    border: 2px solid var(--text-muted);
    background: transparent;
    transition: all 0.4s cubic-bezier(0.4, 0, 0.2, 1);
}

.phase-step.active .phase-dot {
    border-color: var(--accent-blue);
    background: var(--accent-blue);
    box-shadow: 0 0 16px rgba(88, 166, 255, 0.6), 0 0 40px rgba(88, 166, 255, 0.2);
    animation: phase-pulse 2s ease-in-out infinite;
}

.phase-step.complete .phase-dot {
    border-color: var(--accent-green);
    background: var(--accent-green);
    box-shadow: 0 0 10px rgba(63, 185, 80, 0.4);
}

.phase-num {
    font-size: 0.68rem;
    font-weight: 700;
    color: var(--text-muted);
    text-transform: uppercase;
    letter-spacing: 0.08em;
}

.phase-step.active .phase-num { color: var(--accent-blue); }
.phase-step.complete .phase-num { color: var(--accent-green); }

.phase-name {
    font-size: 0.78rem;
    color: var(--text-muted);
    font-weight: 400;
}

.phase-step.active .phase-name { color: var(--text-secondary); }
.phase-step.complete .phase-name { color: var(--text-secondary); }

.phase-connector {
    flex: 1;
    height: 2px;
    background: var(--text-muted);
    opacity: 0.2;
    margin: 0 6px;
    margin-bottom: 32px;
    max-width: 90px;
}

.phase-connector.complete {
    background: var(--accent-green);
    opacity: 0.7;
}

.phase-connector.active {
    background: linear-gradient(90deg, var(--accent-green), var(--accent-blue));
    opacity: 0.7;
}

@keyframes phase-pulse {
    0%, 100% { box-shadow: 0 0 16px rgba(88, 166, 255, 0.6), 0 0 40px rgba(88, 166, 255, 0.2); }
    50% { box-shadow: 0 0 24px rgba(88, 166, 255, 0.9), 0 0 60px rgba(88, 166, 255, 0.3); }
}

/* ── Thought Stream Container ─────────────────────────────── */
.thought-stream {
    padding: 8px 0;
}

/* ── Phase Header (bold status message) ──────────────────── */
.thought-phase-title {
    font-size: 0.88rem;
    font-weight: 600;
    color: var(--text-primary);
    padding: 14px 4px 6px 4px;
    line-height: 1.5;
}

.thought-phase-title:first-child {
    padding-top: 4px;
}

/* ── Collapsible Agent Group ─────────────────────────────── */
.thought-group {
    margin: 2px 0;
}

.thought-group summary {
    display: flex;
    align-items: center;
    gap: 8px;
    padding: 5px 4px;
    cursor: pointer;
    list-style: none;
    font-size: 0.82rem;
    color: #8b949e;
    transition: color 0.15s;
    user-select: none;
}

.thought-group summary::-webkit-details-marker { display: none; }

.thought-group summary::before {
    content: '\203A';
    font-size: 1rem;
    font-weight: 600;
    color: #484f58;
    transition: transform 0.2s;
    display: inline-block;
    width: 12px;
    text-align: center;
    flex-shrink: 0;
}

.thought-group[open] summary::before {
    transform: rotate(90deg);
}

.thought-group summary:hover {
    color: var(--text-secondary);
}

.thought-group-icon {
    font-size: 0.82rem;
    flex-shrink: 0;
    opacity: 0.7;
}

.thought-group-label {
    flex: 1;
}

.thought-group-status {
    font-size: 0.75rem;
    color: #484f58;
    font-family: var(--font-mono);
    flex-shrink: 0;
}

.thought-group-body {
    padding: 2px 0 6px 24px;
    border-left: 1px solid rgba(255, 255, 255, 0.05);
    margin-left: 5px;
}

/* ── Individual Thought Line ─────────────────────────────── */
.thought-line {
    display: flex;
    align-items: baseline;
    gap: 8px;
    padding: 3px 0;
    font-size: 0.8rem;
    color: #6e7681;
    line-height: 1.5;
    animation: thought-fade-in 0.25s ease;
}

.thought-line-icon {
    flex-shrink: 0;
    font-size: 0.72rem;
    opacity: 0.5;
    width: 14px;
    text-align: center;
}

.thought-line-text {
    flex: 1;
}

.thought-line-meta {
    flex-shrink: 0;
    font-size: 0.72rem;
    font-family: var(--font-mono);
    color: #484f58;
}

.thought-line.error {
    color: #f85149;
}

.thought-line.error .thought-line-icon {
    opacity: 0.8;
}

/* ── Completion Checkmark ────────────────────────────────── */
.thought-done {
    display: flex;
    align-items: center;
    gap: 8px;
    padding: 5px 4px;
    font-size: 0.82rem;
    color: #8b949e;
}

.thought-done-icon {
    width: 18px;
    height: 18px;
    border-radius: 50%;
    border: 1.5px solid #3fb950;
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 0.65rem;
    color: #3fb950;
    flex-shrink: 0;
}

/* ── Results Container (bordered list) ───────────────────── */
.thought-results {
    border: 1px solid rgba(255, 255, 255, 0.06);
    border-radius: 10px;
    margin: 4px 0 6px 24px;
    overflow: hidden;
}

.thought-result-item {
    display: flex;
    align-items: center;
    gap: 10px;
    padding: 7px 14px;
    border-bottom: 1px solid rgba(255, 255, 255, 0.04);
    font-size: 0.78rem;
    color: #8b949e;
}

.thought-result-item:last-child {
    border-bottom: none;
}

.thought-result-icon {
    font-size: 0.72rem;
    opacity: 0.6;
    flex-shrink: 0;
}

.thought-result-name {
    flex: 1;
    color: var(--text-secondary);
}

.thought-result-detail {
    font-family: var(--font-mono);
    font-size: 0.72rem;
    color: #484f58;
    flex-shrink: 0;
}

/* ── Phase Separator ─────────────────────────────────────── */
.thought-separator {
    border: none;
    height: 0;
    margin: 6px 0;
}

/* ── Thinking Spinner (dotted circle) ────────────────────── */
.thinking-pulse {
    display: inline-flex;
    align-items: center;
    padding: 6px 4px;
}

.thinking-pulse .spinner-ring {
    width: 18px;
    height: 18px;
    border: 2px dotted #D29922;
    border-radius: 50%;
    animation: spinner-rotate 2s linear infinite;
}

@keyframes spinner-rotate {
    from { transform: rotate(0deg); }
    to { transform: rotate(360deg); }
}

@keyframes thought-fade-in {
    from { opacity: 0; }
    to { opacity: 1; }
}

/* ── Severity Badges ───────────────────────────────────────── */
.severity-badge {
    display: inline-block;
    padding: 3px 12px;
    border-radius: 20px;
    font-family: var(--font-mono);
    font-size: 0.68rem;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.06em;
}

.severity-badge.critical {
    color: var(--accent-red);
    border: 1px solid rgba(248, 81, 73, 0.3);
    background: rgba(248, 81, 73, 0.08);
    box-shadow: 0 0 12px rgba(248, 81, 73, 0.1);
    animation: badge-glow-red 3s ease-in-out infinite;
}

.severity-badge.warning {
    color: var(--accent-amber);
    border: 1px solid rgba(210, 153, 34, 0.3);
    background: rgba(210, 153, 34, 0.08);
}

.severity-badge.pass {
    color: var(--accent-green);
    border: 1px solid rgba(63, 185, 80, 0.3);
    background: rgba(63, 185, 80, 0.08);
    box-shadow: 0 0 12px rgba(63, 185, 80, 0.08);
}

.severity-badge.minor {
    color: var(--text-secondary);
    border: 1px solid var(--border-subtle);
    background: rgba(255, 255, 255, 0.02);
}

@keyframes badge-glow-red {
    0%, 100% { box-shadow: 0 0 12px rgba(248, 81, 73, 0.1); }
    50% { box-shadow: 0 0 20px rgba(248, 81, 73, 0.25); }
}

/* ── Verdict Indicators ────────────────────────────────────── */
.verdict-pass { color: var(--accent-green); font-weight: 700; }
.verdict-warn { color: var(--accent-amber); font-weight: 700; }
.verdict-fail { color: var(--accent-red); font-weight: 700; }

/* ── Metric Cards ──────────────────────────────────────────── */
div[data-testid="stMetric"] {
    background: var(--glass-bg) !important;
    backdrop-filter: var(--glass-blur) !important;
    -webkit-backdrop-filter: var(--glass-blur) !important;
    border: 1px solid var(--glass-border) !important;
    border-radius: var(--radius-md) !important;
    padding: 18px 22px !important;
}

div[data-testid="stMetric"] label {
    color: var(--text-muted) !important;
    font-weight: 600 !important;
    font-size: 0.7rem !important;
    text-transform: uppercase !important;
    letter-spacing: 0.08em !important;
}

div[data-testid="stMetric"] [data-testid="stMetricValue"] {
    font-weight: 700 !important;
    font-variant-numeric: tabular-nums !important;
    color: var(--text-primary) !important;
}

/* ── Tab Styling ───────────────────────────────────────────── */
.stTabs [data-baseweb="tab-list"] {
    gap: 4px !important;
    background: var(--bg-surface) !important;
    border-radius: var(--radius-md) !important;
    padding: 4px !important;
    border: 1px solid var(--border-subtle) !important;
}

.stTabs [data-baseweb="tab"] {
    border-radius: var(--radius-sm) !important;
    padding: 8px 20px !important;
    font-weight: 500 !important;
    font-size: 0.82rem !important;
    color: var(--text-muted) !important;
    transition: all 0.2s !important;
}

.stTabs [data-baseweb="tab"]:hover {
    color: var(--text-secondary) !important;
}

.stTabs [aria-selected="true"] {
    background: rgba(255, 255, 255, 0.05) !important;
    color: var(--text-primary) !important;
}

/* ── Vertical Timeline ─────────────────────────────────────── */
.timeline {
    position: relative;
    padding-left: 36px;
}

.timeline::before {
    content: '';
    position: absolute;
    left: 14px;
    top: 0;
    bottom: 0;
    width: 2px;
    background: linear-gradient(180deg, var(--accent-blue), var(--accent-purple), var(--accent-green));
    opacity: 0.4;
    border-radius: 1px;
}

.timeline-day {
    position: relative;
    margin-bottom: 24px;
}

.timeline-day::before {
    content: '';
    position: absolute;
    left: -26px;
    top: 22px;
    width: 12px;
    height: 12px;
    border-radius: 50%;
    background: var(--accent-blue);
    border: 2px solid var(--bg-base);
    box-shadow: 0 0 12px rgba(88, 166, 255, 0.4);
}

.timeline-day-card {
    background: var(--glass-bg);
    backdrop-filter: var(--glass-blur);
    -webkit-backdrop-filter: var(--glass-blur);
    border: 1px solid var(--glass-border);
    border-radius: var(--radius-lg);
    padding: 20px 24px;
    transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
}

.timeline-day-card:hover {
    background: var(--bg-card-hover);
    border-color: var(--border-hover);
    box-shadow: 0 8px 32px rgba(0, 0, 0, 0.25);
}

.timeline-day-header {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 16px;
    padding-bottom: 12px;
    border-bottom: 1px solid var(--border-subtle);
}

.timeline-day-title {
    font-weight: 700;
    font-size: 1rem;
    color: var(--text-primary);
    letter-spacing: -0.01em;
}

.timeline-day-meta {
    display: flex;
    gap: 12px;
    align-items: center;
}

.timeline-day-cost {
    font-family: var(--font-mono);
    font-weight: 600;
    font-variant-numeric: tabular-nums;
    color: var(--accent-green);
    font-size: 0.88rem;
}

.timeline-day-weather {
    font-size: 0.78rem;
    color: var(--text-muted);
}

.timeline-activity {
    display: flex;
    gap: 14px;
    padding: 10px 0;
    border-bottom: 1px solid rgba(255, 255, 255, 0.04);
    align-items: flex-start;
    font-size: 0.86rem;
}

.timeline-activity:last-child {
    border-bottom: none;
    padding-bottom: 0;
}

.timeline-activity-time {
    flex-shrink: 0;
    min-width: 110px;
    font-family: var(--font-mono);
    font-weight: 500;
    color: var(--accent-blue);
    font-variant-numeric: tabular-nums;
    font-size: 0.82rem;
}

.timeline-activity-info {
    flex: 1;
}

.timeline-activity-title {
    color: var(--text-primary);
    font-weight: 500;
}

.timeline-activity-cat {
    color: var(--text-muted);
    font-size: 0.78rem;
    margin-top: 2px;
}

.timeline-activity-cost {
    flex-shrink: 0;
    font-family: var(--font-mono);
    color: var(--accent-green);
    font-weight: 600;
    font-variant-numeric: tabular-nums;
    font-size: 0.84rem;
}

/* ── Weather Row ───────────────────────────────────────────── */
.weather-row {
    display: flex;
    align-items: center;
    gap: 16px;
    padding: 12px 18px;
    border-radius: var(--radius-sm);
    background: var(--glass-bg);
    backdrop-filter: var(--glass-blur);
    -webkit-backdrop-filter: var(--glass-blur);
    border: 1px solid var(--glass-border);
    margin: 5px 0;
    font-size: 0.86rem;
}

.weather-row .day-label {
    min-width: 110px;
    font-weight: 600;
    color: var(--text-primary);
}

.weather-row .condition {
    min-width: 100px;
    color: var(--text-secondary);
}

.weather-row .temp-high { color: var(--accent-red); font-weight: 600; }
.weather-row .temp-low { color: var(--accent-blue); font-weight: 600; }
.weather-row .precip { color: var(--text-muted); font-size: 0.8rem; }

/* ── Iteration Card ────────────────────────────────────────── */
.iter-card {
    background: var(--glass-bg);
    backdrop-filter: var(--glass-blur);
    -webkit-backdrop-filter: var(--glass-blur);
    border: 1px solid var(--glass-border);
    border-radius: var(--radius-md);
    padding: 18px 22px;
    margin: 8px 0;
    transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
}

.iter-card:hover {
    background: var(--bg-card-hover);
    border-color: var(--border-hover);
}

.iter-header {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 8px;
}

.iter-header .iter-num {
    font-weight: 700;
    font-size: 0.9rem;
    color: var(--text-primary);
}

.iter-header .iter-score {
    font-family: var(--font-mono);
    font-variant-numeric: tabular-nums;
    font-weight: 600;
}

/* ── Hero / Landing Page ──────────────────────────────────── */
.hero-container {
    text-align: center;
    padding: 80px 20px 60px 20px;
    max-width: 800px;
    margin: 0 auto;
}

.hero-title {
    font-size: 3.5rem;
    font-weight: 800;
    letter-spacing: -0.05em;
    margin-bottom: 16px;
    background: linear-gradient(135deg, #58A6FF 0%, #BC8CFF 40%, #3FB950 80%, #D29922 100%);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
    background-clip: text;
    line-height: 1.1;
}

.hero-subtitle {
    font-size: 1.15rem;
    color: var(--text-secondary);
    font-weight: 400;
    line-height: 1.8;
    max-width: 620px;
    margin: 0 auto;
}

.hero-grid {
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: 16px;
    margin-top: 56px;
}

.hero-step {
    background: var(--glass-bg);
    backdrop-filter: var(--glass-blur);
    -webkit-backdrop-filter: var(--glass-blur);
    border: 1px solid var(--glass-border);
    border-radius: var(--radius-lg);
    padding: 24px 20px;
    text-align: left;
    transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
    position: relative;
    overflow: hidden;
}

.hero-step::before {
    content: '';
    position: absolute;
    top: 0;
    left: 0;
    right: 0;
    height: 2px;
    border-radius: var(--radius-lg) var(--radius-lg) 0 0;
}

.hero-step:hover {
    background: var(--bg-card-hover);
    border-color: var(--border-hover);
    box-shadow: 0 8px 32px rgba(0, 0, 0, 0.3);
    transform: translateY(-3px);
}

.hero-step .step-num {
    font-family: var(--font-mono);
    font-weight: 700;
    font-size: 0.65rem;
    text-transform: uppercase;
    letter-spacing: 0.1em;
    margin-bottom: 10px;
}

.hero-step .step-title {
    font-weight: 700;
    color: var(--text-primary);
    margin-bottom: 6px;
    font-size: 1rem;
}

.hero-step .step-desc {
    color: var(--text-muted);
    font-size: 0.82rem;
    line-height: 1.6;
}

.hero-divider {
    width: 60px;
    height: 2px;
    background: linear-gradient(90deg, var(--accent-blue), var(--accent-purple));
    margin: 32px auto 0 auto;
    border-radius: 1px;
    opacity: 0.6;
}

.hero-tagline {
    font-family: var(--font-mono);
    font-size: 0.78rem;
    color: var(--text-muted);
    margin-top: 20px;
    letter-spacing: 0.04em;
}

/* ── Selected Flight/Hotel Summary ────────────────────────── */
.selection-card {
    background: var(--glass-bg);
    backdrop-filter: var(--glass-blur);
    -webkit-backdrop-filter: var(--glass-blur);
    border: 1px solid var(--glass-border);
    border-radius: var(--radius-lg);
    padding: 20px 24px;
    transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
}

.selection-card:hover {
    background: var(--bg-card-hover);
    border-color: var(--border-hover);
}

.selection-label {
    font-family: var(--font-mono);
    font-size: 0.65rem;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.1em;
    color: var(--text-muted);
    margin-bottom: 8px;
}

/* ── Progress Bars ─────────────────────────────────────────── */
.stProgress > div > div > div > div {
    background: linear-gradient(90deg, var(--accent-blue), var(--accent-green)) !important;
    border-radius: 4px !important;
}

/* ── Scrollbar ─────────────────────────────────────────────── */
::-webkit-scrollbar { width: 5px; height: 5px; }
::-webkit-scrollbar-track { background: transparent; }
::-webkit-scrollbar-thumb {
    background: rgba(255, 255, 255, 0.1);
    border-radius: 3px;
}
::-webkit-scrollbar-thumb:hover {
    background: rgba(255, 255, 255, 0.2);
}

/* ── Container borders ─────────────────────────────────────── */
div[data-testid="stVerticalBlockBorderWrapper"] {
    border-color: var(--border-subtle) !important;
    border-radius: var(--radius-md) !important;
}

/* ── General Overrides ─────────────────────────────────────── */
.stMarkdown a {
    color: var(--accent-blue) !important;
}

.stCaption, .stCaption p {
    color: var(--text-muted) !important;
}

/* Ensure all text inputs/selects have dark bg */
input, select, textarea {
    background: var(--bg-surface) !important;
    color: var(--text-primary) !important;
    border-color: var(--border-subtle) !important;
}

/* Multiselect tags (global fallback) */
span[data-baseweb="tag"] {
    background: rgba(88, 166, 255, 0.12) !important;
    border: 1px solid rgba(88, 166, 255, 0.2) !important;
    color: var(--accent-blue) !important;
    border-radius: 6px !important;
    font-family: var(--font-mono) !important;
    font-size: 0.72rem !important;
}

/* Slider (global fallback) */
div[data-testid="stSlider"] > div > div > div > div {
    background: linear-gradient(90deg, var(--accent-blue), var(--accent-purple)) !important;
}

div[data-testid="stSlider"] [role="slider"] {
    background: #fff !important;
    border: 2px solid var(--accent-blue) !important;
    box-shadow: 0 0 10px rgba(88, 166, 255, 0.3) !important;
}
</style>
"""


def inject_css() -> None:
    """Inject custom CSS into the Streamlit app. Call once at page load."""
    import streamlit as st
    st.markdown(CUSTOM_CSS, unsafe_allow_html=True)
