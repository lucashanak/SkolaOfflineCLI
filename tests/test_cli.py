"""Offline testy parserů a výpisů. Spuštění: python -m unittest discover tests"""

import contextlib
import datetime
import io
import json
import os
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import absences  # noqa: E402
import api  # noqa: E402
import homework  # noqa: E402
import main  # noqa: E402
import marks  # noqa: E402
import messages  # noqa: E402
import printy  # noqa: E402
import report  # noqa: E402
import timetable  # noqa: E402
import token_handler  # noqa: E402
import user_handler  # noqa: E402


def fixture(name):
    return json.loads((ROOT / name).read_text(encoding="utf-8"))


def printed(function, *args):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        function(*args)
    return out.getvalue()


PARENT = {
    "personID": "P1",
    "fullName": "Jan Novák",
    "userType": "parent",
    "schoolYearId": "Y1",
    "children": [
        {"id": "C1", "displayName": "Žofie Nováková", "className": "III.B"},
        {"id": "C2", "displayName": "Petr Novák", "className": "I.A"},
    ],
}
STUDENT = {
    "personID": "S1",
    "fullName": "Eva Malá",
    "userType": "student",
    "schoolYearId": "Y1",
    "class": {"id": "K1", "abbrev": "4.A", "name": "4.A"},
}


def schedule(lesson_from, lesson_to, hour_type="ROZVRH", subject="M", **extra):
    item = {
        "lessonIdFrom": lesson_from,
        "lessonIdTo": lesson_to,
        "hourType": {"id": hour_type, "description": hour_type.title()},
        "subject": {"abbrev": subject, "name": subject} if subject else None,
        "rooms": [{"abbrev": "U1"}] if subject else [],
        "teachers": [{"abbrev": "Nov"}],
    }
    item.update(extra)
    return item


def week(days):
    return {
        "lessons": [
            {
                "id": str(i),
                "caption": str(i),
                "beginTime": f"2026-12-07T{7 + i:02d}:00:00",
                "endTime": f"2026-12-07T{7 + i:02d}:45:00",
            }
            for i in range(1, 10)
        ],
        "days": [
            {"date": f"{date}T00:00:00", "schedules": schedules}
            for date, schedules in days.items()
        ],
    }


class UserTest(unittest.TestCase):
    def test_parent_reads_children_not_own_id(self):
        user = user_handler.User().load(PARENT)
        self.assertTrue(user.is_parent)
        self.assertEqual([s.id for s in user.students], ["C1", "C2"])

    def test_student_account_is_its_own_student(self):
        user = user_handler.User().load(STUDENT)
        self.assertEqual([(s.id, s.class_name) for s in user.students], [("S1", "4.A")])

    def test_student_without_class_does_not_crash(self):
        data = dict(STUDENT)
        del data["class"]
        self.assertEqual(user_handler.User().load(data).students[0].id, "S1")

    def test_select_by_index_and_name_without_diacritics(self):
        user = user_handler.User().load(PARENT)
        self.assertEqual(user.select_students("2")[0].id, "C2")
        self.assertEqual(user.select_students("zofie")[0].id, "C1")
        self.assertEqual(len(user.select_students(None)), 2)

    def test_account_without_students_is_not_treated_as_a_student(self):
        for kind in ("parent", "employee"):
            user = user_handler.User().load(
                {"personID": "P1", "fullName": "X", "userType": kind, "children": []}
            )
            self.assertEqual(user.students, [])
            with self.assertRaisesRegex(ValueError, "nemá žádného žáka"):
                user.select_students(None)

    def test_child_name_falls_back_without_none(self):
        data = dict(PARENT, children=[{"id": "C9", "firstName": None, "lastName": "Malý"}])
        self.assertEqual(user_handler.User().load(data).students[0].name, "Malý")

    def test_select_rejects_unknown_and_ambiguous(self):
        user = user_handler.User().load(PARENT)
        for selector in ("karel", "nov", "3", "0"):
            with self.assertRaises(ValueError):
                user.select_students(selector)


