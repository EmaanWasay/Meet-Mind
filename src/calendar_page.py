import json  # reads and writes JSON
import re  # finds words in a text
from datetime import date, datetime, time, timedelta  # works with dates and times
from html import escape  # makes names safe to put on the page
import streamlit as st  # makes the web page
from meetings import ROOT, actions_file, open_task, people_of, record_of, title_of  # our meetings
from style import FACES, KINDS, face  # our design

MONTHS = ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december"]  # all months
WEEKDAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]  # all days


def meeting_day(meeting):  # the date of a meeting
    record = record_of(meeting)  # saved when you made the meeting
    return datetime.fromisoformat(record["time"]).date() if record else date.today()  # the AMI meetings have no date, so we use today


def guess_day(text, start):  # turn words like "tomorrow" or "2nd January" into a real date
    text = text.lower()  # small letters
    names = "|".join(MONTHS)  # january|february|march...
    found = re.search(rf"(?P<day>\d{{1,2}})(?:st|nd|rd|th)?(?: of)? (?P<month>{names})", text) or re.search(rf"(?P<month>{names}) (?:the )?(?P<day>\d{{1,2}})", text)  # "2nd January" or "January 2"
    if found:  # a day and a month were said
        month = MONTHS.index(found["month"]) + 1  # January is month 1
        try:  # this fails for a day that does not exist, like 31 February
            day = date(start.year, month, int(found["day"]))  # first try this year
            return day if day >= start else day.replace(year=start.year + 1)  # already over? Then it's next year
        except ValueError:  # there is no such day
            return None  # let the user choose
    if "tomorrow" in text:  # the day after the meeting
        return start + timedelta(days=1)  # one day later
    if re.search(r"\b(today|tonight)\b", text):  # the same day
        return start  # the day of the meeting
    if re.search(r"\b(before|until)\b", text):  # "before Thursday" is not one clear day
        return None  # let the user choose
    for number, name in enumerate(WEEKDAYS):  # go through Monday to Sunday
        if name in text:  # this day was said
            return start + timedelta(days=(number - start.weekday() - 1) % 7 + 1)  # the next time this day comes
    return None  # no date was said


def guess_time(text):  # turn "2 a.m." or "10:30" into a real time
    found = re.search(r"\b(\d{1,2})(?::(\d{2}))? ?(a\.?m|p\.?m)", text.lower()) or re.search(r"\b(\d{1,2}):(\d{2})()", text)  # with am or pm, or like 14:30
    if not found or int(found[1]) > 23 or int(found[2] or 0) > 59:  # no time, or a time that does not exist
        return None  # leave it empty
    hour = int(found[1]) % 12 + (12 if found[3].startswith("p") else 0) if found[3] else int(found[1])  # 2 pm is 14
    return time(hour, int(found[2] or 0))  # the finished time


def when_boxes(meeting, i, a):  # the date and time boxes, with a small check
    start, deadline = meeting_day(meeting), a["deadline"]  # the day of the meeting, and the words from the meeting
    first_day = date.fromisoformat(a["day"]) if a.get("day") else guess_day(deadline, start)  # your date, or our guess
    first_time = time.fromisoformat(a["clock"]) if a.get("clock") else None if a.get("day") else guess_time(deadline)  # your time, or our guess
    one, two = st.columns(2)  # two boxes side by side
    day = one.date_input("Date", first_day, format="DD/MM/YYYY", key=f"day_{meeting}_{i}_{deadline}")  # the user can change the date
    clock = two.time_input("Time (optional)", first_time, key=f"clock_{meeting}_{i}_{deadline}")  # and the time
    if day is None:  # there is no date
        st.caption("No clear date was said. Choose one if you want this in the calendar.")  # say what to do
        return None, None  # nothing to save
    far = (day - start).days  # how many days after the meeting
    words = re.search(r"\b(today|tonight|tomorrow)\b", a["quote"].lower())  # did they say a near day?
    st.caption(f"{day:%A} {day.day} {day:%B %Y}. " + ("The day of the meeting." if far == 0 else f"{abs(far)} {'day' if abs(far) == 1 else 'days'} {'after' if far > 0 else 'before'} the meeting."))  # the date in words, so a mistake is easy to see
    if words and far > 1:  # the two things don't fit together
        st.warning(f"Somebody also said \"{words[0]}\", but this date is {far} days after the meeting. Please check it.")  # ask the user to look
    return str(day), f"{clock:%H:%M}" if clock else None  # the date and time as text


