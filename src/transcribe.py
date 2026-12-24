import json  # reads and writes JSON
import wave  # reads .wav files
from pathlib import Path  # helps us work with folders and files
import numpy as np  # works with long lists of numbers
from faster_whisper import WhisperModel  # the speech-to-text tool

MEETING = "IS1009a"  # change only this name for another meeting

ROOT = Path(__file__).parent.parent  # the main MeetMind folder
AUDIO = ROOT / "audio" / f"{MEETING}.wav"  # the meeting we listen to
OUTPUT = ROOT / "words" / f"{MEETING}.json"  # where the words are saved

with wave.open(str(AUDIO), "rb") as w:  # open the audio file
    raw = w.readframes(w.getnframes())  # read all the sound data
audio = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0  # numbers between -1 and 1

print("Transcribing...")  # the slow part starts
model = WhisperModel("small", device="cpu", compute_type="int8")  # load the speech model
segments, info = model.transcribe(audio, language="en", vad_filter=True, word_timestamps=True)  # also give the time of each word

words = []  # every word with its time
for s in segments:  # go through each piece of speech
    print(f"[{s.start:.1f}s] {s.text.strip()}", flush=True)  # show it on screen
    for word in s.words:  # go through each word in it
        words.append({"start": round(float(word.start), 2), "end": round(float(word.end), 2), "word": word.word})  # save the word and its time

OUTPUT.parent.mkdir(exist_ok=True)  # make the words folder if it's not there
OUTPUT.write_text(json.dumps(words, ensure_ascii=False), encoding="utf-8")  # save all words
print("Done! Words:", len(words))  # tells us it finished