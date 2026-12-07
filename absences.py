"""Absence za aktuální pololetí."""

import datetime
from dataclasses import dataclass
from typing import Optional

import api


def semester_start(today=None):
    """První den probíhajícího pololetí.

    1. pololetí běží od 1. 9. do konce ledna (leden tedy patří k září
    předchozího kalendářního roku), 2. pololetí od 1. 2.
    """
    today = today or datetime.date.today()
    if today.month >= 9:
        return datetime.date(today.year, 9, 1)
    if today.month == 1:
        return datetime.date(today.year - 1, 9, 1)
    return datetime.date(today.year, 2, 1)


def _params(student_id, today=None):
    today = today or datetime.date.today()
    return {
        "DateFrom": api.api_date(semester_start(today)),
        # Do konce dnešního dne, ať nevypadnou dnešní hodiny.
        "DateTo": api.api_date(
            datetime.datetime.combine(today, datetime.time(23, 59, 59))
        ),
        # Rodič musí říct, o které dítě jde; žákovi parametr nevadí.
        "studentId": student_id,
    }


def get_absences_download(student_id, today=None):
    return api.get("absences/inPeriod", _params(student_id, today))


def get_absences_in_subjects_download(student_id, today=None):
    return api.get("absences/inSubject", _params(student_id, today))


@dataclass
class DayOfAbsences:
    date: str
    excused: int
    unexcused: int
    notcounted: int
    unevaluated: int
    unevaluated_with_apology: int


@dataclass
class Absences:
    absences: int
    hours: int
    excused: int
    unexcused: int
    notcounted: int
    unevaluated: int
    unevaluated_with_apology: int


@dataclass
class AbsencesInSubject:
    subject_name: str
    absences: int
    percentage: float
    number_of_hours: int
    excused: int
    unexcused: int
    notcounted: int
    # None = škola pro předmět žádný limit absence nenastavila
    allowed_absences: Optional[int]
    allowed_percentage: Optional[float]


def absences_parser(in_period, in_subject):
    """Vrací (dny, předměty, souhrn) z odpovědí inPeriod a inSubject."""
    absences = {}
    for day in in_period.get("absences") or []:
        absences[day["date"]] = DayOfAbsences(
            day["date"],
            day.get("numberOfExcused", 0),
            day.get("numberOfUnexcused", 0),
            day.get("numberOfNotCounted", 0),
            day.get("numberOfUnevaluated", 0),
            day.get("numberOfUnevaluatedWithApology", 0),
        )

    absences_in_subject = {}
    for subject_info in in_subject.get("subjects") or []:
        subject = subject_info.get("subject") or {}
        name = subject.get("name") or "?"
        # Klíčem je ID – dva předměty se stejným názvem se nesmí přepsat.
        key = subject.get("id") or f"{name}#{len(absences_in_subject)}"
        absences_in_subject[key] = AbsencesInSubject(
            subject_name=name,
            absences=subject_info.get("absenceAll", 0),
            percentage=subject_info.get("absenceAllPercentage", 0.0),
            number_of_hours=subject_info.get("numberOfHours", 0),
            excused=subject_info.get("numberOfExcused", 0),
            unexcused=subject_info.get("numberOfUnexcused", 0),
            notcounted=subject_info.get("numberOfNotCounted", 0),
            allowed_absences=subject_info.get("allowedAbsence"),
            allowed_percentage=subject_info.get("allowedAbsencePercentage"),
        )

    summary = Absences(
        absences=in_subject.get("summaryAbsenceAll", 0),
        hours=in_subject.get("summaryNumberOfHours", 0),
        excused=in_subject.get("summaryNumberOfExcused", 0),
        unexcused=in_subject.get("summaryNumberOfUnexcused", 0),
        notcounted=in_subject.get("summaryNumberOfNotCounted", 0),
        unevaluated=in_subject.get("summaryNumberOfUnevaluated", 0),
        unevaluated_with_apology=in_subject.get(
            "summaryNumberOfUnevaluatedWithApology", 0
        ),
    )
    return absences, absences_in_subject, summary