def say_when(a):  # the saved date as a sentence
    day = date.fromisoformat(a["day"])  # the date
    return f"{day:%A} {day.day} {day:%B %Y}" + (f" at {a['clock']}" if a["clock"] else "")  # for example Sunday 27 December 2026 at 02:00


def save_when(meeting, i, day, clock):  # save the date of one task
    actions = json.loads(actions_file(meeting).read_text(encoding="utf-8"))  # all tasks of this meeting
    actions[i].update(day=day, clock=clock)  # put the date and time in
    actions_file(meeting).write_text(json.dumps(actions, indent=2, ensure_ascii=False), encoding="utf-8")  # save the list


def calendar_file(meeting, i, a):  # one event for Google Calendar or Outlook
    day = date.fromisoformat(a["day"])  # the date
    if a["clock"]:  # there is a time
        start = datetime.combine(day, time.fromisoformat(a["clock"]))  # put date and time together
        when = [f"DTSTART:{start:%Y%m%dT%H%M%S}", f"DTEND:{start + timedelta(hours=1):%Y%m%dT%H%M%S}"]  # it lasts one hour
    else:  # there is no time
        when = [f"DTSTART;VALUE=DATE:{day:%Y%m%d}", f"DTEND;VALUE=DATE:{day + timedelta(days=1):%Y%m%d}"]  # it lasts all day
    title = a["title"].replace("\\", "\\\\").replace(",", "\\,").replace(";", "\\;")  # calendar files need these signs marked
    rows = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//MeetMind//EN", "BEGIN:VEVENT", f"UID:{meeting}-{i}@meetmind", f"DTSTAMP:{datetime.now():%Y%m%dT%H%M%S}", *when, f"SUMMARY:{title}", "END:VEVENT", "END:VCALENDAR", ""]  # the lines of the file
    return "\r\n".join(rows)  # one text


@st.dialog("When is it?")  # a small window on top of the calendar
def ask_when(meeting, i, a):  # the user clicked a task in the calendar
    st.html(f'<div class="mm-big">{escape(a["title"])}</div>')  # the title
    st.caption(f"{a['owner']}, from the meeting \"{title_of(meeting)}\". What was said: {a['deadline']}")  # who, and where it comes from
    day, clock = when_boxes(meeting, i, a)  # date and time
    save, off, more = st.columns(3)  # three buttons side by side
    if save.button("Save", type="primary", icon=":material/check:", width="stretch", disabled=day is None):  # the user agrees with the date
        save_when(meeting, i, day, clock)  # save it
        st.rerun()  # close the window
    if a.get("day") and off.button("Remove", icon=":material/event_busy:", width="stretch"):  # only if it's in the calendar now
        save_when(meeting, i, None, None)  # forget the date
        st.rerun()  # close the window
    if more.button("Open task", icon=":material/open_in_new:", width="stretch", on_click=open_task, args=(meeting, i)):  # see the proof from the meeting
        st.rerun()  # close the window and go there


