"""El modelo: traerlo a la placa y hacerle muchas preguntas de una vez.

Los programas que lo usan no saben de placas ni de fichas: le dan conversaciones y reciben textos.
"""

import time
from collections.abc import Sequence

import torch
from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig

from text2sql.config import ModelConfig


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
    return model.eval(), tokenizer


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
def answer(model, tokenizer, conversations: Sequence[list[dict]], config: ModelConfig) -> list[str]:
    """Contesta todas las conversaciones y devuelve los textos en el mismo orden."""
    texts = [
        tokenizer.apply_chat_template(
            messages,
            tokenize=False,
            add_generation_prompt=True,
            enable_thinking=config.thinking,
        )
        for messages in conversations
    ]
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
        if len(texts) > 1:
            print(f"  {done}/{len(texts)} en {time.perf_counter() - start:.0f} s", flush=True)
    return answers
