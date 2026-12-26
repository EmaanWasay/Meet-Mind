import json  # reads and writes JSON
from pathlib import Path  # helps us work with folders and files

MEETING = "IS1009a"  # the meeting we work on

ROOT = Path(__file__).parent.parent  # the main MeetMind folder
words = json.loads((ROOT / "words" / f"{MEETING}.json").read_text(encoding="utf-8"))  # what was said, from Whisper
turns = json.loads((ROOT / "speakers" / f"{MEETING}.json").read_text(encoding="utf-8"))  # who was speaking, from pyannote
OUTPUT = ROOT / "transcripts" / f"{MEETING}_speakers.txt"  # the new transcript with speakers


def find_speaker(word):  # find who said one word
    middle = (word["start"] + word["end"]) / 2  # the middle of the word
    def distance(turn):  # how far the word is from one turn
        return max(turn["start"] - middle, middle - turn["end"], 0)  # 0 means the word is inside the turn
    return min(turns, key=distance)["speaker"]  # take the closest turn


lines = []  # the new transcript
for word in words:  # go through every word
    speaker = find_speaker(word)  # who said it
    last = lines[-1] if lines else None  # the line we are building now
    new_line = last is None or last["speaker"] != speaker  # a new person starts a new line
    if last and word["start"] - last["end"] > 2:  # a silence of more than 2 seconds
        new_line = True  # also starts a new line
        length = last["end"] - last["start"] if last else 0  # how many seconds this line is already
        if length > 10 and (last["text"].endswith((".", "?", "!")) or word["start"] - last["end"] > 0.4):  # long line, and the sentence is finished or the person takes a breath
            new_line = True  # start a new line
        if length > 20:  # still no full stop and no breath
            new_line = True  # start a new line anyway
    if new_line:  # we need a new line
        lines.append({"start": word["start"], "end": word["end"], "speaker": speaker, "text": word["word"].strip()})  # start it with this word
    else:  # the same person keeps talking
        last["end"] = word["end"]  # the line gets longer
        last["text"] += word["word"]  # add the word

with open(OUTPUT, "w", encoding="utf-8") as file:  # open the text file for writing
    for line in lines:  # go through the lines
        row = f"[{line['start']:.1f}s - {line['end']:.1f}s] {line['speaker']}: {line['text']}"  # time, speaker and words
        print(row)  # show it on screen
        file.write(row + "\n")  # save it in the file
print("Done! Lines:", len(lines))  # tells us it finished