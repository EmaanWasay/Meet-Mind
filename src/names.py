import json  # reads and writes JSON
import wave  # reads .wav files
from pathlib import Path  # helps us work with folders and files
import numpy as np  # works with long lists of numbers
import streamlit as st  # makes the web page

ROOT = Path(__file__).parent.parent  # the main MeetMind folder
CHOOSE = "Choose a name"  # the first choice in every list
UNKNOWN = "I don't know"  # the honest choice


@st.cache_data  # load the audio only once, so the page stays fast
def load_audio(meeting):  # read the sound of the meeting
    with wave.open(str(ROOT / "audio" / f"{meeting}.wav"), "rb") as w:  # open the audio file
        return np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16), w.getframerate()  # the sound and its speed


def names_page(meeting):  # the "Who is speaking?" page
    st.title("Who is speaking?")  # the big heading
    st.write("Listen to each voice and choose the name. MeetMind waits for you before it makes any tasks or emails.")  # what to do

    turns = json.loads((ROOT / "speakers" / f"{meeting}.json").read_text(encoding="utf-8"))  # who spoke when
    rows = (ROOT / "transcripts" / f"{meeting}_speakers.txt").read_text(encoding="utf-8").splitlines()  # the transcript with speakers
    sound, rate = load_audio(meeting)  # the audio
    people = st.session_state["meeting"]["participants"]  # the names from the consent page
    choices = [CHOOSE] + [p["name"] for p in people] + [UNKNOWN]  # what the user can pick

    chosen = {}  # the name for each voice
    for number, speaker in enumerate(sorted({t["speaker"] for t in turns}), start=1):  # one box for each voice
        with st.container(border=True):  # draw a box
            st.subheader(f"Voice {number}")  # a friendly title
            longest = max((t for t in turns if t["speaker"] == speaker), key=lambda t: t["end"] - t["start"])  # their longest speech
            begin = int(longest["start"] * rate)  # where the clip starts
            end = int(min(longest["end"], longest["start"] + 8) * rate)  # the clip is at most 8 seconds
            st.audio(sound[begin:end], sample_rate=rate)  # a small player
            texts = [r.split(f"{speaker}: ", 1)[1] for r in rows if f"{speaker}: " in r]  # everything this voice said
            if texts:  # only if there is text
                st.caption("They also said: " + max(texts, key=len)[:150] + "...")  # show a part of the longest text
            chosen[speaker] = st.selectbox("Name", choices, key=f"voice_{speaker}")  # the user picks the name

    ready = CHOOSE not in chosen.values()  # True when every voice has a choice
    if not ready:  # something is missing
        st.warning("Please choose a name for every voice. You can also pick \"I don't know\".")  # tell the user
    if st.button("Save names and continue", type="primary", disabled=not ready):  # works only when all is chosen
        names = {}  # the final names
        for number, speaker in enumerate(sorted(chosen), start=1):  # go through the voices
            names[speaker] = f"Unknown speaker {number}" if chosen[speaker] == UNKNOWN else chosen[speaker]  # a real name or "Unknown"
        text = "\n".join(rows)  # the whole transcript
        for speaker, name in names.items():  # go through the names
            text = text.replace(f"] {speaker}: ", f"] {name}: ")  # put the real name in
        (ROOT / "transcripts" / f"{meeting}_named.txt").write_text(text, encoding="utf-8")  # save the new transcript
        record = {"names": names, "participants": people}  # the names and the roles
        (ROOT / "names").mkdir(exist_ok=True)  # make the folder if it's not there
        (ROOT / "names" / f"{meeting}.json").write_text(json.dumps(record, indent=2, ensure_ascii=False), encoding="utf-8")  # save them
        st.session_state["names"] = names  # remember them while the app is open
        st.rerun()  # go to the next page