"""Los exámenes: leerlos siempre igual, acá, en Colab y en los tests.

Los dos quedaron cerrados antes de que un modelo los contestara (ver `exams/README.md`). El de la
tienda guarda solo preguntas y consultas: la base es una sola y se arma con su semilla.
"""

import hashlib
from pathlib import Path

from text2sql.data import Example, load_jsonl, read_lines
from text2sql.shop import shop_script

EXAMS = Path(__file__).resolve().parent.parent / "exams"
RESERVED = 200  # los primeros lugares del sorteo común, que las difíciles no pueden repetir
PARTS = ("common", "hard", "shop")  # las tres partes en las que se muestra la nota


def draw(pool: list[Example], part: str) -> list[Example]:
    """El sorteo del examen oficial: en qué orden se revisan las preguntas de cada parte.

    El orden sale del número de cada pregunta y no de cuántas haya: si mañana el filtro saca una,
    las demás siguen en el mismo orden. Las difíciles saltean las primeras `RESERVED` del sorteo
    común, para que ninguna pregunta caiga en las dos partes.
    """

    def in_order(candidates: list[Example], salt: str) -> list[Example]:
        return sorted(
            candidates, key=lambda e: hashlib.sha256(f"{salt}/{e.id}".encode()).hexdigest()
        )

    common = in_order(pool, "common")
    if part == "common":
        return common
    taken = {e.id for e in common[:RESERVED]}
    return in_order([e for e in pool if e.hard and e.id not in taken], "hard")


def load_official() -> list[Example]:
    """200 preguntas revisadas: 100 sorteadas entre todas y 100 entre las difíciles."""
    return load_jsonl(EXAMS / "official.jsonl")


def load_shop() -> list[Example]:
    """100 preguntas nuestras sobre la tienda: 50 fáciles y 50 difíciles."""
    database = shop_script()
    return [Example(database=database, **line) for line in read_lines(EXAMS / "shop.jsonl")]


def load_shots() -> list[Example]:
    """Los casos resueltos que se le pueden mostrar al modelo antes de preguntarle."""
    return load_jsonl(EXAMS / "shots.jsonl")


def official_parts() -> dict[str, str]:
    """De qué sorteo salió cada pregunta del oficial: `common` o `hard`."""
    return {line["id"]: line["part"] for line in read_lines(EXAMS / "official.jsonl")}
