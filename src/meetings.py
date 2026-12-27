import json  # reads and writes JSON
import os  # settings for the helper program
import subprocess  # starts another Python program
import sys  # tells us which Python we are using
from datetime import datetime  # reads the date of a meeting
from html import escape  # makes names safe to put on the page
from pathlib import Path  # helps us work with folders and files
import streamlit as st  # makes the web page
from style import KINDS, badge, face, heading  # our design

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
        if key.startswith("voice_") or key in ("intro", "names", "rename", "editing", "task"):  # things from the last meeting
            del st.session_state[key]  # forget them
    st.session_state["current"] = meeting  # remember which meeting is open
    st.session_state["meeting"] = {"participants": people_of(meeting)}  # the people in this meeting
    st.session_state["page"] = "Review"  # go to the review page


def status_of(meeting):  # one short sentence about each meeting
    if not names_file(meeting).exists():  # the voices have no names
        return badge("orange", "record_voice_over", "Next: tell us who is speaking")  # the next step
    if not actions_file(meeting).exists():  # there are no tasks yet
        return badge("orange", "search", "Next: find the tasks")  # the next step
    actions = json.loads(actions_file(meeting).read_text(encoding="utf-8"))  # read the tasks
    waiting = sum(a["status"] == "pending" for a in actions)  # count the undecided ones
    return badge("blue", "pending_actions", f"{waiting} of {len(actions)} tasks waiting for you") if waiting else badge("green", "check_circle", "All tasks reviewed")  # what is left


def delete_meeting(meeting):  # delete everything we saved about one meeting
    if not meeting.startswith("own_"):  # the AMI meetings and ZOOM01 are protected
        return  # do nothing
    for folder in ("audio", "words", "speakers", "transcripts", "names", "actions", "summaries", "consent"):  # all folders with meeting files
        for file in (ROOT / folder).glob(f"{meeting}*"):  # every file of this meeting
            file.unlink()  # delete it
    st.cache_data.clear()  # also forget the sound in the app's memory
    if st.session_state.get("current") == meeting:  # this meeting was open
        del st.session_state["current"]  # close it


@st.dialog("Delete this meeting?")  # a small window on top of the page
def ask_delete(meeting):  # always ask before deleting
    st.write(f"**{title_of(meeting)}**")  # which meeting it is
    st.write("The recording, the text, the names, the consent, the summary and the tasks will be deleted from this computer.")  # what will be lost
    st.warning("You can't undo this.")  # be clear about it
    left, right = st.columns(2)  # two buttons side by side
    if left.button("Keep it"):  # the user changed their mind
        st.rerun()  # close the window
    if right.button("Yes, delete it", type="primary"):  # the user is sure
        delete_meeting(meeting)  # delete the files
        st.rerun()  # close the window and show the new list


def open_task(meeting, i):  # the user clicked a task on the home page
    open_meeting(meeting)  # open its meeting
    st.session_state["task"] = i  # and show this task


def meeting_tile(meeting):  # one small card for one meeting
    words = json.loads((ROOT / "words" / f"{meeting}.json").read_text(encoding="utf-8"))  # all the words
    people, record = people_of(meeting), record_of(meeting)  # everybody, and our own record
    when = f"{datetime.fromisoformat(record['time']):%d %b, %H:%M}" if record else meeting  # the date and time, or the AMI code
    with st.container(border=True, key=f"card_{meeting}", height="stretch"):  # all cards in a row have the same height
        heading("graphic_eq", title_of(meeting), f"{when}, {max(1, round(words[-1]['end'] / 60))} min")  # icon, name and details
        st.html(f'<span class="mm-who">{"".join(face(p["name"], people) for p in people)}</span>')  # the people
        st.markdown(status_of(meeting))  # what comes next
        open_side, more_side = st.columns([4, 1])  # two buttons side by side
        open_side.button("Open", key=f"open_{meeting}", width="stretch", on_click=open_meeting, args=(meeting,))  # open this meeting
        if meeting.startswith("own_") and more_side.button("", key=f"delete_{meeting}", icon=":material/delete:", type="tertiary", help="Delete this meeting"):  # only our own meetings can be deleted
            ask_delete(meeting)  # ask first


