import json  # writes JSON files
import os  # settings for the helper program
import subprocess  # starts another Python program
import sys  # tells us which Python we are using
from datetime import datetime  # gives us the date and time
from pathlib import Path  # helps us read the file ending
import streamlit as st  # makes the web page
from consent import consent_form, privacy_box  # names, consent and privacy
from meetings import ROOT, open_meeting  # the main folder, and the function that opens a meeting

START = ":material/mic: Record now"  # the first choice
UPLOAD = ":material/upload_file: Upload a file"  # the second choice


def process(meeting, people):  # run process.py from inside the app
    command = [sys.executable, "-u", str(ROOT / "src" / "process.py"), meeting, str(people)]  # the meeting and the number of people
    with st.status("Opening the recording...", expanded=True) as box:  # show that we are working
        st.write("Please keep this page open and do not refresh it.")  # refreshing would stop the work
        program = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", env={**os.environ, "PYTHONUTF8": "1"})  # start the program
        lines = []  # everything the program says
        for line in program.stdout:  # read it line by line
            lines.append(line)  # remember it
            if line.startswith("Step"):  # a new step begins
                box.update(label=line.strip())  # tell the user
        if program.wait() == 0:  # it finished without an error
            box.update(label="Done! The meeting is ready.", state="complete")  # show it
            return True  # it worked
        box.update(label="Something went wrong", state="error", expanded=True)  # show the problem
        st.code("".join(lines)[-800:])  # the last lines help us find the reason
        return False  # it did not work


def new_meeting_page():  # the "New meeting" page
    st.html('<div class="mm-big">New meeting</div>')  # the big heading
    left, right = st.columns([6, 5], gap="large")  # people on the left, recording on the right
    with left, st.container(border=True, key="card_people"):  # a card on the left side
        title = st.text_input("What is the meeting about?", placeholder="For example: Campus Bites", key="title").strip()  # the name of the meeting
        people = consent_form()  # the names, or nothing if somebody did not agree
    with right:  # the right side
        with st.container(border=True, key="card_sound"):  # a card for the recording
            way = st.segmented_control("Recording", [START, UPLOAD], default=None if "way" in st.session_state else START, key="way", label_visibility="collapsed", width="stretch") or START  # record now or upload
            if way == START:  # the user wants to record
                sound = st.audio_input("Click the microphone to start. Click again to stop.", disabled=not people)  # works only after everyone agreed
                st.caption("Records this computer's microphone. For Zoom, upload the file.")  # be honest about the limit
            else:  # the user has a file
                sound = st.file_uploader("Sound file from Zoom, Teams or your phone", type=["wav", "m4a", "mp3", "mp4"], disabled=not people)  # works only after everyone agreed
            ready = bool(title and people and sound)  # True when all parts are finished
            if not people:  # the form on the left is not finished
                st.caption(":material/lock: Locked until everyone has a name and agrees.")  # say why nothing can be clicked
            start = st.button("Let the AI listen", icon=":material/graphic_eq:", type="primary", width="stretch", disabled=not ready)  # the main button
        progress_side = st.container()  # the progress appears here, right under the button
        privacy_box()  # always visible before people agree
    if not start:  # the user has not clicked yet
        return  # wait

    now = datetime.now()  # the date and time
    meeting = f"own_{now:%Y%m%d_%H%M%S}"  # a unique name, for example own_20261226_101500
    upload = ROOT / "audio" / f"{meeting}_upload{Path(sound.name).suffix.lower()}"  # where the sound is saved
    record = ROOT / "consent" / f"{meeting}.json"  # where the names and the consent are saved
    record.parent.mkdir(exist_ok=True)  # make the folder if it's not there
    upload.write_bytes(sound.getvalue())  # save the sound
    record.write_text(json.dumps({"title": title, "time": now.isoformat(timespec="seconds"), "participants": people}, indent=2, ensure_ascii=False), encoding="utf-8")  # save the record
    with progress_side:  # right under the button
        if process(meeting, len(people)):  # do the slow work
            st.button("Next: who is speaking?", type="primary", width="stretch", on_click=open_meeting, args=(meeting,))  # go to the next page
        else:  # it did not work
            upload.unlink(missing_ok=True)  # delete the sound
            record.unlink(missing_ok=True)  # delete the record
