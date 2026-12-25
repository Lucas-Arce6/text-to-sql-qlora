"""El servidor de la página, con un modelo de mentira y sin placa."""

import threading

import pytest
import torch
from fastapi.testclient import TestClient

from text2sql.app.main import create_app
from text2sql.config import AppConfig, ModelConfig, PromptConfig

PARIS = "How many customers live in Paris?"  # la primera del examen de la tienda


FACTORY = PromptConfig()


class FakeStudent:
    """Con post-its contesta bien la primera del examen; sin ellos, pide una columna que no está."""

    def __init__(self, prompt=FACTORY, **knobs):
        self.config = ModelConfig(adapter="checkpoints/p05/quince-mil", **knobs)
        self.prompt = prompt
        self.heard = []

    def write(self, database: str, question: str, notes: bool) -> tuple[str | None, float]:
        self.heard.append((question, notes))
        assert "CREATE TABLE customers" in database
        good = "SELECT COUNT(*) FROM customers WHERE city = 'Paris'"
        return (good if notes else "SELECT COUNT(town) FROM customers"), 1.234


@pytest.fixture
def student():
    return FakeStudent()


@pytest.fixture
def client(student):
    return TestClient(create_app(student, AppConfig()))


def ask(client, question=PARIS, notes=True):
    return client.post("/api/ask", json={"question": question, "notes": notes})


def test_sirve_la_pagina_y_el_examen(client):
    page = client.get("/")
    assert page.status_code == 200 and "text/html" in page.headers["content-type"]
    assert len(client.get("/exam.json").json()["parts"]) == 3


def test_dice_que_modelo_contesta(client):
    live = {"model": "Qwen3-1.7B", "notes": "quince-mil", "as_in_exam": True, "max_question": 300}
    assert client.get("/api/live").json() == live


@pytest.mark.parametrize(
    "student", [FakeStudent(PromptConfig(shots=3)), FakeStudent(max_new_tokens=20)]
)
def test_con_otras_perillas_no_contesta_como_en_el_examen(student):
    """La página no puede prometer la nota del examen si el modelo está contestando distinto."""
    client = TestClient(create_app(student, AppConfig()))
    assert client.get("/api/live").json()["as_in_exam"] is False


def test_contesta_con_y_sin_post_its(client, student):
    after, before = ask(client).json(), ask(client, notes=False).json()
    assert after["sql"].endswith("'Paris'") and after["total"] == 1 and after["seconds"] == 1.2
    assert before["error"] == {"reason": "sqlite", "message": "no such column: town"}
    assert student.heard == [(PARIS, True), (PARIS, False)]


def test_una_pregunta_del_examen_viene_corregida(client):
    after, before = ask(client, f"  {PARIS} ").json(), ask(client, notes=False).json()
    assert (after["kind"], after["strict"]) == ("right", True)
    assert before["kind"] == "does_not_run"


def test_una_pregunta_nueva_no_tiene_nota(client):
    """Sin la consulta correcta al lado, nadie puede corregirla."""
    assert ask(client, "How many clients are in Paris?").json()["kind"] is None


@pytest.mark.parametrize("question", ["", "   ", "x" * 301])
def test_una_pregunta_vacia_o_larguisima_no_llega_al_modelo(client, student, question):
    assert ask(client, question).status_code == 422
    assert student.heard == []


def test_un_pedido_gigante_se_rechaza_sin_leerlo(client):
    assert ask(client, "x" * 1_000_000).status_code == 413


def test_si_no_entra_nadie_mas_dice_que_esta_ocupado(student):
    """Con dos lugares: dos preguntan, el tercero recibe "ocupado", y después hay lugar de nuevo."""
    inside, go = threading.Semaphore(0), threading.Event()
    write = student.write

    def slow(*args):
        inside.release()
        assert go.wait(timeout=10)
        return write(*args)

    student.write = slow
    client = TestClient(create_app(student, AppConfig(visitors=2)))
    got = []
    threads = [threading.Thread(target=lambda: got.append(ask(client))) for _ in range(2)]
    for thread in threads:
        thread.start()
    assert inside.acquire(timeout=10) and inside.acquire(timeout=10)
    busy = ask(client)
    assert busy.status_code == 429 and busy.headers["retry-after"]
    go.set()
    for thread in threads:
        thread.join()
    assert [answer.status_code for answer in got] == [200, 200]
    assert ask(client).status_code == 200


def test_sin_memoria_en_la_placa_avisa_y_sigue_andando(client, student):
    write = student.write

    def no_room(*args):
        raise torch.OutOfMemoryError("CUDA out of memory")

    student.write = no_room
    for _ in range(AppConfig().visitors + 1):  # cada pedido devuelve su lugar aunque falle
        assert ask(client).status_code == 503
    student.write = write
    assert ask(client).status_code == 200


def test_sin_modelo_queda_el_examen_grabado():
    client = TestClient(create_app(None, AppConfig()))
    assert client.get("/exam.json").status_code == 200
    assert client.get("/api/live").status_code == 404
    assert ask(client).status_code == 404


def test_otra_pagina_no_puede_preguntar(client):
    """Sin permiso, el navegador le corta el paso a una página de otro sitio."""
    headers = {"Origin": "https://example.com", "Access-Control-Request-Method": "POST"}
    answer = client.options("/api/ask", headers=headers)
    assert "access-control-allow-origin" not in answer.headers


def test_el_nombre_corto_sale_del_modelo(student):
    student.config = ModelConfig(name="Qwen/Qwen3-8B", adapter="notes/grande")
    client = TestClient(create_app(student, AppConfig()))
    assert client.get("/api/live").json()["model"] == "Qwen3-8B"
