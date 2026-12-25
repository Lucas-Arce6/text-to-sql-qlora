"""El curso: con qué hoja estudia, qué se le corrige y qué queda guardado.

El modelo es un Qwen3 de juguete en la CPU: no baja nada. Lo que necesita la placa o el tokenizador
de verdad se saltea solo si no están.
"""

import copy
import math
from dataclasses import replace
from types import SimpleNamespace

import pytest
import torch
from peft import PeftModel

from text2sql import training
from text2sql.config import ModelConfig, PromptConfig, TrainConfig
from text2sql.data import Example
from text2sql.model import chat_text
from text2sql.prompt import build_messages
from text2sql.training import (
    CourseError,
    Watcher,
    check_unseen,
    course_arguments,
    encode,
    encode_all,
    pick_study,
    train,
)

PETS = "CREATE TABLE pets (id INT, name TEXT); INSERT INTO pets VALUES (1, 'Ñata'), (2, 'Rex')"
CARS = "CREATE TABLE cars (id INT); INSERT INTO cars VALUES (1)"
NAMES = Example("a", PETS, "All the names?", "SELECT name FROM pets;", hard=False)
COUNT = Example("b", PETS, "How many pets?", "SELECT COUNT(*) FROM pets;", hard=False)
QUICK = TrainConfig(
    examples=8, epochs=4, rank=4, lr=0.01, batch_size=2, accumulate=2, looks=2, score_sample=0
)


