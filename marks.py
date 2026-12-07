"""Průběžné hodnocení (známky) po předmětech."""

from dataclasses import dataclass, field

import api


def get_marks_download(student_id, school_year_id=None):
    return api.get(
        f"students/{student_id}/marks/bySubject", {"SchoolYearId": school_year_id}
    )


@dataclass
class Mark:
    mark_date: str
    theme: str
    mark_text: str
    weight: float
    class_average: str = None
    verbal: str = None
    mark_type: str = None

    @property
    def mark_value(self):
        """Známka jako číslo, pokud to číslo je (jinak None – body, N, 1- …)."""
        try:
            return int(self.mark_text)
        except (TypeError, ValueError):
            return None


@dataclass
class MarksInSubject:
    subject_name: str
    marks_avg: str
    marks: list = field(default_factory=list)


def all_marks_parser(data):
    """Převede odpověď ``marks/bySubject``. Chybějící pole nejsou chyba –
    třeba průměr třídy posílají jen některé školy."""
    result = []
    for subject in data.get("subjects") or []:
        info = subject.get("subject") or {}
        in_subject = MarksInSubject(
            info.get("name") or info.get("abbrev") or "?",
            subject.get("averageText") or "",
        )
        for mark in subject.get("marks") or []:
            in_subject.marks.append(
                Mark(
                    mark_date=mark.get("markDate"),
                    theme=mark.get("theme") or "",
                    mark_text=mark.get("markText"),
                    weight=mark.get("weight"),
                    class_average=mark.get("classAverage"),
                    verbal=mark.get("verbalEvaluation"),
                    mark_type=mark.get("type"),
                )
            )
        result.append(in_subject)
    return result
