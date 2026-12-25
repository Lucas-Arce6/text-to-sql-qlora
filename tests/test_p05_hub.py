"""Lo que se sube a Hugging Face: los post-its con su ficha. La ficha no puede decir otra cosa que el repo."""

import ast
import json
import re
import shutil
from pathlib import Path

import pytest

import pack_adapter
from text2sql.config import ModelConfig, PromptConfig
from text2sql.prompt import build_messages

PROJECT = Path(pack_adapter.__file__).resolve().parent
CARD = (PROJECT / "hub" / "README.md").read_text(encoding="utf-8")
README = (PROJECT / "README.md").read_text(encoding="utf-8")


@pytest.fixture
def notes(tmp_path):
    """Una carpeta como la que deja el curso, con la ficha vacía que escribe la librería."""
    folder = tmp_path / "curso"
    folder.mkdir()
    config = {"base_model_name_or_path": ModelConfig().name, "revision": ModelConfig().revision}
    (folder / "adapter_config.json").write_text(json.dumps(config), encoding="utf-8")
    (folder / "adapter_model.safetensors").write_bytes(b"post-its")
    (folder / "README.md").write_text("[More Information Needed]", encoding="utf-8")
    (folder / "training_args.bin").write_bytes(b"no hace falta para usarlo")
    return folder


def pack(notes: Path, out: Path) -> None:
    pack_adapter.main(["--adapter", str(notes), "--out", str(out)])


def test_lleva_los_post_its_con_nuestra_ficha_y_nada_mas(notes, tmp_path):
    out = tmp_path / "hub"
    pack(notes, out)
    assert {path.name for path in out.iterdir()} == {
        "README.md",
        "adapter_config.json",
        "adapter_model.safetensors",
    }
    assert (out / "adapter_model.safetensors").read_bytes() == b"post-its"
    assert (out / "README.md").read_text(encoding="utf-8") == CARD


@pytest.mark.parametrize("key", ["base_model_name_or_path", "revision"])
def test_no_acepta_post_its_de_otro_modelo_ni_de_otra_version(notes, tmp_path, key):
    path = notes / "adapter_config.json"
    config = json.loads(path.read_text(encoding="utf-8"))
    path.write_text(json.dumps(config | {key: "otro"}), encoding="utf-8")
    with pytest.raises(SystemExit, match="otro"):
        pack(notes, tmp_path / "hub")
    assert not (tmp_path / "hub").exists()


@pytest.mark.parametrize("name", ["adapter_config.json", "adapter_model.safetensors"])
def test_si_falta_algo_avisa(notes, tmp_path, name):
    (notes / name).unlink()
    with pytest.raises(SystemExit, match=name):
        pack(notes, tmp_path / "hub")


def test_no_pisa_una_carpeta_con_cosas(notes, tmp_path):
    out = tmp_path / "hub"
    shutil.copytree(notes, out)
    with pytest.raises(SystemExit, match="ya tiene cosas"):
        pack(notes, out)
    assert (out / "training_args.bin").exists()


# --- la ficha y el README dicen lo que se midió ---------------------------------------------------
def scores_in(text: str) -> list[list[list[int]]]:
    """Las filas de la tabla de notas: `80 (66)` es la nota y, entre paréntesis, la estricta."""
    rows = []
    for line in text.replace("*", "").splitlines():
        cells = [cell.strip() for cell in line.strip("|").split("|")][1:]
        found = [re.fullmatch(r"(\d+) \((\d+)\)", cell) for cell in cells]
        if found and all(found):
            rows.append([[int(n) for n in match.groups()] for match in found])
    return rows


def test_las_notas_son_las_de_la_planilla():
    exam = json.loads(
        (PROJECT / "text2sql" / "app" / "static" / "exam.json").read_text(encoding="utf-8")
    )
    measured = [
        [model["scores"][stage][part] for part in ("common", "hard", "shop")]
        for model in exam["models"]
        for stage in ("before", "shots", "after")
    ]
    assert scores_in(README) == measured
    assert scores_in(CARD) == measured[:3], "se sube solo el chico"


