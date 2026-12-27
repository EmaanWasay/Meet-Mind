import json  # writes JSON files
from datetime import datetime  # gives us the date and time
from pathlib import Path  # helps us read the file ending
import streamlit as st  # makes the web page
from consent import consent_form, privacy_box  # names, consent and privacy
from meetings import ROOT, run_ai  # the main folder, and the function that starts the AI

START = ":material/mic: Record now"  # the first choice
UPLOAD = ":material/upload_file: Upload a file"  # the second choice


def recorder(ready):  # the microphone. A finished recording is kept safe
    if "sound" not in st.session_state:  # there is no recording yet
        take = st.session_state.setdefault("take", 0)  # the number of this recording, so an old one never comes back
        sound = st.audio_input("Click the microphone to start. Click again to stop.", disabled=not ready, key=f"mic{take}")  # works only when everything is filled in
        st.caption("Records this computer's microphone. For Zoom, upload the file.")  # be honest about the limit
        if sound:  # the user clicked stop
            st.session_state["sound"] = sound.getvalue()  # keep the recording in memory
            st.rerun()  # show the player instead of the microphone
        return None  # nothing to use yet
    st.success("Your recording is ready. Listen to it, or let the AI listen.", icon=":material/check_circle:")  # tell the user it is safe
    st.audio(st.session_state["sound"])  # a player, without the microphone button
    with st.popover("Record again", icon=":material/restart_alt:", width="stretch"):  # a small window that asks first
        st.write("This deletes the recording you have now.")  # what will be lost
        if st.button("Yes, delete it", icon=":material/delete:", width="stretch"):  # the user is sure
            del st.session_state["sound"]  # forget the recording
            st.session_state["take"] += 1  # start with a fresh microphone
            st.rerun()  # show the microphone again
    return st.session_state["sound"]  # the recording


def new_meeting_page():  # the "New meeting" page
    st.html('<div class="mm-big">New meeting</div>')  # the big heading
    left, right = st.columns([6, 5], gap="large")  # people on the left, recording on the right
    with left, st.container(border=True, key="card_people"):  # a card on the left side
        title = st.text_input("What is the meeting about?", placeholder="For example: Campus Bites", key=f"form_title{st.session_state.get('form', 0)}").strip()  # the name of the meeting
        people = consent_form()  # the names, or nothing if somebody did not agree
    ready = bool(title and people)  # True when the left side is finished
    with right:  # the right side
        with st.container(border=True, key="card_sound"):  # a card for the recording
            way = st.segmented_control("Recording", [START, UPLOAD], default=None if "way" in st.session_state else START, key="way", label_visibility="collapsed", width="stretch") or START  # record now or upload
            if way == START:  # the user wants to record
                sound, ending = recorder(ready), ".wav"  # the recording, and the kind of file
            else:  # the user has a file
                file = st.file_uploader("Sound file from Zoom, Teams or your phone", type=["wav", "m4a", "mp3", "mp4"], disabled=not ready)  # works only when everything is filled in
                sound, ending = (file.getvalue(), Path(file.name).suffix.lower()) if file else (None, "")  # the file, and the kind of file
            if not title:  # the meeting has no name
                st.caption(":material/lock: Locked. First write what the meeting is about.")  # say what is missing
            elif not people:  # the names or the consent are missing
                st.caption(":material/lock: Locked until everyone has a name and agrees.")  # say what is missing
            start = st.button("Let the AI listen", icon=":material/graphic_eq:", type="primary", width="stretch", disabled=not (ready and sound))  # the main button
        privacy_box()  # always visible before people agree
    if not start:  # the user has not clicked yet
        return  # wait

    now = datetime.now()  # the date and time
    meeting = f"own_{now:%Y%m%d_%H%M%S}"  # a unique name, for example own_20261226_101500
    record = ROOT / "consent" / f"{meeting}.json"  # where the names and the consent are saved
    record.parent.mkdir(exist_ok=True)  # make the folder if it's not there
    (ROOT / "audio" / f"{meeting}_upload{ending}").write_bytes(sound)  # save the sound
    record.write_text(json.dumps({"title": title, "time": now.isoformat(timespec="seconds"), "participants": people}, indent=2, ensure_ascii=False), encoding="utf-8")  # save the record
    run_ai("process.py", meeting, str(len(people)))  # do the slow work in a window that locks the page