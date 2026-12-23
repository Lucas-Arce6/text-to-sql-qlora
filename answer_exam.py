"""Rendir: el modelo contesta un examen y sus respuestas quedan guardadas. Usa la GPU.

    python answer_exam.py base --exam rehearsal --limit 200
    python answer_exam.py base --exam official shop
    python answer_exam.py base-3 --exam official shop --set shots=3
    python answer_exam.py curso --exam official shop --set adapter=checkpoints/p05/curso

No pone la nota: de eso se ocupa grade_exam.py. Deja `runs/p05/answers/NOMBRE-EXAMEN.json`.
"""

import argparse
import hashlib
import json
import time
from collections.abc import Sequence
from dataclasses import asdict
from pathlib import Path

from text2sql.config import ModelConfig, PromptConfig, add_settings, with_settings
from text2sql.data import Example, load_jsonl
from text2sql.exams import load_official, load_shop, load_shots
from text2sql.model import AdapterError, answer, load_model
from text2sql.prompt import build_messages
from text2sql.report import Sheet, save_sheet

ANSWERS = Path("runs/p05/answers")
REHEARSAL = Path("data/p05/rehearsal.jsonl")
EXAM_NAMES = ("rehearsal", "official", "shop")


def load_exam(name: str, limit: int | None = None) -> list[Example]:
    """Las preguntas de un examen. Solo el simulacro se puede rendir por la mitad."""
    if name == "rehearsal":
        if not REHEARSAL.exists():
            raise SystemExit(f"Falta {REHEARSAL}: primero corré get_data.py")
        return load_jsonl(REHEARSAL)[:limit]
    return load_official() if name == "official" else load_shop()


def fingerprint(conversations: list) -> str:
    """La huella de la hoja que vio el modelo: si cambia una letra del pedido, cambia."""
    text = json.dumps(conversations, ensure_ascii=False)
    return hashlib.sha256(text.encode()).hexdigest()[:12]


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("name", help="cómo se va a llamar este modelo en la tabla")
    parser.add_argument("--exam", nargs="+", choices=EXAM_NAMES, default=["rehearsal"])
    parser.add_argument("--limit", type=int, help="solo las primeras N del simulacro")
    add_settings(parser)
    args = parser.parse_args(argv)
    try:
        config, prompt = with_settings(args.set, ModelConfig(), PromptConfig())
    except ValueError as error:
        parser.error(str(error))

    exams = {name: load_exam(name, args.limit) for name in args.exam}
    shots = load_shots()
    print(f"Cargando {config.name}...", flush=True)
    try:
        model, tokenizer = load_model(config)
    except AdapterError as error:
        raise SystemExit(f"No pude: {error}") from None
    for exam_name, exam in exams.items():
        print(f"{exam_name}: {len(exam)} preguntas", flush=True)
        conversations = [build_messages(e.database, e.question, prompt, shots) for e in exam]
        start = time.perf_counter()
        texts = answer(model, tokenizer, conversations, config)
        card = {
            "model": asdict(config),
            "prompt": asdict(prompt),
            "paper": fingerprint(conversations),
            "seconds": round(time.perf_counter() - start, 1),
        }
        path = ANSWERS / f"{args.name}-{exam_name}.json"
        answers = {e.id: text for e, text in zip(exam, texts, strict=True)}
        save_sheet(path, Sheet(args.name, exam_name, answers, card))
        print(f"  guardado en {path} ({card['seconds']:.0f} s)")


if __name__ == "__main__":
    main()
