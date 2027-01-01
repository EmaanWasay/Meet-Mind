import json  # reads and writes JSON
from html import escape  # makes names safe to put on the page
import streamlit as st  # makes the web page
from calendar_page import calendar_file, calendar_page, guess_day, guess_time, meeting_day, say_when, when_boxes  # our "Calendar" page
from cards import show_email, summary_card, summary_file  # the email and the summary
from meetings import ROOT, actions_file, find_tasks, home_page, names_file, open_meeting, title_of  # our "Home" page
from new_meeting import new_meeting_page  # our "New meeting" page
from names import names_page  # our "Who is speaking?" page
from settings import load_settings, settings_page, use_text_size  # our "Agent settings" page
from style import KINDS, LOGO, MENU, badge, conversation, face, heading, show_logo, use_style  # our design

TYPES = ["task", "email", "calendar"]  # the three kinds of action


def save():  # save all actions to the file
    FILE.write_text(json.dumps(actions, indent=2, ensure_ascii=False), encoding="utf-8")  # write the list


def update(i, **changes):  # change action number i and save it
    actions[i].update(changes)  # put the new values in
    save()  # save to the file
    st.session_state["editing"] = None  # close the edit form


def start_edit(i):  # runs when the user clicks Edit
    st.session_state["editing"] = i  # remember which card is being edited


def pick(i):  # the user clicked a task in the list
    st.session_state["task"] = i  # show this task
    st.session_state["editing"] = None  # close the edit form


def decide(i, status, day=None, clock=None):  # the user clicked Approve, Reject or Undo
    update(i, status=status, decided_by="user", day=day, clock=clock)  # remember that a person decided, and the date
    draft = status == "approved" and actions[i]["type"] == "email"  # is there a draft to look at?
    if status != "pending":  # the user made a decision
        st.toast(f"{status.capitalize()}{' and added to the calendar' if day else ''}: {actions[i]['title']}")  # a small message in the corner
        if not draft:  # nothing more to do here
            st.session_state["task"] = next((n for n, a in enumerate(actions) if a["status"] == "pending"), i)  # go to the next undecided task


def lines_around(a):  # what people said just before and after this task
    found = []  # every line of the meeting
    for row in (ROOT / "transcripts" / f"{MEETING}_named.txt").read_text(encoding="utf-8").splitlines():  # go through the transcript
        time_part, rest = row.split("] ", 1)  # separate the time from the rest
        name, words = rest.split(": ", 1)  # separate the name from the words
        found.append((float(time_part[1:].split("s")[0]), name, words))  # save all three
    place = next((n for n, line in enumerate(found) if line[0] == a.get("time")), None)  # the line with the proof
    return [] if place is None else found[max(0, place - 2):place + 2]  # two lines before and one after


def apply_autonomy(level):  # follow the level from the settings page
    changed = False  # nothing changed yet
    for a in actions:  # go through the actions
        by = a.get("decided_by")  # who decided: "user", "ai" or nobody
        if level == "auto" and a["status"] == "pending" and by is None and a["confidence"] == "high" and a["quote_found"]:  # the AI is sure and nobody has decided
            day, clock = guess_day(a["deadline"], meeting_day(MEETING)), guess_time(a["deadline"])  # turn the words into a date and a time
            a.update(status="approved", decided_by="ai", day=str(day) if day else None, clock=f"{clock:%H:%M}" if day and clock else None)  # the AI approves it and puts it in the calendar
            changed = True  # we must save
        if level != "auto" and by == "ai":  # the AI is no longer allowed to decide
            a.update(status="pending", decided_by=None)  # give the decision back to the user
            changed = True  # we must save
    if changed:  # something is different
        save()  # save the list


def add_task_form():  # lets the user add a task that the AI missed
    with st.expander("Did the AI miss something? Add a task", icon=":material/add:"):  # opens when the user clicks it
        with st.form("new_task", clear_on_submit=True):  # a form that becomes empty after saving
            title = st.text_input("What needs to be done?")  # box for the title
            people = [p["name"] for p in st.session_state["meeting"]["participants"]]  # the people in this meeting
            owner = st.selectbox("Who will do it?", people + ["everyone"])  # choose the person
            day = st.date_input("Deadline (optional)", None, format="DD/MM/YYYY")  # box for the deadline
            kind = st.selectbox("Type", TYPES)  # choose the kind of action
            if st.form_submit_button("Add task"):  # the user clicked the button
                if not title.strip():  # the title is empty
                    st.warning("Please write what needs to be done.")  # ask for it
                else:  # everything is fine
                    actions.append({  # put the new task at the end of the list
                        "type": kind, "title": title.strip(), "owner": owner,  # what and who
                        "deadline": f"{day.day} {day:%B}" if day else "no deadline", "day": str(day) if day else None, "clock": None,  # when
                        "confidence": "", "quote": "", "quote_found": True,  # no AI information here
                        "status": "approved", "added_by": "user", "decided_by": "user",  # you wrote it, so it's already approved
                    })  # end of the new task
                    save()  # save the list
                    st.rerun()  # refresh the page


