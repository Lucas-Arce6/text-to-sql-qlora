"""El examen ya corregido, listo para la página.

Es la caja de los exámenes viejos: cada hoja con su birome, guardada una vez. La página la abre sin
el modelo atrás, así que se puede mirar en una compu sin placa. Todo sale de las planillas que los
modelos llenaron y del mismo corrector que pone las notas: acá no se escribe ningún número a mano.
"""

import json
from dataclasses import dataclass
from pathlib import Path

from text2sql.data import Example
from text2sql.exams import load_official, load_shop, official_parts
from text2sql.prompt import extract_sql
from text2sql.report import Grades, Sheet, grade_sheet, load_sheet, paired_margin, score
from text2sql.shown import shown, tables

STAGES = ("before", "shots", "after")
# Cómo van en la página (primero la base que se puede probar), y de qué examen es cada parte.
PARTS = {"shop": "shop", "common": "official", "hard": "official"}
SHOWN_ROWS = 8  # de cada resultado, cuántas filas se guardan (el total va siempre)
TABLE_ROWS = 3  # las mismas que ve el modelo en su hoja


@dataclass(frozen=True)
class Entrant:
    """Un modelo que rindió: con qué nombre guardó cada planilla y dónde hizo el curso."""

    name: str
    before: str
    shots: str  # el "antes" con tres casos resueltos en la pregunta
    after: str
    place: str


def _sheets(entrants: list[Entrant], folder: Path, exam: str) -> dict[tuple[str, str], Sheet]:
    """Las planillas que haya de un examen, por modelo y momento. Todas de la misma hoja."""
    found = {}
    papers: dict[bool, tuple[str, str]] = {}
    for entrant in entrants:
        for stage in STAGES:
            name = getattr(entrant, stage)
            path = folder / "answers" / f"{name}-{exam}.json"
            if not path.exists():
                continue
            sheet = load_sheet(path)
            paper = sheet.card.get("paper")
            # Con ejemplos la hoja es otra a propósito: se compara contra las que también los tienen.
            first, expected = papers.setdefault(stage == "shots", (name, paper))
            if paper != expected:
                raise ValueError(f"en {exam}, {name} rindió con otra hoja que {first}")
            found[entrant.name, stage] = sheet
    return found


def _course(entrant: Entrant, folder: Path) -> dict | None:
    """Cuánto duró el curso y con cuántos ejercicios, si ya terminó."""
    path = folder / "training" / f"{entrant.after}.json"
    if not path.exists():
        return None
    history = json.loads(path.read_text(encoding="utf-8"))
    return {
        "notes": entrant.after,
        "examples": history["train"]["examples"],
        "minutes": round(history["course"]["minutes"]),
        "place": entrant.place,
    }


def _margin(before: Grades | None, after: Grades | None, parts: tuple[str, ...]):
    """Cuánto mejoró y entre qué valores podría estar la mejora de verdad (None: falta una nota)."""
    if before is None or after is None:
        return None
    marks = [[v.right for part in parts for v in grades[part]] for grades in (before, after)]
    return list(paired_margin(*marks))


def _answer(database: str, text: str, verdict) -> dict:
    sql = extract_sql(text)
    grade = {"sql": sql, "kind": verdict.kind, "strict": verdict.strict}
    return grade | shown(database, sql, SHOWN_ROWS)


def exam_page(entrants: list[Entrant], folder: Path) -> dict:
    """Todo lo que la página muestra del examen. Lo que un modelo todavía no rindió va como None."""
    exams: dict[str, list[Example]] = {"official": load_official(), "shop": load_shop()}
    parts = official_parts() | {e.id: "shop" for e in exams["shop"]}
    grades: dict[tuple[str, str, str], Grades] = {}
    answers: dict[tuple[str, str, str], dict] = {}
    for exam_name, exam in exams.items():
        for (model, stage), sheet in _sheets(entrants, folder, exam_name).items():
            graded = grades[model, stage, exam_name] = grade_sheet(sheet, exam, parts)
            turn = {part: iter(verdicts) for part, verdicts in graded.items()}
            for e in exam:
                verdict = next(turn[parts[e.id]])
                answers[model, stage, e.id] = _answer(e.database, sheet.answers[e.id], verdict)

    def scores(model: str, stage: str) -> dict:
        """La nota de cada parte: responde la pregunta, y estricta."""
        done = {part: grades.get((model, stage, exam)) for part, exam in PARTS.items()}
        return {
            part: [round(mark) for mark in score(graded[part])] if graded else None
            for part, graded in done.items()
        }

    def margins(model: str, rival: str) -> dict:
        """Cuánto le saca el curso a `rival`: al modelo como viene, o con ejemplos a la vista."""
        return {
            exam: _margin(
                *(grades.get((model, stage, exam)) for stage in (rival, "after")),
                parts=tuple(part for part, home in PARTS.items() if home == exam),
            )
            for exam in exams
        }

    def question(e: Example) -> dict:
        page = {
            "id": e.id,
            "question": e.question,
            "key": {"sql": e.sql} | shown(e.database, e.sql, SHOWN_ROWS),
            "answers": [
                {stage: answers.get((entrant.name, stage, e.id)) for stage in ("before", "after")}
                for entrant in entrants
            ],
        }
        return page if parts[e.id] == "shop" else page | {"tables": tables(e.database, TABLE_ROWS)}

    everyone = [e for exam in exams.values() for e in exam]
    return {
        "models": [
            {
                "name": entrant.name,
                "course": _course(entrant, folder),
                "scores": {stage: scores(entrant.name, stage) for stage in STAGES},
                "margins": {rival: margins(entrant.name, rival) for rival in ("before", "shots")},
            }
            for entrant in entrants
        ],
        "parts": [
            {"key": part, "questions": [question(e) for e in everyone if parts[e.id] == part]}
            for part in PARTS
        ],
        "tables": tables(exams["shop"][0].database, TABLE_ROWS),
    }