def home_page():  # the first page
    ready = sorted((p.stem for p in (ROOT / "speakers").glob("*.json")), reverse=True)  # every meeting that is ready, newest first
    own = [m for m in ready if m.startswith(("own_", "ZOOM"))]  # only our own meetings
    waiting = []  # all undecided tasks from our own meetings
    for meeting in own:  # go through our meetings
        if actions_file(meeting).exists():  # the AI has found tasks here
            for i, a in enumerate(json.loads(actions_file(meeting).read_text(encoding="utf-8"))):  # go through the tasks
                if a["status"] == "pending":  # nobody has decided yet
                    waiting.append((meeting, i, a))  # remember it

    now = datetime.now()  # the time on this computer
    hello = "Good morning" if 5 <= now.hour < 12 else "Good afternoon" if 12 <= now.hour < 18 else "Good evening"  # a friendly start
    left, right = st.columns([5, 7], gap="large")  # start card on the left, tasks on the right
    with left, st.container(key="hero", height="stretch"):  # the big coloured card
        heading("mic", "Start a meeting", "Talk as usual. The AI writes the to-do list.")  # icon and text
        one, two = st.columns(2)  # two buttons side by side
        one.button("Record", key="go_record", icon=":material/mic:", width="stretch", on_click=st.session_state.update, kwargs={"page": "New meeting", "way": ":material/mic: Record now"})  # record now
        two.button("Upload", key="go_upload", icon=":material/upload_file:", width="stretch", on_click=st.session_state.update, kwargs={"page": "New meeting", "way": ":material/upload_file: Upload a file"})  # upload a file
    with right, st.container(border=True, key="card_waiting", height="stretch"):  # the card with the tasks
        st.caption(f"{hello}. It's {now:%A} {now.day} {now:%B}.")  # greeting and date
        st.html(f'<div class="mm-big">{len(waiting) or "No"} {"task is" if len(waiting) == 1 else "tasks are"} waiting for you</div>')  # the most important number
        for meeting, i, a in waiting[:4]:  # the first four tasks
            text_side, button_side = st.columns([5, 1], vertical_alignment="center")  # text on the left, button on the right
            with text_side:  # the left side
                heading(KINDS[a["type"]][1], a["title"], f"{escape(a['owner'])}, {escape(a['deadline'])}", a["type"])  # icon, task, person and deadline
            button_side.button("Review", key=f"go_{meeting}_{i}", width="stretch", on_click=open_task, args=(meeting, i))  # open this task

    title_side, switch_side = st.columns([3, 1], vertical_alignment="bottom")  # heading on the left, switch on the right
    title_side.html('<div class="mm-big" style="margin-top:1rem">Your meetings</div>')  # the heading
    found = ready if switch_side.toggle("Show AMI test meetings") else own  # the AMI meetings are hidden at first
    for start in range(0, len(found), 3):  # three meetings in every row
        for place, meeting in zip(st.columns(3), found[start:start + 3]):  # put each one in its place
            with place:  # one of the three places
                meeting_tile(meeting)  # show the card


@st.dialog("The AI is working", dismissible=False)  # a window over the page. Nobody can close it, so no other button can be clicked
def run_ai(file, meeting, *more):  # start process.py or extract.py, and wait until it is finished
    st.write("Please wait. The page is locked until the AI is finished.")  # tell the user why
    names = {"Round 1": "Looking for possible tasks...", "Round 2": "Checking the tasks...", "Summary": "Writing the summary..."}  # easy words for each step
    worked, lines = [], []  # did each program finish, and everything they say
    with st.status("Starting...") as box:  # show that we are working
        for name in [file, "writer.py"] if file == "extract.py" else [file]:  # after the tasks, the AI also writes the summary
            command = [sys.executable, "-u", str(ROOT / "src" / name), meeting, *more]  # the same as typing: python extract.py IS1009c
            program = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", env={**os.environ, "PYTHONUTF8": "1"})  # start the program
            for line in program.stdout:  # read it line by line
                lines.append(line)  # remember it
                if line.startswith(("Step", "Round", "Summary")):  # a new step begins
                    box.update(label=names.get(line[:7], line.strip()))  # tell the user
            worked.append(program.wait() == 0)  # True if it finished without an error
            if not worked[-1]:  # something went wrong
                break  # don't start the next program
    if worked[0]:  # the main program worked. Without a summary you can still use the tasks
        st.session_state["next_meeting"] = meeting  # open this meeting now
        if file == "process.py":  # a new meeting is ready
            st.session_state.pop("sound", None)  # we don't need the recording in memory any more
            st.session_state["take"] = st.session_state.get("take", 0) + 1  # a fresh microphone for the next meeting
            st.session_state["form"] = st.session_state.get("form", 0) + 1  # and an empty form
    else:  # it did not work
        st.session_state["problem"] = "".join(lines)[-800:]  # the last lines help us find the reason
        if file == "process.py":  # a new meeting that is not finished
            delete_meeting(meeting)  # remove the half-finished files
    st.rerun()  # close the window


def find_tasks(meeting):  # the user clicked "Find the tasks"
    run_ai("extract.py", meeting)  # let the AI read the meeting