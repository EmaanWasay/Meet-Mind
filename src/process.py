import os  # reads the secret token
os.environ["PYANNOTE_METRICS_ENABLED"] = "false"  # do not send usage statistics to pyannote
import json  # writes JSON files
import sys  # reads what the app tells us
import time  # measures how long it takes
import wave  # writes .wav files
from pathlib import Path  # helps us work with folders and files
import av  # opens almost every sound file: wav, m4a, mp3, mp4
import numpy as np  # works with long lists of numbers
import torch  # PyTorch. It must come before Whisper, so Whisper can find the NVIDIA files
from dotenv import load_dotenv  # opens the .env file
from faster_whisper import WhisperModel  # the speech-to-text tool
from pyannote.audio import Pipeline  # the speaker tool

TEST = len(sys.argv) == 1  # True when you click Run in VS Code
MEETING, PEOPLE = ("ZOOM01", 2) if TEST else (sys.argv[1], int(sys.argv[2]))  # the app gives us the meeting and the number of people
GPU = torch.cuda.is_available()  # True if we can use the graphics card

ROOT = Path(__file__).parent.parent  # the main MeetMind folder
load_dotenv(ROOT / ".env")  # load your token from the .env file


def load_sound(path):  # open any sound file with 1 channel and 16000 samples per second
    changer = av.AudioResampler(format="s16", layout="mono", rate=16000)  # the tool that changes the format
    parts = []  # small pieces of sound
    with av.open(str(path)) as file:  # open the file
        for frame in file.decode(audio=0):  # go through the sound, piece by piece
            parts += [p.to_ndarray()[0] for p in changer.resample(frame)]  # change each piece
        parts += [p.to_ndarray()[0] for p in changer.resample(None)]  # the last piece
    return np.concatenate(parts)  # put all pieces together


def get_words(sound):  # what was said
    whisper = WhisperModel("small", device="cuda" if GPU else "cpu", compute_type="float16" if GPU else "int8")  # load Whisper
    begin = time.time()  # start the stopwatch
    segments, _ = whisper.transcribe(sound.astype(np.float32) / 32768, language="en", vad_filter=True, word_timestamps=True)  # speech to text
    words = [{"start": round(float(w.start), 2), "end": round(float(w.end), 2), "word": w.word} for s in segments for w in s.words]  # every word with its time
    print(f"Whisper: {time.time() - begin:.0f} seconds")  # stop the stopwatch
    return words  # give back all words


def get_turns(sound):  # who was speaking
    pipeline = Pipeline.from_pretrained("pyannote/speaker-diarization-community-1", token=os.environ["HF_TOKEN"])  # load pyannote
    pipeline.to(torch.device("cuda" if GPU else "cpu"))  # move it to the graphics card if we have one
    begin = time.time()  # start the stopwatch
    waveform = torch.from_numpy(sound.astype(np.float32) / 32768).unsqueeze(0)  # make a tensor with 1 channel
    result = pipeline({"waveform": waveform, "sample_rate": 16000}, max_speakers=PEOPLE)  # find the voices
    print(f"pyannote: {time.time() - begin:.0f} seconds")  # stop the stopwatch
    return [{"start": round(t.start, 2), "end": round(t.end, 2), "speaker": name} for t, _, name in result.exclusive_speaker_diarization.itertracks(yield_label=True)]  # the list of turns


def join(words, turns):  # who said what
    lines = []  # the new transcript
    for word in words:  # go through every word
        middle = (word["start"] + word["end"]) / 2  # the middle of the word
        speaker = min(turns, key=lambda t: max(t["start"] - middle, middle - t["end"], 0))["speaker"]  # the closest speaker
        last = lines[-1] if lines else None  # the line we are building now
        length = last["end"] - last["start"] if last else 0  # how many seconds this line is already
        pause = word["start"] - last["end"] if last else 0  # the silence before this word
        new_line = last is None or last["speaker"] != speaker or pause > 2  # new person or a silence
        if length > 10 and (last["text"].endswith((".", "?", "!")) or pause > 0.4):  # long line, and a full stop or a breath
            new_line = True  # start a new line
        if length > 20:  # still no full stop and no breath
            new_line = True  # start a new line anyway
        if new_line:  # we need a new line
            lines.append({"start": word["start"], "end": word["end"], "speaker": speaker, "text": word["word"].strip()})  # start it
        else:  # the same person keeps talking
            last["end"] = word["end"]  # the line gets longer
            last["text"] += word["word"]  # add the word
    return "\n".join(f"[{x['start']:.1f}s - {x['end']:.1f}s] {x['speaker']}: {x['text']}" for x in lines) + "\n"  # the finished text


def save(folder, name, text):  # save one text file
    (ROOT / folder).mkdir(exist_ok=True)  # make the folder if it's not there
    (ROOT / folder / name).write_text(text, encoding="utf-8")  # write the file


print("Running on:", "graphics card" if GPU else "processor")  # show which one we use
source = ROOT / "audio" / "ZOOM01.wav" if TEST else next((ROOT / "audio").glob(f"{MEETING}_upload.*"))  # the sound file
sound = load_sound(source)  # read the sound
print(f"Sound: {len(sound) / 16000 / 60:.1f} minutes")  # show how long it is
print("Step 1 of 2: writing down the words...")  # the app shows this to the user
words = get_words(sound)  # sound to words
print("Step 2 of 2: finding who is speaking...")  # the app shows this to the user
turns = get_turns(sound)  # find the speakers
if not words or not turns:  # nobody spoke
    raise SystemExit("I could not hear any speech in this recording.")  # stop with a clear message
print(f"Finished: {len(words)} words, {len({t['speaker'] for t in turns})} speakers")  # a short result

if TEST:  # you clicked Run
    raise SystemExit("This was only a speed test. Nothing was saved.")  # keep your ZOOM01 results as they are

with wave.open(str(ROOT / "audio" / f"{MEETING}.wav"), "wb") as w:  # save the sound for the "Who is speaking?" page
    w.setnchannels(1)  # one channel
    w.setsampwidth(2)  # 2 bytes for each sample
    w.setframerate(16000)  # samples per second
    w.writeframes(sound.tobytes())  # the sound itself
save("words", f"{MEETING}.json", json.dumps(words, ensure_ascii=False))  # save the words
save("transcripts", f"{MEETING}_speakers.txt", join(words, turns))  # save the transcript
save("speakers", f"{MEETING}.json", json.dumps(turns, indent=2))  # save the speakers
source.unlink()  # delete the uploaded copy, because we have our own .wav now