from base64 import b64encode  # turns a picture into text
from html import escape  # makes names safe to put on the page
from pathlib import Path  # finds the logo file
import streamlit as st  # makes the web page

MENU = {  # the pages in the top menu, each with an icon
    "Home": ":material/home:",  # a house
    "New meeting": ":material/mic:",  # a microphone
    "Review": ":material/checklist:",  # a list with ticks
    "Calendar": ":material/calendar_month:",  # a calendar
    "Settings": ":material/tune:",  # sliders
}  # end of the menu
KINDS = {"task": ("blue", "task_alt"), "email": ("orange", "mail"), "calendar": ("green", "event")}  # a colour and an icon for each type
FACES = ["#2f63d6", "#c23f1e", "#0b7a66", "#8a5f00", "#7347b8", "#b03570"]  # one colour for each person: blue, red, green, yellow, purple, pink
LOGO = Path(__file__).parent / "logo.png"  # our logo: a brain that is also a speech bubble


def badge(colour, icon, text):  # a small coloured label with an icon
    text = str(text).replace("[", "(").replace("]", ")")  # square brackets would break the label
    return f":{colour}-badge[:material/{icon}: {text}]"  # Streamlit turns this into a label


def face_colour(name, people):  # every person always gets the same colour in a meeting
    names = [p["name"] for p in people]  # everybody in the meeting
    return FACES[names.index(name) % len(FACES)] if name in names else "#66757a"  # grey for "everyone" and "unclear"


def face(name, people):  # a round picture with the first letter of the name
    return f'<span class="mm-face" style="background:{face_colour(name, people)}" title="{escape(name)}">{escape(name[:1].upper())}</span>'  # the letter in a coloured circle


def heading(icon, title, small, kind=""):  # an icon in a circle, a title and a small text
    st.html(f'<div class="mm-row"><span class="mm-circle {kind}">{icon}</span><div><h3>{escape(title)}</h3><p>{small}</p></div></div>')  # put them side by side


def both(light, dark):  # one colour for light mode and one for dark mode
    return f"light-dark({light}, {dark})"  # the browser picks the right one, also when you switch


