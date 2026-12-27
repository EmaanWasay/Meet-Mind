import json  # reads and writes JSON
import os  # reads the secret key
import sys  # the app tells us which meeting to use
import time  # lets us wait between questions
from pathlib import Path  # helps us work with folders and files
from dotenv import load_dotenv  # opens the .env file
from groq import Groq  # talks to Groq

ROOT = Path(__file__).parent.parent  # the main MeetMind folder
PART = 2000  # a long meeting is cut into parts of 2000 words, because the free plan has a limit
TEXT = {"type": "string"}  # a field with normal text

SUMMARY = """You write a short summary of a meeting for people who were not there.
Use only what was said. Do not guess and do not add anything.
A computer wrote down the words, so some words can be wrong. Leave out words that make no sense.
Write in simple English with short sentences.
about: 2 or 3 sentences that say what the meeting was about and what came out of it.
points: the 3 to 5 most important topics, in the order they were said. One short sentence for each.
decisions: what the group agreed on. An idea, a wish or a question is not a decision. Return an empty list if nothing was decided.
Do not list the tasks that people must do later, because the app shows them in another place.
quote: for every point and decision, copy a short part of the meeting word for word that proves it, without the time and without the speaker's name."""  # the rules for the summary

EMAIL = """You write one short email that a person sends after a meeting.
The sender is {sender}. Write as the sender, with "I".
The reader may not know about the meeting, so say clearly why you write.
Use only facts from the meeting. Never invent names, dates, prices or reasons.
If something important is missing, write it in square brackets, for example [name] or [date].
Leave out private things that the reader does not need, for example health, family or other tasks.
Be friendly and clear. Use 2 to 5 short sentences.
to: who gets the email, for example "the gym owner". Never write an email address.
subject: at most 8 words.
body: start with a greeting, and end with the name of the sender."""  # the rules for an email


def form(fields):  # the shape of one answer
    return {"type": "object", "properties": fields, "required": list(fields), "additionalProperties": False}  # every field must be there, and nothing else


def ask(rules, text, shape):  # send one question to Groq
    load_dotenv(ROOT / ".env")  # load your key from the .env file
    client = Groq(api_key=os.environ["GROQ_API_KEY"], max_retries=5)  # connect, and try again if Groq is busy
    reply = client.chat.completions.create(  # send the question
        model="openai/gpt-oss-120b", temperature=0, seed=42, reasoning_effort="low",  # the same model as for the tasks
        messages=[{"role": "system", "content": rules}, {"role": "user", "content": text}],  # the rules and the text
        response_format={"type": "json_schema", "json_schema": {"name": "answer", "strict": True, "schema": shape}},  # force our form
    )  # end of the question
    return json.loads(reply.choices[0].message.content)  # turn the answer into Python data


def read_lines(meeting):  # read the meeting as (time, name, words)
    lines = []  # the list of lines
    for row in (ROOT / "transcripts" / f"{meeting}_named.txt").read_text(encoding="utf-8").splitlines():  # go through the text
        time_part, rest = row.split("] ", 1)  # separate the time from the rest
        name, words = rest.split(": ", 1)  # separate the name from the words
        lines.append((float(time_part[1:].split("s")[0]), name, words))  # save all three
    return lines  # give back the list


def show(lines):  # turn lines into text for the AI
    return "\n".join(f"[{t:.0f}] {name}: {words}" for t, name, words in lines)  # time, name and words


def clean(text):  # make text easy to compare
    return " ".join(text.lower().split())  # small letters and single spaces


def find_proof(lines, quote):  # check that a quote was really said
    text, ends = "", []  # all words of the meeting, and where each line ends
    for line in lines:  # go through the lines
        text += clean(line[2]) + " "  # add the words of this line
        ends.append(len(text))  # remember where it ends
    place = text.find(clean(quote))  # look for the quote
    if not clean(quote) or place < 0:  # nobody said this
        return {"time": None, "speaker": None}  # no proof
    line = next(line for end, line in zip(ends, lines) if place < end)  # the line where the quote starts
    return {"time": line[0], "speaker": line[1]}  # when it was said, and by whom


def write_summary(meeting):  # write the summary and save it
    lines = read_lines(meeting)  # the meeting
    point = {"type": "array", "items": form({"text": TEXT, "quote": TEXT})}  # a list of sentences with a proof
    shape = form({"about": TEXT, "points": point, "decisions": point})  # the full answer form
    parts, size = [[]], 0  # the meeting in parts, and the words in the last part
    for line in lines:  # go through the lines
        if size > PART:  # this part is full
            parts.append([])  # start a new part
            size = 0  # count again
        parts[-1].append(line)  # put the line in the last part
        size += len(line[2].split())  # count its words
    print("Summary: reading the meeting...")  # tell the app
    if len(parts) == 1:  # a short meeting
        answer = ask(SUMMARY, show(lines), shape)  # one question is enough
    else:  # a long meeting
        notes = []  # the important things from every part
        for part in parts:  # one part at a time
            found = ask(SUMMARY, show(part), shape)  # ask about this part
            notes += [f"- Topic: {p['text']} Quote: {p['quote']}" for p in found["points"]] + [f"- Decision: {p['text']} Quote: {p['quote']}" for p in found["decisions"]]  # keep the topics and decisions
            time.sleep(30)  # wait, because the free plan allows 8000 tokens a minute
        answer = ask(SUMMARY, "These are notes from all parts of one meeting. Copy the quotes from the notes.\n" + "\n".join(notes), shape)  # make one summary of all notes
    for p in answer["points"] + answer["decisions"]:  # check every sentence
        p.update(find_proof(lines, p["quote"]))  # when was it said?
    file = ROOT / "summaries" / f"{meeting}.json"  # where the summary is saved
    file.parent.mkdir(exist_ok=True)  # make the folder if it's not there
    file.write_text(json.dumps(answer, indent=2, ensure_ascii=False), encoding="utf-8")  # save it


def write_email(meeting, a):  # write the email for one task
    near = [line for line in read_lines(meeting) if a.get("time") is not None and a["time"] - 45 <= line[0] <= a["time"] + 60]  # what was said around this task
    sender = a["owner"] if a["owner"] not in ("everyone", "unclear") else "[your name]"  # the person who does the task
    text = f"The task: {a['title']}\nDeadline: {a['deadline']}\n\nWhat was said:\n{show(near) or 'nothing more is known'}"  # everything the AI may use
    return ask(EMAIL.format(sender=sender), text, form({"to": TEXT, "subject": TEXT, "body": TEXT}))  # the finished email


if __name__ == "__main__":  # the app started this file as a program
    write_summary(sys.argv[1])  # write the summary of this meeting