"""Vysvědčení (pololetní hodnocení)."""

from dataclasses import dataclass

import api


def get_report_download(student_id):
    return api.get(f"students/{student_id}/marks/final")


@dataclass
class FinalMark:
    subject_name: str
    mark: str


@dataclass
class Grade:
    marks: list
    grade_name: str
    year: str
    semester: str
    closed: bool
    achievment_text: str
    average: float
    absent_hours: int
    excused_hours: int
    unexcused_hours: int


def report_parser(data):
    grades = []
    for grade in data.get("certificateTerms") or []:
        subject_id_to_name = {
            subject["id"]: subject.get("name") or subject.get("abbrev") or "?"
            for subject in grade.get("subjects") or []
        }
        marks = []
        for mark in grade.get("finalMarks") or []:
            # U slovního hodnocení nebo neklasifikace známka chybí.
            text = (
                mark.get("markText")
                or mark.get("shortcutToDisplay")
                or mark.get("verbalEvaluation")
                or "-"
            )
            marks.append(
                FinalMark(subject_id_to_name.get(mark.get("subjectId"), "?"), text)
            )
        grades.append(
            Grade(
                marks,
                grade.get("gradeName") or "",
                grade.get("schoolYearName") or "",
                grade.get("semesterName") or "",
                grade.get("closed"),
                grade.get("achievementText") or "",
                grade.get("marksAverage"),
                grade.get("absentHours"),
                grade.get("excusedHours"),
                grade.get("notExcusedHours"),
            )
        )
    return grades
