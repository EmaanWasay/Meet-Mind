import json  # reads and writes JSON
from pathlib import Path  # helps us work with folders and files
import streamlit as st  # makes the web page

FILE = Path(__file__).parent.parent / "settings.json"  # where your settings are saved
DEFAULTS = {"autonomy": "ask", "show_confidence": True, "show_quote": True, "mail": "Gmail", "text_size": "Normal"}  # the settings for a new user
SIZES = {"Normal": 17, "Large": 20, "Very large": 23}  # the size of the text in pixels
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


def use_text_size():  # make all text bigger if you want
    st.html(f"<style>html {{ font-size: {SIZES[load_settings()['text_size']]}px !important; }} .mm-face {{ flex: none; }}</style>")  # everything grows together, and the faces stay round


def settings_page():  # the "Agent settings" page
    st.html('<div class="mm-big">You decide how much the AI may do</div>')  # the main idea of this page
    left, right = st.columns(2, gap="large")  # two cards side by side
    control = left.container(border=True, key="card_control", height="stretch")  # the left card
    more = right.container(border=True, key="card_more", height="stretch")  # the right card
    now = load_settings()  # the settings we have now

    control.subheader("How independent is the AI?")  # part 1: control
    level = control.radio("Level", list(LEVELS), index=list(LEVELS).index(now["autonomy"]), format_func=LEVELS.get, label_visibility="collapsed")  # choose one level
    if level == "auto":  # the level with the most risk
        control.warning(HELP[level])  # show it in yellow
    else:  # the safer levels
        control.info(HELP[level])  # show it in blue

    control.subheader("Email")  # part 2: your email program
    mail = control.segmented_control("Open emails in", ["Gmail", "Outlook"], default=now["mail"], required=True)  # choose one
    control.subheader("Reading")  # part 3: easier to read
    size = control.segmented_control("Text size", list(SIZES), default=now["text_size"], required=True)  # choose one
    control.caption("Light or dark mode: click the three dots at the top right.")  # where to find it

    more.subheader("Explanations")  # part 4: why did the AI suggest this?
    confidence = more.toggle("Show how sure the AI is", now["show_confidence"])  # on or off
    quote = more.toggle("Show what was said in the meeting", now["show_quote"])  # on or off

    more.subheader("Privacy")  # part 5: people's data
    more.toggle("Ask everyone for consent before a meeting", True, disabled=True)  # always on, nobody can switch it off
    more.caption("This is always on. Nobody is recorded without agreeing.")  # say why

    new = {"autonomy": level, "show_confidence": confidence, "show_quote": quote, "mail": mail, "text_size": size}  # the new settings
    if new != now:  # something changed
        FILE.write_text(json.dumps(new, indent=2), encoding="utf-8")  # save it at once
        st.toast("Settings saved")  # a small message in the corner
        if size != now["text_size"]:  # the text must grow or shrink now
            st.rerun()  # show the page again