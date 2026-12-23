"""El corrector: corre la consulta del modelo y la de referencia, y compara lo que devuelven.

Hay mil maneras de escribir bien la misma consulta, así que comparar textos sería injusto. Es como
corregir una cuenta mirando el resultado y no la letra. Da dos notas:

- **responde la pregunta** (`right`, la principal): están todas las columnas correctas, aunque
  vengan en otro orden o sobre alguna;
- **estricta** (`strict`): las mismas columnas y en el mismo orden que la referencia.

La diferencia entre las dos muestra cuánto de una mejora es aprender el oficio y cuánto es copiar
el estilo de los ejemplos.
"""

import itertools
import re
import sqlite3
from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass
from itertools import islice

from text2sql.sandbox import QueryError, Table, build_database, run_query

# Textos entre comillas y comentarios: se borran antes de buscar palabras clave.
_QUOTED_OR_COMMENT = re.compile(r"'(?:[^']|'')*'|\"(?:[^\"]|\"\")*\"|--[^\n]*|/\*.*?\*/", re.DOTALL)
_MAX_PAIRINGS = 5_000  # con muchas columnas iguales hay demasiadas parejas posibles: se corta acá


@dataclass(frozen=True)
class Verdict:
    """La nota de una respuesta. `kind`: right, wrong_result, does_not_run o no_query."""

    kind: str
    strict: bool = False
    detail: str = ""

    @property
    def right(self) -> bool:
        return self.kind == "right"


def without_quotes(sql: str) -> str:
    """La consulta con los textos entre comillas y los comentarios tapados con espacios.

    Cada letra queda en su lugar: las posiciones sirven para la consulta original.
    """
    return _QUOTED_OR_COMMENT.sub(lambda match: " " * len(match.group()), sql)


def _outside(sql: str) -> str:
    """Como `without_quotes`, pero tapando también lo que está entre paréntesis."""
    depth, outside = 0, []
    for char in without_quotes(sql):
        depth += (char == "(") - (char == ")")
        outside.append(char if depth == 0 else " ")
    return "".join(outside)


def is_ordered(sql: str) -> bool:
    """¿La consulta ordena su resultado final? (un ORDER BY entre paréntesis no cuenta)"""
    return re.search(r"\border\s+by\b", _outside(sql), re.IGNORECASE) is not None


def _with_tiebreak(sql: str) -> str:
    """La misma consulta, pero los empates del ORDER BY final los decide la función `tiebreak()`."""
    outside = _outside(sql)
    order = list(re.finditer(r"\border\s+by\b", outside, re.IGNORECASE))[-1]
    rest = re.compile(r"\blimit\b|;|$", re.IGNORECASE).search(outside, order.end())
    return f"{sql[: rest.start()].rstrip()}, tiebreak() {sql[rest.start() :]}"


def _plain(value):
    """1, 1.0 y 0.9999999999999 son el mismo número; los textos quedan como están."""
    if isinstance(value, float):
        value = float(f"{value:.9g}")
        return int(value) if value.is_integer() else value
    return value


def _pairings(options: list[list[int]], used: tuple[int, ...] = ()) -> Iterator[tuple[int, ...]]:
    """Las maneras de darle a cada columna de la referencia una columna distinta de la respuesta."""
    if len(used) == len(options):
        yield used
        return
    for column in options[len(used)]:
        if column not in used:
            yield from _pairings(options, (*used, column))


def same_result(expected: Table, got: Table, ordered: bool, strict: bool) -> bool:
    """¿Las dos tablas dicen lo mismo? `ordered`: el orden de las filas también cuenta."""
    want = [tuple(map(_plain, row)) for row in expected.rows]
    have = [tuple(map(_plain, row)) for row in got.rows]
    if len(want) != len(have):
        return False
    pack = list if ordered else Counter  # Counter: las filas sin orden, pero contando repetidas
    if strict:
        return len(expected.columns) == len(got.columns) and pack(want) == pack(have)

    # Para cada columna correcta, qué columnas de la respuesta tienen los mismos valores...
    have_columns = [pack(row[i] for row in have) for i in range(len(got.columns))]
    options = []
    for i in range(len(expected.columns)):
        column = pack(row[i] for row in want)
        options.append([j for j, other in enumerate(have_columns) if other == column])
    if not all(options):
        return False  # falta alguna columna: no hay nada que emparejar
    # ...y alguna manera de emparejarlas tiene que hacer coincidir las filas enteras.
    target = pack(want)
    return any(
        pack(tuple(row[j] for j in pairing) for row in have) == target
        for pairing in islice(_pairings(options), _MAX_PAIRINGS)
    )


def _reverse_rows(con: sqlite3.Connection) -> None:
    """Rehace cada tabla con las mismas filas, de la última a la primera."""
    con.execute("PRAGMA legacy_alter_table = ON")  # que renombrar no se queje de las vistas
    names = con.execute(
        "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'"
    ).fetchall()
    for (name,) in names:
        quoted = '"' + name.replace('"', '""') + '"'
        con.execute(f"CREATE TABLE _reversed AS SELECT * FROM {quoted} ORDER BY rowid DESC")
        con.execute(f"DROP TABLE {quoted}")
        con.execute(f"ALTER TABLE _reversed RENAME TO {quoted}")


def is_stable(database: str, sql: str) -> bool:
    """¿La consulta tiene una sola respuesta, o hay un empate escondido?

    "El más vendido", y son dos: la respuesta depende de la suerte y la pregunta no sirve para un
    examen. Se prueba de dos maneras: dando vuelta las filas de la base y, si la consulta ordena,
    decidiendo los empates primero para un lado y después para el otro.
    """
    ordered = is_ordered(sql)
    con = build_database(database)
    try:
        results = [run_query(con, sql)]
        if ordered:
            for step in (1, -1):
                counter = itertools.count(0, step)
                con.create_function("tiebreak", 0, lambda counter=counter: next(counter))
                try:
                    results.append(run_query(con, _with_tiebreak(sql)))
                except QueryError:
                    break  # algunas (UNION) no dejan sumar un desempate: queda la otra prueba
        _reverse_rows(con)
        results.append(run_query(con, sql))
    finally:
        con.close()
    return all(same_result(results[0], other, ordered, strict=True) for other in results[1:])


def grade(database: str, expected_sql: str, answer_sql: str | None) -> Verdict:
    """Corrige una respuesta corriendo las dos consultas sobre la misma base recién armada."""
    con = build_database(database)
    try:
        try:
            expected = run_query(con, expected_sql)
        except QueryError as error:
            raise ValueError(f"la consulta de referencia no corre: {error}") from error
        if answer_sql is None:
            return Verdict("no_query", detail="no devolvió ninguna consulta")
        try:
            got = run_query(con, answer_sql)
        except QueryError as error:
            return Verdict("does_not_run", detail=str(error))
    finally:
        con.close()
    ordered = is_ordered(expected_sql)
    if same_result(expected, got, ordered=ordered, strict=False):
        return Verdict("right", strict=same_result(expected, got, ordered=ordered, strict=True))
    return Verdict("wrong_result", detail="corre, pero el resultado es otro")
