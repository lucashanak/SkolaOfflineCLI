"""Domácí úkoly z modulu Úkoly.

Pozor: řada škol modul nepoužívá a úkoly posílá jen zprávami – prázdný
seznam tedy neznamená, že žák žádné úkoly nemá.
"""

from dataclasses import dataclass, field

from bs4 import BeautifulSoup

import api

STATES = {
    "awaitingElaboration": "čeká na vypracování",
    "waitingForEvaluation": "čeká na hodnocení",
    "fulfilled": "splněno",
    "notFulfilled": "nesplněno",
    "evaluated": "ohodnoceno",
    "afterTheDeadline": "po termínu",
    "canceled": "zrušeno",
    "returned": "vráceno",
    "done": "hotovo",
}


def get_homework_download(student_id, school_year_id=None, only_active=False):
    return api.get(
        f"students/{student_id}/homeworks",
        {
            "SchoolYearId": school_year_id,
            "Filter": "active" if only_active else "all",
        },
    )


@dataclass
class Homework:
    homework_id: str = ""
    assigned: str = None
    due: str = None
    subject: str = ""
    teacher: str = ""
    name: str = ""
    content: str = ""
    state: str = ""
    evaluation: str = ""
    attachments: list = field(default_factory=list)


def homework_parser(data):
    result = []
    for raw in data.get("homeworks") or []:
        subject = raw.get("subject") or {}
        teacher = raw.get("teacher") or {}
        state = raw.get("stateHomeWork") or ""
        content = BeautifulSoup(raw.get("content") or "", "html.parser").get_text(" ")
        result.append(
            Homework(
                homework_id=raw.get("id") or "",
                assigned=raw.get("dateStart"),
                due=raw.get("dateEndStudent") or raw.get("dateEnd"),
                subject=subject.get("abbrev") or subject.get("name") or "",
                teacher=teacher.get("displayName") or teacher.get("lastName") or "",
                name=raw.get("name") or "",
                content=" ".join(content.split()),
                state=STATES.get(state, state),
                evaluation=raw.get("evaluation") or "",
                attachments=[
                    a.get("nameUser") or a.get("name") or "?"
                    for a in raw.get("attachments") or []
                ],
            )
        )
    result.sort(key=lambda hw: hw.due or "", reverse=True)
    return result
