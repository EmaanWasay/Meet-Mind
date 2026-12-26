import base64  # turns sound into text, so it fits inside the page
import io  # a file that lives only in memory
import json  # reads and writes JSON
import wave  # reads .wav files
from pathlib import Path  # helps us work with folders and files
import numpy as np  # works with long lists of numbers
import streamlit as st  # makes the web page
from introductions import find_introductions  # the AI that finds where people say their name

ROOT = Path(__file__).parent.parent  # the main MeetMind folder
CHOOSE = "Choose a name"  # the first choice in every list
UNKNOWN = "I don't know"  # the honest choice


@st.cache_data  # load the audio only once, so the page stays fast
def load_audio(meeting):  # read the sound of the meeting
    with wave.open(str(ROOT / "audio" / f"{meeting}.wav"), "rb") as w:  # open the audio file
        return np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16), w.getframerate()  # the sound and its speed


def play(clip, rate):  # show a player with the sound inside the page
    loud = clip / max(np.abs(clip).max(), 1) * 30000  # make quiet voices louder
    memory = io.BytesIO()  # an empty file in memory
    with wave.open(memory, "wb") as w:  # write a small .wav file into it
        w.setnchannels(1)  # one channel
        w.setsampwidth(2)  # 2 bytes for each sample
        w.setframerate(rate)  # samples per second
        w.writeframes(loud.astype(np.int16).tobytes())  # the sound itself
    code = base64.b64encode(memory.getvalue()).decode()  # the sound as text
    st.html(f'<audio controls style="width:100%" src="data:audio/wav;base64,{code}"></audio>')  # the player


def names_page(meeting):  # the "Who is speaking?" page
    st.title("Who is speaking?")  # the big heading
    st.write("Listen to each voice and choose the name. MeetMind waits for you before it makes any tasks or emails.")  # what to do

    turns = json.loads((ROOT / "speakers" / f"{meeting}.json").read_text(encoding="utf-8"))  # who spoke when
    rows = (ROOT / "transcripts" / f"{meeting}_speakers.txt").read_text(encoding="utf-8").splitlines()  # the transcript with speakers
    sound, rate = load_audio(meeting)  # the audio
    people = st.session_state["meeting"]["participants"]  # the names from the consent page
    choices = [CHOOSE] + [p["name"] for p in people] + [UNKNOWN]  # what the user can pick

    saved = ROOT / "names" / f"{meeting}.json"  # your choices from last time
    if saved.exists():  # you already named these voices before
        st.success("Your names from last time are filled in. Just check them and continue.")  # tell the user
        for speaker, name in json.loads(saved.read_text(encoding="utf-8"))["names"].items():  # go through the saved names
            if f"voice_{speaker}" not in st.session_state:  # only the first time
                st.session_state[f"voice_{speaker}"] = name  # choose the name in the list

    if "intro" not in st.session_state:  # we have not asked the AI yet
        with st.spinner("Finding where people introduce themselves..."):  # show that we are working
            try:  # this can fail, for example without internet
                st.session_state["intro"] = find_introductions(meeting, people)  # ask the AI
            except Exception as error:  # something went wrong
                st.session_state["intro"] = {}  # continue without the AI
                st.warning(f"The AI could not find the introductions ({type(error).__name__}). You can still listen and choose.")  # tell the user
    intro = st.session_state["intro"]  # what the AI found

    chosen = {}  # the name for each voice
    for number, speaker in enumerate(sorted({t["speaker"] for t in turns}), start=1):  # one box for each voice
        if number % 2 == 1:  # voice 1, 3, 5...
            places = st.columns(2, gap="medium")  # begin a new row with two places
        with places[(number - 1) % 2], st.container(border=True, key=f"card_voice{number}", height="stretch"):  # draw a card
            st.subheader(f"Voice {number}")  # a friendly title
            found = intro.get(speaker)  # what the AI found for this voice
            if found:  # the AI found a good moment
                begin, end, words = found["start"], found["end"], found["words"]  # play that moment
            else:  # the AI found nothing, so we use a simple rule
                own = [t for t in turns if t["speaker"] == speaker]  # everything this voice said
                first = next((t for t in own if t["end"] - t["start"] >= 4.5), own[0])  # their first longer speech
                begin, end, words = first["start"], first["end"], ""  # play that moment
            end = min(end, begin + 10)  # the clip is at most 10 seconds
            if not words:  # the AI found nothing, but we can still show the text of the clip
                words = "".join(w["word"] for w in json.loads((ROOT / "words" / f"{meeting}.json").read_text(encoding="utf-8")) if begin <= w["start"] < end).strip()  # every word in this clip
            play(sound[int(begin * rate):int(end * rate)].astype(float), rate)  # a small player
            if words:  # only if there is text
                st.caption(f"In this clip: \"{words[:200]}\"")  # show the words of the clip
            if found and found["name"] != "unknown":  # the AI has a suggestion
                st.info(f"AI suggestion: **{found['name']}**. Please listen and check.")  # show it, but don't choose it
            chosen[speaker] = st.selectbox("Name (choose or type a new one)", choices, key=f"voice_{speaker}", accept_new_options=True)  # the user picks or types the name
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
        saved.parent.mkdir(exist_ok=True)  # make the folder if it's not there
        saved.write_text(json.dumps(record, indent=2, ensure_ascii=False), encoding="utf-8")  # save them
        st.session_state["names"] = names  # remember them while the app is open
        st.rerun()  # go to the next page