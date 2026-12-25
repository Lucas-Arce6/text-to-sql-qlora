"""Lo que ve la página de una consulta: las primeras filas y el total, o por qué no se pudo.

Todo sale listo para viajar como JSON, que sabe menos tipos que una base de datos: lo que no sabe
escribir (un infinito, bytes, un entero enorme) va como texto.
"""

import math

from text2sql.sandbox import QueryError, build_database, run_query

_EXACT = 2**53 - 1  # el entero más grande que JavaScript guarda sin redondear
_LONGEST = 200  # un texto más largo que esto se corta: es una celda, no una página


def _cell(value):
    """Un valor de la base, como algo que JSON sabe escribir."""
    if isinstance(value, bytes):
        value = value.hex()
    elif (isinstance(value, float) and not math.isfinite(value)) or (
        isinstance(value, int) and abs(value) > _EXACT
    ):
        value = str(value)
    if isinstance(value, str) and len(value) > _LONGEST:
        return value[:_LONGEST] + "…"
    return value


def shown(database: str, sql: str | None, most: int) -> dict:
    """Corre la consulta con el guardián de siempre y cuenta qué pasó."""
    if sql is None:
        return {"error": {"reason": "no_query", "message": ""}}
    con = build_database(database)
    try:
        table = run_query(con, sql)
    except QueryError as error:
        return {"error": {"reason": error.reason, "message": str(error)}}
    finally:
        con.close()
    return {
        "columns": list(table.columns),
        "rows": [[_cell(value) for value in row] for row in table.rows[:most]],
        "total": len(table.rows),
    }


def tables(database: str, most: int) -> list[dict]:
    """Las tablas de una base, cada una con sus primeras filas: lo que tiene enfrente el modelo."""
    con = build_database(database)
    try:
        names = run_query(con, "SELECT name FROM sqlite_master WHERE type = 'table'").rows
    finally:
        con.close()
    return [
        {"name": name} | shown(database, f'SELECT * FROM "{name.replace('"', '""')}"', most)
        for (name,) in names
    ]
