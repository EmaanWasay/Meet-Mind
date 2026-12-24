import json  # reads and writes JSON
import os  # reads the secret key
import time  # lets us wait between questions
import urllib.request  # built-in tool for talking to Ollama
from pathlib import Path  # helps us work with folders and files
from dotenv import load_dotenv  # opens the .env file
from groq import Groq  # talks to Groq

MEETING = "IS1009a"  # change only this name for another meeting
AI = "groq"  # write "groq" for the cloud or "qwen" for your laptop
PART = 200  # each part of the meeting is 200 seconds (3 minutes)
OVERLAP = 50  # parts share 50 seconds, so nothing is cut in half

ROOT = Path(__file__).parent.parent  # the main MeetMind folder
TRANSCRIPT = ROOT / "transcripts" / f"{MEETING}.txt"  # the text from Step 4
OUTPUT = ROOT / "actions" / f"{MEETING}_{AI}.json"  # each AI gets its own results file
load_dotenv(ROOT / ".env")  # load your key from the .env file

FIND = """You find possible action items in one part of a meeting transcript.
An action item is anything a person or the group says they will do AFTER this meeting.
Include promises, preparing for the next meeting, and vague ones. They are checked later.
Include work that a leader gives to someone, such as "you're doing the report" or "Anna is coming up with a plan".
If several people get work, copy a separate quote for each person.
Do not include product ideas or things done during this meeting.
Copy short quotes word for word, without the time in brackets.
Return an empty list if there are none.
Answer only with JSON: {"items": [{"quote": "..."}]}"""  # rules for round 1

CHECK = """You make the final action list for one moment of a meeting.
You get possible quotes and the lines around them.
An action is work that a person or the group will do after this meeting ends.
Work done before the next meeting counts, even if it is described in a vague way.
If several quotes are about the same work, write ONE action for them.
If different people get different work, write one action for each person.
Read all the lines and add clear actions that the possible quotes missed.
Leave out things people already did during the meeting, such as trying a tool.
If people get their own work, do not add a general action like "do individual work".
"We will meet again" is the deadline of the work, not a separate action.
Leave out ideas, rejected plans, jokes and remarks where nobody agrees to do the work.
title: a short sentence that starts with a verb and says what will be done.
owner: the name or job role of the person. Use "everyone" for the whole group.
deadline: look in all the lines and use the words from the meeting. Write "unclear" if it is not said.
type: "email" only for sending an email, "calendar" only for booking a meeting, otherwise "task".
confidence: high if the work and owner are clear, medium if one is unclear, low if vague.
quote: copy the best quote word for word, without the time in brackets.
Return an empty list if there is no real action.
Answer only with JSON: {"actions": [{"quote": "...", "title": "...", "type": "...", "owner": "...", "deadline": "...", "confidence": "..."}]}"""  # rules for round 2

TEXT = {"type": "string"}  # a field with normal text
FIND_FORM = {"type": "object", "properties": {"items": {"type": "array", "items": {"type": "object", "properties": {"quote": TEXT}, "required": ["quote"], "additionalProperties": False}}}, "required": ["items"], "additionalProperties": False}  # the answer form for round 1
ONE = {"type": "object", "properties": {"quote": TEXT, "title": TEXT, "type": {"type": "string", "enum": ["task", "email", "calendar"]}, "owner": TEXT, "deadline": TEXT, "confidence": {"type": "string", "enum": ["high", "medium", "low"]}}, "required": ["quote", "title", "type", "owner", "deadline", "confidence"], "additionalProperties": False}  # the shape of one action
CHECK_FORM = {"type": "object", "properties": {"actions": {"type": "array", "items": ONE}}, "required": ["actions"], "additionalProperties": False}  # the answer form for round 2

def ask_qwen(messages, form):  # ask Qwen on your laptop
    body = {"model": "qwen3.5:4b", "messages": messages, "format": form, "think": False, "stream": False, "options": {"temperature": 0, "num_ctx": 8192}}  # the message
    request = urllib.request.Request("http://localhost:11434/api/chat", data=json.dumps(body).encode("utf-8"), headers={"Content-Type": "application/json"})  # prepare it
    with urllib.request.urlopen(request, timeout=900) as response:  # send it and wait
        return json.loads(response.read())["message"]["content"]  # give back the answer