class TimetableTest(unittest.TestCase):
    def test_week_range(self):
        monday = datetime.date(2026, 12, 7)
        friday = datetime.date(2026, 12, 11)
        self.assertEqual(timetable.week_range(datetime.date(2026, 12, 7)), (monday, friday))
        self.assertEqual(timetable.week_range(datetime.date(2026, 12, 11)), (monday, friday))
        # o víkendu následující týden
        self.assertEqual(
            timetable.week_range(datetime.date(2026, 12, 12)),
            (datetime.date(2026, 12, 14), datetime.date(2026, 12, 18)),
        )
        self.assertEqual(
            timetable.week_range(datetime.date(2026, 12, 9), week_offset=-1)[0],
            datetime.date(2026, 11, 30),
        )

    def test_request_uses_student_id_and_single_week(self):
        with mock.patch.object(api, "get", return_value=week({})) as get:
            timetable.get_timetable("C1", "Y1", today=datetime.date(2026, 12, 9))
        path, params = get.call_args.args
        self.assertEqual(path, "timeTable")
        self.assertEqual(params["StudentId"], "C1")
        self.assertEqual(params["DateFrom"], "2026-12-07T00:00:00.000")
        self.assertEqual(params["DateTo"], "2026-12-11T00:00:00.000")

    def test_upstream_sample_parses_and_prints(self):
        parsed = timetable.timetable_week_parser(fixture("timetable_response.json"))
        self.assertEqual(len(parsed.days), 5)
        types = {l.lesson_type for d in parsed.days for l in d.lessons}
        self.assertNotIn("SUPLOVANA", types)
        self.assertIn("SKOLNI_AKCE", types)
        out = printed(printy.print_timetable, parsed)
        self.assertIn("* suplování", out)

    def test_short_week_and_ninth_lesson(self):
        data = week(
            {
                "2026-12-07": [schedule("1", "1"), schedule("9", "9", subject="TV")],
                "2026-12-09": [schedule("2", "3", subject="VV")],
            }
        )
        parsed = timetable.timetable_week_parser(data)
        self.assertEqual([d.date.day for d in parsed.days], [7, 9])
        out = printed(printy.print_timetable, parsed)
        self.assertIn("TV", out)
        self.assertEqual(out.count("VV"), 2)  # dvouhodinovka zabere dva sloupce
        self.assertIn("St", out)
        self.assertNotIn("Út", out)

    def test_event_without_subject_rooms_or_description(self):
        event = schedule("4", "5", "SKOLNI_AKCE", None, title="Slaměný betlém - výstava")
        replaced = schedule("4", "4", "SUPLOVANA", "ČaS")
        parsed = timetable.timetable_week_parser(week({"2026-12-07": [replaced, event]}))
        lessons = parsed.days[0].lessons
        self.assertEqual(len(lessons), 1)
        self.assertTrue(lessons[0].is_event)
        self.assertEqual((lessons[0].lesson_from, lessons[0].lesson_to), ("4", "5"))
        out = printed(printy.print_timetable, parsed)
        self.assertIn("Slaměný", out)
        self.assertNotIn("ČaS", out)

    def test_days_outside_requested_week_are_dropped(self):
        data = week({"2026-12-07": [schedule("1", "1")], "2026-12-14": [schedule("1", "1")]})
        parsed = timetable.timetable_week_parser(
            data, datetime.date(2026, 12, 7), datetime.date(2026, 12, 11)
        )
        self.assertEqual(len(parsed.days), 1)

    def test_unknown_lesson_id_is_listed_not_lost(self):
        odd = schedule("X9", "X9", subject="Kroužek", beginTime="2026-12-07T16:30:00")
        parsed = timetable.timetable_week_parser(week({"2026-12-07": [schedule("1", "1"), odd]}))
        self.assertIn("16:30: Kroužek", printed(printy.print_timetable, parsed))

    def test_lessons_without_period_list_are_not_called_no_teaching(self):
        data = week({"2026-12-07": [schedule("1", "1", beginTime="2026-12-07T08:00:00")]})
        data["lessons"] = None
        out = printed(printy.print_timetable, timetable.timetable_week_parser(data))
        self.assertIn("08:00: M", out)
        self.assertNotIn("Žádná výuka", out)

    def test_empty_week(self):
        out = printed(printy.print_timetable, timetable.timetable_week_parser(week({})))
        self.assertIn("není v rozvrhu nic", out)


