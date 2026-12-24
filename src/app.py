import json  # reads and writes JSON
from pathlib import Path  # helps us work with folders and files
import streamlit as st  # makes the web page

FILE = Path(__file__).parent.parent / "actions" / "ES2004a.json"  # the actions Qwen found
actions = json.loads(FILE.read_text(encoding="utf-8"))  # load them into a list


def update(i, **changes):  # change action number i and save it
    actions[i].update(changes)  # put the new values in
    FILE.write_text(json.dumps(actions, indent=2, ensure_ascii=False), encoding="utf-8")  # save to the file
    st.session_state["editing"] = None  # close the edit form


def start_edit(i):  # runs when the user clicks Edit
    st.session_state["editing"] = i  # remember which card is being edited


st.set_page_config(page_title="MeetMind")  # the name on the browser tab
st.title("Review actions")  # the big heading
st.caption("AI can make mistakes. Nothing happens until you approve it.")  # honest message to the user

waiting = sum(a["status"] == "pending" for a in actions)  # count the undecided actions
st.write(f"**{waiting}** of {len(actions)} actions waiting for you")  # show the count

for i, a in enumerate(actions):  # make one card per action
    with st.container(border=True):  # draw a box around the card
        st.subheader(a["title"])  # the action's title
        st.write(f"Type: {a['type']} | Owner: {a['owner']} | Deadline: {a['deadline']}")  # the details
        st.write(f"AI confidence: **{a['confidence']}**")  # how sure the AI says it is
        st.info(f"Why? Someone said: \"{a['quote']}\"")  # the evidence from the meeting
        if not a["quote_found"]:  # the quote is not in the transcript
            st.error("This quote was not found in the meeting. Please check it.")  # warn the user
        if "unclear" in (a["owner"], a["deadline"]):  # something is missing
            st.warning("Owner or deadline is unclear. Please check it.")  # ask the user to look

        if st.session_state.get("editing") == i:  # this card is being edited
            with st.form(f"form{i}"):  # a small form
                title = st.text_input("Title", a["title"])  # box for the title
                owner = st.text_input("Owner", a["owner"])  # box for the owner
                deadline = st.text_input("Deadline", a["deadline"])  # box for the deadline
                if st.form_submit_button("Save changes"):  # the user clicked Save
                    update(i, title=title, owner=owner, deadline=deadline, edited=True)  # save the new values
                    st.rerun()  # refresh the page
        elif a["status"] == "pending":  # the user has not decided yet
            c1, c2, c3 = st.columns(3)  # three places side by side
            c1.button("Approve", key=f"ok{i}", on_click=update, args=(i,), kwargs={"status": "approved"})  # say yes
            c2.button("Edit", key=f"edit{i}", on_click=start_edit, args=(i,))  # fix something first
            c3.button("Reject", key=f"no{i}", on_click=update, args=(i,), kwargs={"status": "rejected"})  # say no
        else:  # the user has already decided
            st.write(f"You **{a['status']}** this action.")  # show the decision
            st.button("Undo", key=f"undo{i}", on_click=update, args=(i,), kwargs={"status": "pending"})  # change your mind