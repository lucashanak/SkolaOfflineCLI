"""Výpis dat do terminálu."""

import textwrap

import pyfiglet
from tabulate import tabulate

import api

DNY = ["Po", "Út", "St", "Čt", "Pá", "So", "Ne"]
CELL_WIDTH = 14


def _table(rows, **kwargs):
    return tabulate(rows, tablefmt="fancy_grid", **kwargs)


def _date(text, year=False):
    """Datum z API jako „7. 12.“ (nebo „7. 12. 2026“)."""
    parsed = api.parse_date(text) if isinstance(text, str) else text
    if parsed is None:
        return ""
    return f"{parsed.day}. {parsed.month}." + (f" {parsed.year}" if year else "")


def _value(value, empty="-"):
    return empty if value is None or value == "" else value


def print_heading(text):
    print()
    print(f"\033[1m{'=' * 12} {text} {'=' * 12}\033[0m")


def print_children(user):
    rows = [["č.", "jméno", "třída"]]
    for index, student in enumerate(user.students, start=1):
        rows.append([index, student.name, student.class_name])
    print(_table(rows))


# rozvrh ---------------------------------------------------------------------


def _lesson_text(lesson):
    if lesson.is_event:
        title = lesson.lesson_title or lesson.type_name or lesson.lesson_type or "?"
        lines = textwrap.wrap(title, CELL_WIDTH) or [title]
    else:
        lines = [lesson.subject_abbrev + ("*" if lesson.changed else "")]
        if lesson.classroom_abbrev:
            lines.append(lesson.classroom_abbrev)
    if lesson.teacher_abbr:
        lines.extend(textwrap.wrap(lesson.teacher_abbr, CELL_WIDTH))
    return "\n".join(lines)


def _column(timetable, lesson_id, begin=""):
    for index, period in enumerate(timetable.periods):
        if period.id == lesson_id:
            return index
    # Neznámé ID hodiny – zkusíme ji zařadit podle času začátku.
    if begin:
        for index, period in enumerate(timetable.periods):
            if period.begin == begin:
                return index
    return None


def print_timetable(timetable):
    """Tabulka dny × vyučovací hodiny. Sloupce se berou z hodin, které škola
    opravdu má (včetně nulté nebo deváté), prázdné okraje se oříznou."""
    if not timetable.days:
        print("Na tento týden není v rozvrhu nic.")
        return

    grid = []
    unplaced = []
    used = set()
    for day in timetable.days:
        cells = [[] for _ in timetable.periods]
        for lesson in day.lessons:
            first = _column(timetable, lesson.lesson_from, lesson.begin)
            last = _column(timetable, lesson.lesson_to)
            if first is None:
                unplaced.append((day, lesson))
                continue
            if last is None or last < first:
                last = first
            text = _lesson_text(lesson)
            for index in range(first, last + 1):
                cells[index].append(text)
                used.add(index)
        grid.append(cells)

    first_day, last_day = timetable.days[0].date, timetable.days[-1].date
    print(f"Týden {_date(first_day)} – {_date(last_day, year=True)}")

    if used:
        columns = range(min(used), max(used) + 1)
        header = [""] + [
            "\n".join(
                part
                for part in (timetable.periods[i].caption, timetable.periods[i].begin)
                if part
            )
            for i in columns
        ]
        rows = [header]
        for day, cells in zip(timetable.days, grid):
            label = f"{DNY[day.date.weekday()]}\n{_date(day.date)}"
            rows.append([label] + ["\n──\n".join(cells[i]) for i in columns])
        print(_table(rows))
        if any(lesson.changed for day in timetable.days for lesson in day.lessons):
            print("* suplování")
    elif not unplaced:
        print("Žádná výuka.")

    for day, lesson in unplaced:
        text = _lesson_text(lesson).replace("\n", " ")
        print(f"{DNY[day.date.weekday()]} {_date(day.date)} {lesson.begin}: {text}")


# absence --------------------------------------------------------------------


def print_absences(absences, absences_in_subject, summary):
    day_array = [
        [
            "datum",
            "omluveno",
            "neomluveno",
            "nezapočítáno",
            "nevyhodnoceno",
            "nevyhodnoceno\ns omluvou",
        ]
    ]
    for day in absences.values():
        day_array.append(
            [
                _date(day.date, year=True),
                day.excused,
                day.unexcused,
                day.notcounted,
                day.unevaluated,
                day.unevaluated_with_apology,
            ]
        )
    if len(day_array) > 1:
        print(_table(day_array))
    else:
        print("V tomto pololetí žádná absence.")

    subject_array = [
        [
            "předmět",
            "absence",
            "procenta",
            "počet hodin",
            "omluveno",
            "neomluveno",
            "nezapočítáno",
            "povolená\nabsence",
            "povolená\nprocenta",
        ]
    ]
    for item in absences_in_subject.values():
        subject_array.append(
            [
                item.subject_name,
                item.absences,
                item.percentage,
                item.number_of_hours,
                item.excused,
                item.unexcused,
                item.notcounted,
                _value(item.allowed_absences),
                _value(item.allowed_percentage),
            ]
        )
    if len(subject_array) > 1:
        print(_table(subject_array))

    print(
        _table(
            [
                [
                    "absence celkem",
                    "počet hodin",
                    "omluveno",
                    "neomluveno",
                    "nezapočítáno",
                    "nevyhodnoceno",
                    "nevyhodnoceno\ns omluvou",
                ],
                [
                    summary.absences,
                    summary.hours,
                    summary.excused,
                    summary.unexcused,
                    summary.notcounted,
                    summary.unevaluated,
                    summary.unevaluated_with_apology,
                ],
            ]
        )
    )


