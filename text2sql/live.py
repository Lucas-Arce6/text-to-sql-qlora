"""El alumno en vivo: un solo modelo en la placa, que contesta con o sin sus post-its.

Es una persona con anteojos: para saber cómo veía antes, se los saca un momento. No hacen falta dos
personas (ni dos modelos: en 6 GB no entran). Pero tiene que atender de a uno: si se los saca para
uno mientras le contesta a otro, el segundo recibe la respuesta equivocada.
"""

import time
from contextlib import nullcontext
from threading import Lock

from text2sql.config import ModelConfig, PromptConfig
from text2sql.exams import load_shots
from text2sql.model import answer, without_adapter
from text2sql.prompt import build_messages, extract_sql


class Student:
    """El modelo con su curso hecho, listo para que le pregunten."""

    def __init__(self, model, tokenizer, config: ModelConfig, prompt: PromptConfig):
        self.model, self.tokenizer = model, tokenizer
        self.config, self.prompt = config, prompt
        self._shots = load_shots()
        self._turn = Lock()

    def write(self, database: str, question: str, notes: bool) -> tuple[str | None, float]:
        """La consulta que escribe y cuántos segundos tardó, sin contar la espera en la fila.

        `notes`: con los post-its puestos o no.
        """
        messages = build_messages(database, question, self.prompt, self._shots)
        with self._turn, nullcontext() if notes else without_adapter(self.model):
            start = time.perf_counter()
            text = answer(self.model, self.tokenizer, [messages], self.config)[0]
            seconds = time.perf_counter() - start
        return extract_sql(text), seconds
