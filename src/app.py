import json  # reads and writes JSON
from datetime import datetime, timedelta  # works with dates and times
from urllib.parse import quote  # makes text safe to put inside a link
import streamlit as st  # makes the web page
from meetings import actions_file, find_tasks, meetings_page, names_file, title_of  # our "Meetings" page
from new_meeting import new_meeting_page  # our "New meeting" page
from names import names_page  # our "Who is speaking?" page
from settings import LEVELS, load_settings, settings_page  # our "Agent settings" page

TYPES = ["task", "email", "calendar"]  # the three kinds of action


def save():  # save all actions to the file
    FILE.write_text(json.dumps(actions, indent=2, ensure_ascii=False), encoding="utf-8")  # write the list


def update(i, **changes):  # change action number i and save it
    actions[i].update(changes)  # put the new values in
    save()  # save to the file
    st.session_state["editing"] = None  # close the edit form


def start_edit(i):  # runs when the user clicks Edit
    st.session_state["editing"] = i  # remember which card is being edited


def decide(i, status):  # the user clicked Approve, Reject or Undo
    update(i, status=status, decided_by="user")  # remember that a person decided, not the AI


def apply_autonomy(level):  # follow the level from the settings page
    changed = False  # nothing changed yet
    for a in actions:  # go through the actions
        by = a.get("decided_by")  # who decided: "user", "ai" or nobody
        if level == "auto" and a["status"] == "pending" and by is None and a["confidence"] == "high" and a["quote_found"]:  # the AI is sure and nobody has decided
            a.update(status="approved", decided_by="ai")  # the AI approves it
            changed = True  # we must save
        if level != "auto" and by == "ai":  # the AI is no longer allowed to decide
            a.update(status="pending", decided_by=None)  # give the decision back to the user
            changed = True  # we must save
    if changed:  # something is different
        save()  # save the list


def add_task_form():  # lets the user add a task that the AI missed
    st.subheader("Did the AI miss something?")  # small heading
    with st.expander("➕ Add a task"):  # opens when the user clicks it
        with st.form("new_task", clear_on_submit=True):  # a form that becomes empty after saving
            title = st.text_input("What needs to be done?")  # box for the title
            people = [p["name"] for p in st.session_state["meeting"]["participants"]]  # the people in this meeting
            owner = st.selectbox("Who will do it?", people + ["everyone"])  # choose the person
            deadline = st.text_input("Deadline (optional)")  # box for the deadline
            kind = st.selectbox("Type", TYPES)  # choose the kind of action
            if st.form_submit_button("Add task"):  # the user clicked the button
                if not title.strip():  # the title is empty
                    st.warning("Please write what needs to be done.")  # ask for it
                else:  # everything is fine
                    actions.append({  # put the new task at the end of the list
                        "type": kind, "title": title.strip(), "owner": owner,  # what and who
                        "deadline": deadline.strip() or "no deadline",  # when
                        "confidence": "", "quote": "", "quote_found": True,  # no AI information here
                        "status": "approved", "added_by": "user", "decided_by": "user",  # you wrote it, so it's already approved
                    })  # end of the new task
                    save()  # save the list
                    st.rerun()  # refresh the page


def change_names():  # the user wants to name the voices again
    st.session_state["rename"] = True  # show the names page
    st.session_state.pop("names", None)  # forget the last answer


def show_email(i, a):  # the email draft for an approved email action
    st.write("**Email draft**")  # small heading
    to = st.text_input("To", key=f"to{i}", placeholder="name@example.com")  # the user types the address
    subject = st.text_input("Subject", a["title"], key=f"sub{i}")  # starts with the action title
    text = f"Hi,\n\nThis is a follow-up from our meeting: {a['title']}.\nDeadline: {a['deadline']}\n\nBest regards"  # simple draft
    message = st.text_area("Message", text, key=f"msg{i}", height=180)  # the user can change the text
    link = f"https://mail.google.com/mail/?view=cm&fs=1&to={quote(to)}&su={quote(subject)}&body={quote(message)}"  # a Gmail link with the draft inside
    st.link_button("Open in Gmail", link)  # opens the draft in Gmail
    st.caption("Nothing is sent until you press Send in Gmail.")  # the user stays in control


def show_calendar(i, a):  # the calendar event for an approved calendar action
    st.write("**Calendar event**")  # small heading
    day = st.date_input("Date", key=f"day{i}")  # the user picks the date
    clock = st.time_input("Start time", key=f"time{i}")  # the user picks the time
    start = datetime.combine(day, clock)  # put date and time together
    end = start + timedelta(hours=1)  # the event lasts one hour
    title = a["title"].replace("\\", "\\\\").replace(",", "\\,").replace(";", "\\;")  # calendar files need these signs marked
    rows = [  # the lines of a calendar file
        "BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//MeetMind//EN",  # start of the file
        "BEGIN:VEVENT", f"UID:meetmind-{i}-{start:%Y%m%dT%H%M%S}",  # start of the event, with its own ID
        f"DTSTAMP:{datetime.now():%Y%m%dT%H%M%S}",  # when the file was made
        f"DTSTART:{start:%Y%m%dT%H%M%S}", f"DTEND:{end:%Y%m%dT%H%M%S}",  # start and end time
        f"SUMMARY:{title}", "END:VEVENT", "END:VCALENDAR", "",  # the title, then the end of the file
    ]  # end of the lines
    st.download_button("Download calendar file", "\r\n".join(rows), f"meetmind_{i}.ics", "text/calendar", key=f"ics{i}")  # saves the .ics file


st.set_page_config(page_title="MeetMind")  # the name on the browser tab