class MarksTest(unittest.TestCase):
    def test_upstream_sample(self):
        parsed = marks.all_marks_parser(fixture("marks_response.json"))
        self.assertTrue(parsed and parsed[0].marks)
        self.assertEqual(parsed[0].marks[0].mark_value, 1)
        self.assertIn("průměr třídy", printed(printy.print_marks, parsed))

    def test_missing_class_average_and_non_numeric_mark(self):
        data = {
            "subjects": [
                {
                    "subject": {"name": "Matematika"},
                    "averageText": None,
                    "marks": [
                        {"markDate": "2026-11-27T00:00:00", "theme": "test", "markText": "1-", "weight": 1.0}
                    ],
                },
                {"subject": {"name": "Hudební výchova"}, "marks": []},
            ]
        }
        parsed = marks.all_marks_parser(data)
        self.assertIsNone(parsed[0].marks[0].mark_value)
        out = printed(printy.print_marks, parsed)
        self.assertIn("1-", out)
        self.assertIn("27. 11.", out)
        self.assertNotIn("průměr třídy", out)
        self.assertIn("Bez známek: Hudební výchova", out)

    def test_no_marks_at_all(self):
        parsed = marks.all_marks_parser({"subjects": [{"subject": {"name": "M"}, "marks": []}]})
        self.assertIn("Zatím žádné známky", printed(printy.print_marks, parsed))


class AbsencesTest(unittest.TestCase):
    def test_semester_start(self):
        cases = {
            (2026, 12, 7): (2026, 9, 1),
            (2026, 9, 1): (2026, 9, 1),
            (2027, 1, 20): (2026, 9, 1),  # leden patří k 1. pololetí
            (2027, 2, 1): (2027, 2, 1),
            (2027, 6, 15): (2027, 2, 1),
        }
        for today, expected in cases.items():
            self.assertEqual(
                absences.semester_start(datetime.date(*today)), datetime.date(*expected)
            )

    def test_requests_carry_student_id(self):
        today = datetime.date(2027, 1, 20)
        with mock.patch.object(api, "get", return_value={}) as get:
            absences.get_absences_download("C1", today)
            absences.get_absences_in_subjects_download("C1", today)
        self.assertEqual(
            [call.args[0] for call in get.call_args_list],
            ["absences/inPeriod", "absences/inSubject"],
        )
        for call in get.call_args_list:
            self.assertEqual(call.args[1]["studentId"], "C1")
            self.assertEqual(call.args[1]["DateFrom"], "2026-09-01T00:00:00.000")
            self.assertEqual(call.args[1]["DateTo"], "2027-01-20T23:59:59.000")

    def test_parse_and_print(self):
        in_period = {"absences": [{"date": "2026-10-13T00:00:00", "numberOfExcused": 5}]}
        in_subject = {
            "summaryAbsenceAll": 5,
            "summaryNumberOfHours": 100,
            "summaryNumberOfExcused": 5,
            "subjects": [
                {
                    "subject": {"name": "Matematika"},
                    "absenceAll": 5,
                    "absenceAllPercentage": 5.0,
                    "numberOfHours": 100,
                    "numberOfExcused": 5,
                    "allowedAbsence": None,
                    "allowedAbsencePercentage": None,
                }
            ],
        }
        days, subjects, summary = absences.absences_parser(in_period, in_subject)
        self.assertEqual(summary.excused, 5)
        (subject,) = subjects.values()
        self.assertIsNone(subject.allowed_absences)  # žádný limit není nula
        out = printed(printy.print_absences, days, subjects, summary)
        self.assertIn("13. 10. 2026", out)
        row = next(line for line in out.splitlines() if "Matematika" in line)
        self.assertEqual([c.strip() for c in row.split("│")[-3:-1]], ["-", "-"])

    def test_same_named_subjects_are_kept_apart(self):
        in_subject = {
            "subjects": [
                {"subject": {"id": "1", "name": "TV"}, "absenceAll": 1},
                {"subject": {"id": "2", "name": "TV"}, "absenceAll": 2},
            ]
        }
        _, subjects, _ = absences.absences_parser({}, in_subject)
        self.assertEqual([s.absences for s in subjects.values()], [1, 2])

    def test_empty(self):
        out = printed(printy.print_absences, *absences.absences_parser({}, {}))
        self.assertIn("žádná absence", out)


