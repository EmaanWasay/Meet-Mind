import os  # reads the secret token
os.environ["PYANNOTE_METRICS_ENABLED"] = "false"  # do not send usage statistics to pyannote
import json  # reads and writes JSON
import time  # measures how long it takes
import wave  # reads .wav files
from pathlib import Path  # helps us work with folders and files
import numpy as np  # works with long lists of numbers
import torch  # PyTorch, runs the neural networks
from dotenv import load_dotenv  # opens the .env file
from pyannote.audio import Pipeline  # the speaker diarization tool

MEETING = "IS1009a"  # the meeting we test
PEOPLE = 4  # how many people are in the meeting

ROOT = Path(__file__).parent.parent  # the main MeetMind folder
AUDIO = ROOT / "audio" / f"{MEETING}.wav"  # the sound file
OUTPUT = ROOT / "speakers" / f"{MEETING}.json"  # where the result is saved
load_dotenv(ROOT / ".env")  # load your token from the .env file

with wave.open(str(AUDIO), "rb") as w:  # open the audio file
    rate = w.getframerate()  # samples per second, 16000 for us
    raw = w.readframes(w.getnframes())  # read all the sound data
sound = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0  # numbers between -1 and 1
waveform = torch.from_numpy(sound).unsqueeze(0)  # make a tensor with the shape (1 channel, samples)
print("Tensor shape:", tuple(waveform.shape))  # show the shape

device = torch.device("cuda" if torch.cuda.is_available() else "cpu")  # use the graphics card if PyTorch can see it
print("Running on:", device)  # show which one it is
pipeline = Pipeline.from_pretrained("pyannote/speaker-diarization-community-1", token=os.environ["HF_TOKEN"])  # load the trained models
pipeline.to(device)  # move the models to the graphics card or processor

print("Finding speakers...")  # the slow part starts
begin = time.time()  # start the stopwatch
result = pipeline({"waveform": waveform, "sample_rate": rate}, max_speakers=PEOPLE)  # at most 4 peopleprint(f"Finished in {time.time() - begin:.0f} seconds")  # stop the stopwatch

turns = []  # who spoke when
for turn, _, speaker in result.exclusive_speaker_diarization.itertracks(yield_label=True):  # one speaker at a time
    turns.append({"start": round(turn.start, 2), "end": round(turn.end, 2), "speaker": speaker})  # save the turn

OUTPUT.parent.mkdir(exist_ok=True)  # make the speakers folder if it's not there
OUTPUT.write_text(json.dumps(turns, indent=2), encoding="utf-8")  # save the result

for t in turns[:12]:  # the first 12 turns
    print(f"{t['start']:7.1f}s - {t['end']:7.1f}s  {t['speaker']}")  # show them
for name in sorted({t["speaker"] for t in turns}):  # go through each speaker
    total = sum(t["end"] - t["start"] for t in turns if t["speaker"] == name)  # add up their speaking time
    print(f"{name} spoke for {total:.0f} seconds")  # show the total
print("Voice embeddings:", result.speaker_embeddings.shape)  # one list of numbers per speaker