st.sidebar.title("MeetMind")  # the name at the top of the side menu
page = st.sidebar.radio("Menu", ["Meetings", "New meeting", "Review actions", "Agent settings"], key="page", label_visibility="collapsed")  # the side menu

if page == "Agent settings":  # the user opened the settings
    settings_page()  # show the settings
    st.stop()  # do not show anything else

if page == "New meeting":  # the user wants to add a meeting
    new_meeting_page()  # show the page
    st.stop()  # do not show anything else


if page == "Meetings" or "current" not in st.session_state:  # the user opened the list, or no meeting is open
    meetings_page()  # show all meetings
    st.stop()  # do not show anything else

MEETING = st.session_state["current"]  # the meeting that is open
FILE = actions_file(MEETING)  # the file with its tasks
st.sidebar.caption(f"Open meeting: {title_of(MEETING)}")  # always show which meeting this is

if not names_file(MEETING).exists() or (st.session_state.get("rename") and "names" not in st.session_state):  # no names yet, or you want to change them
    names_page(MEETING)  # show the "Who is speaking?" page
    st.stop()  # do not show anything else

if not FILE.exists():  # the AI has not read this meeting yet
    st.title("Find the tasks")  # the big heading
    st.write("The names are ready. Now the AI can read the meeting and suggest tasks. Nothing is sent to anyone.")  # what happens next
    if st.button("Find the tasks", type="primary") and find_tasks(MEETING):  # the user clicked, and it worked
        st.rerun()  # show the tasks
    st.stop()  # do not show anything else

actions = json.loads(FILE.read_text(encoding="utf-8"))  # load the tasks into a list
st.title("Review actions")  # the big heading
settings = load_settings()  # your choices from the settings page
apply_autonomy(settings["autonomy"])  # let the AI do only what you allow
if settings["autonomy"] == "auto":  # the AI may approve tasks
    st.caption("AI can make mistakes. It approved some tasks for you, so please check them.")  # honest message to the user
else:  # you approve everything
    st.caption("AI can make mistakes. Nothing happens until you approve it.")  # honest message to the user
st.caption(f"AI level: {LEVELS[settings['autonomy']]}")  # always show how much the AI may do

waiting = sum(a["status"] == "pending" for a in actions)  # count the undecided actions
st.write(f"**{waiting}** of {len(actions)} actions waiting for you")  # show the count

for i, a in enumerate(actions):  # make one card per action
    with st.container(border=True):  # draw a box around the card
        st.subheader(a["title"])  # the action's title
        st.write(f"Type: {a['type']} | Owner: {a['owner']} | Deadline: {a['deadline']}")  # the details
        if a.get("added_by") == "user":  # this task came from the user
            st.caption("Added by you")  # so nobody thinks it came from the AI
        else:  # this task came from the AI
            if settings["show_confidence"]:  # you want to see it
                st.write(f"AI confidence: **{a['confidence']}**")  # how sure the AI says it is
            if settings["show_quote"]:  # you want to see it
                st.info(f"Why? {a.get('speaker') or 'Someone'} said: \"{a['quote']}\"")  # who said it, and the evidence
        if not a["quote_found"]:  # the quote is not in the transcript
            st.error("This quote was not found in the meeting. Please check it.")  # warn the user
        if "unclear" in (a["owner"], a["deadline"]):  # something is missing
            st.warning("Owner or deadline is unclear. Please check it.")  # ask the user to look

        if st.session_state.get("editing") == i:  # this card is being edited
            with st.form(f"form{i}"):  # a small form
                kind = st.selectbox("Type", TYPES, index=TYPES.index(a["type"]))  # choose the kind of action
                title = st.text_input("Title", a["title"])  # box for the title
                owner = st.text_input("Owner", a["owner"])  # box for the owner
                deadline = st.text_input("Deadline", a["deadline"])  # box for the deadline
                if st.form_submit_button("Save changes"):  # the user clicked Save
                    changed = [kind, title, owner, deadline] != [a["type"], a["title"], a["owner"], a["deadline"]]  # True only if something is different
                    update(i, type=kind, title=title, owner=owner, deadline=deadline, edited=changed or a.get("edited", False))  # save, and mark it as edited only if it really changed
                    st.rerun()  # refresh the page
        elif a["status"] == "pending":  # the user has not decided yet
            c1, c2, c3 = st.columns(3)  # three places side by side
            c1.button("Approve", key=f"ok{i}", on_click=decide, args=(i, "approved"))  # say yes
            c2.button("Edit", key=f"edit{i}", on_click=start_edit, args=(i,))  # fix something first
            c3.button("Reject", key=f"no{i}", on_click=decide, args=(i, "rejected"))  # say no
        else:  # the user has already decided
            if a.get("decided_by") == "ai":  # the AI decided
                st.warning("The AI approved this task for you. Please check it.")  # be honest about it
            else:  # you decided
                st.write(f"You **{a['status']}** this action.")  # show the decision
            if a["status"] == "approved" and settings["autonomy"] != "suggest":  # the AI may prepare things
                if a["type"] == "email":  # an approved email
                    show_email(i, a)  # show the email draft
                if a["type"] == "calendar":  # an approved event
                    show_calendar(i, a)  # show the calendar event
            st.button("Undo", key=f"undo{i}", on_click=decide, args=(i, "pending"))  # change your mind

add_task_form()  # show the "Add a task" box under the list

with st.expander("More options"):  # things you don't need often
    st.button("Change the names", on_click=change_names)  # go back to "Who is speaking?"
    st.caption("After changing the names, find the tasks again.")  # the next step
    sure = st.checkbox("I know that my decisions for this meeting will be lost")  # a safety check
    if st.button("Find the tasks again", disabled=not sure) and find_tasks(MEETING):  # make a new list
        st.rerun()  # show the new tasks