"""Preguntale a la tienda de café: el modelo escribe la consulta y se ve la tabla que devuelve.

    python ask.py "Which 3 products sold the most units?"
    python ask.py --set shots=3
    python ask.py            (pregunta tras pregunta, sin volver a cargar el modelo)
    python ask.py --set adapter=checkpoints/p05/curso      (el antes y el después, uno abajo del otro)

Las preguntas van en inglés, que es lo que va a aprender. Enter sin escribir nada para salir.
"""

import argparse
import time
from collections.abc import Sequence
from contextlib import nullcontext

from text2sql.config import ModelConfig, PromptConfig, add_settings, with_settings
from text2sql.exams import load_shots
from text2sql.model import AdapterError, answer, load_model, without_adapter
from text2sql.prompt import build_messages, extract_sql
from text2sql.sandbox import QueryError, Table, build_database, run_query
from text2sql.shop import shop_script


def as_text(table: Table, most: int = 10) -> str:
    """La tabla para leer en la terminal, con las columnas derechas."""
    rows = [table.columns, *table.rows[:most]]
    cells = [["" if value is None else str(value) for value in row] for row in rows]
    widths = [max(map(len, column)) for column in zip(*cells)]
    lines = ["  ".join(c.ljust(w) for c, w in zip(row, widths)).rstrip() for row in cells]
    lines.insert(1, "  ".join("-" * w for w in widths))
    if len(table.rows) > most:
        lines.append(f"... y {len(table.rows) - most} filas más")
    return "\n".join(lines)


def result_of(shop: str, sql: str | None) -> str:
    """Lo que devuelve la consulta, o por qué no se pudo."""
    if sql is None:
        return "No escribió ninguna consulta."
    con = build_database(shop)
    try:
        return as_text(run_query(con, sql))
    except QueryError as error:
        return f"No corre: {error}"
    finally:
        con.close()


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("question", nargs="?", help="en inglés; sin esto, va preguntando")
    add_settings(parser)
    args = parser.parse_args(argv)
    try:
        config, prompt = with_settings(args.set, ModelConfig(), PromptConfig())
    except ValueError as error:
        parser.error(str(error))

    print(f"Cargando {config.name}...", flush=True)
    try:
        model, tokenizer = load_model(config)
    except AdapterError as error:
        raise SystemExit(f"No pude: {error}") from None
    # Un solo modelo en memoria: el "antes" es el mismo, con los post-its apagados.
    rounds = [("", nullcontext)]
    if config.adapter:
        rounds = [("ANTES del curso", lambda: without_adapter(model)), ("DESPUÉS", nullcontext)]
    shop, shots = shop_script(), load_shots()
    while question := args.question or input("\nPregunta (en inglés): ").strip():
        messages = build_messages(shop, question, prompt, shots)
        for title, mode in rounds:
            start = time.perf_counter()
            with mode():
                text = answer(model, tokenizer, [messages], config)[0]
            sql = extract_sql(text)
            print(f"\n{f'--- {title} ---' if title else ''}\n{sql or text}")
            print(f"\n{result_of(shop, sql)}\n\n({time.perf_counter() - start:.1f} s)")
        if args.question:
            break


if __name__ == "__main__":
    main()
