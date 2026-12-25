"""El guardián: corre consultas escritas por un modelo sin confiar en ellas.

Lo que escribe el modelo es texto de un desconocido. El guardián es como el mostrador de un
archivo: podés pedir que te lean algo, pero no pasás del otro lado, no te llevás nada y, si tardás
demasiado, te cortan. Una sola consulta, solo de lectura, con tope de tiempo, de filas y de tamaño.
"""

import re
import sqlite3
import time
from dataclasses import dataclass

# Lo único que una consulta puede hacer. Todo lo demás (borrar, crear, abrir otra base, cambiar
# configuraciones) se rechaza antes de empezar a correr.
_ALLOWED = {
    sqlite3.SQLITE_SELECT,
    sqlite3.SQLITE_READ,
    sqlite3.SQLITE_FUNCTION,
    sqlite3.SQLITE_RECURSIVE,
}
_FORBIDDEN_FUNCTIONS = {"load_extension"}
_CHECK_EVERY = 1_000  # cada cuántos pasitos de SQLite se mira el reloj
# Un número separado en miles, 31_191_000. Los textos, los nombres y los comentarios se reconocen
# antes, enteros, para no tocar lo que tengan adentro.
_SPLIT_NUMBER = re.compile(
    r"""'(?:[^']|'')*' | "[^"]*" | `[^`]*` | \[[^\]]*\] | --[^\n]* | /\*.*?\*/
    | (?P<number>\b\d+(?:_\d+)+)""",
    re.DOTALL | re.VERBOSE,
)


@dataclass(frozen=True)
class Limits:
    """Las perillas del guardián."""

    seconds: float = 2.0
    max_rows: int = 5_000
    max_bytes: int = 1_000_000  # el valor más grande que puede armar una consulta
    max_total: int = 10_000_000  # y todos los textos del resultado juntos


@dataclass(frozen=True)
class Table:
    """El resultado de una consulta: los nombres de las columnas y las filas."""

    columns: tuple[str, ...]
    rows: list[tuple]


class QueryError(Exception):
    """La consulta no se pudo correr. `reason`: not_allowed, too_slow, too_big o sqlite."""

    def __init__(self, reason: str, message: str):
        super().__init__(message)
        self.reason = reason


def _too_late(deadline: float):
    """Lo que SQLite pregunta cada tanto mientras trabaja: True = cortá."""
    return lambda: time.monotonic() > deadline


def _only_reading(action, arg1, arg2, *_):
    """El portero: SQLite le pregunta por cada cosa que la consulta quiere hacer."""
    if action not in _ALLOWED:
        return sqlite3.SQLITE_DENY
    if action == sqlite3.SQLITE_FUNCTION and (arg2 or "").lower() in _FORBIDDEN_FUNCTIONS:
        return sqlite3.SQLITE_DENY
    return sqlite3.SQLITE_OK


def plain_numbers(script: str) -> str:
    """El mismo script con los números de corrido: 31_191_000 pasa a 31191000.

    SQLite entiende los separados recién desde la 3.46, y Colab trae una anterior: sin esto, un
    ejercicio del estudio se puede armar en una compu y en la otra no.
    """
    return _SPLIT_NUMBER.sub(
        lambda m: m[0].replace("_", "") if m["number"] else m[0],
        script,
    )


def build_database(script: str, limits: Limits = Limits()) -> sqlite3.Connection:
    """Arma en memoria la base que describe `script` (sus CREATE TABLE e INSERT)."""
    con = sqlite3.connect(":memory:", isolation_level=None)
    con.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, limits.max_bytes)
    con.setlimit(sqlite3.SQLITE_LIMIT_ATTACHED, 0)  # nunca otra base, ni un archivo
    con.set_progress_handler(_too_late(time.monotonic() + limits.seconds), _CHECK_EVERY)
    try:
        con.executescript(plain_numbers(script))
    except sqlite3.Error as error:
        con.close()
        raise QueryError("sqlite", f"la base no se pudo armar: {error}") from error
    con.set_progress_handler(None, 0)
    return con


def run_query(con: sqlite3.Connection, sql: str, limits: Limits = Limits()) -> Table:
    """Corre una consulta de lectura y devuelve su tabla, o avisa por qué no se pudo."""
    deadline = time.monotonic() + limits.seconds
    con.set_authorizer(_only_reading)
    con.set_progress_handler(_too_late(deadline), _CHECK_EVERY)
    try:
        cursor = con.execute(sql)
        if cursor.description is None:
            raise QueryError("sqlite", "no hay ninguna consulta para correr")
        columns = tuple(column[0] for column in cursor.description)
        rows = _collect(cursor, limits)
    except (sqlite3.Error, sqlite3.Warning, OverflowError) as error:
        raise _explain(error) from error
    finally:
        # El guardián se va con la consulta: la conexión queda lista para la próxima.
        con.set_authorizer(None)
        con.set_progress_handler(None, 0)
    return Table(columns, rows)


def _collect(cursor: sqlite3.Cursor, limits: Limits) -> list[tuple]:
    """Junta las filas de a una, para cortar apenas se pasa y no cuando ya llenó la memoria."""
    rows, total = [], 0
    for row in cursor:
        rows.append(row)
        total += sum(len(value) for value in row if isinstance(value, (str, bytes)))
        if len(rows) > limits.max_rows:
            raise QueryError("too_big", f"devuelve más de {limits.max_rows} filas")
        if total > limits.max_total:
            raise QueryError("too_big", "el resultado entero es demasiado grande")
    return rows


def _explain(error: Exception) -> QueryError:
    """Traduce el error de SQLite a uno de nuestros motivos."""
    code = getattr(error, "sqlite_errorcode", None)
    if code == sqlite3.SQLITE_INTERRUPT:
        return QueryError("too_slow", "tardó demasiado y se cortó")
    if code in (sqlite3.SQLITE_TOOBIG, sqlite3.SQLITE_NOMEM):
        return QueryError("too_big", "quiso armar un valor demasiado grande")
    if code == sqlite3.SQLITE_AUTH:
        return QueryError("not_allowed", "solo se permite leer")
    return QueryError("sqlite", str(error))