def calendar_style():  # the colours and sizes of the calendar
    dark = st.context.theme.type == "dark"  # is dark mode on?
    card, soft, lane = ("#1b3236", "#24434a", "#16292c") if dark else ("#fffdf8", "#efe6d6", "#f7f2e9")  # the sheet, the bar and the days
    strong, on_strong = ("#f0a57e", "#1a1f21") if dark else ("#a84b25", "#fff8f0")  # the circle around today, and its number
    text, quiet = ("#f4efe6", "#bfd0cc") if dark else ("#1e3a3f", "#4e5c62")  # normal text and small text
    events = "".join(f'[class*="st-key-event_{n}"] button {{ background: {colour}; }} ' for n, colour in [*enumerate(FACES), ("x", "#5a686d")])  # one colour for each person
    st.html(f"""<style>
        .mm-month {{ font-size: 2.1rem; font-weight: 700; line-height: 1.1; color: {text}; }}
        .mm-month span {{ font-weight: 400; }}
        .mm-month small {{ font-size: 0.95rem; font-weight: 400; color: {quiet}; margin-left: 0.8rem; }}
        .mm-people {{ display: flex; flex-wrap: wrap; gap: 0.4rem 1.2rem; color: {text}; }}
        .mm-people .mm-face {{ margin-right: 0.45rem; }}
        .mm-day {{ display: flex; justify-content: space-between; align-items: center; color: {quiet}; }}
        .mm-day b {{ display: inline-grid; place-items: center; min-width: 1.9rem; height: 1.9rem; margin-left: auto; border-radius: 50%; color: {text}; font-size: 1.05rem; }}
        [class*="st-key-lane"] {{ background: {lane}; border-radius: 10px; padding: 0.35rem 0.4rem; min-height: 5.5rem; }}
        [class*="st-key-lane_week"] {{ min-height: 19rem; padding: 0.55rem; }}
        [class*="st-key-lane_week"] .mm-day b {{ font-size: 1.35rem; min-width: 2.3rem; height: 2.3rem; }}
        [class*="_other_"] .mm-day b {{ color: {quiet}; font-weight: 400; }}
        [class*="_today_"] .mm-day b {{ background: {strong}; color: {on_strong}; }}
        [class*="st-key-event"] button {{ border: 0; color: #fff; padding: 0.4rem 0.55rem; min-height: 0; border-radius: 8px; text-align: left; }}
        [class*="st-key-event"] button > div, [class*="st-key-event"] button > div > span {{ justify-content: flex-start; align-items: flex-start; width: 100%; min-width: 0; gap: 0.35rem; }}
        [class*="st-key-event"] button [data-testid="stMarkdownContainer"] {{ min-width: 0; }}
        [class*="st-key-event"] button p {{ font-size: 0.88rem; line-height: 1.25; }}
        [class*="st-key-event"] button:hover, [class*="st-key-event"] button:focus {{ color: #fff; filter: brightness(1.15); }}
        [class*="st-key-lane_month"] [class*="st-key-event"] button p {{ white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
        {events}
        .st-key-loose {{ background: {soft}; border-radius: 12px; padding: 0.55rem 0.9rem; color: {text}; }}
        .st-key-loose button {{ min-height: 0; padding: 0.3rem 0.7rem; background: {card}; }}
    </style>""")  # the rules for the calendar


