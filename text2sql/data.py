"""Los ejemplos: quedarse con los que se pueden corregir y repartirlos en tres pilas.

Es como preparar un curso con un libro de ejercicios usado: primero se sacan los que no tienen
solución o tienen dos, y después se separan los que van a ser examen para que nadie los estudie.
"""

import json
import random
import re
from collections.abc import Iterable
from dataclasses import asdict, dataclass
from pathlib import Path

from text2sql.grading import is_stable, without_quotes
from text2sql.sandbox import QueryError, build_database, run_query

_HARD = re.compile(r"\b(join|group\s+by|over|union|except|intersect)\b", re.IGNORECASE)
# Lo que cambia según el día o la suerte: hoy da una cosa y mañana otra.
_CREATE = re.compile(r"create\s+table\b[^;]*", re.IGNORECASE)
_NOT_FIXED = re.compile(r"\bcurrent_(date|time|timestamp)\b|'now'|\brandom\s*\(", re.IGNORECASE)


@dataclass(frozen=True)
class Example:
    """Un ejercicio: una base chiquita, una pregunta en inglés y la consulta correcta."""

    id: str
    database: str
    question: str
    sql: str
    hard: bool


def is_hard(sql: str) -> bool:
    """¿Cruza tablas, agrupa o mete una consulta adentro de otra?"""
    bare = without_quotes(sql)
    selects = len(re.findall(r"\bselect\b", bare, re.IGNORECASE))
    return selects > 1 or _HARD.search(bare) is not None


def why_unusable(database: str, sql: str) -> str | None:
    """Por qué un ejemplo no sirve para corregir corriendo la consulta (None: sirve)."""
    if not sql.lstrip().lower().startswith(("select", "with")):
        return "not_reading"  # borra o cambia datos: no hay tabla para comparar
    if _NOT_FIXED.search(sql):
        return "not_fixed"
    try:
        con = build_database(database)
    except QueryError:
        return "broken_database"  # escrita para otro programa de bases de datos
    try:
        rows = run_query(con, sql).rows
    except QueryError:
        return "broken_query"
    finally:
        con.close()
    # Resultados que una consulta equivocada también puede dar de casualidad:
    if not rows:
        return "empty"
    if all(value is None for row in rows for value in row):
        return "only_nulls"
    if rows == [(0,)]:
        return "only_zero"
    try:
        return None if is_stable(database, sql) else "tie"
    except QueryError:
        return "broken_database"


def same_text(text: str) -> str:
    """Para comparar sin que importen mayúsculas ni espacios."""
    return " ".join(text.lower().split())


def tables_of(database: str) -> set[str]:
    """Las tablas de una base, sin sus filas: cada CREATE TABLE, para comparar."""
    return {same_text(create) for create in _CREATE.findall(database)}


def split_study(
    examples: Iterable[Example], exam: Iterable[Example], seed: int = 0, rehearsal: int = 500
) -> tuple[list[Example], list[Example]]:
    """Separa el simulacro y deja en el estudio solo lo que no se cruza con ningún examen.

    Del estudio sale también lo que use una tabla del examen o del simulacro, aunque tenga otras
    filas: sería conocer de antes la base que le van a tomar.
    """
    pool, exam = list(examples), list(exam)
    random.Random(seed).shuffle(pool)

    def without(candidates: list[Example], reserved: Iterable[Example]) -> list[Example]:
        reserved = list(reserved)
        questions = {same_text(e.question) for e in reserved}
        databases = {same_text(e.database) for e in reserved}
        return [
            e
            for e in candidates
            if same_text(e.question) not in questions and same_text(e.database) not in databases
        ]

    pool = without(pool, exam)
    practice = pool[:rehearsal]
    known = set().union(*(tables_of(e.database) for e in [*exam, *practice]))
    study = without(pool[rehearsal:], practice)
    return [e for e in study if not known & tables_of(e.database)], practice


def save_jsonl(path: Path, items: Iterable) -> None:
    """Guarda una ficha por línea (dataclass o diccionario), con tildes legibles."""
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        json.dumps(item if isinstance(item, dict) else asdict(item), ensure_ascii=False)
        for item in items
    ]
    path.write_text("".join(line + "\n" for line in lines), encoding="utf-8", newline="\n")


def read_lines(path: Path) -> list[dict]:
    """Las fichas de un archivo, como diccionarios."""
    with path.open(encoding="utf-8") as file:
        return [json.loads(line) for line in file if line.strip()]


def load_jsonl(path: Path) -> list[Example]:
    """Lee una pila de ejemplos guardada con `save_jsonl`."""
    fields = Example.__dataclass_fields__
    return [Example(**{k: v for k, v in line.items() if k in fields}) for line in read_lines(path)]
