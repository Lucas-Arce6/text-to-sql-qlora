"""El examen ya corregido que lee la página: las notas, lo que falta y cada respuesta."""

import json
import re
from pathlib import Path

import pytest

import record_exam
from text2sql import recorded
from text2sql.data import Example
from text2sql.exams import load_official, load_shop
from text2sql.recorded import Entrant, exam_page
from text2sql.report import Sheet, save_sheet

EXAMS = Path(__file__).resolve().parent.parent / "exams"
DATABASE = "CREATE TABLE t (n INT, who TEXT); INSERT INTO t VALUES (1, 'a'), (2, 'b'), (3, 'c')"
OFFICIAL = [
    Example("o1", DATABASE, "How many?", "SELECT COUNT(*) FROM t", hard=False),
    Example("o2", DATABASE, "The sum?", "SELECT SUM(n) FROM t", hard=True),
]
SHOP = [
    Example("s1", DATABASE, "The largest?", "SELECT MAX(n) FROM t", hard=False),
    Example("s2", DATABASE, "The smallest?", "SELECT MIN(n) FROM t", hard=False),
]
SMALL = Entrant("Small", before="base", shots="base-3", after="course", place="here")
BIG = Entrant("Big", before="big", shots="big-3", after="big-course", place="there")


def hand_in(folder, name, exam, answers, paper="same"):
    path = folder / "answers" / f"{name}-{exam}.json"
    save_sheet(path, Sheet(name, exam, answers, {"paper": paper}))


@pytest.fixture
def runs(tmp_path, monkeypatch):
    """Dos exámenes de dos preguntas, y las planillas del chico: antes 2 de 4 y después 3 de 4."""
    monkeypatch.setattr(recorded, "load_official", lambda: OFFICIAL)
    monkeypatch.setattr(recorded, "load_shop", lambda: SHOP)
    monkeypatch.setattr(recorded, "official_parts", lambda: {"o1": "common", "o2": "hard"})
    hand_in(tmp_path, "base", "official", {"o1": "SELECT COUNT(*) FROM t", "o2": "I don't know"})
    hand_in(tmp_path, "base", "shop", {"s1": "SELECT nope FROM t", "s2": "SELECT MIN(n) FROM t"})
    hand_in(tmp_path, "course", "official", {q.id: q.sql for q in OFFICIAL})
    hand_in(tmp_path, "course", "shop", {"s1": "SELECT MAX(n) FROM t", "s2": "SELECT 7"})
    return tmp_path


def test_las_notas_son_las_de_la_planilla(runs):
    page = exam_page([SMALL], runs)
    [model] = page["models"]
    assert model["scores"]["before"] == {"common": [100, 100], "hard": [0, 0], "shop": [50, 50]}
    assert model["scores"]["after"] == {"common": [100, 100], "hard": [100, 100], "shop": [50, 50]}
    assert model["margins"]["before"]["official"][0] == 50
    assert model["margins"]["before"]["shop"][0] == 0


def test_cada_pregunta_trae_la_correcta_y_las_dos_respuestas(runs):
    page = exam_page([SMALL], runs)
    parts = {part["key"]: part["questions"] for part in page["parts"]}
    assert list(parts) == ["shop", "common", "hard"]
    largest = parts["shop"][0]
    assert largest["question"] == "The largest?"
    assert largest["key"] == {
        "sql": "SELECT MAX(n) FROM t",
        "columns": ["MAX(n)"],
        "rows": [[3]],
        "total": 1,
    }
    [answers] = largest["answers"]
    assert answers["before"]["kind"] == "does_not_run"
    assert answers["before"]["error"] == {"reason": "sqlite", "message": "no such column: nope"}
    assert answers["after"]["kind"] == "right"
    assert parts["hard"][0]["answers"][0]["before"]["sql"] is None


def test_las_tablas_van_una_vez_si_son_las_del_cafe_y_con_la_pregunta_si_no(runs):
    page = exam_page([SMALL], runs)
    table = {
        "name": "t",
        "columns": ["n", "who"],
        "rows": [[1, "a"], [2, "b"], [3, "c"]],
        "total": 3,
    }
    assert page["tables"] == [table]
    parts = {part["key"]: part["questions"] for part in page["parts"]}
    assert parts["common"][0]["tables"] == [table]
    assert "tables" not in parts["shop"][0]


def test_lo_que_falta_queda_pendiente(runs):
    hand_in(runs, "big", "shop", {q.id: q.sql for q in SHOP})
    page = exam_page([SMALL, BIG], runs)
    big = page["models"][1]
    assert big["scores"]["before"] == {"common": None, "hard": None, "shop": [100, 100]}
    assert big["scores"]["after"] == {"common": None, "hard": None, "shop": None}
    nothing = {"official": None, "shop": None}
    assert big["margins"] == {"before": nothing, "shots": nothing}
    assert big["course"] is None
    shop, common, _ = (part["questions"] for part in page["parts"])
    assert shop[0]["answers"][1]["before"]["kind"] == "right"
    assert shop[0]["answers"][1]["after"] is None
    assert common[0]["answers"][1] == {"before": None, "after": None}


