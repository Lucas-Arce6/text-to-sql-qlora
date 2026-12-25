"""La página: preguntale a la tienda y mirá qué contesta el modelo antes y después del curso.

    python serve.py
    python serve.py --set adapter=checkpoints/p05/otro shots=3     (otros post-its, otras perillas)
    python serve.py --recorded                                     (solo el examen, sin la placa)

La página queda en http://127.0.0.1:8000, solo en esta compu. Para cortarla: Ctrl+C.
"""

import argparse
import socket
import threading
import webbrowser
from collections.abc import Sequence
from pathlib import Path

import uvicorn

from text2sql.app.main import create_app
from text2sql.config import AppConfig, ModelConfig, PromptConfig, add_settings, with_settings
from text2sql.live import Student
from text2sql.model import AdapterError, load_model

HOST = "127.0.0.1"  # solo esta compu: nadie de la red de tu casa la ve
NOTES = "checkpoints/p05/quince-mil"  # los post-its del curso de 15.000 ejercicios


def check_port_is_free(port: int) -> None:
    """Frena con un mensaje claro si el puerto ya está tomado (por ejemplo, la página ya abierta)."""
    with socket.socket() as probe:
        try:
            probe.bind((HOST, port))
        except OSError:
            raise SystemExit(
                f"El puerto {port} está ocupado: ¿la página ya está abierta en otra terminal? "
                f"Cortala (Ctrl+C) o usá otro, por ejemplo --port {port + 1}"
            ) from None


def load_student(config: ModelConfig, prompt: PromptConfig) -> Student:
    """El modelo con sus post-its. Si no están, avisa antes de cargar nada."""
    if not (Path(config.adapter) / "adapter_config.json").exists():
        raise SystemExit(
            f"En {config.adapter} no hay post-its: bajalos (en el README está cómo), corré "
            "train_lora.py, o abrí la página solo con el examen: --recorded"
        )
    print(f"Cargando {config.name}...", flush=True)
    try:
        model, tokenizer = load_model(config)
    except AdapterError as error:
        raise SystemExit(f"No pude: {error}") from None
    return Student(model, tokenizer, config, prompt)


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--no-browser", action="store_true", help="no abrir el navegador")
    parser.add_argument("--recorded", action="store_true", help="solo el examen, sin modelo")
    add_settings(parser)
    args = parser.parse_args(argv)
    try:
        config, prompt, page = with_settings(
            args.set, ModelConfig(adapter=NOTES), PromptConfig(), AppConfig()
        )
    except ValueError as error:
        parser.error(str(error))

    check_port_is_free(args.port)
    student = None if args.recorded else load_student(config, prompt)
    url = f"http://{HOST}:{args.port}"
    print(f"\nLa página está en {url}\nPara cortarla: Ctrl+C\n", flush=True)
    if not args.no_browser:  # un segundo después, cuando ya está escuchando
        threading.Timer(1.0, webbrowser.open, (url,)).start()
    uvicorn.run(create_app(student, page), host=HOST, port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
