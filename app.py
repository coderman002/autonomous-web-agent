import logging
import time
from pathlib import Path
import streamlit as st

import config
from agent_controller import BrowserController
from planner import AgentPlanner

# Logging setup
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("WebAgentApp")

# Page config
st.set_page_config(
    page_title="Autonomous Web Agent — Visual Dashboard",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Injected CSS for premium styling (dark mode layout, glassmorphic log panels, structured screenshots)
st.markdown("""
<style>
    /* Dark Theme Global Rules */
    .stApp {
        background-color: #0b0f19;
        color: #d1d5db;
    }
    
    /* Header Gradient Banner */
    .banner {
        background: linear-gradient(135deg, #1e1b4b 0%, #0b0f19 100%);
        border: 1px solid #312e81;
        border-radius: 12px;
        padding: 2rem;
        margin-bottom: 2rem;
        box-shadow: 0 10px 25px rgba(0, 0, 0, 0.5);
    }
    .banner h1 {
        background: linear-gradient(90deg, #818cf8 0%, #c084fc 100%);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        font-family: 'Inter', sans-serif;
        font-weight: 800;
        margin-bottom: 0.5rem;
    }
    .banner p {
        color: #9ca3af;
        font-size: 1.1rem;
        margin-top: 0;
    }
    
    /* Execution KPI metrics */
    .metrics-row {
        display: flex;
        gap: 1rem;
        margin-bottom: 1.5rem;
        flex-wrap: wrap;
    }
    .metric-card {
        flex: 1;
        min-width: 200px;
        background: rgba(17, 24, 39, 0.7);
        border: 1px solid #374151;
        border-radius: 8px;
        padding: 1rem;
        text-align: center;
        box-shadow: 0 4px 6px rgba(0, 0, 0, 0.2);
    }
    .metric-val {
        font-size: 1.5rem;
        font-weight: 700;
        color: #818cf8;
    }
    .metric-lbl {
        font-size: 0.85rem;
        color: #9ca3af;
        text-transform: uppercase;
        margin-top: 0.2rem;
    }
    
    /* Log console container */
    .console-log {
        background-color: #030712;
        border: 1px solid #1f2937;
        border-radius: 8px;
        padding: 1rem;
        font-family: 'Courier New', Courier, monospace;
        color: #10b981;
        max-height: 350px;
        overflow-y: auto;
    }
    
    /* Interactive elements tree container */
    .dom-tree {
        background-color: #030712;
        border: 1px solid #1f2937;
        border-radius: 8px;
        padding: 1rem;
        font-family: 'Courier New', Courier, monospace;
        color: #a78bfa;
        max-height: 250px;
        overflow-y: auto;
        font-size: 0.85rem;
    }
    
    /* Visual container bounds */
    .view-container {
        border: 1px solid #374151;
        border-radius: 10px;
        padding: 1rem;
        background: rgba(17, 24, 39, 0.4);
    }
</style>
""", unsafe_allow_html=True)

# Render Banner
st.markdown("""
<div class="banner">
    <h1>🤖 Autonomous Web Agent</h1>
    <p>A visual multi-modal browser assistant that translates high-level goals into keyboard and mouse interactions.</p>
</div>
""", unsafe_allow_html=True)

# Sidebar configurations
st.sidebar.markdown("### 🎛️ Agent Control Panel")

openai_key = st.sidebar.text_input(
    "OpenAI API Key",
    value=config.OPENAI_API_KEY,
    type="password",
    help="Required to execute cognitive browser planning."
)

headless_opt = st.sidebar.checkbox(
    "Headless Execution (run in background)",
    value=config.HEADLESS,
    help="Uncheck to open a physical browser window on your desktop."
)
# Override config
config.HEADLESS = headless_opt

max_steps_slider = st.sidebar.slider("Maximum Step Budget", 3, 20, config.MAX_STEPS)

st.sidebar.markdown("---")

# Predefined tasks list
tasks_presets = [
    "Search Wikipedia for 'Artificial Intelligence' and extract definition",
    "Go to news.ycombinator.com and extract the title of the #1 story",
    "Go to duckduckgo.com, search for 'latest space discoveries' and read the first result title",
    "Custom Task..."
]

selected_task = st.sidebar.selectbox("Choose Goal Preset", tasks_presets, index=0)

goal_text = ""
if selected_task == "Custom Task...":
    goal_text = st.sidebar.text_area("Specify Custom Task Goal", "")
else:
    goal_text = selected_task

st.sidebar.markdown("---")

# Mode indicator card
st.sidebar.markdown("### 🚦 System Status")
if openai_key:
    st.sidebar.markdown("- **Planning engine**: Active (LLM-driven) 🟢")
else:
    st.sidebar.markdown("- **Planning engine**: Simulation Mode 🟡")
st.sidebar.markdown(f"- **Browser View**: {'Hidden' if headless_opt else 'Visible'}")

# Execution state initializations
if "agent_active" not in st.session_state:
    st.session_state.agent_active = False
if "current_step" not in st.session_state:
    st.session_state.current_step = 0
if "current_url" not in st.session_state:
    st.session_state.current_url = "N/A"
if "logs" not in st.session_state:
    st.session_state.logs = []
if "screenshot_path" not in st.session_state:
    st.session_state.screenshot_path = None
if "dom_elements" not in st.session_state:
    st.session_state.dom_elements = "No DOM loaded yet."
if "final_answer" not in st.session_state:
    st.session_state.final_answer = None

# Controller instances
planner = AgentPlanner(api_key=openai_key)

# App grid layout
metrics_placeholder = st.empty()

col_screenshot, col_telemetry = st.columns([3, 2])

with col_screenshot:
    st.markdown("### 🖥️ Live Browser View")
    screenshot_placeholder = st.empty()
    if st.session_state.screenshot_path and Path(st.session_state.screenshot_path).exists():
        screenshot_placeholder.image(str(st.session_state.screenshot_path), use_container_width=True)
    else:
        screenshot_placeholder.info("Browser screenshot will display here once execution begins.")

with col_telemetry:
    st.markdown("### 🔌 Interaction Metadata")
    st.markdown("#### Visible Elements Index")
    dom_placeholder = st.empty()
    dom_placeholder.markdown(f'<div class="dom-tree">{st.session_state.dom_elements}</div>', unsafe_allow_html=True)
    
    st.markdown("#### Execution Steps Log")
    log_placeholder = st.empty()
    if st.session_state.logs:
        log_html = "<br>".join(st.session_state.logs)
        log_placeholder.markdown(f'<div class="console-log">{log_html}</div>', unsafe_allow_html=True)
    else:
        log_placeholder.info("System logs will print here.")

st.markdown("---")

# Buttons Row
btn_col1, btn_col2, btn_col3 = st.columns([2, 2, 4])

with btn_col1:
    start_btn = st.button("🚀 Start Browser Agent", use_container_width=True, disabled=st.session_state.agent_active)
with btn_col2:
    stop_btn = st.button("🛑 Stop Agent Run", use_container_width=True, disabled=not st.session_state.agent_active)

# Final complete output banner
final_outcome_placeholder = st.empty()
if st.session_state.final_answer:
    final_outcome_placeholder.success(f"🎉 **Final Answer:** {st.session_state.final_answer}")

# Action triggers
if stop_btn:
    st.session_state.agent_active = False
    st.session_state.logs.append("[SYSTEM] Execution aborted by user.")
    st.rerun()

if start_btn and goal_text:
    # Reset states
    st.session_state.agent_active = True
    st.session_state.current_step = 0
    st.session_state.logs = ["[SYSTEM] Initializing Playwright controller..."]
    st.session_state.final_answer = None
    st.session_state.screenshot_path = None
    st.session_state.dom_elements = "Loading initial DOM tree..."
    final_outcome_placeholder.empty()
    st.rerun()

# Execution loop (handles active runs)
if st.session_state.agent_active:
    # Clean screenshots folder on start
    if st.session_state.current_step == 0:
        try:
            for f in config.SCREENSHOTS_DIR.glob("*.png"):
                f.unlink()
        except Exception:
            pass
            
    controller = BrowserController()
    try:
        controller.start()
        st.session_state.logs.append("[SYSTEM] Browser instance ready.")
        
        # Default starting point if not already set by planner
        controller.navigate_to("https://www.google.com")
        st.session_state.current_url = controller.page.url
        
        # Capture starting screenshot
        shot = controller.capture_screenshot()
        st.session_state.screenshot_path = shot
        st.session_state.dom_elements = controller.get_interactive_elements()
        
        # Trigger reruns dynamically to refresh layouts
        history_actions = []
        
        while st.session_state.current_step < max_steps_slider and st.session_state.agent_active:
            st.session_state.current_step += 1
            step_num = st.session_state.current_step
            
            # Print state details
            metrics_placeholder.markdown(f"""
            <div class="metrics-row">
                <div class="metric-card"><div class="metric-val">{step_num} / {max_steps_slider}</div><div class="metric-lbl">Step Count</div></div>
                <div class="metric-card"><div class="metric-val">{st.session_state.current_url[:40]}...</div><div class="metric-lbl">Current Location</div></div>
                <div class="metric-card"><div class="metric-val">{"LLM Driven" if openai_key else "Simulated"}</div><div class="metric-lbl">Model Mode</div></div>
            </div>
            """, unsafe_allow_html=True)
            
            # Render starting state in placeholders
            screenshot_placeholder.image(str(st.session_state.screenshot_path), use_container_width=True)
            dom_placeholder.markdown(f'<div class="dom-tree">{st.session_state.dom_elements}</div>', unsafe_allow_html=True)
            
            st.session_state.logs.append(f"&gt; [STEP {step_num}] Evaluating current view...")
            log_placeholder.markdown(f'<div class="console-log">{"<br>".join(st.session_state.logs)}</div>', unsafe_allow_html=True)
            
            # Execute step
            action_payload, result_text = planner.run_step(
                goal_text,
                step_num,
                controller,
                history_actions
            )
            
            # Log choices
            thought = action_payload.get("thought", "")
            action_type = action_payload.get("action", "")
            
            log_text = f"<b>Agent Thought:</b> {thought}<br><b>System Action:</b> {result_text}"
            st.session_state.logs.append(log_text)
            history_actions.append(f"Step {step_num}: {action_type} - {result_text}")
            
            # Capture update screenshot & DOM
            shot = controller.capture_screenshot()
            st.session_state.screenshot_path = shot
            st.session_state.current_url = controller.page.url
            st.session_state.dom_elements = controller.get_interactive_elements()
            
            # Refresh view placeholders
            screenshot_placeholder.image(str(st.session_state.screenshot_path), use_container_width=True)
            dom_placeholder.markdown(f'<div class="dom-tree">{st.session_state.dom_elements}</div>', unsafe_allow_html=True)
            log_placeholder.markdown(f'<div class="console-log">{"<br>".join(st.session_state.logs)}</div>', unsafe_allow_html=True)
            
            if action_type == "complete":
                st.session_state.final_answer = action_payload.get("answer", "")
                st.session_state.logs.append("[SYSTEM] Goal achieved successfully.")
                break
                
            time.sleep(1)  # Buffer visual rendering
            
    except Exception as e:
        logger.error(f"Error in execution thread: {e}")
        st.session_state.logs.append(f"[ERROR] Session error: {str(e)}")
    finally:
        controller.close()
        st.session_state.agent_active = False
        metrics_placeholder.empty()
        st.rerun()