class ReportTest(unittest.TestCase):
    DATA = {
        "certificateTerms": [
            {
                "gradeName": "1. ročník",
                "schoolYearName": "2024/2025",
                "semesterName": "1. pololetí",
                "closed": True,
                "achievementText": "prospěl(a) s vyznamenáním",
                "marksAverage": 1,
                "absentHours": 40,
                "excusedHours": 39,
                "notExcusedHours": 1,
                "subjects": [{"id": "A", "name": "Chování"}],
                "finalMarks": [
                    {"subjectId": "A", "markText": "1"},
                    {"subjectId": "B", "markText": None},
                ],
            }
        ]
    }

    def test_columns_match_values(self):
        parsed = report.report_parser(self.DATA)
        self.assertEqual(
            (parsed[0].absent_hours, parsed[0].excused_hours, parsed[0].unexcused_hours),
            (40, 39, 1),
        )
        self.assertEqual([m.mark for m in parsed[0].marks], ["1", "-"])
        out = printed(printy.print_report, parsed)
        header, row = [
            [cell.strip() for cell in line.split("│")[1:-1]]
            for line in out.splitlines()
            if "│" in line
        ][:2]
        values = dict(zip(header, row))
        self.assertEqual(
            (values["absence"], values["omluveno"], values["neomluveno"]), ("40", "39", "1")
        )
        self.assertIn("Neomluvené:  1", out)
        self.assertNotIn("Nezapočítané", out)

    def test_empty(self):
        self.assertIn("žádné vysvědčení", printed(printy.print_report, report.report_parser({})))


class MessagesTest(unittest.TestCase):
    DATA = {
        "messages": [
            {
                "id": "M1",
                "sentDate": "2026-12-07T14:32:10.35",
                "read": False,
                "sender": {"name": "Mgr. Učitelka"},
                "involve": "Novák Petr",
                "title": "dú",
                "text": "<p>Dobrý den,</p>\n\n\n<p>&nbsp;</p><p>Slabikář str. 4</p>",
                "attachments": [{"name": "x.pdf", "nameUser": "Plán.pdf"}],
            },
            {
                "id": "M2",
                "sentDate": "2026-12-01T08:00:00",  # bez zlomků sekundy
                "read": True,
                "sender": {"name": "Vedení"},
                "title": None,
                "text": None,
                "attachments": [],
            },
        ]
    }

    def test_parse(self):
        parsed = messages.message_parser(self.DATA)
        self.assertEqual(parsed[0].send_date, "7. 12. 2026")
        self.assertEqual(parsed[1].send_date, "1. 12. 2026")
        self.assertEqual(parsed[0].attachments, ["Plán.pdf"])
        self.assertEqual(parsed[0].plain_text, "Dobrý den,\n\nSlabikář str. 4")
        self.assertEqual(parsed[1].plain_text, "")

    def test_instances_do_not_share_state(self):
        first, second = messages.message_parser(self.DATA)
        self.assertNotEqual(first.title, second.title)

    def test_index_is_one_based_and_validated(self):
        parsed = messages.message_parser(self.DATA)
        self.assertIn("Mgr. Učitelka", printed(printy.print_one_message, parsed, 1))
        self.assertIn("Vedení", printed(printy.print_one_message, parsed, 2))
        for bad in (0, 3, -1):
            with self.assertRaises(ValueError):
                printy.print_one_message(parsed, bad)

    def test_list_and_unread_filter(self):
        out = printed(printy.print_messages, messages.message_parser(self.DATA))
        self.assertIn("nepřečtené (1 z 2)", out)
        with mock.patch.object(api, "get", return_value={}) as get:
            messages.get_messages_download(7, True, datetime.datetime(2026, 12, 7, 12))
        params = get.call_args.args[1]
        self.assertEqual(params["MessageReadStatus"], "notRead")
        self.assertEqual(params["DateFrom"], "2026-11-30T12:00:00.000")


