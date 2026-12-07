"""Přihlášený uživatel a žáci, na které se smí dívat."""

import unicodedata
from dataclasses import dataclass

import api


@dataclass
class Student:
    id: str
    name: str
    class_name: str = ""

    @property
    def label(self):
        return f"{self.name} ({self.class_name})" if self.class_name else self.name


def _fold(text):
    """Malá písmena bez diakritiky – pro porovnávání jmen."""
    normalized = unicodedata.normalize("NFKD", text or "")
    return "".join(c for c in normalized if not unicodedata.combining(c)).casefold()


class User:
    def __init__(self):
        self.personid = None
        self.school_year_id = None
        self.user_type = None
        self.full_name = ""
        self.school = ""
        self.modules = []
        self.ostatni = {}
        self.students = []

    def get_data(self):
        """Načte profil z API."""
        self.load(api.get("user"))
        return self

    def load(self, data):
        """Naplní uživatele z odpovědi ``GET /v1/user``."""
        self.ostatni = data
        self.personid = data.get("personID")
        self.school_year_id = data.get("schoolYearId")
        self.user_type = data.get("userType")
        self.full_name = data.get("fullName") or ""
        self.school = data.get("schoolOrganizationName") or ""
        self.modules = data.get("enabledModules") or []

        children = data.get("children") or []
        if children:
            # Rodič: data žáků se čtou přes ID dítěte, ne přes ID rodiče.
            self.students = [
                Student(
                    child["id"],
                    child.get("displayName")
                    or " ".join(
                        part
                        for part in (child.get("firstName"), child.get("lastName"))
                        if part
                    ),
                    child.get("className") or "",
                )
                for child in children
            ]
        elif self.user_type in ("parent", "employee", "system"):
            # Na takovém účtu není žák, jehož rozvrh nebo známky by šly číst;
            # zprávy fungují dál.
            self.students = []
        else:
            klass = data.get("class") or {}
            self.students = [
                Student(
                    self.personid,
                    self.full_name,
                    klass.get("abbrev") or klass.get("name") or "",
                )
            ]
        return self

    @property
    def is_parent(self):
        return self.user_type == "parent"

    def select_students(self, selector=None):
        """Vybere žáky podle ``--child``: pořadí (od 1) nebo část jména.

        Bez výběru vrací všechny. Při nejasném nebo neznámém výběru vyhodí
        ValueError s vysvětlením.
        """
        if not self.students:
            raise ValueError(
                f"Účet „{self.full_name}“ ({self.user_type}) nemá žádného žáka – "
                "rozvrh, známky, absence, úkoly ani vysvědčení pro něj nejsou. "
                "Zprávy (-z) fungují."
            )
        if selector is None or not str(selector).strip():
            return list(self.students)

        selector = str(selector).strip()
        if selector.isdigit():
            index = int(selector)
            if 1 <= index <= len(self.students):
                return [self.students[index - 1]]
            raise ValueError(
                f"Dítě č. {index} neexistuje, na účtu jich je {len(self.students)}."
            )

        needle = _fold(selector)
        matches = [s for s in self.students if needle in _fold(s.name)]
        if len(matches) == 1:
            return matches
        names = ", ".join(s.label for s in self.students)
        if not matches:
            raise ValueError(f"Dítě „{selector}“ na účtu není. K dispozici: {names}")
        raise ValueError(f"„{selector}“ odpovídá víc dětem. K dispozici: {names}")