def move(days=0, months=0):  # the user clicked an arrow
    day = st.session_state["shown"]  # the day we look at now
    if months:  # go to another month
        number = day.year * 12 + day.month - 1 + months  # count all months, so December + 1 works
        st.session_state["shown"] = date(number // 12, number % 12 + 1, 1)  # the first day of that month
    else:  # go to another week
        st.session_state["shown"] = day + timedelta(days=days)  # seven days earlier or later


def day_box(day, name, kind, events, people):  # one day in the calendar
    with st.container(key=f"lane_{kind}_{day}", height="stretch", gap="xxsmall"):  # one box
        st.html(f'<div class="mm-day">{name}<b>{day.day}</b></div>')  # the name and the number of the day
        for meeting, i, a in sorted(events, key=lambda e: e[2]["clock"] or ""):  # the events of this day, in time order
            names = [p["name"] for p in people]  # everybody who has a colour
            colour = names.index(a["owner"]) % len(FACES) if a["owner"] in names else "x"  # the same number as the face colour
            label = f"**{a['clock']}** {a['title']}" if a["clock"] else a["title"]  # the time and the title
            label += f"  \n:small[{a['owner']}]" if "week" in kind else ""  # the week view has space for the name too
            if st.button(label, key=f"event_{colour}_{meeting}_{i}", icon=f":material/{KINDS[a['type']][1]}:", width="stretch", help=f"{a['owner']}: {a['title']}"):  # click to change it
                ask_when(meeting, i, a)  # open the small window


def calendar_page():  # the "Calendar" page
    calendar_style()  # switch the calendar design on
    today = date.today()  # the date on this computer
    shown = st.session_state.setdefault("shown", today)  # the day we look at
    events, loose = [], []  # tasks with a date, and tasks without a date
    for file in sorted((ROOT / "actions").glob("*_groq.json"), key=lambda f: (not f.name.startswith("own_"), f.name)):  # every meeting, our own first
        meeting = file.name.removesuffix("_groq.json")  # the name of the meeting
        for i, a in enumerate(json.loads(file.read_text(encoding="utf-8"))):  # go through the tasks
            if a["status"] == "approved" and a.get("day"):  # you approved it and it has a date
                events.append((meeting, i, a))  # it goes in the calendar
            elif a["status"] == "approved" and (meeting.startswith(("own_", "ZOOM")) or meeting == st.session_state.get("current")):  # approved, but no date yet
                loose.append((meeting, i, a))  # it waits above the calendar
    people = [{"name": name} for name in dict.fromkeys(p["name"] for m, _, _ in events + loose for p in people_of(m))]  # everybody, without repeats

    with st.container(border=True, key="card_calendar"):  # one big sheet
        title_side, view_side, arrows = st.columns([5, 2, 2], vertical_alignment="center")  # title, switch and arrows
        view = view_side.segmented_control("View", ["Month", "Week"], default="Month", key="view", label_visibility="collapsed", required=True, width="stretch")  # one week or one month
        week = view == "Week"  # True for the week view
        title_side.html(f'<div class="mm-month">{shown:%B} <span>{shown.year}</span>{f"<small>Week {shown.isocalendar().week}</small>" if week else ""}</div>')  # for example December 2026, Week 52
        back, now, forward = arrows.columns([1, 2, 1], gap="xxsmall")  # three small buttons
        back.button("", icon=":material/chevron_left:", key="back", help="Earlier", width="stretch", on_click=move, kwargs={"days": -7} if week else {"months": -1})  # go back
        now.button("Today", key="now", width="stretch", on_click=st.session_state.update, kwargs={"shown": today})  # go to today
        forward.button("", icon=":material/chevron_right:", key="forward", help="Later", width="stretch", on_click=move, kwargs={"days": 7} if week else {"months": 1})  # go forward
        st.html('<div class="mm-people">' + "".join(f"<span>{face(p['name'], people)}{escape(p['name'])}</span>" for p in people) + "</div>")  # which colour is which person

        if loose:  # some tasks have no date
            with st.container(horizontal=True, key="loose", gap="xsmall", vertical_alignment="center"):  # one line above the calendar
                st.html(f"<b>{len(loose)} without a date</b>", width="content")  # how many
                for meeting, i, a in loose:  # go through them
                    if st.button(a["title"], key=f"loose_{meeting}_{i}", icon=":material/add:", help=a["owner"]):  # click to choose a date
                        ask_when(meeting, i, a)  # open the small window

        first = shown if week else shown.replace(day=1)  # the first day we need
        monday = first - timedelta(days=first.weekday())  # go back to Monday
        last = monday + timedelta(days=6) if week else (first + timedelta(days=31)).replace(day=1) - timedelta(days=1)  # the last day we need
        start, sheet = monday, st.container(gap="xxsmall")  # remember the first row, and keep the rows close together
        while monday <= last:  # one row for every week
            for place, n in zip(sheet.columns(7, gap="xxsmall"), range(7)):  # seven days in a row
                day = monday + timedelta(days=n)  # this day
                kind = ("week" if week else "month") + ("_today" if day == today else "_other" if not week and day.month != shown.month else "")  # today gets a colour, other months are lighter
                with place:  # one of the seven places
                    day_box(day, f"{day:%a}" if monday == start else "", kind, [e for e in events if e[2]["day"] == str(day)], people)  # the first row also shows Mon, Tue, Wed...
            monday += timedelta(days=7)  # the next week