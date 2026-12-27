import json  # reads and writes JSON
import re  # finds words in a text
import time  # gives every email its own number
from urllib.parse import quote  # makes text safe to put inside a link
import streamlit as st  # makes the web page
from meetings import ROOT, actions_file, run_ai  # our meetings, and the function that starts the AI
from settings import load_settings  # your choices
from style import heading  # our design
from writer import write_email  # the AI that writes emails

LINKS = {  # the address of an empty email. The app fills in the three parts
    "Gmail": "https://mail.google.com/mail/?view=cm&fs=1&to={to}&su={subject}&body={body}",  # Gmail
    "Outlook": "https://outlook.office.com/mail/deeplink/compose?to={to}&subject={subject}&body={body}",  # Outlook for school and work
}  # end of the links


def summary_file(meeting):  # where the summary of one meeting is saved
    return ROOT / "summaries" / f"{meeting}.json"  # for example IS1009c.json


def show_points(title, points):  # a small heading with sentences under it
    if not points:  # there is nothing to show
        return  # skip it
    st.subheader(title)  # "Main points" or "Decisions"
    for p in points:  # one sentence at a time
        with st.container(gap="xxsmall"):  # keep the sentence and its proof close together
            st.write(p["text"])  # the sentence
            if p["time"] is None:  # we could not find the proof
                st.caption(":material/warning: This was not found in the meeting. Please check it.")  # warn the user
            elif load_settings()["show_quote"]:  # you want to see what was said
                st.caption(f"{int(p['time'] // 60)}:{int(p['time'] % 60):02d}, {p['speaker']}: \"{p['quote']}\"")  # the time, the person and the words


def summary_card(meeting, waiting):  # the summary on the right side of the Review page
    heading("summarize", "Summary", "Written by the AI. It can make mistakes.")  # icon and text
    if not summary_file(meeting).exists():  # the AI has not written it yet
        st.write("This meeting has no summary yet. Your tasks stay the same.")  # nothing will be lost
        if st.button("Write the summary", type="primary", icon=":material/edit_note:"):  # the user wants one
            run_ai("writer.py", meeting)  # let the AI write it
        return  # nothing more to show
    summary = json.loads(summary_file(meeting).read_text(encoding="utf-8"))  # read the summary
    st.write(summary["about"])  # what the meeting was about
    show_points("Main points", summary["points"])  # the most important topics
    show_points("Decisions", summary["decisions"])  # what the group agreed on
    if waiting:  # some tasks are not decided
        st.button(f"Review {len(waiting)} {'task' if len(waiting) == 1 else 'tasks'}", type="primary", icon=":material/arrow_forward:", on_click=st.session_state.update, kwargs={"task": waiting[0]})  # go to the first one


def save_draft(meeting, i, draft):  # save the email of one task
    actions = json.loads(actions_file(meeting).read_text(encoding="utf-8"))  # all tasks of this meeting
    actions[i]["draft"] = draft  # put the email in
    actions_file(meeting).write_text(json.dumps(actions, indent=2, ensure_ascii=False), encoding="utf-8")  # save the list


@st.dialog("The AI is writing your email", dismissible=False)  # a window that locks the page
def new_draft(meeting, i, a):  # let the AI write the email
    with st.spinner("One moment..."):  # show that we are working
        try:  # this can fail, for example without internet
            draft = {**write_email(meeting, a), "failed": False}  # the email from the AI
        except Exception:  # Groq did not answer
            draft = {"to": "", "subject": a["title"], "body": f"Hi,\n\nThis is a follow-up from our meeting: {a['title']}.\nDeadline: {a['deadline']}\n\nBest regards", "failed": True}  # a simple email, so you can still work
    save_draft(meeting, i, {**draft, "address": "", "number": int(time.time()), "about": [a["title"], a["owner"], a["deadline"]]})  # save it, and remember which task it belongs to
    st.rerun()  # close the window


def show_email(i, a):  # the email for an approved task
    meeting, draft = st.session_state["current"], a.get("draft")  # the open meeting, and the saved email
    if not draft or draft["about"] != [a["title"], a["owner"], a["deadline"]]:  # there is no email, or you changed the task
        new_draft(meeting, i, a)  # let the AI write it
        return  # wait for the email
    st.subheader("Your email")  # small heading
    if draft["failed"]:  # the AI could not write it
        st.warning("The AI could not write this email, so here is a simple one.")  # be honest about it
        st.button("Let the AI try again", icon=":material/refresh:", on_click=save_draft, args=(meeting, i, None))  # forget the simple one
    else:  # the AI wrote it
        st.caption("Written by the AI. Read it before you send it.")  # remind the user to check

    def box(field, label, **more):  # one text box that saves what you type
        key = f"{field}_{meeting}_{draft['number']}"  # a name for this box
        make = st.text_area if field == "body" else st.text_input  # the message needs a big box
        make(label, draft[field], key=key, on_change=lambda: save_draft(meeting, i, {**draft, field: st.session_state[key]}), **more)  # save every change

    box("address", f"To ({draft['to']})" if draft["to"] else "To", placeholder="name@example.com")  # you type the address, the AI never guesses it
    box("subject", "Subject")  # you can change it
    box("body", "Message", height=260)  # you can change it
    if re.search(r"\[[^\]]+\]", draft["subject"] + draft["body"]):  # the AI left something open
        st.warning("Fill in the parts in [brackets] before you send it.")  # ask the user to finish it
    program = load_settings()["mail"]  # Gmail or Outlook
    link = LINKS[program].format(to=quote(draft["address"]), subject=quote(draft["subject"]), body=quote(draft["body"]))  # put everything in the link
    st.link_button(f"Open in {program}", link, icon=":material/open_in_new:")  # opens the email in a new tab
    st.html('<style>.stApp:has(textarea:focus, input[type="text"]:focus) [data-testid="stLinkButton"] a { pointer-events: none; opacity: 0.45; }</style>')  # the button waits while you type, so the old text is never opened
    st.caption(f"Changed something? Click next to the box first. Nothing is sent until you press Send in {program}.")  # the user stays in control