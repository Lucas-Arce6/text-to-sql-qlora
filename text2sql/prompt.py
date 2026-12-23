"""El pedido: qué ve el modelo antes de contestar, y cómo se lee lo que contesta.

Es la hoja del examen. Todos los modelos reciben la misma, escrita en un solo lugar: si el "antes" y
el "después" leyeran hojas distintas, la comparación no valdría nada.
"""

import re
import sqlite3
from collections.abc import Sequence

from text2sql.config import PromptConfig
from text2sql.data import Example
from text2sql.grading import without_quotes
from text2sql.sandbox import build_database

SYSTEM = (
    "You are an expert in SQLite. You answer each question with one SQL query and nothing else."
)
_LONGEST_VALUE = 60  # un texto larguísimo en una celda no aporta nada y ocupa lugar

_FENCE = re.compile(r"```(?:[a-z]*sql[a-z]*)?\s*(.*?)(?:```|\Z)", re.DOTALL | re.IGNORECASE)
# "WITH" también es una palabra común del inglés: solo cuenta si sigue como en una consulta.
_WITH = r'with\s+(?:recursive\s+)?["\w]+\s*(?:\([^)]*\)\s*)?as\s*(?:(?:not\s+)?materialized\s*)?\('
_STARTS = (
    re.compile(rf"^[ \t]*(?:select\b|{_WITH})", re.IGNORECASE | re.MULTILINE),  # en su renglón
    re.compile(rf"\bSELECT\b|(?i:{_WITH}|(?<=:)\s*select\b)"),  # en medio de una frase
)
# Sin recuadro, un renglón en blanco separa la consulta de la explicación, salvo que lo que sigue
# sea más consulta.
_BLANK_LINE = re.compile(
    r"(?<![,(\s])\s*\n[ \t]*\n(?!\s*(?:\)|(?:SELECT|FROM|WHERE|GROUP BY|HAVING|ORDER BY|LIMIT|UNION"
    r"|EXCEPT|INTERSECT|(?:LEFT |INNER |CROSS )?JOIN|AND|OR|ON)\b))"
)


def _literal(value) -> str:
    """Un valor escrito como en SQL, para que el modelo vea cómo está guardado."""
    if value is None:
        return "NULL"
    if not isinstance(value, str):
        return str(value)
    short = value if len(value) <= _LONGEST_VALUE else value[:_LONGEST_VALUE] + "..."
    return "'" + short.replace("'", "''") + "'"


def describe_database(con: sqlite3.Connection, sample_rows: int) -> str:
    """Las tablas de la base con sus primeras filas: así ve cómo se escriben fechas y nombres."""
    tables = con.execute(
        "SELECT name, sql FROM sqlite_master WHERE type IN ('table', 'view') "
        "AND name NOT LIKE 'sqlite_%' ORDER BY rowid"
    ).fetchall()
    parts = []
    for name, create in tables:
        lines = [create.strip() + ";"]
        quoted = name.replace('"', '""')
        rows = con.execute(f'SELECT * FROM "{quoted}" LIMIT ?', (sample_rows,)).fetchall()
        if rows:
            lines.append("-- first rows:")
            lines += [f"-- ({', '.join(map(_literal, row))})" for row in rows]
        parts.append("\n".join(lines))
    return "\n\n".join(parts)


def _ask(database: str, question: str, sample_rows: int) -> dict:
    """La hoja con una pregunta: la base y qué se quiere saber."""
    con = build_database(database)
    try:
        tables = describe_database(con, sample_rows)
    finally:
        con.close()
    return {
        "role": "user",
        "content": f"{tables}\n\nQuestion: {question}\n\n"
        "Write one SQLite query that returns exactly what the question asks for.",
    }


def build_messages(
    database: str, question: str, config: PromptConfig, shots: Sequence[Example] = ()
) -> list[dict]:
    """La conversación completa: las reglas, los casos resueltos (si hay) y la pregunta."""
    if config.shots > len(shots):
        raise ValueError(f"se piden {config.shots} casos resueltos y hay {len(shots)}")
    messages = [{"role": "system", "content": SYSTEM}]
    for shot in shots[: config.shots]:
        messages.append(_ask(shot.database, shot.question, config.sample_rows))
        messages.append({"role": "assistant", "content": shot.sql})
    messages.append(_ask(database, question, config.sample_rows))
    return messages


def _start(text: str) -> int | None:
    """Dónde empieza la primera consulta de lectura."""
    for pattern in _STARTS:
        if found := pattern.search(text):
            return found.start()
    return None


def extract_sql(text: str) -> str | None:
    """La consulta que hay en una respuesta, venga sola o adornada. None si no hay ninguna.

    Se lee con buena voluntad a propósito: lo que se mide es si sabe SQL, no si sabe callarse.
    """
    if "<think>" in text and "</think>" not in text:
        return None  # se quedó sin lugar mientras pensaba: nunca llegó a contestar
    text = text.rsplit("</think>", 1)[-1]
    boxes = [box for box in _FENCE.findall(text) if box.strip()]
    if box := next((box for box in boxes if _start(box) is not None), None):
        query = box
    elif (start := _start(text)) is not None:
        query = _BLANK_LINE.split(text[start:].lstrip(), maxsplit=1)[0]
    elif boxes:
        query = boxes[0]  # no lee nada (un DROP, por ejemplo): que lo rechace el guardián
    else:
        return None
    end = without_quotes(query).find(";")
    return (query if end < 0 else query[:end]).strip() or None
