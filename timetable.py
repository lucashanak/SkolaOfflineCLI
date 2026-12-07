"""Rozvrh: stažení týdne a převod na strukturu pro tisk."""

import datetime
from dataclasses import dataclass, field

import api

# Původní hodina, kterou nahradilo suplování nebo akce – do rozvrhu nepatří.
REPLACED_TYPES = {"SUPLOVANA"}
# Typy, které chceme v tabulce označit jako změnu oproti stálému rozvrhu.
CHANGED_TYPES = {"SUPLOVANI"}


@dataclass
class Period:
    """Vyučovací hodina dne (sloupec rozvrhu)."""

    id: str
    caption: str
    begin: str = ""
    end: str = ""


@dataclass
class Lesson:
    lesson_from: str = None
    lesson_to: str = None
    lesson_type: str = None
    type_name: str = None
    subject_abbrev: str = None
    subject_name: str = None
    classroom_abbrev: str = None
    teacher_abbr: str = None
    lesson_title: str = None
    lesson_description: str = None
    begin: str = ""
    changed: bool = False

    @property
    def is_event(self):
        return not self.subject_abbrev and not self.subject_name


@dataclass
class Day:
    date: datetime.date
    lessons: list = field(default_factory=list)


@dataclass
class Timetable:
    periods: list = field(default_factory=list)
    days: list = field(default_factory=list)


def week_range(today=None, week_offset=0):
    """Pondělí a pátek zobrazovaného týdne.

    O víkendu se bere následující týden. ``week_offset`` posouvá o celé týdny.
    """
    today = today or datetime.date.today()
    monday = today - datetime.timedelta(days=today.weekday())
    if today.weekday() >= 5:
        monday += datetime.timedelta(days=7)
    monday += datetime.timedelta(weeks=week_offset)
    return monday, monday + datetime.timedelta(days=4)


def get_timetable(student_id, school_year_id=None, week_offset=0, today=None):
    """Stáhne a rozparsuje rozvrh žáka pro jeden týden."""
    monday, friday = week_range(today, week_offset)
    data = api.get(
        "timeTable",
        {
            "StudentId": student_id,
            "DateFrom": api.api_date(monday),
            "DateTo": api.api_date(friday),
            "SchoolYearId": school_year_id,
        },
    )
    return timetable_week_parser(data, monday, friday)


def _hhmm(text):
    parsed = api.parse_date(text)
    return parsed.strftime("%H:%M") if parsed else ""


def _join(items, key):
    values = []
    for item in items or []:
        value = item.get(key) or item.get("name") or item.get("displayName")
        if value and value not in values:
            values.append(value)
    return ", ".join(values) or None


def timetable_week_parser(data, date_from=None, date_to=None):
    """Převede odpověď ``GET /v1/timeTable`` na :class:`Timetable`.

    Dny se párují podle data, ne podle pořadí – API může vrátit víc i míň dní,
    než kolik jich týden má.
    """
    periods = [
        Period(
            str(item["id"]),
            str(item.get("caption") or item["id"]),
            _hhmm(item.get("beginTime")),
            _hhmm(item.get("endTime")),
        )
        for item in data.get("lessons") or []
    ]

    days = []
    for raw_day in data.get("days") or []:
        parsed = api.parse_date(raw_day.get("date"))
        if parsed is None:
            continue
        date = parsed.date()
        if date_from and date < date_from:
            continue
        if date_to and date > date_to:
            continue
        days.append(Day(date, timetable_day_parser(raw_day)))
    days.sort(key=lambda day: day.date)
    return Timetable(periods, days)


def timetable_day_parser(day):
    lessons = []
    for raw in day.get("schedules") or []:
        lesson = lesson_parser(raw)
        if lesson.lesson_type in REPLACED_TYPES:
            continue
        lessons.append(lesson)
    return lessons


def lesson_parser(hodina):
    """Jedna položka rozvrhu – běžná hodina i školní akce bez předmětu."""
    hour_type = hodina.get("hourType") or {}
    subject = hodina.get("subject") or {}
    lesson = Lesson()
    lesson.lesson_type = hour_type.get("id")
    lesson.type_name = hour_type.get("description") or hour_type.get("displayName")
    lesson.changed = lesson.lesson_type in CHANGED_TYPES
    lesson.lesson_from = _text(hodina.get("lessonIdFrom"))
    lesson.lesson_to = _text(hodina.get("lessonIdTo")) or lesson.lesson_from
    if lesson.lesson_from is None:
        lesson.lesson_from = lesson.lesson_to
    lesson.begin = _hhmm(hodina.get("beginTime"))
    lesson.subject_abbrev = subject.get("abbrev") or subject.get("name")
    lesson.subject_name = subject.get("name")
    lesson.classroom_abbrev = _join(hodina.get("rooms"), "abbrev")
    lesson.teacher_abbr = _join(hodina.get("teachers"), "abbrev")
    lesson.lesson_title = hodina.get("title")
    lesson.lesson_description = hodina.get("description")
    return lesson


def _text(value):
    return None if value is None or value == "" else str(value)
