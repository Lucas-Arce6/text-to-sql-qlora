"""Baja los ejemplos, se queda con los que sirven y los reparte en tres pilas.

    python proyectos/p05_sql/get_data.py

Escribe `data/p05/study.jsonl` (para el curso), `rehearsal.jsonl` (el simulacro, para elegir y
probar perillas) y `exam_pool.jsonl` (de donde sale el examen oficial). Tarda unos segundos.
"""

import argparse
from collections import Counter
from collections.abc import Iterable
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from pathlib import Path

from text2sql.data import Example, is_hard, save_jsonl, split_study, why_unusable


@dataclass(frozen=True)
class DataConfig:
    """De dónde salen los ejemplos y cómo se reparten."""

    repo: str = "gretelai/synthetic_text_to_sql"  # Apache 2.0
    revision: str = "740ab236e64503fba51be1101df7a1be83bf455d"  # siempre la misma versión
    rehearsal: int = 500
    seed: int = 0
    workers: int = 6


REASONS = {
    None: "sirven",
    "not_reading": "cambian datos en vez de leer",
    "broken_query": "usan funciones de otras bases",
    "broken_database": "la base no se puede armar en SQLite",
    "not_fixed": "dependen de la fecha de hoy o de la suerte",
    "empty": "no devuelven nada",
    "only_nulls": "devuelven todo vacío",
    "only_zero": "devuelven un solo 0",
    "tie": "tienen un empate: hay más de una respuesta correcta",
}


def _reason(row: dict) -> str | None:
    return why_unusable(row["sql_context"], row["sql"])


def usable(rows: list[dict], prefix: str, workers: int) -> tuple[list[Example], Counter]:
    """Los ejemplos que sirven, y la cuenta de por qué salió el resto."""
    if workers > 1:
        with ProcessPoolExecutor(workers) as pool:
            reasons = list(pool.map(_reason, rows, chunksize=500))
    else:
        reasons = [_reason(row) for row in rows]
    examples = [
        Example(
            id=f"{prefix}-{row['id']}",
            database=row["sql_context"].strip(),
            question=row["sql_prompt"].strip(),
            sql=row["sql"].strip(),
            hard=is_hard(row["sql"]),
        )
        for row, reason in zip(rows, reasons, strict=True)
        if reason is None
    ]
    return examples, Counter(reasons)


def download(config: DataConfig, split: str) -> list[dict]:
    """Baja una parte del conjunto (la primera vez) y la lee."""
    from huggingface_hub import hf_hub_download
    from pyarrow import parquet

    path = hf_hub_download(
        config.repo,
        f"synthetic_text_to_sql_{split}.snappy.parquet",
        repo_type="dataset",
        revision=config.revision,
    )
    return parquet.read_table(path, columns=["id", "sql_prompt", "sql_context", "sql"]).to_pylist()


def report(name: str, reasons: Counter, examples: Iterable[Example]) -> None:
    print(f"\n{name}: {sum(reasons.values()):,} ejemplos")
    for reason, count in reasons.most_common():
        print(f"  {count:>7,}  {REASONS[reason]}")
    print(f"  ({sum(e.hard for e in examples):,} de los que sirven son difíciles)")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--folder", type=Path, default=Path("data/p05"))
    args = parser.parse_args()
    config = DataConfig()

    exam_pool, reasons = usable(download(config, "test"), "test", config.workers)
    report("Para el examen", reasons, exam_pool)
    train, reasons = usable(download(config, "train"), "train", config.workers)
    report("Para estudiar", reasons, train)

    study, rehearsal = split_study(train, exam_pool, config.seed, config.rehearsal)
    piles = {"study": study, "rehearsal": rehearsal, "exam_pool": exam_pool}
    print()
    for name, examples in piles.items():
        save_jsonl(args.folder / f"{name}.jsonl", examples)
        print(f"{name}.jsonl: {len(examples):,}")


if __name__ == "__main__":
    main()