def test_el_ejemplo_de_la_ficha_usa_la_hoja_del_curso():
    """Con otra hoja contesta peor, y parecería que las notas eran mentira."""
    [code] = re.findall(r"```python\n(.+?)```", CARD, re.DOTALL)
    values = {
        node.targets[0].id: ast.literal_eval(node.value)
        for node in ast.parse(code).body
        if isinstance(node, ast.Assign)
        and isinstance(node.targets[0], ast.Name)
        and node.targets[0].id in {"BASE", "REVISION", "ADAPTER", "messages"}
    }
    assert (values["BASE"], values["REVISION"]) == (ModelConfig().name, ModelConfig().revision)
    assert values["ADAPTER"] == pack_adapter.REPO
    sheet = values["messages"][1]["content"]
    tables, rest = sheet.split("\n\nQuestion: ")
    inserts = [
        f"INSERT INTO {name} VALUES {', '.join(re.findall(r'^-- (\(.+\))$', block, re.MULTILINE))};"
        for block in tables.split("\n\n")
        for name in re.findall(r"^CREATE TABLE (\w+)", block)
    ]
    database = "\n".join([tables, *inserts])
    assert values["messages"] == build_messages(database, rest.split("\n\n")[0], PromptConfig())


def test_todos_los_links_van_al_mismo_modelo():
    page = (PROJECT / "text2sql" / "app" / "static" / "index.html").read_text(encoding="utf-8")
    link = f"https://huggingface.co/{pack_adapter.REPO}"
    assert link in README and link in page
    named = re.findall(r"[\w-]+/qwen3-1\.7b-text-to-sql[\w-]*", CARD + README + page)
    assert set(named) == {pack_adapter.REPO}


def test_la_ficha_dice_de_donde_sale():
    header = CARD.split("---")[1]
    for line in (
        "license: apache-2.0",
        f"base_model: {ModelConfig().name}",
        "library_name: peft",
        "- gretelai/synthetic_text_to_sql",
    ):
        assert line in header.splitlines(), line
    assert "More Information Needed" not in CARD


def test_la_ficha_dice_que_instalar_con_las_versiones_medidas():
    pins = (PROJECT / "requirements.txt").read_text(encoding="utf-8").split()
    [install] = re.findall(r"^pip install (.+)$", CARD, re.MULTILINE)
    for name in ("torch", "transformers", "accelerate", "bitsandbytes", "peft"):
        [pin] = [p for p in pins if p.startswith(f"{name}==")]
        assert pin in install.split()


def test_el_ejemplo_carga_el_modelo_como_en_el_examen():
    """Si la carga cambia en model.py, cambia también en la ficha."""
    [code] = re.findall(r"```python\n(.+?)```", CARD, re.DOTALL)
    loader = (PROJECT / "text2sql" / "model.py").read_text(encoding="utf-8")
    for knob in (
        "load_in_4bit=True",
        'bnb_4bit_quant_type="nf4"',
        "bnb_4bit_use_double_quant=True",
        "bnb_4bit_compute_dtype=torch.float16",
        "dtype=torch.float16",
        "use_safetensors=True",
        "use_kernels=False",
    ):
        assert knob in loader and knob in code, knob


def test_una_ficha_a_medio_escribir_no_sale(notes, tmp_path, monkeypatch):
    card = tmp_path / "card.md"
    card.write_text(f"antes {pack_adapter.UNFINISHED} después", encoding="utf-8")
    monkeypatch.setattr(pack_adapter, "CARD", card)
    with pytest.raises(SystemExit, match="ficha"):
        pack(notes, tmp_path / "hub")
    assert not (tmp_path / "hub").exists()
    assert pack_adapter.UNFINISHED not in CARD