class HomeworkTest(unittest.TestCase):
    def test_parse_and_print(self):
        data = {
            "homeworks": [
                {
                    "id": "H1",
                    "dateStart": "2026-10-12T00:00:00",
                    "dateEnd": "2026-10-14T00:00:00",
                    "name": "Pracovní sešit str. 19",
                    "content": "<p>cv. 1 &amp; 2</p>",
                    "subject": {"abbrev": "AJ", "name": "Anglický jazyk"},
                    "teacher": {"displayName": "Mgr. La"},
                    "stateHomeWork": "done",
                    "attachments": [],
                }
            ]
        }
        with mock.patch.object(api, "get", return_value=data) as get:
            parsed = homework.homework_parser(homework.get_homework_download("C1", "Y1"))
        self.assertEqual(get.call_args.args[0], "students/C1/homeworks")
        self.assertEqual(get.call_args.args[1]["Filter"], "all")
        self.assertEqual(parsed[0].content, "cv. 1 & 2")
        out = printed(printy.print_homework, parsed)
        self.assertIn("hotovo", out)
        self.assertIn("14. 10.", out)

    def test_empty_points_to_messages(self):
        self.assertIn("-z", printed(printy.print_homework, homework.homework_parser({})))


class FakeResponse:
    def __init__(self, status, payload=None, text=""):
        self.status_code = status
        self._payload = payload
        self.text = text or json.dumps(payload or {})
        self.ok = 200 <= status < 300
        self.reason = "reason"

    def json(self):
        if self._payload is None:
            raise ValueError("no json")
        return self._payload


class ApiTest(unittest.TestCase):
    def test_expired_token_is_renewed_and_request_repeated_with_new_token(self):
        responses = [FakeResponse(401), FakeResponse(200, {"ok": True})]
        with mock.patch.object(token_handler, "get_token_from_file", return_value="old"), \
             mock.patch.object(token_handler, "renew_token", return_value="new") as renew, \
             mock.patch.object(api.requests, "get", side_effect=responses) as get:
            self.assertEqual(api.get("user", {"a": 1, "b": None}), {"ok": True})
        renew.assert_called_once()
        headers = [call.kwargs["headers"]["Authorization"] for call in get.call_args_list]
        self.assertEqual(headers, ["Bearer old", "Bearer new"])
        self.assertEqual(get.call_args.kwargs["params"], {"a": 1})

    def test_forbidden_reports_server_message(self):
        response = FakeResponse(403, {"userMessage": "Nemáte oprávnění k zobrazení absencí."})
        with mock.patch.object(token_handler, "get_token_from_file", return_value="t"), \
             mock.patch.object(api.requests, "get", return_value=response):
            with self.assertRaisesRegex(api.ApiError, "Nemáte oprávnění"):
                api.get("absences/inPeriod")

    def test_still_unauthorized_after_renewal(self):
        with mock.patch.object(token_handler, "get_token_from_file", return_value="t"), \
             mock.patch.object(token_handler, "renew_token", return_value="n"), \
             mock.patch.object(api.requests, "get", return_value=FakeResponse(401)):
            with self.assertRaises(api.ApiError):
                api.get("user")

    def test_parse_date_variants(self):
        self.assertEqual(api.parse_date("2026-12-07T14:32:10.35").microsecond, 350000)
        self.assertEqual(api.parse_date("2026-12-07T14:32:10").hour, 14)
        self.assertEqual(api.parse_date("2026-12-07T14:32:10.1234567").second, 10)
        self.assertIsNone(api.parse_date(None))
        self.assertIsNone(api.parse_date("nesmysl"))


