# app.py
import streamlit as st
import subprocess
import json
import time
from pathlib import Path
import pandas as pd
from typing import List, Dict

# -------------------------------------------------
# Streamlit config
# -------------------------------------------------
st.set_page_config(page_title="PinnacleAI - Firmware", layout="wide")

# -------------------------------------------------
# Session state
# -------------------------------------------------
if "project_initialized" not in st.session_state:
    st.session_state.project_initialized = False

if "project_dir" not in st.session_state:
    st.session_state.project_dir = None

# -------------------------------------------------
# Helpers
# -------------------------------------------------
def run_cmd_with_progress(cmd: List[str], cwd=None):
    progress_bar = st.progress(0)
    log_box = st.empty()

    process = subprocess.Popen(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        cwd=cwd,
        bufsize=1
    )

    logs = []
    progress_value = 0

    progress_keywords = {
        "processing": 5,
        "configuring": 10,
        "resolving": 20,
        "downloading": 40,
        "installing": 60,
        "toolchain": 75,
        "framework": 80,
        "building": 85,
        "finished": 100,
        "success": 100,
    }

    for line in iter(process.stdout.readline, ""):
        logs.append(line)
        log_box.code("".join(logs[-20:]))

        lower = line.lower()
        for key, val in progress_keywords.items():
            if key in lower:
                progress_value = max(progress_value, val)
                progress_bar.progress(progress_value)

        time.sleep(0.01)

    process.wait()
    progress_bar.progress(100)

    return process.returncode, "".join(logs)


@st.cache_data(ttl=300)
def load_all_boards():
    proc = subprocess.run(
        ["pio", "boards", "--json-output"],
        capture_output=True,
        text=True
    )
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr)
    return json.loads(proc.stdout)


def pretty_board_label(b):
    return f"{b.get('id')} — {b.get('name')} [{b.get('platform')}]"


def choose_framework(board):
    platform = (board.get("platform") or "").lower()
    frameworks = board.get("frameworks", [])

    platform_pref = {
        "ststm32": ["stm32cube", "zephyr", "arduino"],
        "espressif32": ["espidf", "arduino"],
        "espressif8266": ["arduino"],
        "nordicnrf52": ["zephyr", "arduino"],
        "raspberrypi": ["pico-sdk", "arduino"],
    }

    for fw in platform_pref.get(platform, []):
        if fw in frameworks:
            return fw

    for fw in ["stm32cube", "espidf", "zephyr", "arduino"]:
        if fw in frameworks:
            return fw

    return frameworks[0] if frameworks else "arduino"


def format_frequency(freq):
    if not freq:
        return "N/A"
    try:
        return f"{int(freq) // 1_000_000} MHz"
    except Exception:
        return str(freq)


def render_board_details(board):
    st.subheader("Board Specifications")

    general = {
        "Board ID": board.get("id"),
        "Name": board.get("name"),
        "Vendor": board.get("vendor"),
        "Platform": board.get("platform"),
        "MCU": board.get("mcu"),
        "CPU Frequency": format_frequency(board.get("fcpu")),
        "Frameworks": ", ".join(board.get("frameworks", [])),
    }

    st.markdown("### General")
    st.table(pd.DataFrame(general.items(), columns=["Property", "Value"]))


    if board.get("memory"):
        st.markdown("### Memory")
        st.table(pd.DataFrame(board["memory"].items(), columns=["Type", "Size"]))

    if board.get("connectivity"):
        st.markdown("### Connectivity")
        st.table(pd.DataFrame({"Interface": board["connectivity"]}))

    debug_upload = {}
    if board.get("debug", {}).get("tools"):
        debug_upload["Debug Tools"] = ", ".join(board["debug"]["tools"].keys())
    if board.get("upload", {}).get("protocols"):
        debug_upload["Upload Protocols"] = ", ".join(board["upload"]["protocols"])

    if debug_upload:
        st.markdown("### Debug & Upload")
        st.table(pd.DataFrame(debug_upload.items(), columns=["Capability", "Details"]))

    with st.expander("Raw JSON"):
        st.json(board)

# -------------------------------------------------
# UI
# -------------------------------------------------
st.title("PinnacleAI - Firmware Generator")

try:
    with st.spinner("Loading PlatformIO boards..."):
        boards = load_all_boards()
except Exception as e:
    st.error("Failed to load boards. Is PlatformIO installed?")
    st.code(str(e))
    st.stop()

# ----- Board dropdown only -----
PLACEHOLDER = "-- Select a board --"
labels = [PLACEHOLDER] + [pretty_board_label(b) for b in boards]

col1, col2 = st.columns([2, 3])

with col1:
    st.subheader("Board Selection")
    selected_label = st.selectbox("Boards", labels, index=0)

    if selected_label == PLACEHOLDER:
        st.info("Select a board to view specs and initialize a project.")
        st.stop()

    selected_board = next(
        b for b in boards if pretty_board_label(b) == selected_label
    )

    recommended_fw = choose_framework(selected_board)

    chosen_fw = st.selectbox(
        "Framework",
        selected_board.get("frameworks", [recommended_fw]),
        index=selected_board.get("frameworks", []).index(recommended_fw)
        if recommended_fw in selected_board.get("frameworks", [])
        else 0
    )

    project_name = st.text_input(
        "Project folder name",
        value=selected_board.get("id")
    )

    init_btn = st.button("Initialize Project")

    build_btn = st.button(
        "Build Project",
        disabled=not st.session_state.project_initialized
    )

with col2:
    render_board_details(selected_board)

# -------------------------------------------------
# Actions
# -------------------------------------------------
if init_btn:
    project_dir = Path(project_name).resolve()
    project_dir.mkdir(exist_ok=True)

    st.info("📦 Initializing project and downloading dependencies...")

    init_cmd = [
        "pio", "project", "init",
        "--board", selected_board["id"],
        "--project-dir", str(project_dir),
        "--project-option", f"framework={chosen_fw}"
    ]

    code, logs = run_cmd_with_progress(init_cmd)

    if code == 0:
        st.success("✅ Project initialized successfully")
        st.session_state.project_initialized = True
        st.session_state.project_dir = str(project_dir)
    else:
        st.error("❌ Initialization failed")
        st.code(logs)

if build_btn:
    if not st.session_state.project_initialized:
        st.warning("Initialize the project first.")
    else:
        st.info("Building project...")
        code, logs = run_cmd_with_progress(
            ["pio", "run"],
            cwd=st.session_state.project_dir
        )

        if code == 0:
            st.success("✅ Build completed successfully")
        else:
            st.error("❌ Build failed")
            st.code(logs)

