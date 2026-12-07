#!/usr/bin/env python3
"""SkolaOffline CLI – neoficiální klient Školy OnLine pro příkazovou řádku."""

import argparse
import logging
import sys

import absences
import api
import homework
import marks
import messages
import printy
import report
import timetable
import token_handler
import user_handler


def build_parser():
    parser = argparse.ArgumentParser(
        description="Neoficiální klient Školy OnLine (žákovský i rodičovský účet)."
    )
    parser.add_argument(
        "-t", "--timetable", action="store_true", help="rozvrh na tento týden"
    )
    parser.add_argument("-m", "--marks", action="store_true", help="známky")
    parser.add_argument(
        "-a", "--absences", action="store_true", help="absence v tomto pololetí"
    )
    parser.add_argument(
        "-u", "--homework", action="store_true", help="domácí úkoly z modulu Úkoly"
    )
    parser.add_argument("-r", "--report", action="store_true", help="vysvědčení")
    parser.add_argument(
        "-z", "--messages", action="store_true", help="přehled přijatých zpráv"
    )
    parser.add_argument(
        "-k",
        "--message",
        type=int,
        default=None,
        metavar="ČÍSLO",
        help="vypíše zprávu s daným číslem z přehledu --messages",
    )
    parser.add_argument(
        "-c",
        "--child",
        default=None,
        metavar="DÍTĚ",
        help="rodičovský účet: jen toto dítě (pořadové číslo nebo část jména); "
        "bez volby se vypíšou všechny děti",
    )
    parser.add_argument(
        "--children", action="store_true", help="vypíše děti na rodičovském účtu"
    )
    parser.add_argument(
        "-w",
        "--week",
        type=int,
        default=0,
        metavar="N",
        help="posun rozvrhu o N týdnů (1 = příští, -1 = minulý)",
    )
    parser.add_argument(
        "--days",
        type=int,
        default=31,
        metavar="N",
        help="zprávy za posledních N dní (výchozí 31)",
    )
    parser.add_argument(
        "--unread", action="store_true", help="jen nepřečtené zprávy"
    )
    parser.add_argument(
        "-v", "--verbose", action="store_true", help="vypisovat průběh přihlašování"
    )
    return parser


def student_sections(args, user):
    """Akce, které se dělají zvlášť pro každého žáka: (název, funkce(žák))."""
    sections = []
    if args.timetable:
        sections.append(
            (
                "Rozvrh",
                lambda s: printy.print_timetable(
                    timetable.get_timetable(s.id, user.school_year_id, args.week)
                ),
            )
        )
    if args.marks:
        sections.append(
            (
                "Známky",
                lambda s: printy.print_marks(
                    marks.all_marks_parser(
                        marks.get_marks_download(s.id, user.school_year_id)
                    )
                ),
            )
        )
    if args.absences:
        sections.append(
            (
                "Absence",
                lambda s: printy.print_absences(
                    *absences.absences_parser(
                        absences.get_absences_download(s.id),
                        absences.get_absences_in_subjects_download(s.id),
                    )
                ),
            )
        )
    if args.homework:
        sections.append(
            (
                "Domácí úkoly",
                lambda s: printy.print_homework(
                    homework.homework_parser(
                        homework.get_homework_download(s.id, user.school_year_id)
                    )
                ),
            )
        )
    if args.report:
        sections.append(
            (
                "Vysvědčení",
                lambda s: printy.print_report(
                    report.report_parser(report.get_report_download(s.id))
                ),
            )
        )
    return sections


def run(name, action):
    """Spustí jednu akci; chyba jedné části nezastaví ostatní."""
    try:
        action()
        return True
    except (api.ApiError, ValueError) as exc:
        print(f"{name}: {exc}", file=sys.stderr)
        return False


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.verbose:
        logging.basicConfig(level=logging.INFO, format="%(message)s")

    wants_messages = args.messages or args.message is not None
    per_student = (
        args.timetable or args.marks or args.absences or args.homework or args.report
    )
    if not (per_student or wants_messages or args.children):
        parser.print_help()
        return 0
    if args.days < 1:
        parser.error("--days musí být kladné číslo")

    ok = True
    try:
        user = user_handler.User().get_data()
        students = []
        if per_student or args.child:
            students = user.select_students(args.child)
    except (token_handler.AuthError, api.ApiError, ValueError) as exc:
        print(exc, file=sys.stderr)
        return 1

    if args.children:
        printy.print_children(user)

    sections = student_sections(args, user)
    try:
        for student in students:
            for name, action in sections:
                if len(students) > 1 or len(sections) > 1:
                    printy.print_heading(f"{name} – {student.label}")
                ok &= run(name, lambda: action(student))

        if wants_messages:
            # Jedno stažení pro přehled i detail, ať čísla zpráv sedí.
            inbox = []

            def load():
                inbox.extend(
                    messages.message_parser(
                        messages.get_messages_download(args.days, args.unread)
                    )
                )

            if not run("Zprávy", load):
                ok = False
            else:
                if args.messages:
                    if sections:
                        printy.print_heading("Zprávy")
                    printy.print_messages(inbox)
                if args.message is not None:
                    if sections or args.messages:
                        printy.print_heading(f"Zpráva č. {args.message}")
                    ok &= run(
                        "Zpráva",
                        lambda: printy.print_one_message(inbox, args.message),
                    )
    except token_handler.AuthError as exc:
        print(exc, file=sys.stderr)
        return 1

    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