class TokenTest(unittest.TestCase):
    def setUp(self):
        import tempfile

        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        base = Path(self.dir.name)
        for name, path in (("TOKEN_FILE", base / "token"), ("CREDENTIALS_FILE", base / "credentials")):
            patcher = mock.patch.object(token_handler, name, path)
            patcher.start()
            self.addCleanup(patcher.stop)
        env = mock.patch.dict("os.environ", {}, clear=False)
        env.start()
        self.addCleanup(env.stop)
        import os

        os.environ.pop("SKOLAONLINE_USERNAME", None)
        os.environ.pop("SKOLAONLINE_PASSWORD", None)

    def test_missing_credentials_is_a_clear_error(self):
        with self.assertRaisesRegex(token_handler.AuthError, "credentials"):
            token_handler.token_login()

    def test_password_login_stores_tokens_privately(self):
        token_handler.CREDENTIALS_FILE.write_text("jmeno\nhes lo \n", encoding="utf-8")
        ok = FakeResponse(200, {"access_token": "A", "refresh_token": "R"})
        with mock.patch.object(token_handler.requests, "post", return_value=ok) as post:
            self.assertEqual(token_handler.token_login(), "A")
        sent = post.call_args.kwargs["data"]
        self.assertEqual((sent["username"], sent["password"]), ("jmeno", "hes lo "))
        self.assertEqual(token_handler.read_refresh_token(), "R")
        if sys.platform != "win32":
            self.assertEqual(token_handler.TOKEN_FILE.stat().st_mode & 0o777, 0o600)

    def test_refresh_first_then_password(self):
        # Údaje vznikly dřív než tokeny – jinak by se refresh přeskočil.
        token_handler.CREDENTIALS_FILE.write_text("u\np\n", encoding="utf-8")
        token_handler.write_token("old", "R1")
        past = token_handler.TOKEN_FILE.stat().st_mtime - 100
        os.utime(token_handler.CREDENTIALS_FILE, (past, past))
        responses = [FakeResponse(400, {"error": "invalid_grant"}), FakeResponse(200, {"access_token": "A2", "refresh_token": "R2"})]
        with mock.patch.object(token_handler.requests, "post", side_effect=responses) as post:
            self.assertEqual(token_handler.renew_token(), "A2")
        grants = [call.kwargs["data"]["grant_type"] for call in post.call_args_list]
        self.assertEqual(grants, ["refresh_token", "password"])

    def test_refresh_keeps_old_refresh_token_when_none_returned(self):
        token_handler.write_token("old", "R1")
        with mock.patch.object(token_handler.requests, "post", return_value=FakeResponse(200, {"access_token": "A2"})):
            self.assertEqual(token_handler.refresh_login(), "A2")
        self.assertEqual(token_handler.read_refresh_token(), "R1")

    def test_existing_world_readable_token_is_tightened(self):
        if sys.platform == "win32":
            self.skipTest("unixová práva")
        token_handler.TOKEN_FILE.write_text("starý dlouhý obsah\nR0", encoding="utf-8")
        token_handler.TOKEN_FILE.chmod(0o644)
        token_handler.write_token("A", "R")
        self.assertEqual(token_handler.TOKEN_FILE.stat().st_mode & 0o777, 0o600)
        self.assertEqual(token_handler.TOKEN_FILE.read_text(encoding="utf-8"), "A\nR")

    def test_newer_credentials_discard_tokens_of_the_old_account(self):
        import os

        token_handler.write_token("old", "R1")
        token_handler.CREDENTIALS_FILE.write_text("jiny\np\n", encoding="utf-8")
        now = token_handler.TOKEN_FILE.stat().st_mtime
        os.utime(token_handler.TOKEN_FILE, (now - 100, now - 100))
        os.utime(token_handler.CREDENTIALS_FILE, (now - 50, now - 50))
        self.assertTrue(token_handler.credentials_changed())
        ok = FakeResponse(200, {"access_token": "A2", "refresh_token": "R2"})
        with mock.patch.object(token_handler.requests, "post", return_value=ok) as post:
            self.assertEqual(token_handler.get_token_from_file(), "A2")
        self.assertEqual(post.call_args.kwargs["data"]["grant_type"], "password")
        self.assertFalse(token_handler.credentials_changed())

    def test_login_response_without_token_is_an_auth_error(self):
        token_handler.CREDENTIALS_FILE.write_text("u\np\n", encoding="utf-8")
        with mock.patch.object(token_handler.requests, "post", return_value=FakeResponse(200, {"foo": 1})):
            with self.assertRaises(token_handler.AuthError):
                token_handler.token_login()

    def test_wrong_password(self):
        token_handler.CREDENTIALS_FILE.write_text("u\np\n", encoding="utf-8")
        bad = FakeResponse(400, {"error_description": "The username/password couple is invalid."})
        with mock.patch.object(token_handler.requests, "post", return_value=bad):
            with self.assertRaisesRegex(token_handler.AuthError, "jméno a heslo"):
                token_handler.token_login()


