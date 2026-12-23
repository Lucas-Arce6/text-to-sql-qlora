"""La planilla de respuestas y la nota.

Rendir y corregir van separados, como en la escuela: el modelo llena una planilla (acá o en Colab)
y después se corrige sin él. Así todos pasan por el mismo corrector, y se puede volver a corregir
sin volver a preguntar.
"""

import json
from collections import Counter, defaultdict
from collections.abc import Sequence
from dataclasses import asdict, dataclass, field
from pathlib import Path

import numpy as np

from text2sql.data import Example
from text2sql.grading import Verdict, grade
from text2sql.prompt import extract_sql

TITLES = {
    "common": "comunes",
    "hard": "difíciles",
    "shop": "tienda",
    "rehearsal": "simulacro",
}
KINDS = {
    "wrong_result": "corre, pero da otra cosa",
    "does_not_run": "no corre",
    "no_query": "no escribió una consulta",
}

Grades = dict[str, list[Verdict]]  # de cada parte, el veredicto de cada pregunta


@dataclass(frozen=True)
class Sheet:
    """La planilla de un modelo en un examen. `card` dice qué modelo era y cómo se le preguntó."""

    name: str
    exam: str
    answers: dict[str, str]
    card: dict = field(default_factory=dict)


def save_sheet(path: Path, sheet: Sheet) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(asdict(sheet), ensure_ascii=False, indent=1)
    path.write_text(text + "\n", encoding="utf-8", newline="\n")


def load_sheet(path: Path) -> Sheet:
    return Sheet(**json.loads(path.read_text(encoding="utf-8")))


def grade_sheet(sheet: Sheet, exam: Sequence[Example], parts: dict[str, str]) -> Grades:
    """Corrige una planilla entera, en el orden del examen y separada por partes."""
    if sheet.answers.keys() != {e.id for e in exam}:
        raise ValueError(f"la planilla de {sheet.name} no coincide con el examen {sheet.exam}")
    graded = defaultdict(list)
    for e in exam:
        graded[parts[e.id]].append(grade(e.database, e.sql, extract_sql(sheet.answers[e.id])))
    return dict(graded)


def score(verdicts: Sequence[Verdict]) -> tuple[float, float]:
    """Las dos notas sobre 100: responde la pregunta, y estricta."""
    n = len(verdicts)
    return 100 * sum(v.right for v in verdicts) / n, 100 * sum(v.strict for v in verdicts) / n


def mistakes(verdicts: Sequence[Verdict]) -> dict[str, int]:
    """Cuántos errores hay de cada tipo."""
    count = Counter(v.kind for v in verdicts)
    return {kind: count[kind] for kind in KINDS}


def paired_margin(
    before: Sequence[bool], after: Sequence[bool], seed: int = 0, draws: int = 10_000
) -> tuple[float, float, float]:
    """Cuántos puntos mejora `after`, y entre qué valores podría estar la mejora de verdad.

    El examen es un puñado de preguntas sacado de una bolsa enorme: con otro puñado la diferencia
    daría un poco distinta. Para ver cuánto, se arman 10.000 exámenes sorteando de estas mismas
    preguntas (algunas salen repetidas) y se mira dónde caen 95 de cada 100 diferencias. Si el
    rango incluye al 0, la mejora puede ser suerte.
    """
    if len(before) != len(after):
        raise ValueError("solo se comparan notas de las mismas preguntas")
    change = np.asarray(after, dtype=float) - np.asarray(before, dtype=float)
    picks = np.random.default_rng(seed).integers(len(change), size=(draws, len(change)))
    low, high = np.percentile(100 * change[picks].mean(axis=1), [2.5, 97.5])
    return float(100 * change.mean()), float(low), float(high)


def table(grades: dict[str, Grades]) -> str:
    """Una fila por modelo y una columna por parte, lista para pegar en un README."""
    parts = [part for part in TITLES if any(part in graded for graded in grades.values())]
    lines = [
        "| | " + " | ".join(TITLES[part] for part in parts) + " |",
        "|---" * (len(parts) + 1) + "|",
    ]
    for name, graded in grades.items():
        cells = []
        for part in parts:
            if part not in graded:
                cells.append("—")
                continue
            right, strict = score(graded[part])
            cells.append(f"**{right:.0f}** ({strict:.0f})")
        lines.append(f"| {name} | " + " | ".join(cells) + " |")
    return "\n".join(lines)