def ask_groq(messages, form):  # ask the big model in the cloud
    client = Groq(api_key=os.environ["GROQ_API_KEY"], max_retries=5)  # connect with your key, and try again if Groq is busy
    shape = {"type": "json_schema", "json_schema": {"name": "answer", "strict": True, "schema": form}}  # force our JSON form
    reply = client.chat.completions.create(model="openai/gpt-oss-120b", messages=messages, response_format=shape, reasoning_effort="low", temperature=0)  # send the question
    time.sleep(7)  # wait, because the free plan allows about 10 questions a minute
    return reply.choices[0].message.content  # give back the answer


def ask(rules, text, form):  # send one question to the AI we chose
    messages = [{"role": "system", "content": rules}, {"role": "user", "content": text}]  # the rules and the text
    answer = ask_groq(messages, form) if AI == "groq" else ask_qwen(messages, form)  # pick the right AI
    return json.loads(answer[answer.find("{"): answer.rfind("}") + 1])  # turn it into Python data


def clean(text):  # make text easy to compare
    return " ".join(text.lower().split())  # small letters and single spaces


def show(some_lines):  # turn lines into text for the AI
    return "\n".join(f"[{t:.0f}] {words}" for t, words in some_lines)  # one line each, with the time


lines = []  # every line as (start time, words)
for row in TRANSCRIPT.read_text(encoding="utf-8").splitlines():  # go through the transcript
    time_part, words = row.split("] ", 1)  # separate the time from the words
    lines.append((float(time_part[1:].split("s")[0]), words))  # save both


def find_time(quote):  # find when a quote was said
    text = ""  # all words so far
    ends = []  # where each line ends in the text
    for t, words in lines:  # go through the lines
        text += clean(words) + " "  # add the words
        ends.append((len(text), t))  # remember the end and the time
    place = text.find(clean(quote))  # look for the quote
    if not clean(quote) or place < 0:  # it is not there
        return None  # no time found
    return next(t for end, t in ends if place < end)  # the time of the line where it starts


quotes = []  # possible actions as (quote, part of the meeting)
begin = 0  # start of the first part
while begin <= lines[-1][0]:  # until the end of the meeting
    part = [(t, w) for t, w in lines if begin <= t < begin + PART]  # the lines in this part
    if part:  # skip empty parts
        print(f"Round 1: reading from {begin}s...")  # show progress
        for found in ask(FIND, show(part), FIND_FORM)["items"]:  # go through what the AI found
            if clean(found["quote"]) not in [clean(q) for q, _ in quotes]:  # skip exact repeats
                quotes.append((found["quote"], part))  # keep it for round 2
    begin += PART - OVERLAP  # move to the next part

found_at = sorted((find_time(q), q) for q, _ in quotes if find_time(q) is not None)  # real quotes only, in time order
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
    around = [(t, w) for t, w in lines if first - 60 <= t <= last + 60]  # one minute before and after
    text = "Possible quotes:\n" + "\n".join(q for _, q in group) + "\n\nLines around them:\n" + show(around)  # what the AI will read
    for action in ask(CHECK, text, CHECK_FORM)["actions"]:  # go through the final actions
        when = find_time(action["quote"])  # when it was said

        if clean(action["quote"]) in [clean(a["quote"]) for a in actions]:  # we already have this one
            continue  # skip the repeat
        action.update(time=when, quote_found=when is not None, status="pending")  # add the evidence
        actions.append(action)  # put it in the final list

OUTPUT.write_text(json.dumps(actions, indent=2, ensure_ascii=False), encoding="utf-8")  # save the actions
print(json.dumps(actions, indent=2, ensure_ascii=False))  # show them
print(f"Done with {AI}! Possible: {len(quotes)}, final: {len(actions)}")  # the totals