def rows(tokenizer, count=8):
    return encode_all(tokenizer, [NAMES, COUNT] * (count // 2), PromptConfig(), 2000)


# --- la hoja de estudio --------------------------------------------------------------------------
def check_sheet(tokenizer):
    row = encode(tokenizer, NAMES, PromptConfig())
    hidden = [i for i, label in zip(row["input_ids"], row["labels"]) if label == -100]
    graded = [label for label in row["labels"] if label != -100]
    exam = chat_text(tokenizer, build_messages(PETS, NAMES.question, PromptConfig()))
    assert tokenizer.decode(hidden) == exam
    assert hidden == tokenizer(exam)["input_ids"]
    assert row["input_ids"] == hidden + graded  # primero la hoja, después la consulta
    assert graded[-1] == tokenizer.eos_token_id
    assert tokenizer.decode(graded[:-1]) == NAMES.sql


def test_estudia_con_la_misma_hoja_del_examen_y_solo_se_le_corrige_la_consulta(toy_tokenizer):
    check_sheet(toy_tokenizer)


def test_con_el_tokenizador_de_verdad():
    from huggingface_hub import try_to_load_from_cache
    from transformers import AutoTokenizer

    config = ModelConfig()
    # Se mira el archivo, y no si `from_pretrained` falla: con el modelo bajado a medias no falla,
    # devuelve un tokenizador vacío. Pasa en Colab, donde otro test baja solo el config.json.
    if not isinstance(
        try_to_load_from_cache(config.name, "tokenizer.json", revision=config.revision), str
    ):
        pytest.skip("el tokenizador de Qwen3 no está en esta compu")
    tokenizer = AutoTokenizer.from_pretrained(
        config.name, revision=config.revision, local_files_only=True
    )
    check_sheet(tokenizer)
    assert tokenizer.eos_token == "<|im_end|>"


def test_lo_que_no_entra_se_descarta_entero(toy_tokenizer):
    long_one = replace(NAMES, id="c", question="Names? " * 100)
    short = len(encode(toy_tokenizer, NAMES, PromptConfig())["input_ids"])
    kept = encode_all(toy_tokenizer, [NAMES, long_one], PromptConfig(), short)
    assert kept == [encode(toy_tokenizer, NAMES, PromptConfig())]


# --- qué se estudia ------------------------------------------------------------------------------
def test_los_pocos_estan_adentro_de_los_muchos():
    study = [replace(NAMES, id=str(i)) for i in range(10)]
    assert pick_study(study, 3) == pick_study(study, 8)[:3]


def test_pedir_mas_de_los_que_hay_avisa():
    with pytest.raises(CourseError, match="examples"):
        pick_study([NAMES], 2)


@pytest.mark.parametrize(
    "seen",
    [
        Example("x", CARS, "all the  NAMES?", "SELECT 1", hard=False),  # la misma pregunta
        Example("x", PETS.replace("Rex", "Luna"), "Another?", "SELECT 1", hard=False),  # la tabla
    ],
)
def test_corta_si_hay_algo_del_examen_en_el_estudio(seen):
    with pytest.raises(CourseError, match="examen"):
        check_unseen([seen], [NAMES])


def test_lo_que_no_tiene_nada_del_examen_pasa():
    check_unseen([Example("x", CARS, "How many cars?", "SELECT 1", hard=False)], [NAMES])


# --- el curso ------------------------------------------------------------------------------------
def test_aprende_y_solo_cambian_los_post_its(toy_model, toy_tokenizer, tmp_path):
    before = copy.deepcopy(toy_model.state_dict())
    study, scores = rows(toy_tokenizer), iter([10.0, 20.0, 30.0])
    course = train(
        toy_model, toy_tokenizer, study, study[:2], QUICK, tmp_path / "x", lambda _: next(scores)
    )
    assert [look.seen for look in course.looks] == [0, 16, 32]  # una antes de empezar y dos más
    assert [look.score for look in course.looks] == [10, 20, 30]
    assert course.looks[-1].study < course.looks[0].study
    assert course.looks[-1].rehearsal < course.looks[0].rehearsal
    base = {k.replace(".base_layer", ""): v for k, v in toy_model.state_dict().items()}
    assert all(torch.equal(base[name], value) for name, value in before.items())


def test_guarda_el_mejor_momento(toy_model, toy_tokenizer, tmp_path):
    base, study = copy.deepcopy(toy_model), rows(toy_tokenizer)
    course = train(toy_model, toy_tokenizer, study, study[:2], QUICK, tmp_path / "x")
    after = [look for look in course.looks if look.step > 0]
    assert course.best_step == min(after, key=lambda look: look.rehearsal).step
    loaded = PeftModel.from_pretrained(base, tmp_path / "x")
    assert any(p.abs().sum() > 0 for name, p in loaded.named_parameters() if "lora_B" in name)


def test_si_empeora_no_pisa_el_mejor(tmp_path):
    saved = []
    model = SimpleNamespace(save_pretrained=lambda folder: saved.append(state.global_step))
    watcher = Watcher(tmp_path, QUICK, 100, None)
    for step, error in ((0, 0.5), (1, 3.0), (2, 1.0), (3, 2.0)):
        state = SimpleNamespace(global_step=step, epoch=step / 3)
        for name, value in (("study", error / 2), ("rehearsal", error)):
            metrics = {f"eval_{name}_loss": value}
            watcher.on_evaluate(None, state, None, model=model, metrics=metrics)
    # La de antes de empezar no cuenta: ahí todavía no hay nada anotado para guardar.
    assert saved == [1, 2] and watcher.best_step == 2
    assert [look.study for look in watcher.looks] == [0.25, 1.5, 0.5, 1.0]


def test_los_ejercicios_hechos_se_cuentan_bien_aunque_la_ultima_tanda_venga_corta(
    toy_model, toy_tokenizer, tmp_path
):
    study = rows(toy_tokenizer, 6)  # de a 4: cada pasada corrige con 4 y después con 2
    course = train(toy_model, toy_tokenizer, study, study[:2], QUICK, tmp_path / "x")
    assert [look.seen for look in course.looks] == [0, 12, 24]


def test_la_misma_semilla_da_el_mismo_curso(toy_model, toy_tokenizer, tmp_path):
    twin, study = copy.deepcopy(toy_model), rows(toy_tokenizer)
    one = train(toy_model, toy_tokenizer, study, study[:2], QUICK, tmp_path / "one")
    torch.manual_seed(123)  # venga como venga el dado, el curso arranca igual
    two = train(twin, toy_tokenizer, study, study[:2], QUICK, tmp_path / "two")
    assert [look.rehearsal for look in one.looks] == [look.rehearsal for look in two.looks]


def test_un_nan_corta_y_dice_que_tocar(toy_model, toy_tokenizer, tmp_path):
    with torch.no_grad():
        toy_model.model.layers[0].mlp.up_proj.weight.fill_(math.nan)
    study = rows(toy_tokenizer)
    with pytest.raises(CourseError, match="nan.*lr"):
        train(toy_model, toy_tokenizer, study, study[:2], QUICK, tmp_path / "x")


def test_sin_lugar_en_la_placa_dice_que_tocar(toy_model, toy_tokenizer, tmp_path, monkeypatch):
    def full(*_args, **_kwargs):
        raise torch.OutOfMemoryError("CUDA out of memory")

    monkeypatch.setattr(training.SFTTrainer, "train", full)
    study = rows(toy_tokenizer)
    with pytest.raises(CourseError, match="batch_size"):
        train(toy_model, toy_tokenizer, study, study[:2], QUICK, tmp_path / "x")


# --- la placa ------------------------------------------------------------------------------------
@pytest.mark.parametrize("gpu", [False, True])
def test_nunca_bf16(gpu, tmp_path):
    if gpu and not torch.cuda.is_available():
        pytest.skip("sin GPU")
    arguments = course_arguments(TrainConfig(), tmp_path, steps=10, gpu=gpu)
    assert arguments.bf16 is False and arguments.fp16 is gpu


@pytest.mark.skipif(not torch.cuda.is_available(), reason="sin GPU")
def test_fp16_aprende_en_la_placa(toy_model, toy_tokenizer, tmp_path):
    model, study = toy_model.half().cuda(), rows(toy_tokenizer)
    course = train(model, toy_tokenizer, study, study[:2], QUICK, tmp_path / "x")
    assert course.looks[-1].rehearsal < course.looks[0].rehearsal
    assert course.peak_gb > 0
