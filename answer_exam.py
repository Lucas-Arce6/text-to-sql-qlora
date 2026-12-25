"""Rendir: el modelo contesta un examen y sus respuestas quedan guardadas. Usa la GPU.

    python answer_exam.py base --exam rehearsal --limit 200
    python answer_exam.py base --exam official shop
    python answer_exam.py base-3 --exam official shop --set shots=3
    python answer_exam.py curso --exam official shop --set adapter=checkpoints/p05/curso

Con --once, lo que ya está rendido se saltea: sirve para correr todo de nuevo si se cortó (Colab).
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
# La huella de cada hoja, según cuántos casos resueltos lleva a la vista: las que vieron los modelos de
# las etapas 1 y 2. Con otra hoja, las notas no se podrían comparar.
PAPERS = {
    ("official", 0): "88864f416225",
    ("official", 3): "e57b63effea1",
    ("shop", 0): "57055fa4c9aa",
    ("shop", 3): "d3379e0e5c99",
}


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


def write_papers(exam_name: str, exam: list[Example], prompt: PromptConfig) -> list:
    """Las hojas de un examen, una conversación por pregunta. Corta si no son las de siempre."""
    shots = load_shots()
    papers = [build_messages(e.database, e.question, prompt, shots) for e in exam]
    expected = PAPERS.get((exam_name, prompt.shots))
    if prompt.sample_rows == PromptConfig().sample_rows and expected not in (
        None,
        fingerprint(papers),
    ):
        raise SystemExit(
            f"{exam_name}: no es la misma hoja que rindieron los demás modelos. Cambió el pedido o el "
            "examen, y las notas no se podrían comparar"
        )
    return papers


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("name", help="cómo se va a llamar este modelo en la tabla")
    parser.add_argument("--exam", nargs="+", choices=EXAM_NAMES, default=["rehearsal"])
    parser.add_argument("--limit", type=int, help="solo las primeras N del simulacro")
    parser.add_argument(
        "--once", action="store_true", help="saltear los exámenes que este nombre ya rindió"
    )
    add_settings(parser)
    args = parser.parse_args(argv)
    try:
        config, prompt = with_settings(args.set, ModelConfig(), PromptConfig())
    except ValueError as error:
        parser.error(str(error))

    done = [n for n in args.exam if args.once and (ANSWERS / f"{args.name}-{n}.json").exists()]
    for name in done:
        print(f"{name}: '{args.name}' ya está rendido, no se repite", flush=True)
    exams = {name: load_exam(name, args.limit) for name in args.exam if name not in done}
    papers = {name: write_papers(name, exam, prompt) for name, exam in exams.items()}
    if not exams:
        return
    print(f"Cargando {config.name}...", flush=True)
    try:
        model, tokenizer = load_model(config)
    except AdapterError as error:
        raise SystemExit(f"No pude: {error}") from None
    for exam_name, exam in exams.items():
        print(f"{exam_name}: {len(exam)} preguntas", flush=True)
        conversations = papers[exam_name]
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
