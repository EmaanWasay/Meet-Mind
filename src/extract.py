import json  # reads and writes JSON
import urllib.request  # built-in tool for talking to Ollama
from pathlib import Path  # helps us work with folders and files

ROOT = Path(__file__).parent.parent  # the main MeetMind folder
TRANSCRIPT = ROOT / "transcripts" / "ES2004a.txt"  # the text we made in Step 4
OUTPUT = ROOT / "actions" / "ES2004a.json"  # where the actions are saved

lines = []  # transcript lines with a short time, for Qwen
words = []  # only the spoken text, for checking quotes
for row in TRANSCRIPT.read_text(encoding="utf-8").splitlines():  # go through each line
    time_part, text = row.split("] ", 1)  # separate the time from the words
    start = time_part[1:].split("s")[0]  # keep only the start time
    lines.append(f"[{start}] {text}")  # save the short version
    words.append(text)  # save only the words

PROMPT = """You find action items in meeting transcripts.
An action item is anything a person or the whole group says they will do AFTER this meeting.
Read the whole transcript. Check the last part carefully, because people often agree on next steps there.
Include group actions too, such as preparing for the next meeting. Then the owner is "everyone".
Include vague actions, but give them low confidence. A person will review every action later.
Do not list product ideas, opinions, rejected plans or things done during the meeting.
If the owner or deadline is not said, write "unclear". Do not invent names or dates.
Copy one short quote word for word from the transcript, without the time in brackets.
Return an empty list only if nobody agreed to do anything.
Answer only with JSON like this:
{"actions": [{"type": "task, email or calendar", "title": "...", "owner": "...", "deadline": "...", "confidence": "high, medium or low", "quote": "..."}]}"""  # the new rules for Qwen

FIELDS = ["type", "title", "owner", "deadline", "confidence", "quote"]  # what every action must have
props = {name: {"type": "string"} for name in FIELDS}  # every field is text
props["type"]["enum"] = ["task", "email", "calendar"]  # only these types are allowed
props["confidence"]["enum"] = ["high", "medium", "low"]  # only these levels are allowed
item = {"type": "object", "properties": props, "required": FIELDS}  # the shape of one action
schema = {"type": "object", "properties": {"actions": {"type": "array", "items": item}}, "required": ["actions"]}  # a list of actions

body = {  # the message we send to Ollama
    "model": "qwen3.5:4b",  # your model
    "messages": [  # the conversation
        {"role": "system", "content": PROMPT},  # the rules
        {"role": "user", "content": "\n".join(lines)},  # the transcript
    ],  # end of the conversation
    "format": schema,  # ask for our JSON shape
    "think": False,  # answer directly, which is faster
    "stream": False,  # send the full answer at once
    "options": {"temperature": 0, "num_ctx": 16384},  # steady answers, and room for the full meeting
}  # end of the message

print("Qwen is reading the meeting...")  # tells us it's working
request = urllib.request.Request("http://localhost:11434/api/chat", data=json.dumps(body).encode("utf-8"), headers={"Content-Type": "application/json"})  # prepare the message
with urllib.request.urlopen(request, timeout=900) as response:  # send it and wait up to 15 minutes
    answer = json.loads(response.read())["message"]["content"]  # take out Qwen's answer

answer = answer[answer.find("{"): answer.rfind("}") + 1]  # keep only the JSON part
actions = json.loads(answer)["actions"]  # turn the text into a Python list

full_text = " ".join(" ".join(words).lower().split())  # all spoken words as one long text
for action in actions:  # go through each action
    quote = " ".join(action["quote"].lower().split())  # clean the quote the same way
    action["quote_found"] = bool(quote) and quote in full_text  # True if it was really said
    action["status"] = "pending"  # the user has not decided yet

OUTPUT.write_text(json.dumps(actions, indent=2, ensure_ascii=False), encoding="utf-8")  # save the actions
print(json.dumps(actions, indent=2, ensure_ascii=False))  # show them on screen
print("Done! Actions found:", len(actions))  # tells us how many