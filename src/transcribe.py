import wave  # built-in Python tool for reading .wav files
from pathlib import Path  # helps us work with folders and files
import numpy as np  # works with long lists of numbers
from faster_whisper import WhisperModel  # the speech-to-text tool

ROOT = Path(__file__).parent.parent  # the main MeetMind folder
AUDIO = ROOT / "audio" / "IS1009a.wav"  # the new meeting
OUTPUT = ROOT / "transcripts" / "IS1009a.txt"

with wave.open(str(AUDIO), "rb") as w:  # open the audio file for reading
    print("Rate:", w.getframerate(), "Channels:", w.getnchannels(), "Bytes:", w.getsampwidth())  # show the audio format
    raw = w.readframes(w.getnframes())  # read all the sound data

audio = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0  # turn the sound into numbers between -1 and 1
print ("Audio length:", len(audio) / w.getframerate(), "seconds")  # show how long the audio is

print("Loading model...")  # tells us where we are
model = WhisperModel("small", device="cpu", compute_type="int8")  # load the speech model
print("Transcribing...")  # tells us the slow part has started
segments, info = model.transcribe(audio, language="en", vad_filter=True)  # give it the numbers, skipping silence

with open(OUTPUT, "w", encoding="utf-8") as file:  # open the text file for writing
    for s in segments:  # go through each piece of speech
        line = f"[{s.start:.1f}s - {s.end:.1f}s] {s.text.strip()}"  # add the time to the text
        print(line, flush=True)  # show it on screen right away
        file.write(line + "\n")  # save it in the file

print("Done!")  # tells us it finished