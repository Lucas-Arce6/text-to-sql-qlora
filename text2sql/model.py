"""El modelo: traerlo a la placa y hacerle muchas preguntas de una vez.

Los programas que lo usan no saben de placas ni de fichas: le dan conversaciones y reciben textos.
"""

import time
from collections.abc import Sequence
from contextlib import AbstractContextManager, nullcontext
from pathlib import Path

import torch
from peft import PeftConfig, PeftModel
from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig

from text2sql.config import ModelConfig


class AdapterError(Exception):
    """Los post-its no van con este modelo, o no están."""


def add_adapter(model, folder: str, config: ModelConfig) -> PeftModel:
    """Le pega al modelo los post-its de un curso. Tienen que ser de ese mismo modelo."""
    if not (Path(folder) / "adapter_config.json").exists():
        raise AdapterError(f"en {folder} no hay post-its: primero corré train_lora.py")
    notes = PeftConfig.from_pretrained(folder)
    if notes.base_model_name_or_path != config.name:
        raise AdapterError(
            f"esos post-its son de {notes.base_model_name_or_path}, y el modelo es {config.name}"
        )
    if notes.revision != config.revision:
        raise AdapterError(f"esos post-its son de otra versión de {config.name}")
    return PeftModel.from_pretrained(model, folder).eval()


def without_adapter(model) -> AbstractContextManager:
    """Mientras dura, los post-its no cuentan: contesta el modelo de antes. Después vuelven solos."""
    return model.disable_adapter() if isinstance(model, PeftModel) else nullcontext()


def load_model(config: ModelConfig):
    """Devuelve el modelo, ya en la placa y listo para contestar, y su tokenizador."""
    tokenizer = AutoTokenizer.from_pretrained(
        config.name,
        revision=config.revision,
        # El relleno va adelante: el modelo sigue escribiendo justo donde termina la pregunta.
        padding_side="left",
    )
    small = BitsAndBytesConfig(
        load_in_4bit=True,
        bnb_4bit_quant_type="nf4",
        bnb_4bit_use_double_quant=True,
        bnb_4bit_compute_dtype=torch.float16,  # la RTX 2060 y la T4 de Colab no tienen bf16
    )
    model = AutoModelForCausalLM.from_pretrained(
        config.name,
        revision=config.revision,
        dtype=torch.float16,
        device_map={"": 0},
        quantization_config=small if config.four_bit else None,
        use_safetensors=True,  # un formato que solo guarda números: no puede traer programas
        use_kernels=False,  # no bajar ni correr código extra de internet
    )
    if config.adapter:
        model = add_adapter(model, config.adapter, config)
    return model.eval(), tokenizer


def chat_text(tokenizer, messages: list[dict], thinking: bool = False) -> str:
    """La hoja tal como la lee el modelo, hasta donde le toca escribir a él.

    La usan el examen y el curso: así estudia exactamente con la hoja que después le toman.
    """
    return tokenizer.apply_chat_template(
        messages, tokenize=False, add_generation_prompt=True, enable_thinking=thinking
    )


def in_batches(lengths: Sequence[int], extra: int, limit: int) -> list[list[int]]:
    """Reparte las preguntas en tandas que entren en la memoria. Devuelve sus posiciones.

    En una tanda todas ocupan lo que la más larga, así que se juntan las de largo parecido (como
    poner en la misma caja los libros del mismo tamaño). `extra` es el lugar para la respuesta.
    """
    batches: list[list[int]] = []
    for i in sorted(range(len(lengths)), key=lambda i: -lengths[i]):
        longest = lengths[batches[-1][0]] if batches else 0
        if batches and (longest + extra) * (len(batches[-1]) + 1) <= limit:
            batches[-1].append(i)
        else:
            batches.append([i])
    return batches


@torch.inference_mode()
def answer(
    model,
    tokenizer,
    conversations: Sequence[list[dict]],
    config: ModelConfig,
    quiet: bool = False,
) -> list[str]:
    """Contesta todas las conversaciones y devuelve los textos en el mismo orden."""
    texts = [chat_text(tokenizer, messages, config.thinking) for messages in conversations]
    lengths = [len(ids) for ids in tokenizer(texts)["input_ids"]] if texts else []
    answers = [""] * len(texts)
    done, start = 0, time.perf_counter()
    for batch in in_batches(lengths, config.max_new_tokens, config.batch_tokens):
        inputs = tokenizer([texts[i] for i in batch], return_tensors="pt", padding=True)
        output = model.generate(
            **inputs.to(model.device),
            max_new_tokens=config.max_new_tokens,
            do_sample=False,  # sin azar: siempre la palabra más probable
            temperature=None,
            top_p=None,
            top_k=None,
        )
        written = output[:, inputs["input_ids"].shape[1] :]
        for i, text in zip(batch, tokenizer.batch_decode(written, skip_special_tokens=True)):
            answers[i] = text
        done += len(batch)
        if len(texts) > 1 and not quiet:
            print(f"  {done}/{len(texts)} en {time.perf_counter() - start:.0f} s", flush=True)
    return answers
