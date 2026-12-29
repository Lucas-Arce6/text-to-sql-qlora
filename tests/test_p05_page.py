"""La versión fija de la página, para GitHub Pages: se arma sola, no pide nada y se comparte bien."""

import importlib.util
import re
import subprocess
import sys
from pathlib import Path

import pytest

from colab import pack

ROOT = Path(__file__).resolve().parents[1]


def _load_build_page():
    """Carga build_page.py por su ruta.

    En el taller hay otros proyectos con un build_page.py: corriendo todos los tests juntos,
    `import build_page` agarraría el que pytest haya cargado primero.
    """
    spec = importlib.util.spec_from_file_location("p05_build_page", ROOT / "build_page.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


build_page = _load_build_page()

SITE = "https://lucas-arce6.github.io/text-to-sql-qlora/"


def content_of(page: str, name: str) -> str:
    [found] = re.findall(rf'<meta (?:name|property)="{re.escape(name)}" content="([^"]*)">', page)
    return found


def test_la_version_fija_lleva_todo_lo_que_la_pagina_pide(tmp_path):
    build_page.main(["--site", SITE, "--out", str(tmp_path / "page")])
    files = {path.name for path in (tmp_path / "page").iterdir()}
    originals = {path.name for path in build_page.STATIC.iterdir()}
    assert files == originals | {"preview.png", "live.mp4"}
    page = (tmp_path / "page" / "index.html").read_text(encoding="utf-8")
    assert content_of(page, "video") == "live.mp4"
    # Una ruta que empiece con "/" iría a la raíz de github.io, afuera del proyecto. La única que
    # tiene que ir ahí es la barra del portfolio.
    script = (build_page.STATIC / "app.js").read_text(encoding="utf-8")
    assert re.findall(r'(?:src|href)="(/[^"]*)"', page) == ["/frame.js"]
    assert re.findall(r'fetch\("/', script) == []


def test_la_publicada_lleva_la_barra_del_portfolio(tmp_path):
    # Va primero, para que la barra aparezca con la página. En casa no está, y no hace falta.
    build_page.main(["--site", SITE, "--out", str(tmp_path / "page")])
    page = (tmp_path / "page" / "index.html").read_text(encoding="utf-8")
    frame = '<script src="/frame.js" data-project="text-to-sql-qlora"></script>'
    assert page[page.index("<body>") :].splitlines()[1].strip() == frame
    assert "/frame.js" not in (build_page.STATIC / "index.html").read_text(encoding="utf-8")
    # La barra cambia el idioma, y un link del portfolio puede pedirlo (?lang=es).
    script = (build_page.STATIC / "app.js").read_text(encoding="utf-8")
    assert 'addEventListener("demo:lang", (event) => chooseLanguage(event.detail));' in script
    start = script[script.index("async function start()") :]
    assert start.index('get("lang")') < start.index("LANG_KEY")
    # Y lo que ella ya tiene no se repite.
    css = (build_page.STATIC / "styles.css").read_text(encoding="utf-8")
    assert '[data-framed] .links :is(#lang, [data-t="code"]) { display: none; }' in css


def test_al_compartir_el_link_se_ve_la_imagen_y_el_titulo(tmp_path):
    build_page.main(["--site", SITE, "--out", str(tmp_path / "page")])
    page = (tmp_path / "page" / "index.html").read_text(encoding="utf-8")
    assert content_of(page, "og:url") == SITE
    assert content_of(page, "og:image") == SITE + "preview.png"
    assert content_of(page, "og:title") == re.search(r"<title>(.+)</title>", page)[1]
    assert content_of(page, "og:description") == content_of(page, "description")
    assert "Lucas Arce" in content_of(page, "description")
    header = build_page.PREVIEW.read_bytes()[:24]
    size = int.from_bytes(header[16:20]), int.from_bytes(header[20:24])
    assert size == (1200, 630), "la medida que pide LinkedIn"


def test_en_casa_la_pagina_pregunta_si_hay_un_modelo():
    """Con `serve.py` no hay video: la página busca al modelo que tiene atrás."""
    page = (build_page.STATIC / "index.html").read_text(encoding="utf-8")
    assert content_of(page, "video") == ""


def test_no_pisa_una_carpeta_con_cosas(tmp_path):
    (tmp_path / "notes.txt").write_text("mías", encoding="utf-8")
    with pytest.raises(SystemExit, match="ya tiene cosas"):
        build_page.main(["--site", SITE, "--out", str(tmp_path)])
    assert [path.name for path in tmp_path.iterdir()] == ["notes.txt"]


def test_una_direccion_mal_escrita_se_avisa(tmp_path):
    with pytest.raises(SystemExit, match="https://"):
        build_page.main(["--site", "lucas-arce6.github.io", "--out", str(tmp_path / "page")])


def test_se_arma_sin_instalar_nada():
    """GitHub la publica con Python solo: si pidiera PyTorch, bajaría un giga para copiar archivos."""
    program = "import sys, build_page; print(*sys.modules)"
    loaded = subprocess.run(
        [sys.executable, "-c", program], cwd=ROOT, capture_output=True, text=True, check=True
    ).stdout.split()
    assert not {"torch", "transformers", "fastapi", "numpy"} & set(loaded)


def test_lo_que_se_queda_en_casa_existe():
    """Un nombre mal escrito en esa lista mandaría el archivo a Colab. Va acá porque este test no viaja."""
    assert [name for name in pack.PAGE if not (ROOT / name).exists()] == []


def test_mientras_el_repo_sea_privado_no_se_publica_nada():
    workflow = (ROOT / ".github" / "workflows" / "page.yml").read_text(encoding="utf-8")
    assert "if: ${{ !github.event.repository.private }}" in workflow
    assert f"SITE_URL: {SITE}" in workflow
    assert "pip install" not in workflow


def test_github_prueba_con_las_mismas_versiones():
    def pins(name: str) -> dict[str, str]:
        lines = (ROOT / name).read_text(encoding="utf-8").splitlines()
        return dict(re.match(r"([\w-]+)==([^\s+]+)", x).groups() for x in lines if "==" in x[:25])

    ci, local = pins("requirements-ci.txt"), pins("requirements.txt")
    assert ci == local and "torch" in ci
    assert "+cpu" in (ROOT / "requirements-ci.txt").read_text(encoding="utf-8")
