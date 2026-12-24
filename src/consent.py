import json  # reads and writes JSON
from datetime import datetime  # gives us the date and time
from pathlib import Path  # helps us work with folders and files
import streamlit as st  # makes the web page

FOLDER = Path(__file__).parent.parent / "consent"  # where the consent records are saved


def consent_page():  # the page everyone sees before the meeting
    st.title("Before we start")  # the big heading
    st.write("MeetMind listens to your meeting and suggests a list of actions.")  # what the app does
    st.info(  # a blue box with the facts
        "**What happens with your voice?**\n"  # the question people have
        "- Your voice is used to write down the meeting and show who said what.\n"  # the purpose
        "- The audio is processed on this computer.\n"  # where the audio goes
        "- The written text and your name are sent to Groq, a cloud AI service.\n"  # where the text goes
        "- We do not save a voiceprint to recognize you in other meetings.\n"  # no saved voices
        "- You can say no, or stop at any time."  # it is a free choice
    )  # end of the box

    count = st.number_input("Number of participants", min_value=2, max_value=10, key="count")  # how many people
    people = []  # the list of participants
    for i in range(int(count)):  # one row for each person
        with st.container(border=True):  # draw a box around the row
            left, right = st.columns(2)  # two places side by side
            name = left.text_input("Name", key=f"name{i}").strip()  # the person writes their name
            role = right.text_input("Role (optional)", key=f"role{i}").strip()  # for example project manager
            agree = st.checkbox("I agree that MeetMind records and analyses my voice in this meeting", key=f"agree{i}")  # never ticked in advance
            people.append({"name": name, "role": role, "agree": agree})  # add the person to the list

    names = [p["name"].lower() for p in people]  # all names in small letters
    problem = None  # nothing is wrong yet
    if "" in names:  # somebody has no name
        problem = "Please fill in every name."  # say what is missing
    elif len(set(names)) < len(names):  # two people have the same name
        problem = "Two people have the same name. Please add a last name."  # say how to fix it
    elif not all(p["agree"] for p in people):  # somebody did not agree
        problem = "Everyone must agree before the meeting can start."  # say why we wait
    if problem:  # something is not ready
        st.warning(problem)  # show the message

    if st.button("Start meeting", type="primary", disabled=problem is not None):  # works only when all is ready
        now = datetime.now()  # the time of the consent
        meeting = {"time": now.isoformat(timespec="seconds"), "participants": people}  # the consent record
        FOLDER.mkdir(exist_ok=True)  # make the folder if it's not there
        file = FOLDER / f"{now:%Y-%m-%d_%H-%M-%S}.json"  # a file name with the date and time
        file.write_text(json.dumps(meeting, indent=2, ensure_ascii=False), encoding="utf-8")  # save the record
        st.session_state["meeting"] = meeting  # remember it while the app is open
        st.rerun()  # go to the next page