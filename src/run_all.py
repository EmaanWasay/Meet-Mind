import os  # reads the secret token
os.environ["PYANNOTE_METRICS_ENABLED"] = "false"  # do not send usage statistics to pyannote
import json  # reads and writes JSON
import time  # measures how long it takes
import wave  # reads .wav files
from pathlib import Path  # helps us work with folders and files
import numpy as np  # works with long lists of numbers
import torch  # PyTorch, runs the neural networks
from dotenv import load_dotenv  # opens the .env file
from faster_whisper import WhisperModel  # the speech-to-text tool
from pyannote.audio import Pipeline  # the speaker tool
from torchaudio.functional import resample  # changes the speed of a sound file

MEETINGS = ["ZOOM01"]  # our own Zoom meeting
PEOPLE = 2  # at most 2 people: Emaan and Shumail

ROOT = Path(__file__).parent.parent  # the main MeetMind folder
load_dotenv(ROOT / ".env")  # load your token from the .env file
for folder in ("words", "speakers", "transcripts"):  # the 3 folders we need
    (ROOT / folder).mkdir(exist_ok=True)  # make each one if it's not there


def fix_sound(path):  # make a .wav file fit our models: 1 channel and 16000 samples per second
    with wave.open(str(path), "rb") as w:  # open the file
        channels, size, rate = w.getnchannels(), w.getsampwidth(), w.getframerate()  # how the file was saved
        raw = w.readframes(w.getnframes())  # read all the sound data
    if size != 2:  # our code can only read 16-bit sound
        raise SystemExit("Please save the sound as a 16-bit WAV file and try again.")  # stop with a clear message
    if channels == 1 and rate == 16000:  # the file is already good
        return  # nothing to do
    sound = np.frombuffer(raw, dtype=np.int16).reshape(-1, channels).mean(axis=1)  # mix left and right into 1 channel
    sound = resample(torch.from_numpy(sound.astype(np.float32)), rate, 16000).numpy()  # change to 16000 samples per second
    with wave.open(str(path), "wb") as w:  # open the same file for writing
        w.setnchannels(1)  # one channel
        w.setsampwidth(2)  # 2 bytes for each sample
        w.setframerate(16000)  # samples per second
        w.writeframes(np.clip(sound, -32768, 32767).astype(np.int16).tobytes())  # save the sound
    print(f"   sound fixed: {channels} channel(s) at {rate} -> 1 channel at 16000")  # tell us what changed


def load_sound(meeting):  # read one audio file
    fix_sound(ROOT / "audio" / f"{meeting}.wav")  # first make sure the file fits
    with wave.open(str(ROOT / "audio" / f"{meeting}.wav"), "rb") as w:  # open it
        raw = w.readframes(w.getnframes())  # read all the sound data
        return np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0, w.getframerate()  # the sound and its speed


def get_words(meeting, sound):  # step 1: what was said
    segments, info = whisper.transcribe(sound, language="en", vad_filter=True, word_timestamps=True)  # speech to text
    words = []  # every word with its time
    for s in segments:  # go through each piece of speech
        print(f"   text: {s.end / 60:.1f} of {info.duration / 60:.1f} minutes", end="\r", flush=True)  # show progress on one line
        for w in s.words:  # go through each word
            words.append({"start": round(float(w.start), 2), "end": round(float(w.end), 2), "word": w.word})  # save it
    print()  # go to a new line
    return words  # give back all words


def get_turns(sound, rate):  # step 2: who was speaking
    waveform = torch.from_numpy(sound).unsqueeze(0)  # make a tensor with 1 channel
    result = pipeline({"waveform": waveform, "sample_rate": rate}, max_speakers=PEOPLE)  # find the voices
    return [{"start": round(t.start, 2), "end": round(t.end, 2), "speaker": name} for t, _, name in result.exclusive_speaker_diarization.itertracks(yield_label=True)]  # the list of turns


def join(words, turns):  # step 3: who said what
    lines = []  # the new transcript
    for word in words:  # go through every word
        middle = (word["start"] + word["end"]) / 2  # the middle of the word
        speaker = min(turns, key=lambda t: max(t["start"] - middle, middle - t["end"], 0))["speaker"]  # the closest speaker
        last = lines[-1] if lines else None  # the line we are building now
        new_line = last is None or last["speaker"] != speaker or word["start"] - last["end"] > 2  # new person or a silence
        if last and last["end"] - last["start"] > 10 and last["text"].endswith((".", "?", "!")):  # long line and finished sentence
            new_line = True  # start a new line
        if new_line:  # we need a new line
            lines.append({"start": word["start"], "end": word["end"], "speaker": speaker, "text": word["word"].strip()})  # start it
        else:  # the same person keeps talking
            last["end"] = word["end"]  # the line gets longer
            last["text"] += word["word"]  # add the word
    return "\n".join(f"[{x['start']:.1f}s - {x['end']:.1f}s] {x['speaker']}: {x['text']}" for x in lines) + "\n"  # the finished text


print("Loading the models...")  # this takes a moment
whisper = WhisperModel("small", device="cpu", compute_type="int8")  # the speech-to-text model
pipeline = Pipeline.from_pretrained("pyannote/speaker-diarization-community-1", token=os.environ["HF_TOKEN"])  # the speaker model
pipeline.to(torch.device("cuda" if torch.cuda.is_available() else "cpu"))  # use the graphics card if possible

for number, meeting in enumerate(MEETINGS, start=1):  # go through the meetings
    print(f"\n[{number} of {len(MEETINGS)}] {meeting}, started at {time.strftime('%H:%M')}")  # show where we are
    words_file = ROOT / "words" / f"{meeting}.json"  # where the words are saved
    turns_file = ROOT / "speakers" / f"{meeting}.json"  # where the speakers are saved
    sound, rate = load_sound(meeting)  # read the audio
    if not words_file.exists():  # skip this step if it's already done
        words_file.write_text(json.dumps(get_words(meeting, sound), ensure_ascii=False), encoding="utf-8")  # do step 1 and save
    print("   text is ready")  # step 1 is finished
    if not turns_file.exists():  # skip this step if it's already done
        print("   finding the speakers, please wait...")  # the slowest part
        turns_file.write_text(json.dumps(get_turns(sound, rate), indent=2), encoding="utf-8")  # do step 2 and save
    words = json.loads(words_file.read_text(encoding="utf-8"))  # read the words
    turns = json.loads(turns_file.read_text(encoding="utf-8"))  # read the speakers
    (ROOT / "transcripts" / f"{meeting}_speakers.txt").write_text(join(words, turns), encoding="utf-8")  # do step 3 and save
    print(f"   finished: {len(words)} words, {len({t['speaker'] for t in turns})} speakers")  # a short result

print("\nAll meetings are done!")  # everything is finished