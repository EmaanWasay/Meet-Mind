import json  # reads and writes JSON
import os  # reads the secret key
import time  # lets us wait between questions
import urllib.request  # built-in tool for talking to Ollama
from pathlib import Path  # helps us work with folders and files
from dotenv import load_dotenv  # opens the .env file
from groq import Groq  # talks to Groq

MEETING = "ES2004a"  # change only this name for another meeting
AI = "groq"  # write "groq" for the cloud or "qwen" for your laptop
PART = 300  # each part of the meeting is 300 seconds (5 minutes)
OVERLAP = 60  # parts share 60 seconds, so nothing is cut in half

ROOT = Path(__file__).parent.parent  # the main MeetMind folder
TRANSCRIPT = ROOT / "transcripts" / f"{MEETING}.txt"  # the text from Step 4
OUTPUT = ROOT / "actions" / f"{MEETING}_{AI}.json"  # each AI gets its own results file
load_dotenv(ROOT / ".env")  # load your key from the .env file

FIND = """You find possible action items in one part of a meeting transcript.
An action item is anything a person or the group says they will do AFTER this meeting.
Include work given to someone, promises, and preparing for the next meeting.
Include vague ones too. They are checked later.
Do not include product ideas or things done during this meeting.
Copy one short quote word for word, without the time in brackets.
Return an empty list if there are none.
Answer only with JSON: {"items": [{"quote": "..."}]}"""  # rules for round 1

CHECK = """You check one possible action item from a meeting.
You get a quote and the lines around it. Judge only the action in the quote.
Set keep to false if it is only an idea, a rejected plan, or something done during the meeting.
Otherwise set keep to true and fill in the details from the lines around it.
title: a short sentence that starts with a verb and says what will be done.
owner: the name or job role of the person. Use "everyone" for the whole group.
deadline: use the words from the meeting, such as "in half an hour".
If the owner or deadline is not said, write "unclear". Do not guess.
type: "email" only for sending an email, "calendar" only for booking a meeting, otherwise "task".
confidence: high if the action and owner are clear, medium if one is unclear, low if vague.
Answer only with JSON: {"keep": true, "type": "...", "title": "...", "owner": "...", "deadline": "...", "confidence": "..."}"""  # rules for round 2

TEXT = {"type": "string"}  # a field with normal text
FIND_FORM = {"type": "object", "properties": {"items": {"type": "array", "items": {"type": "object", "properties": {"quote": TEXT}, "required": ["quote"], "additionalProperties": False}}}, "required": ["items"], "additionalProperties": False}  # the answer form for round 1
CHECK_FORM = {"type": "object", "properties": {"keep": {"type": "boolean"}, "type": {"type": "string", "enum": ["task", "email", "calendar"]}, "title": TEXT, "owner": TEXT, "deadline": TEXT, "confidence": {"type": "string", "enum": ["high", "medium", "low"]}}, "required": ["keep", "type", "title", "owner", "deadline", "confidence"], "additionalProperties": False}  # the answer form for round 2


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

actions = []  # the final list
for quote, part in quotes:  # check each possible action
    print("Round 2: checking:", quote)  # show progress
    when = find_time(quote)  # when it was said
    around = part if when is None else [(t, w) for t, w in lines if when - 60 <= t <= when + 60]  # one minute before and after
    result = ask(CHECK, f"Quote: {quote}\n\nLines around it:\n{show(around)}", CHECK_FORM)  # ask the AI to check it
    if result.pop("keep"):  # the AI says it is a real action
        result.update(quote=quote, time=when, quote_found=when is not None, status="pending")  # add the evidence
        actions.append(result)  # put it in the final list

OUTPUT.write_text(json.dumps(actions, indent=2, ensure_ascii=False), encoding="utf-8")  # save the actions
print(json.dumps(actions, indent=2, ensure_ascii=False))  # show them
print(f"Done with {AI}! Possible: {len(quotes)}, kept: {len(actions)}")  # the totals