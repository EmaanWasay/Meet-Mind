import json  # reads and writes JSON
import os  # reads the secret key
from pathlib import Path  # helps us work with folders and files
from dotenv import load_dotenv  # opens the .env file
from groq import Groq  # talks to Groq

ROOT = Path(__file__).parent.parent  # the main MeetMind folder
MINUTES = 5  # people introduce themselves at the start, so 5 minutes is enough


def read_lines(meeting):  # read the transcript as (start, end, speaker, words)
    lines = []  # the list of lines
    for row in (ROOT / "transcripts" / f"{meeting}_speakers.txt").read_text(encoding="utf-8").splitlines():  # go through the file
        times, rest = row[1:].split("] ", 1)  # separate the times from the rest
        start, end = [float(t.strip().rstrip("s")) for t in times.split(" - ")]  # turn "66.1s - 80.7s" into two numbers
        speaker, words = rest.split(": ", 1)  # separate the speaker from the words
        lines.append((start, end, speaker, words))  # save all four
    return lines  # give back the list


def find_introductions(meeting, participants):  # ask the AI where each person introduces themselves
    saved = ROOT / "names" / f"{meeting}_intro.json"  # the answer from last time
    if saved.exists():  # we already asked
        return json.loads(saved.read_text(encoding="utf-8"))  # use it again, so we don't spend a Groq request

    lines = read_lines(meeting)  # the transcript
    early = [(i, line) for i, line in enumerate(lines) if line[0] < MINUTES * 60]  # only the first 5 minutes, with line numbers
    speakers = sorted({line[2] for _, line in early})  # the voices we hear there
    people = "\n".join(f"- {p['name']} ({p['role'] or 'role not given'})" for p in participants)  # the names and roles
    text = "\n".join(f"{i}. {line[2]}: {line[3]}" for i, line in early)  # the numbered transcript

    rules = f"""You read the start of a meeting. The speakers have no names yet.
People in this meeting:
{people}
For every speaker, choose the number of the line where THAT speaker says their own name or role.
The line must be spoken by that speaker. A line where somebody else says the name does not count.
Talking ABOUT a person or a role does not mean that the speaker is that person.
If they never say their own name or role, write "unknown".
name: the person from the list. Names can be spelled wrong in the transcript, so choose the closest one.
Write "unknown" if nothing shows who the speaker is. Do not guess."""  # the rules for the AI

    names = [p["name"] for p in participants] + ["unknown"]  # the only names the AI may choose
    fields = {"speaker": {"type": "string", "enum": speakers}, "line": {"type": "integer"}, "name": {"type": "string", "enum": names}}  # what we want for each voice
    one = {"type": "object", "properties": fields, "required": list(fields), "additionalProperties": False}  # the shape of one answer
    shape = {"type": "object", "properties": {"voices": {"type": "array", "items": one}}, "required": ["voices"], "additionalProperties": False}  # the full answer form

    load_dotenv(ROOT / ".env")  # load your key from the .env file
    client = Groq(api_key=os.environ["GROQ_API_KEY"], max_retries=3)  # connect to Groq
    reply = client.chat.completions.create(  # send the question
        model="openai/gpt-oss-120b", temperature=0, reasoning_effort="low",  # the same model as before
        messages=[{"role": "system", "content": rules}, {"role": "user", "content": text}],  # the rules and the text
        response_format={"type": "json_schema", "json_schema": {"name": "answer", "strict": True, "schema": shape}},  # force our form
    )  # end of the question

    result = {}  # the checked answers
    for v in json.loads(reply.choices[0].message.content)["voices"]:  # go through the answers
        if 0 <= v["line"] < len(lines) and lines[v["line"]][2] == v["speaker"]:  # check that this voice really said this line
            start, end, _, words = lines[v["line"]]  # the time and the words
            result[v["speaker"]] = {"start": start, "end": end, "words": words, "name": v["name"]}  # keep it
    saved.parent.mkdir(exist_ok=True)  # make the folder if it's not there
    saved.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")  # save it for next time
    return result  # give back the answers