class MainTest(unittest.TestCase):
    def run_main(self, argv, responses):
        def fake_get(path, params=None):
            for prefix, payload in responses.items():
                if path.startswith(prefix):
                    if isinstance(payload, Exception):
                        raise payload
                    return payload
            raise AssertionError(f"neočekávaný dotaz {path}")

        out, err = io.StringIO(), io.StringIO()
        with mock.patch.object(api, "get", side_effect=fake_get) as get, \
             contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = main.main(argv)
        return code, out.getvalue(), err.getvalue(), get

    def test_parent_gets_every_child(self):
        code, out, _, get = self.run_main(["-t"], {"user": PARENT, "timeTable": week({})})
        self.assertEqual(code, 0)
        ids = [c.args[1]["StudentId"] for c in get.call_args_list if c.args[0] == "timeTable"]
        self.assertEqual(ids, ["C1", "C2"])
        self.assertIn("Žofie Nováková (III.B)", out)
        self.assertIn("Petr Novák (I.A)", out)

    def test_child_option_limits_to_one(self):
        _, _, _, get = self.run_main(["-m", "-c", "petr"], {"user": PARENT, "students/": {"subjects": []}})
        self.assertEqual([c.args[0] for c in get.call_args_list][1:], ["students/C2/marks/bySubject"])

    def test_one_failing_section_does_not_stop_the_rest(self):
        code, out, err, _ = self.run_main(
            ["-a", "-r", "-c", "1"],
            {"user": PARENT, "absences/": api.ApiError("403: Nemáte oprávnění"), "students/": {}},
        )
        self.assertEqual(code, 1)
        self.assertIn("Nemáte oprávnění", err)
        self.assertIn("žádné vysvědčení", out)

    def test_message_zero_is_an_error_not_silence(self):
        code, _, err, _ = self.run_main(["-k", "0"], {"user": PARENT, "messages/": MessagesTest.DATA})
        self.assertEqual(code, 1)
        self.assertIn("č. 0", err)

    def test_list_and_detail_share_one_download(self):
        code, out, _, get = self.run_main(["-z", "-k", "2"], {"user": PARENT, "messages/": MessagesTest.DATA})
        self.assertEqual(code, 0)
        self.assertEqual([c.args[0] for c in get.call_args_list].count("messages/received"), 1)
        self.assertIn("Od:      Vedení", out)

    def test_messages_work_on_account_without_students(self):
        teacher = {"personID": "T1", "fullName": "U", "userType": "employee"}
        code, out, _, _ = self.run_main(["-z"], {"user": teacher, "messages/": MessagesTest.DATA})
        self.assertEqual(code, 0)
        self.assertIn("Mgr. Učitelka", out)
        code, _, err, _ = self.run_main(["-t"], {"user": teacher})
        self.assertEqual(code, 1)
        self.assertIn("nemá žádného žáka", err)

    def test_no_arguments_prints_help_without_network(self):
        code, out, _, get = self.run_main([], {})
        self.assertEqual(code, 0)
        self.assertIn("--timetable", out)
        get.assert_not_called()

    def test_auth_error_has_no_traceback(self):
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.object(api, "get", side_effect=token_handler.AuthError("špatné heslo")), \
             contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            self.assertEqual(main.main(["-t"]), 1)
        self.assertEqual(err.getvalue().strip(), "špatné heslo")


if __name__ == "__main__":
    unittest.main()