def change_names():  # the user wants to name the voices again
    st.session_state["rename"] = True  # show the names page
    st.session_state.pop("names", None)  # forget the last answer


st.set_page_config(page_title="MeetMind", page_icon=str(LOGO), layout="wide")  # name, icon, and use the whole screen
use_style()  # switch our design on
use_text_size()  # normal, large or very large text

for key in [k for k in st.session_state if k.startswith("form_")]:  # everything you typed on the "New meeting" page
    st.session_state[key] = st.session_state[key]  # keep it when you visit another page

if "next_meeting" in st.session_state:  # the AI just finished
    open_meeting(st.session_state.pop("next_meeting"))  # open that meeting

with st.container(key="topbar"):  # the bar at the top of every page
    logo_side, menu_side = st.columns([2, 5], vertical_alignment="center")  # logo on the left, menu on the right
    with logo_side:  # the left side
        show_logo()  # logo and name
    page = menu_side.radio("Menu", list(MENU), key="page", horizontal=True, format_func=lambda name: f"{MENU[name]} {name}", label_visibility="collapsed", width="stretch")  # the menu with icons

if "problem" in st.session_state:  # the AI stopped with an error
    st.error("Something went wrong. Nothing was changed. Please try again.")  # tell the user
    with st.expander("Technical details"):  # only for us
        st.code(st.session_state.pop("problem"))  # the last lines help us find the reason

if page == "Settings":  # the user opened the settings
    settings_page()  # show the settings
    st.stop()  # do not show anything else

if page == "New meeting":  # the user wants to add a meeting
    new_meeting_page()  # show the page
    st.stop()  # do not show anything else

if page == "Calendar":  # the user wants to see the dates
    calendar_page()  # show the calendar
    st.stop()  # do not show anything else

if page == "Home" or "current" not in st.session_state:  # the user opened the first page, or no meeting is open
    home_page()  # show the first page
    st.stop()  # do not show anything else

MEETING = st.session_state["current"]  # the meeting that is open
FILE = actions_file(MEETING)  # the file with its tasks

if not names_file(MEETING).exists() or (st.session_state.get("rename") and "names" not in st.session_state):  # no names yet, or you want to change them
    names_page(MEETING)  # show the "Who is speaking?" page
    st.stop()  # do not show anything else

if not FILE.exists():  # the AI has not read this meeting yet
    with st.columns([1, 2, 1])[1], st.container(border=True, key="card_find"):  # one card in the middle of the page
        heading("search", "Find the tasks", "The names are ready. Now the AI can read the meeting.")  # icon and text
        st.caption("The AI only makes a list. Nothing is sent to anyone.")  # what happens next
        if st.button("Find the tasks", type="primary", width="stretch") and find_tasks(MEETING):  # the user clicked, and it worked
            st.rerun()  # show the tasks
    st.stop()  # do not show anything else

actions = json.loads(FILE.read_text(encoding="utf-8"))  # load the tasks into a list
people = st.session_state["meeting"]["participants"]  # everybody in the meeting
settings = load_settings()  # your choices from the settings page
apply_autonomy(settings["autonomy"])  # let the AI do only what you allow
waiting = [n for n, a in enumerate(actions) if a["status"] == "pending"]  # the undecided tasks
first = "summary" if summary_file(MEETING).exists() else waiting[0] if waiting else 0  # start with the summary, if there is one
now = st.session_state.get("task", first)  # what is open on the right side
now = now if now == "summary" else min(now, max(0, len(actions) - 1))  # the summary, or a task that really exists

list_side, task_side = st.columns([4, 7], gap="large")  # all tasks on the left, one task on the right
with list_side:  # the left side
    st.html(f'<div class="mm-big">{escape(title_of(MEETING))}</div>')  # the name of the meeting
    done = len(actions) - len(waiting)  # how many are finished
    st.progress(done / max(1, len(actions)), f"**{done} of {len(actions)}** reviewed")  # a bar that grows with every decision
    rows = st.container(key="tasks", gap="xxsmall")  # keep the rows close together
    rows.button("Summary", key=f"pick_{'on' if now == 'summary' else 'off'}_summary", icon=":material/summarize:", width="stretch", on_click=pick, args=("summary",))  # the first row is the summary
    for i, a in enumerate(actions):  # one row for each task
        icon = {"approved": "check_circle", "rejected": "cancel"}.get(a["status"], "radio_button_unchecked")  # a tick, a cross, or an empty circle
        rows.button(a["title"], key=f"pick_{'on' if i == now else 'off'}{i}", icon=f":material/{icon}:", width="stretch", on_click=pick, args=(i,))  # click to open this task
    add_task_form()  # the "Add a task" box
    with st.expander("More options", icon=":material/more_horiz:"):  # things you don't need often
        st.button("Change the names", on_click=change_names)  # go back to "Who is speaking?"
        st.caption("After changing the names, find the tasks again.")  # the next step
        sure = st.checkbox("I know that my decisions for this meeting will be lost")  # a safety check
        if st.button("Find the tasks again", disabled=not sure) and find_tasks(MEETING):  # make a new list
            st.rerun()  # show the new tasks

