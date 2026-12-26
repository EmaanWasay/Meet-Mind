import json  # reads and writes JSON
import os  # settings for the helper program
import subprocess  # starts another Python program
import sys  # tells us which Python we are using
from pathlib import Path  # helps us work with folders and files
import streamlit as st  # makes the web page

ROOT = Path(__file__).parent.parent  # the main MeetMind folder
PEOPLE = {  # who is in each AMI group. If a name is not said in the meetings, we use the role
    "IS1009": [("Betty", "project manager"), ("Francina", "user interface"), ("Jeanne-Oui", "industrial designer"), ("Eileen", "marketing")],  # group 1
    "ES2004": [("Sarah", "project manager"), ("Interface designer", "user interface"), ("Industrial designer", "industrial designer"), ("Marketing expert", "marketing")],  # group 2
    "TS3003": [("Bart", "project manager"), ("Interface designer", "user interface"), ("Industrial designer", "industrial designer"), ("Freek", "marketing")],  # group 3
    "ZOOM01": [("Emaan", "project manager"), ("Shumail", "designer")],  # our own Zoom meeting
}  # end of the groups
TOPICS = {"a": "Kick-off", "b": "Functional design", "c": "Conceptual design", "d": "Detailed design", "1": "Campus Bites"}  # the last letter or number tells the topic


def record_of(meeting):  # the title, time and people of a meeting we made in the app
    file = ROOT / "consent" / f"{meeting}.json"  # saved by the "New meeting" page
    return json.loads(file.read_text(encoding="utf-8")) if file.exists() else None  # nothing for the AMI meetings


def title_of(meeting):  # the name we show for a meeting
    record = record_of(meeting)  # is it our own meeting?
    return record["title"] if record else TOPICS.get(meeting[-1], meeting)  # your title, or the AMI topic


def people_of(meeting):  # the people in one meeting
    if record_of(meeting):  # it's our own meeting
        return record_of(meeting)["participants"]  # the people from the consent form
    return [{"name": n, "role": r, "agree": True} for n, r in PEOPLE.get(meeting[:6], [])]  # the first 6 letters are the group


def actions_file(meeting):  # where the tasks of one meeting are saved
    return ROOT / "actions" / f"{meeting}_groq.json"  # for example IS1009a_groq.json


def names_file(meeting):  # where the names of one meeting are saved
    return ROOT / "names" / f"{meeting}.json"  # for example IS1009a.json


def open_meeting(meeting):  # the user clicked Open
    for key in list(st.session_state):  # go through the app's memory
        if key.startswith("voice_") or key in ("intro", "names", "rename", "editing"):  # things from the last meeting
            del st.session_state[key]  # forget them
    st.session_state["current"] = meeting  # remember which meeting is open
    st.session_state["meeting"] = {"participants": people_of(meeting)}  # the people in this meeting
    st.session_state["page"] = "Review actions"  # go to the review page


def status_of(meeting):  # one short sentence about each meeting
    if not names_file(meeting).exists():  # the voices have no names
        return "🟡 Next: tell us who is speaking"  # the next step
    if not actions_file(meeting).exists():  # there are no tasks yet
        return "🟡 Next: find the tasks"  # the next step
    actions = json.loads(actions_file(meeting).read_text(encoding="utf-8"))  # read the tasks
    waiting = sum(a["status"] == "pending" for a in actions)  # count the undecided ones
    return f"🔵 {waiting} of {len(actions)} tasks waiting for you" if waiting else "🟢 All tasks reviewed"  # what is left


def delete_meeting(meeting):  # delete everything we saved about one meeting
    if not meeting.startswith("own_"):  # the AMI meetings and ZOOM01 are protected
        return  # do nothing
    for folder in ("audio", "words", "speakers", "transcripts", "names", "actions", "consent"):  # all folders with meeting files
        for file in (ROOT / folder).glob(f"{meeting}*"):  # every file of this meeting
            file.unlink()  # delete it
    st.cache_data.clear()  # also forget the sound in the app's memory
    if st.session_state.get("current") == meeting:  # this meeting was open
        del st.session_state["current"]  # close it


@st.dialog("Delete this meeting?")  # a small window on top of the page
def ask_delete(meeting):  # always ask before deleting
    st.write(f"**{title_of(meeting)}**")  # which meeting it is
    st.write("The recording, the text, the names, the consent and the tasks will be deleted from this computer.")  # what will be lost
    st.warning("You can't undo this.")  # be clear about it
    left, right = st.columns(2)  # two buttons side by side
    if left.button("Keep it"):  # the user changed their mind
        st.rerun()  # close the window
    if right.button("Yes, delete it", type="primary"):  # the user is sure
        delete_meeting(meeting)  # delete the files
        st.rerun()  # close the window and show the new list


def meetings_page():  # the "Meetings" page
    st.title("Meetings")  # the big heading
    st.caption("Choose a meeting to see its tasks.")  # what to do
    st.button("➕ New meeting", type="primary", on_click=st.session_state.update, kwargs={"page": "New meeting"})  # go to the "New meeting" page
    found = sorted((p.stem for p in (ROOT / "speakers").glob("*.json")), reverse=True)  # every meeting that is ready, our own meetings first
    if not found:  # there are no meetings
        st.info("There are no meetings yet.")  # tell the user
    for meeting in found:  # make one card per meeting
        words = json.loads((ROOT / "words" / f"{meeting}.json").read_text(encoding="utf-8"))  # all the words
        with st.container(border=True):  # draw a box
            left, right = st.columns([4, 1], vertical_alignment="center")  # text on the left, button on the right
            left.subheader(title_of(meeting))  # the name of the meeting
            record = record_of(meeting)  # is it our own meeting?
            when = record["time"][:16].replace("T", " ") if record else meeting  # the date and time, or the AMI code
            source = "our own recording" if record or meeting.startswith("ZOOM") else "public AMI recording"  # where the sound comes from
            left.caption(f"{when} | {words[-1]['end'] / 60:.0f} minutes | {len(people_of(meeting))} people | {source}")  # the details
            left.write(status_of(meeting))  # what comes next
            right.button("Open", key=f"open_{meeting}", on_click=open_meeting, args=(meeting,))  # open this meeting
            if meeting.startswith("own_") and right.button("🗑️ Delete", key=f"delete_{meeting}"):  # only our own meetings can be deleted
                ask_delete(meeting)  # ask first


def find_tasks(meeting):  # run extract.py from inside the app
    command = [sys.executable, "-u", str(ROOT / "src" / "extract.py"), meeting]  # the same as typing: python extract.py IS1009c
    with st.status("The AI is reading the meeting. This takes a few minutes...", expanded=True) as box:  # show that we are working
        program = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", env={**os.environ, "PYTHONUTF8": "1"})  # start the program
        lines = []  # everything the program says
        for line in program.stdout:  # read it line by line
            lines.append(line)  # remember it
            if line.startswith("Round 1"):  # the AI is reading a part
                box.update(label="Step 1 of 2: looking for possible tasks...")  # tell the user
            if line.startswith("Round 2"):  # the AI is checking
                box.update(label="Step 2 of 2: checking the tasks...")  # tell the user
        if program.wait() == 0 and actions_file(meeting).exists():  # it finished, and this meeting really has tasks
            box.update(label="Done!", state="complete")  # show it
            return True  # it worked
        box.update(label="Something went wrong", state="error", expanded=True)  # show the problem
        st.code("".join(lines)[-800:])  # the last lines help us find the reason
        return False  # it did not work