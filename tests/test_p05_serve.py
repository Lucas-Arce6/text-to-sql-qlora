"""El programa que levanta la página: avisa antes de cargar el modelo, que tarda."""

import importlib.util
import socket
from pathlib import Path

import pytest

from text2sql.model import AdapterError

ROOT = Path(__file__).resolve().parents[1]


def _load_serve():
    """Carga serve.py por su ruta.

    En el taller hay otros proyectos con un serve.py: corriendo todos los tests juntos,
    `import serve` agarraría el que pytest haya cargado primero.
    """
    spec = importlib.util.spec_from_file_location("p05_serve", ROOT / "serve.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


serve = _load_serve()


@pytest.fixture
def started(monkeypatch):
    """Anota qué se cargó y con qué se arrancó, sin cargar ni arrancar nada."""
    log = {"loaded": [], "ran": []}

    def load_model(config):
        log["loaded"].append(config)
        return "model", "tokenizer"

    monkeypatch.setattr(serve, "load_model", load_model)
    monkeypatch.setattr(serve.uvicorn, "run", lambda app, **where: log["ran"].append(where))
    monkeypatch.setattr(serve.webbrowser, "open", lambda url: None)
    return log


@pytest.fixture
def port():
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


@pytest.fixture
def notes(tmp_path):
    folder = tmp_path / serve.NOTES
    folder.mkdir(parents=True)
    (folder / "adapter_config.json").write_text("{}", encoding="utf-8")


def test_levanta_la_pagina_solo_para_esta_compu(started, notes, port, capsys):
    serve.main(["--port", str(port), "--no-browser"])
    assert started["ran"][0]["host"] == "127.0.0.1" and started["ran"][0]["port"] == port
    assert started["loaded"][0].adapter == serve.NOTES
    assert f"http://127.0.0.1:{port}" in capsys.readouterr().out


def test_las_perillas_llegan_al_modelo(started, notes, port):
    serve.main(["--port", str(port), "--no-browser", "--set", "max_new_tokens=99", "shots=3"])
    assert started["loaded"][0].max_new_tokens == 99


def test_solo_el_examen_no_carga_el_modelo(started, port):
    serve.main(["--port", str(port), "--no-browser", "--recorded"])
    assert started["loaded"] == [] and len(started["ran"]) == 1


def test_sin_post_its_avisa_y_no_carga_nada(started, port):
    with pytest.raises(SystemExit, match="post-its.*--recorded"):
        serve.main(["--port", str(port), "--no-browser"])
    assert started["loaded"] == started["ran"] == []


def test_con_el_puerto_ocupado_avisa_y_no_carga_nada(started, notes):
    with socket.socket() as taken:
        taken.bind(("127.0.0.1", 0))
        taken.listen()
        port = taken.getsockname()[1]
        with pytest.raises(SystemExit, match=f"{port}.*--port {port + 1}"):
            serve.main(["--port", str(port), "--no-browser"])
    assert started["loaded"] == started["ran"] == []


def test_post_its_de_otro_modelo_se_explican(started, notes, port, monkeypatch):
    def refuse(config):
        raise AdapterError("esos post-its son de otro")

    monkeypatch.setattr(serve, "load_model", refuse)
    with pytest.raises(SystemExit, match="esos post-its son de otro"):
        serve.main(["--port", str(port), "--no-browser"])


def test_una_perilla_que_no_existe_se_explica(started, capsys):
    with pytest.raises(SystemExit):
        serve.main(["--set", "nada=1"])
    assert "no existe" in capsys.readouterr().err
