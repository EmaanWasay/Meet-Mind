import json  # reads and writes JSON
from pathlib import Path  # helps us work with folders and files
import streamlit as st  # makes the web page

FILE = Path(__file__).parent.parent / "settings.json"  # where your settings are saved
DEFAULTS = {"autonomy": "ask", "show_confidence": True, "show_quote": True}  # the settings for a new user
LEVELS = {  # how much the AI may do by itself
    "suggest": "Only suggest",  # the AI only shows a list
    "ask": "Ask before every action (Recommended)",  # the AI prepares, you decide
    "auto": "Approve high-confidence tasks for me",  # the AI decides the easy ones
}  # end of the levels
HELP = {  # one simple sentence for each level
    "suggest": "The AI only shows a list. It does not prepare emails or calendar files.",  # the least power
    "ask": "The AI prepares emails and calendar files, but only after you approve.",  # the middle
    "auto": "The AI approves tasks it is sure about. You can undo them. It can be wrong even when it is sure.",  # the most power
}  # end of the sentences


def load_settings():  # read the settings
    if FILE.exists():  # you saved settings before
        return {**DEFAULTS, **json.loads(FILE.read_text(encoding="utf-8"))}  # your choices replace the defaults
    return dict(DEFAULTS)  # the first time, use the defaults


def settings_page():  # the "Agent settings" page
    st.title("Agent settings")  # the big heading
    st.caption("You decide how much the AI may do.")  # the main idea of this page
    now = load_settings()  # the settings we have now

    st.subheader("How independent is the AI?")  # part 1: control
    level = st.radio("Level", list(LEVELS), index=list(LEVELS).index(now["autonomy"]), format_func=LEVELS.get, label_visibility="collapsed")  # choose one level
    if level == "auto":  # the level with the most risk
        st.warning(HELP[level])  # show it in yellow
    else:  # the safer levels
        st.info(HELP[level])  # show it in blue

    st.subheader("Explanations")  # part 2: why did the AI suggest this?
    confidence = st.toggle("Show how sure the AI is", now["show_confidence"])  # on or off
    quote = st.toggle("Show what was said in the meeting", now["show_quote"])  # on or off

    st.subheader("Privacy")  # part 3: people's data
    st.toggle("Ask everyone for consent before a meeting", True, disabled=True)  # always on, nobody can switch it off
    st.caption("This is always on. Nobody is recorded without agreeing.")  # say why

    new = {"autonomy": level, "show_confidence": confidence, "show_quote": quote}  # the new settings
    if new != now:  # something changed
        FILE.write_text(json.dumps(new, indent=2), encoding="utf-8")  # save it at once
        st.toast("Settings saved")  # a small message in the corner