import streamlit as st  # makes the web page


def privacy_box():  # what happens with your voice
    st.info(  # a box with the facts
        "**What happens with your voice?**\n"  # the question people have
        "- It is used to write down the meeting and show who said what.\n"  # the purpose
        "- The audio stays on this computer.\n"  # where the audio goes
        "- The text and your name are sent to Groq, a cloud AI service.\n"  # where the text goes
        "- We do not save a voiceprint.\n"  # no saved voices
        "- You can say no, stop, or delete the meeting at any time."  # it is a free choice
    )  # end of the box


def consent_form():  # everyone writes their name and agrees. Gives back the people, or nothing if it is not finished
    form = st.session_state.setdefault("form", 0)  # the number of this form. Every meeting gets a new, empty form
    st.session_state.setdefault(f"form_count{form}", 2)  # 2 people at the start
    count = st.number_input("How many people?", min_value=1, max_value=10, key=f"form_count{form}")  # how many people
    people = []  # the list of participants
    for i in range(int(count)):  # one row for each person
        with st.container(key=f"person{i}"):  # a row for this person
            one, two, three = st.columns([4, 4, 3], vertical_alignment="bottom")  # three places side by side
            name = one.text_input(f"Name {i + 1}", key=f"form_name{form}_{i}").strip()  # the person writes their name
            role = two.text_input("Role (optional)", key=f"form_role{form}_{i}").strip()  # for example project manager
            agree = three.checkbox("I agree to be recorded", key=f"form_agree{form}_{i}")  # never ticked in advance
            people.append({"name": name, "role": role, "agree": agree})  # add the person to the list

    names = [p["name"].lower() for p in people]  # all names in small letters
    problem = None  # nothing is wrong yet
    if "" in names:  # somebody has no name
        problem = "Please fill in every name."  # say what is missing
    elif len(set(names)) < len(names):  # two people have the same name
        problem = "Two people have the same name. Please add a last name."  # say how to fix it
    elif not all(p["agree"] for p in people):  # somebody did not agree
        problem = "Everyone must agree before you can add the recording."  # say why we wait
    if problem:  # something is not ready
        st.warning(problem)  # show the message
        return None  # not finished yet
    return people  # everyone agreed