# známky ---------------------------------------------------------------------


def print_marks(marks_in_subject):
    without_marks = []
    printed = False
    for subject in marks_in_subject:
        if not subject.marks:
            without_marks.append(subject.subject_name)
            continue
        printed = True
        show_average = any(mark.class_average for mark in subject.marks)
        print()
        print(f"\033[1m{subject.subject_name.upper()}\033[0m")
        print("Průměr: ", _value(subject.marks_avg))
        header = ["č.", "datum", "téma", "známka", "váha"]
        if show_average:
            header.append("průměr třídy")
        mark_array = [header]
        for indx, mark in enumerate(subject.marks, start=1):
            row = [
                indx,
                _date(mark.mark_date),
                mark.theme or _value(mark.mark_type, ""),
                _value(mark.mark_text or mark.verbal),
                _value(mark.weight),
            ]
            if show_average:
                row.append(_value(mark.class_average))
            mark_array.append(row)
        print(_table(mark_array, maxcolwidths=[None, None, 40, 30, None, None]))

    if not printed:
        print("Zatím žádné známky.")
    elif without_marks:
        print()
        print("Bez známek: " + ", ".join(without_marks))


# zprávy ---------------------------------------------------------------------


def print_messages(messages):
    if not messages:
        print("Žádné zprávy.")
        return
    prnt = [["č.", "", "datum", "odesílatel", "týká se", "předmět"]]
    for indx, message in enumerate(messages, start=1):
        flags = ("●" if not message.read else " ") + ("📎" if message.attachments else "")
        prnt.append(
            [
                indx,
                flags,
                message.send_date,
                message.sender,
                message.involve,
                message.title,
            ]
        )
    print(_table(prnt, maxcolwidths=[None, None, None, 28, 18, 50]))
    unread = sum(not message.read for message in messages)
    print(f"● nepřečtené ({unread} z {len(messages)}), 📎 s přílohou")


def print_one_message(messages, indx):
    """Vypíše zprávu s pořadovým číslem ``indx`` (od 1) ze seznamu zpráv."""
    if not 1 <= indx <= len(messages):
        raise ValueError(
            f"Zpráva č. {indx} neexistuje – v seznamu jich je {len(messages)}."
        )
    message = messages[indx - 1]
    print(f"Od:      {message.sender}")
    print(f"Datum:   {message.send_date}")
    if message.involve:
        print(f"Týká se: {message.involve}")
    print(f"Předmět: {message.title}")
    if message.attachments:
        print(f"Přílohy: {', '.join(message.attachments)}")
    print()
    print(message.plain_text)


# úkoly ----------------------------------------------------------------------


def print_homework(homeworks):
    if not homeworks:
        print("V modulu Úkoly nic není.")
        print("(Některé školy modul nepoužívají a úkoly posílají zprávami – zkus -z.)")
        return
    rows = [["zadáno", "termín", "předmět", "úkol", "zadání", "stav"]]
    for hw in homeworks:
        task = hw.content
        if hw.attachments:
            task = (task + "\n" if task else "") + "📎 " + ", ".join(hw.attachments)
        state = hw.state + (f" ({hw.evaluation})" if hw.evaluation else "")
        rows.append(
            [_date(hw.assigned), _date(hw.due), hw.subject, hw.name, task, state]
        )
    print(_table(rows, maxcolwidths=[None, None, None, 28, 50, 20]))


# vysvědčení -----------------------------------------------------------------


def print_report(report):
    if not report:
        print("Zatím žádné vysvědčení.")
        return
    grade_array = [
        [
            "ročník",
            "školní rok",
            "pololetí",
            "uzavřeno",
            "prospěch",
            "průměr",
            "absence",
            "omluveno",
            "neomluveno",
        ]
    ]
    for grade in report:
        grade_array.append(
            [
                grade.grade_name,
                grade.year,
                grade.semester,
                "ano" if grade.closed else "ne",
                grade.achievment_text,
                _value(grade.average),
                _value(grade.absent_hours),
                _value(grade.excused_hours),
                _value(grade.unexcused_hours),
            ]
        )
    print(_table(grade_array))

    for grade in report:
        print(pyfiglet.figlet_format(grade.grade_name, width=180))
        print("Školní rok: ", grade.year)
        print("Pololetí:   ", grade.semester)
        print("Uzavřeno:   ", "ano" if grade.closed else "ne")
        print("Prospěch:   ", grade.achievment_text)
        print("Průměr:     ", _value(grade.average))
        print("Absence:    ", _value(grade.absent_hours))
        print("Omluvené:   ", _value(grade.excused_hours))
        print("Neomluvené: ", _value(grade.unexcused_hours))
        print("Známky: ")
        print(_table([[mark.subject_name, mark.mark] for mark in grade.marks]))