def test_el_curso_cuenta_cuanto_duro_y_donde(runs):
    folder = runs / "training"
    folder.mkdir()
    history = {"train": {"examples": 15000}, "course": {"minutes": 64.2}}
    (folder / "course.json").write_text(json.dumps(history), encoding="utf-8")
    [model] = exam_page([SMALL], runs)["models"]
    assert model["course"] == {
        "notes": "course",
        "examples": 15000,
        "minutes": 64,
        "place": "here",
    }


def test_otra_hoja_no_se_compara(runs):
    hand_in(runs, "big", "shop", {q.id: q.sql for q in SHOP}, paper="other")
    with pytest.raises(ValueError, match="big.*otra hoja"):
        exam_page([SMALL, BIG], runs)


def test_la_hoja_con_ejemplos_es_otra_y_esta_bien(runs):
    hand_in(runs, "base-3", "shop", {q.id: q.sql for q in SHOP}, paper="with examples")
    [model] = exam_page([SMALL], runs)["models"]
    assert model["scores"]["shots"]["shop"] == [100, 100]
    assert model["margins"]["shots"]["shop"][0] == -50, "el curso contra mostrarle ejemplos"
    assert model["margins"]["shots"]["official"] is None


def test_sin_ninguna_planilla_avisa(tmp_path):
    with pytest.raises(SystemExit, match="answer_exam.py"):
        record_exam.main(["--runs", str(tmp_path)])


def test_si_falta_la_historia_del_curso_avisa(runs, monkeypatch, capsys):
    """La página anda igual, pero no puede contar cuánto duró el curso: mejor saberlo acá."""
    for exam, questions in (("official", OFFICIAL), ("shop", SHOP)):
        hand_in(runs, "base-3", exam, {q.id: q.sql for q in questions}, paper="with examples")
    monkeypatch.setattr(record_exam, "ENTRANTS", [SMALL])
    monkeypatch.setattr(record_exam, "PAGE", runs / "exam.json")
    record_exam.main(["--runs", str(runs)])
    assert "course.json" in capsys.readouterr().out


def test_si_falta_una_planilla_no_pisa_el_examen_publicado(runs, monkeypatch):
    """Quien baja el repo no tiene las planillas: correrlo le borraría las notas del grande."""
    monkeypatch.setattr(record_exam, "ENTRANTS", [SMALL])
    monkeypatch.setattr(record_exam, "PAGE", runs / "exam.json")
    record_exam.PAGE.write_text("el publicado", encoding="utf-8")
    with pytest.raises(SystemExit, match="base-3-official.json"):
        record_exam.main(["--runs", str(runs)])
    assert record_exam.PAGE.read_text(encoding="utf-8") == "el publicado"


def test_la_pagina_nombra_preguntas_que_existen():
    """app.js tiene a mano qué preguntas mostrar primero y qué parte marcar en birome."""
    page = json.loads(record_exam.PAGE.read_text(encoding="utf-8"))
    script = record_exam.PAGE.with_name("app.js").read_text(encoding="utf-8")

    def block(name: str) -> str:
        return re.search(rf"^const {name} = (.+?);$", script, re.DOTALL | re.MULTILINE)[1]

    exam = {q["id"]: q for q in page["parts"][0]["questions"]}
    picks = re.findall(r'"(shop-\d+)"', block("PICKS"))
    assert len(picks) == 7 and set(picks) <= exam.keys()
    rings = re.findall(r'"(shop-\d+)": \{ (before|after): "([^"]+)" \}', block("RINGS"))
    assert len(rings) == block("RINGS").count("shop-") == 8
    for id, side, piece in rings:
        answer = exam[id]["answers"][0][side]
        assert answer["kind"] != "right" and piece in " ".join(answer["sql"].split()), id
    fresh = re.findall(r'"([^"]+)"', block("FRESH"))
    assert len(fresh) == 3
    assert not set(fresh) & {q["question"] for q in exam.values()}, "tienen que ser nuevas"


def test_la_tapa_dice_que_se_hizo_y_quien():
    """Quien mira unos segundos tiene que enterarse, aunque todavía no haya cargado el examen."""
    html = record_exam.PAGE.with_name("index.html").read_text(encoding="utf-8")
    cover = html[html.index("<header") : html.index("</header>")]
    for words in ("fine-tuning", "SQL", "QLoRA", "Lucas Arce", "Lucas-Arce6/text-to-sql-qlora"):
        assert words in cover, words


