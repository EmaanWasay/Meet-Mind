import re  # finds words in a text
import json  # reads and writes JSON
import os  # reads the secret key
import time  # lets us wait between questions
from pathlib import Path  # helps us work with folders and files
from dotenv import load_dotenv  # opens the .env file
from groq import Groq  # talks to Groq

import sys  # lets the app tell us which meeting to use
MEETING = sys.argv[1] if len(sys.argv) > 1 else "IS1009a"  # the app gives the name, otherwise use IS1009a
PART = 200  # each part of the meeting is 200 seconds
OVERLAP = 50  # parts share 50 seconds, so nothing is cut in half

ROOT = Path(__file__).parent.parent  # the main MeetMind folder
TRANSCRIPT = ROOT / "transcripts" / f"{MEETING}_named.txt"  # the text with real names, from "Who is speaking?"
OUTPUT = ROOT / "actions" / f"{MEETING}_groq.json"  # where the actions are saved
BACKUP = ROOT / "actions" / f"{MEETING}_before_names.json"  # keeps your old result for the report
load_dotenv(ROOT / ".env")  # load your key from the .env file
client = Groq(api_key=os.environ["GROQ_API_KEY"], max_retries=5)  # connect with your key, and try again if Groq is busy

record = json.loads((ROOT / "names" / f"{MEETING}.json").read_text(encoding="utf-8"))  # the names you chose
people = "\n".join(f"- {p['name']} ({p['role'] or 'role not given'})" for p in record["participants"])  # the list of people and roles
owners = {p["name"] for p in record["participants"]} | set(record["names"].values())  # everybody who can get a task
owners = sorted(owners) + ["everyone", "unclear"]  # the only owners the AI may choose

FIND = f"""You find possible action items in one part of a meeting transcript.
People in this meeting:
{people}
An action item is anything a person or the group says they will do AFTER this meeting.
Include promises, preparing for the next meeting, and vague ones. They are checked later.
Include work that a leader gives to someone, such as "you're doing the report" or "Anna is coming up with a plan".
If several people get work, copy a separate quote for each person.
Do not include product ideas or things done during this meeting.
Copy short quotes word for word, without the time and without the speaker's name.
Return an empty list if there are none."""  # rules for round 1

CHECK = f"""You make the final action list for one moment of a meeting.
People in this meeting:
{people}
You get possible quotes and the lines around them. Each line shows who is speaking.
An action is work that a person or the group will do after this meeting ends.
Work done before the next meeting counts, even if it is described in a vague way.
If several quotes are about the same work, write ONE action for them.
If different people get different work, write one action for each person.
Read all the lines and add clear actions that the possible quotes missed.
Leave out things people already did during the meeting, such as trying a tool.
If people get their own work, do not add a general action like "do individual work".
"We will meet again" is the deadline of the work, not a separate action.
Leave out ideas, rejected plans, jokes and remarks where nobody agrees to do the work.
How to find the owner:
- "I" is the person who is speaking on that line.
- "You" is often the person who answers next, or the person whose role fits the work.
- If only a role is said, choose the person with that role.
- If you worked out the owner and nobody said it clearly, use medium confidence.
- If you really cannot know, choose "unclear".
title: a short sentence that starts with a verb and says what will be done.
deadline: look in all the lines and use the words from the meeting. Write "unclear" if it is not said.
type: "email" only for sending an email, "calendar" only for booking a meeting, otherwise "task".
confidence: high if the work and owner are clear, medium if one is unclear, low if vague.
quote: copy the best quote word for word, without the time and without the speaker's name.
Return an empty list if there is no real action."""  # rules for round 2

TEXT = {"type": "string"}  # a field with normal text


def choose(options):  # a field where only these words are allowed
    return {"type": "string", "enum": options}  # the AI must pick one of them


def form(name, fields):  # a list of things, each with these fields
    one = {"type": "object", "properties": fields, "required": list(fields), "additionalProperties": False}  # the shape of one thing
    return {"type": "object", "properties": {name: {"type": "array", "items": one}}, "required": [name], "additionalProperties": False}  # the full answer form


FIND_FORM = form("items", {"quote": TEXT})  # the answer form for round 1
CHECK_FORM = form("actions", {"quote": TEXT, "title": TEXT, "type": choose(["task", "email", "calendar"]), "owner": choose(owners), "deadline": TEXT, "confidence": choose(["high", "medium", "low"])})  # the answer form for round 2