with task_side, st.container(border=True, key="card_task"):  # the big card on the right side
    if now == "summary":  # the user wants to read the summary
        summary_card(MEETING, waiting)  # show it
        st.stop()  # there is nothing more to show
    if not actions:  # the AI found nothing
        st.info("The AI found no tasks in this meeting. You can add one on the left.")  # what to do now
        st.stop()  # there is nothing more to show
    i, a = now, actions[now]  # the open task
    colour, icon = KINDS[a["type"]]  # the colour and icon of its type
    heading(icon, a["title"], f'<span class="mm-who">{face(a["owner"], people)} {escape(a["owner"])}</span>', a["type"])  # the icon, the title and the person
    labels = [badge(colour, icon, a["type"].capitalize()), badge("gray", "schedule", a["deadline"])]  # the type and the deadline
    if settings["show_confidence"] and a["confidence"]:  # you want to see how sure the AI is
        labels.append(badge("gray", "neurology", f"AI confidence: {a['confidence']}"))  # grey on purpose, because "high" can still be wrong
    if a.get("added_by") == "user":  # this task came from the user
        labels.append(badge("gray", "edit_note", "Added by you"))  # so nobody thinks it came from the AI
    st.markdown(" ".join(labels))  # show the labels side by side
    if "unclear" in (a["owner"], a["deadline"]):  # something is missing
        st.warning("The person or the deadline is unclear. Please check it.")  # ask the user to look

    if a["quote"] and settings["show_quote"]:  # the AI gave a proof, and you want to see it
        st.caption("Why did the AI suggest this?")  # the question people have
        talk = lines_around(a)  # what people said
        if a["quote_found"] and talk:  # we know where it was said
            conversation(talk, a["time"], people)  # show it like a chat
        elif a["quote_found"]:  # we only have the quote
            st.info(f"{a.get('speaker') or 'Someone'} said: \"{a['quote']}\"", icon=":material/format_quote:")  # show the quote
    if not a["quote_found"]:  # the quote is not in the transcript
        st.error("This quote was not found in the meeting. Please check it.")  # warn the user

    if st.session_state.get("editing") == i:  # the user wants to change it
        with st.form(f"form{i}"):  # a small form
            one, two = st.columns(2)  # two boxes side by side
            title = st.text_input("Title", a["title"])  # box for the title
            owner = one.text_input("Person", a["owner"])  # box for the person
            deadline = two.text_input("Deadline", a["deadline"])  # box for the deadline
            kind = st.segmented_control("Type", TYPES, default=a["type"], format_func=str.capitalize) or a["type"]  # choose the kind of action
            if st.form_submit_button("Save changes", type="primary"):  # the user clicked Save
                changed = [kind, title, owner, deadline] != [a["type"], a["title"], a["owner"], a["deadline"]]  # True only if something is different
                update(i, type=kind, title=title, owner=owner, deadline=deadline, edited=changed or a.get("edited", False))  # save, and mark it as edited only if it really changed
                st.rerun()  # refresh the page
    elif a["status"] == "pending":  # the user has not decided yet
        day, clock = when_boxes(MEETING, i, a)  # the date for the calendar
        c1, c2, c3 = st.columns([2, 1, 1])  # Approve is the biggest
        c1.button("Approve", key=f"ok{i}", icon=":material/check:", type="primary", width="stretch", on_click=decide, args=(i, "approved", day, clock))  # say yes, with this date
        c2.button("Edit", key=f"edit{i}", icon=":material/edit:", width="stretch", on_click=start_edit, args=(i,))  # fix something first
        c3.button("Reject", key=f"no{i}", icon=":material/close:", width="stretch", on_click=decide, args=(i, "rejected"))  # say no
        st.caption("AI can make mistakes. Nothing happens until you approve it.")  # honest message to the user
    else:  # somebody has already decided
        if a.get("decided_by") == "ai":  # the AI decided
            st.warning("The AI approved this task for you. Please check it." + (f" It's in the calendar on {say_when(a)}." if a.get("day") else ""))  # be honest about it, and show the date
        else:  # you decided
            if a["status"] == "approved":  # you said yes
                st.success("You approved this task." + (f" It's in the calendar on {say_when(a)}." if a.get("day") else ""))  # show the date too
            else:  # you said no
                st.info("You rejected this task.")  # show the decision
        if a["status"] == "approved" and settings["autonomy"] != "suggest":  # the AI may prepare things
            if a["type"] == "email":  # an approved email
                show_email(i, a)  # show the email draft
            if a.get("day"):  # it is in the calendar
                st.download_button("Download for Google Calendar or Outlook", calendar_file(MEETING, i, a), f"meetmind_{i}.ics", "text/calendar", key=f"ics{i}", icon=":material/download:")  # saves the .ics file
        st.button("Undo", key=f"undo{i}", icon=":material/undo:", on_click=decide, args=(i, "pending"))  # change your mind