def test_lo_que_cuenta_el_porque_es_verdad():
    """Los números del porqué que están escritos a mano en app.js, contra de dónde salieron."""
    script = record_exam.PAGE.with_name("app.js").read_text(encoding="utf-8")
    why = re.search(r"^const WHY = .+?^\];$", script, re.DOTALL | re.MULTILINE)[0]
    discarded = EXAMS.joinpath("discarded.jsonl").read_text(encoding="utf-8").splitlines()
    read = len(discarded) + len(load_official())
    said = re.findall(r"\b\d+\b", why)
    assert said.count(str(read)) == said.count(str(len(discarded))) == 2, "en los dos idiomas"

    page = json.loads(record_exam.PAGE.read_text(encoding="utf-8"))
    shop = page["parts"][0]["questions"]
    months = [q["answers"][0] for q in shop if "strftime" in q["key"]["sql"]]
    kinds = [[answer[side]["kind"] == "right" for answer in months] for side in ("before", "after")]
    assert kinds == [[True] * 4, [False] * 4]
    argentina = next(q for q in shop if q["id"] == "shop-003")
    assert "Argentina" in argentina["question"] and "shop-003" in why
    assert (argentina["answers"][0]["after"]["total"], argentina["key"]["total"]) == (43, 4)
    assert said.count("43") == said.count("4") == 2


def test_el_porque_compara_al_chico_y_al_grande_con_lo_que_paso():
    """Las notas entran solas; lo que está escrito a mano es la conclusión, y tiene que seguir en pie."""
    page = json.loads(record_exam.PAGE.read_text(encoding="utf-8"))
    script = record_exam.PAGE.with_name("app.js").read_text(encoding="utf-8")
    small, big = page["models"]
    assert [small["name"], big["name"]] == re.findall(
        r'^const (?:SMALL|BIG) = "(.+)";$', script, re.MULTILINE
    )

    def public(model, stage):
        return model["scores"][stage]["common"][0] + model["scores"][stage]["hard"][0]

    # "Casi lo mismo" en el examen público, y en el café gana el tamaño por mucho.
    assert abs(public(small, "after") - public(big, "before")) <= 10
    assert big["scores"]["before"]["shop"][0] - small["scores"]["after"]["shop"][0] >= 20
    # Al grande no le conviene: contra tres ejemplos, en el público puede ser suerte y en el café pierde.
    _, low, high = big["margins"]["shots"]["official"]
    assert low < 0 < high
    assert big["margins"]["shots"]["shop"][2] < 0


def test_el_porque_dice_lo_mismo_en_los_dos_idiomas():
    """Cada texto va en inglés y en castellano: los números y las notas que entran son los mismos."""
    script = record_exam.PAGE.with_name("app.js").read_text(encoding="utf-8")
    why = re.search(r"^const WHY = .+?^\];$", script, re.DOTALL | re.MULTILINE)[0]
    why = re.sub(r"^ +see: .+$", "", why, flags=re.MULTILINE)
    texts = re.findall(r'"([^"]+)"', why)
    pairs = list(zip(texts[::2], texts[1::2], strict=True))
    assert len(pairs) == 5 + 11  # las preguntas y los párrafos
    for english, spanish in pairs:
        for piece in (r"\{[^}]*\}", r"\d+"):
            assert re.findall(piece, english) == re.findall(piece, spanish), spanish
    names = set(re.findall(r"\{([^}]*)\}", " ".join(texts))) - {"shots", "after"}
    assert len(names) == 8
    for name in names:
        who, stage, part = name.split()
        assert who in ("small", "big") and stage in recorded.STAGES and part in ("public", "shop")


def test_el_archivo_del_repo_tiene_las_notas_publicadas():
    page = json.loads(record_exam.PAGE.read_text(encoding="utf-8"))
    small, big = page["models"]
    parts = ("common", "hard", "shop")

    def marks(model):
        return {stage: [got[part][0] for part in parts] for stage, got in model["scores"].items()}

    assert marks(small) == {"before": [80, 71, 52], "shots": [86, 79, 54], "after": [94, 89, 62]}
    assert marks(big) == {"before": [91, 84, 86], "shots": [92, 90, 91], "after": [96, 93, 82]}
    assert big["course"] == {
        "notes": "grande",
        "examples": 15000,
        "minutes": 250,
        "place": "Colab T4",
    }
    assert big["margins"]["before"]["official"] == pytest.approx([7, 2.5, 11.5])
    assert big["margins"]["before"]["shop"] == pytest.approx([-4, -12, 4])
    assert big["margins"]["shots"]["official"] == pytest.approx([3.5, -1, 8])
    assert big["margins"]["shots"]["shop"] == pytest.approx([-9, -16, -2])
    margins = small["margins"]
    assert [round(n) for n in margins["before"]["official"]] == [16, 10, 22]
    assert [round(n) for n in margins["before"]["shop"]] == [10, -3, 22]
    assert margins["shots"]["official"] == pytest.approx([9, 4, 14.5])

    parts = {part["key"]: part["questions"] for part in page["parts"]}
    changes = [
        (q["answers"][0]["before"]["kind"] == "right", q["answers"][0]["after"]["kind"] == "right")
        for q in parts["shop"]
    ]
    assert (changes.count((False, True)), changes.count((True, False))) == (26, 16)
    assert [q["question"] for q in parts["shop"]] == [e.question for e in load_shop()]
    official = {q["id"]: q["key"]["sql"] for part in ("common", "hard") for q in parts[part]}
    assert official == {e.id: e.sql for e in load_official()}