def ask(rules, text, shape, effort):  # send one question to Groq
    messages = [{"role": "system", "content": rules}, {"role": "user", "content": text}]  # the rules and the text
    answer_form = {"type": "json_schema", "json_schema": {"name": "answer", "strict": True, "schema": shape}}  # force our JSON form
    reply = client.chat.completions.create(model="openai/gpt-oss-120b", messages=messages, response_format=answer_form, reasoning_effort=effort, temperature=0)  # send the question
    time.sleep(7)  # wait, because the free plan allows about 10 questions a minute
    return json.loads(reply.choices[0].message.content)  # turn the answer into Python data


def clean(text):  # make text easy to compare
    return " ".join(text.lower().split())  # small letters and single spaces

def better_type(action):  # a simple check in case the AI forgot the type
    text = f"{action['title']} {action['quote']}".lower()  # the title and the quote in small letters
    if action["type"] == "task" and re.search(r"\b(invitation|invite|book (a |the )?(meeting|room)|schedule (a |the )?meeting)\b", text):  # words about a meeting
        return "calendar"  # it belongs in the calendar
    if action["type"] == "task" and re.search(r"\be-?mails?\b", text):  # the word email
        return "email"  # it needs an email draft
    return action["type"]  # keep the answer of the AI


lines = []  # every line as (start time, name, words)
for row in TRANSCRIPT.read_text(encoding="utf-8").splitlines():  # go through the transcript
    time_part, rest = row.split("] ", 1)  # separate the time from the rest
    name, words = rest.split(": ", 1)  # separate the name from the words
    lines.append((float(time_part[1:].split("s")[0]), name, words))  # save all three


def show(some_lines):  # turn lines into text for the AI
    return "\n".join(f"[{t:.0f}] {name}: {words}" for t, name, words in some_lines)  # time, name and words


def find_line(quote):  # find which line a quote comes from
    text = ""  # all words so far
    ends = []  # where each line ends in the text
    for number, (t, name, words) in enumerate(lines):  # go through the lines
        text += clean(words) + " "  # add the words, without the names
        ends.append((len(text), number))  # remember where this line ends
    place = text.find(clean(quote))  # look for the quote
    if not clean(quote) or place < 0:  # it is not there
        return None  # nothing found
    return next(number for end, number in ends if place < end)  # the line where the quote starts


quotes = []  # possible actions
begin = 0  # start of the first part
while begin <= lines[-1][0]:  # until the end of the meeting
    part = [line for line in lines if begin <= line[0] < begin + PART]  # the lines in this part
    if part:  # skip empty parts
        print(f"Round 1: reading from {begin}s...")  # show progress
        for found in ask(FIND, show(part), FIND_FORM, "low")["items"]:  # go through what the AI found
            if clean(found["quote"]) not in [clean(q) for q in quotes]:  # skip exact repeats
                quotes.append(found["quote"])  # keep it for round 2
    begin += PART - OVERLAP  # move to the next part

found_at = sorted((lines[find_line(q)][0], q) for q in quotes if find_line(q) is not None)  # real quotes only, in time order
groups = []  # quotes that were said close together
for when, quote in found_at:  # go through the quotes
    if groups and when - groups[-1][-1][0] <= 60 and when - groups[-1][0][0] <= 180:  # close to the last quote
        groups[-1].append((when, quote))  # put it in the same group
    else:  # it is a new moment in the meeting
        groups.append([(when, quote)])  # start a new group

actions = []  # the final list
for group in groups:  # check one moment at a time
    print("Round 2: checking:", [q for _, q in group])  # show progress
    first, last = group[0][0], group[-1][0]  # when the group starts and ends
    around = [line for line in lines if first - 60 <= line[0] <= last + 60]  # one minute before and after
    text = "Possible quotes:\n" + "\n".join(q for _, q in group) + "\n\nLines around them:\n" + show(around)  # what the AI will read
    for action in ask(CHECK, text, CHECK_FORM, "medium")["actions"]:  # go through the final actions
        if (clean(action["quote"]), action["owner"]) in [(clean(a["quote"]), a["owner"]) for a in actions]:  # we already have this one
            continue  # skip the repeat
        number = find_line(action["quote"])  # the line of the quote
        action["time"] = None if number is None else lines[number][0]  # when it was said
        action["speaker"] = None if number is None else lines[number][1]  # who said it
        
        action.update(quote_found=number is not None, status="pending")  # is the quote real, and the user has not decided yet
        action["type"] = better_type(action)  # correct the type if the AI missed it
        actions.append(action)  # put it in the final list

if OUTPUT.exists() and not BACKUP.exists():  # there is an old result without names
    OUTPUT.replace(BACKUP)  # keep it under another name
OUTPUT.write_text(json.dumps(actions, indent=2, ensure_ascii=False), encoding="utf-8")  # save the actions
print(json.dumps(actions, indent=2, ensure_ascii=False))  # show them
print(f"Done! Possible: {len(quotes)}, final: {len(actions)}")  # the totals