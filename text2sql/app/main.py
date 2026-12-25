"""La app con FastAPI: la página, el examen corregido y el modelo contestando.

FastAPI es el mostrador: recibe los pedidos, revisa que vengan bien (si no, contesta 422 antes de
molestar al modelo) y se los pasa al alumno (`text2sql/live.py`), que no sabe nada de HTTP.

- `GET /`: la página (`static/`), y `GET /exam.json`, el examen ya corregido.
- `GET /api/live`: qué modelo está contestando, con qué post-its, y si las demás perillas son las del
  examen. Si no hay ninguno, 404, y la página queda con lo grabado.
- `POST /api/ask`: una pregunta sobre la tienda, con los post-its puestos (`notes`) o sin ellos. La
  página pide las dos.

La consulta que escribe el modelo corre con el guardián de siempre (`text2sql/sandbox.py`), en una
base en memoria que se arma para esa pregunta y se tira.
"""

from dataclasses import replace
from pathlib import Path
from threading import BoundedSemaphore
from typing import Annotated, Any

import torch
from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, StringConstraints

from text2sql.config import AppConfig, ModelConfig, PromptConfig
from text2sql.exams import load_shop
from text2sql.grading import grade
from text2sql.live import Student
from text2sql.shown import shown

STATIC = Path(__file__).resolve().parent / "static"
LETTER_BYTES = 12  # lo que más puede ocupar una letra en JSON (un emoji escrito "\\ud83d\\ude00")


def create_app(student: Student | None, config: AppConfig) -> FastAPI:
    """Arma la app con el modelo ya cargado. Sin modelo (None), queda solo lo grabado."""
    app = FastAPI(
        title="text-to-sql-qlora",
        summary="A small LLM answering questions with SQL, before and after its fine-tuning.",
        max_body_size=LETTER_BYTES * config.max_question + 1024,
    )
    exam = load_shop()
    shop = exam[0].database
    keys = {e.question: e.sql for e in exam}
    seats = BoundedSemaphore(config.visitors)

    class Ask(BaseModel):
        question: Annotated[
            str,
            StringConstraints(strip_whitespace=True, min_length=1, max_length=config.max_question),
        ]
        notes: bool

    @app.get("/api/live")
    def live() -> dict[str, Any]:
        if student is None:
            raise HTTPException(status_code=404, detail="recorded answers only")
        knobs = replace(student.config, name=ModelConfig.name, revision=ModelConfig.revision)
        factory = ModelConfig(adapter=student.config.adapter)
        return {
            "model": student.config.name.rpartition("/")[2],
            "notes": Path(student.config.adapter).name,
            "as_in_exam": (knobs, student.prompt) == (factory, PromptConfig()),
            "max_question": config.max_question,
        }

    # Con "def" (no "async def"), FastAPI corre cada pedido en un hilo aparte: mientras el modelo
    # piensa, el mostrador sigue atendiendo.
    @app.post("/api/ask")
    def ask(request: Ask) -> dict[str, Any]:
        if student is None:
            raise HTTPException(status_code=404, detail="recorded answers only")
        if not seats.acquire(blocking=False):
            raise HTTPException(status_code=429, detail="busy", headers={"Retry-After": "5"})
        try:
            sql, seconds = student.write(shop, request.question, request.notes)
        except torch.OutOfMemoryError:
            torch.cuda.empty_cache()
            raise HTTPException(status_code=503, detail="out of memory") from None
        finally:
            seats.release()
        answer = {"sql": sql, "seconds": round(seconds, 1)}
        key = keys.get(request.question)
        verdict = grade(shop, key, sql) if key else None
        answer |= {"kind": verdict and verdict.kind, "strict": verdict and verdict.strict}
        return answer | shown(shop, sql, config.shown_rows)

    # La página va al final: lo que no es /api ni /docs, lo busca en static/ (index.html en /).
    app.mount("/", StaticFiles(directory=STATIC, html=True), name="page")
    return app