def use_style():  # the small design details that the theme file can't do
    card, soft = both("#ffffff", "#18213c"), both("#e6ecfa", "#24304f")  # the cards, and the soft areas
    strong, on_strong = both("#2f63d6", "#8fb0ff"), both("#ffffff", "#0e1428")  # the logo blue, and the text on it
    cloud, cloud_back = both("#ffb3a1", "#a5452f"), both("#ffdfd7", "#5c2f2b")  # the two layers of the moving cloud, from the logo red
    text, quiet = both("#14213d", "#eef2ff"), both("#4b5878", "#b4c0de")  # normal text and small text
    kinds = {"task": (both("#e2eafc", "#22335f"), both("#2453b8", "#a9c3ff")), "email": (both("#fff0c9", "#463812"), both("#7a5200", "#ffd467")), "calendar": (both("#d5f5ed", "#123f3b"), both("#0a6a58", "#6fe3c8"))}  # blue, yellow and green from the logo
    circles = "".join(f".mm-circle.{k} {{ background: {back}; color: {front}; }}" for k, (back, front) in kinds.items())  # one rule for each type
    st.html(f"""<style>
        [data-testid="stAudioInput"] > div {{ flex-direction: column; justify-content: flex-end; height: 18.5rem; padding-bottom: 1rem; gap: 0; overflow: hidden; }}
        [data-testid="stAudioInput"] > div > div:nth-child(2) {{ width: auto; margin: 0 0 1.9rem; z-index: 2; gap: 1rem; }}
        [data-testid="stAudioInput"] > div > div:nth-child(3) {{ flex: none; width: 80%; z-index: 2; }}
        [data-testid="stAudioInput"] [data-testid="stAudioInputActionButton"] {{ position: relative; flex: none; padding: 0; width: 5.5rem; min-width: 5.5rem; height: 5.5rem; border-radius: 50%; background: {strong}; color: {on_strong}; }}
        [data-testid="stAudioInput"] [data-testid="stAudioInputActionButton"] svg {{ width: 2.6rem; height: 2.6rem; z-index: 1; }}
        [data-testid="stAudioInput"] [data-testid="stAudioInputActionButton"]:disabled {{ background: {soft}; color: {quiet}; }}
        [data-testid="stAudioInput"] > div:has([aria-label="Play"]) [data-testid="stAudioInputActionButton"] {{ width: 3.75rem; min-width: 3.75rem; height: 3.75rem; }}
        [aria-label="Stop recording"]::before, [aria-label="Stop recording"]::after {{ content: ""; position: absolute; inset: 0; border-radius: 50%; background: currentColor; z-index: -1; }}
        [aria-label="Stop recording"]::after {{ color: {cloud}; animation: mm-cloud 3.6s ease-in-out infinite alternate; }}
        [aria-label="Stop recording"]::before {{ color: {cloud_back}; z-index: -2; animation: mm-cloud-back 5.2s ease-in-out infinite alternate; }}
        @keyframes mm-cloud {{
            0% {{ box-shadow: -3.1rem 0.9rem 0 -0.7rem, 3.1rem 0.8rem 0 -0.6rem, -1.5rem -1.2rem 0 -0.2rem, 1.6rem -1rem 0 -0.4rem, 0 0.9rem 0 0.3rem; transform: translateX(-0.35rem); }}
            50% {{ box-shadow: -3.4rem 0.6rem 0 -0.4rem, 2.8rem 1rem 0 -0.8rem, -1.1rem -1.5rem 0 -0.4rem, 1.9rem -1.2rem 0 -0.1rem, 0 1rem 0 0.4rem; transform: translateX(0.3rem) scale(1.04); }}
            100% {{ box-shadow: -2.8rem 1rem 0 -0.8rem, 3.5rem 0.6rem 0 -0.3rem, -1.8rem -1rem 0 -0.1rem, 1.2rem -1.5rem 0 -0.3rem, 0 0.8rem 0 0.2rem; transform: translateX(-0.1rem); }}
        }}
        @keyframes mm-cloud-back {{
            0% {{ box-shadow: -4.6rem 1rem 0 -0.8rem, 4.7rem 1rem 0 -0.9rem, -2.6rem -1.6rem 0 0, 2.7rem -1.5rem 0 -0.2rem, 0 -2.1rem 0 0, 0 1rem 0 1rem; transform: translateX(0.4rem); }}
            50% {{ box-shadow: -4.9rem 0.7rem 0 -0.5rem, 4.4rem 1.2rem 0 -1.1rem, -2.2rem -2rem 0 -0.2rem, 3rem -1.8rem 0 0.1rem, 0.3rem -2.4rem 0 -0.2rem, 0 1rem 0 1.1rem; transform: translateX(-0.4rem) scale(1.05); }}
            100% {{ box-shadow: -4.3rem 1.2rem 0 -1rem, 5rem 0.8rem 0 -0.6rem, -2.9rem -1.4rem 0 0.1rem, 2.3rem -1.9rem 0 -0.3rem, -0.3rem -2rem 0 0.2rem, 0 1rem 0 0.9rem; transform: translateX(0.2rem); }}
        }}
        @media (prefers-reduced-motion: reduce) {{ [aria-label="Stop recording"]::before, [aria-label="Stop recording"]::after {{ animation-duration: 0s; animation-iteration-count: 1; animation-fill-mode: forwards; }} }}
        .stMainBlockContainer {{ padding-top: 1.25rem; max-width: 78rem; }}
        [class*="st-key-card"] {{ background: {card}; padding: 1.25rem 1.5rem; }}
        [data-testid="stHeader"], [data-testid="stToolbar"] {{ background: transparent; pointer-events: none; }}
        [data-testid="stMainMenu"] {{ pointer-events: auto; }}
        .st-key-topbar {{ background: {card}; border-radius: 18px; padding: 0.6rem 1.1rem; margin: 0 3rem 1.25rem 0; }}
        .st-key-hero {{ background: #2f63d6; border-radius: 24px; padding: 2rem 1.75rem; text-align: center; justify-content: center; }}
        .st-key-hero .mm-row {{ flex-direction: column; gap: 3rem; padding-top: 2rem; }}
        .st-key-hero .mm-row h3 {{ font-size: 1.7rem; }}
        .st-key-hero .mm-circle {{ background: #ff6b4a; color: #14213d; width: 5rem; height: 5rem; font-size: 2.7rem; box-shadow: 0 0 0 0.45rem #fff, 0 0 0 1.15rem #ffca3e, 0 0 0 1.6rem #fff, 0 0 0 2.3rem #2fd3b0; }}
        .st-key-hero button {{ background: #fff; color: #2453b8; border: 0; font-weight: 700; }}
        [data-testid="stAudioInput"] [data-testid="stAudioInputActionButton"]:not(:disabled) {{ background: #ff6b4a; color: #14213d; }}
        [data-testid="stStatusWidget"] {{ display: none; }}
        .mm-row {{ display: flex; align-items: center; gap: 1rem; }}
        .mm-row h3 {{ font-size: 1.3rem; font-weight: 700; margin: 0; padding: 0; line-height: 1.25; }}
        .mm-row p {{ margin: 0.2rem 0 0; color: {quiet}; font-size: 0.95rem; }}
        .st-key-hero .mm-row h3, .st-key-hero .mm-row p {{ color: #fff8f0; }}
        .mm-logo {{ width: 3rem; height: 3rem; flex: none; background: url("data:image/png;base64,{b64encode(LOGO.read_bytes()).decode()}") center / contain no-repeat; }}
        .mm-circle {{ font-family: "Material Symbols Rounded"; font-size: 1.5rem; line-height: 1; width: 3rem; height: 3rem; flex: none; border-radius: 50%; display: grid; place-items: center; background: {soft}; color: {strong}; }}
        {circles}
        .mm-face {{ display: inline-grid; place-items: center; width: 1.9rem; height: 1.9rem; border-radius: 50%; color: #fff; font-size: 0.9rem; font-weight: 700; border: 2px solid {card}; margin-right: -0.35rem; }}
        .mm-who {{ display: flex; align-items: center; gap: 0.7rem; color: {text}; }}
        [data-testid="stBaseButton-primary"]:not(:disabled) {{ color: {on_strong}; font-weight: 700; }}
        [data-testid="stAlertContainer"]:has([data-testid="stAlertContentInfo"]) {{ background: {soft}; color: {text}; }}
        [data-testid="stCheckbox"] p {{ white-space: normal; overflow: visible; }}
        [data-testid="stCaptionContainer"] {{ color: {quiet}; opacity: 1; }}
        .st-key-topbar [data-testid="stRadioGroup"] {{ gap: 0.35rem; justify-content: flex-end; width: 100%; }}
        .st-key-topbar [data-testid="stRadioOption"] {{ padding: 0.7rem 0.9rem; border-radius: 12px; }}
        .st-key-topbar [data-testid="stRadioOption"]:hover {{ background: {soft}; }}
        .st-key-topbar [data-testid="stRadioOption"][data-selected="true"] {{ background: {soft}; }}
        .st-key-topbar [data-testid="stRadioOption"][data-selected="true"] p {{ color: {strong}; font-weight: 700; }}
        .st-key-topbar [data-testid="stRadioOption"] > div > div:first-child {{ display: none; }}
        .st-key-topbar .mm-row h3 {{ font-size: 1.4rem; }}
        [class*="st-key-pick"] button {{ justify-content: flex-start; text-align: left; background: transparent; border-color: transparent; padding: 0.8rem 0.9rem; }}
        [class*="st-key-pick"] button > div, [class*="st-key-pick"] button > span {{ justify-content: flex-start; width: 100%; }}
        [class*="st-key-pick"] button:hover {{ background: {soft}; }}
        [class*="st-key-pick_on"] button {{ background: {card}; border-color: {strong}; }}
        .mm-talk {{ display: flex; gap: 0.8rem; align-items: flex-start; margin: 0.55rem 0; }}
        .mm-talk > div {{ background: {soft}; color: {text}; border-radius: 4px 16px 16px 16px; padding: 0.6rem 0.95rem; max-width: 34rem; }}
        .mm-talk small {{ display: block; color: {quiet}; font-size: 0.85rem; }}
        .mm-talk.proof > div {{ outline: 2px solid {strong}; font-weight: 600; }}
        .mm-big {{ font-size: 1.6rem; font-weight: 700; line-height: 1.2; color: {text}; margin: 0.25rem 0 0.75rem; }}
    </style>""")  # the rules for the page, the cards and the menu


def show_logo():  # our logo and name
    st.html('<div class="mm-row"><span class="mm-logo"></span><h3>MeetMind</h3></div>')  # logo and name side by side


def conversation(lines, proof, people):  # show the lines around a task like a chat
    rows = []  # one row for each line
    for when, name, words in lines:  # go through the lines
        kind = "proof" if when == proof else ""  # the line that the AI used as proof gets a frame
        rows.append(f'<div class="mm-talk {kind}">{face(name, people)}<div><small>{escape(name)}, {int(when // 60)}:{int(when % 60):02d}</small>{escape(words)}</div></div>')  # face, name, time and words
    st.html("".join(rows))  # show all rows
