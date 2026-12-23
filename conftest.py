"""Configuración de pytest para el Proyecto 5.

Que este archivo exista hace que pytest agregue esta carpeta al path: así los tests pueden hacer
`import text2sql` (el paquete) e importar los programas (`get_data`, `answer_exam`).
"""

import pytest


@pytest.fixture(autouse=True)
def run_in_a_scratch_folder(tmp_path, monkeypatch):
    """Cada test corre parado en su propia carpeta temporal.

    Los programas guardan en rutas relativas a donde se los corre (`runs/p05/`): así un test nunca
    pisa resultados de verdad.
    """
    monkeypatch.chdir(tmp_path)


TEMPLATE = (
    "{% for m in messages %}<|{{ m['role'] }}|>{{ m['content'] }}<|end|>{% endfor %}"
    "{% if add_generation_prompt %}<|assistant|>{% endif %}"
)


@pytest.fixture(scope="session")
def toy_tokenizer():
    """Un tokenizador de juguete: una ficha por letra, y sin bajar nada."""
    from tokenizers import Tokenizer, decoders, models, pre_tokenizers
    from transformers import PreTrainedTokenizerFast

    letters = sorted(pre_tokenizers.ByteLevel.alphabet())
    inner = Tokenizer(models.BPE(vocab={c: i for i, c in enumerate(letters)}, merges=[]))
    inner.pre_tokenizer = pre_tokenizers.ByteLevel(add_prefix_space=False)
    inner.decoder = decoders.ByteLevel()
    tokenizer = PreTrainedTokenizerFast(
        tokenizer_object=inner,
        eos_token="<|end|>",
        pad_token="<|pad|>",
        additional_special_tokens=["<|system|>", "<|user|>", "<|assistant|>"],
        padding_side="left",
    )
    tokenizer.chat_template = TEMPLATE
    return tokenizer


@pytest.fixture
def toy_model(toy_tokenizer):
    """Un Qwen3 de juguete: la misma arquitectura, dos bloques y números al azar."""
    import torch
    from transformers import Qwen3Config, Qwen3ForCausalLM

    torch.manual_seed(0)
    return Qwen3ForCausalLM(
        Qwen3Config(
            vocab_size=len(toy_tokenizer),
            hidden_size=32,
            intermediate_size=64,
            num_hidden_layers=2,
            num_attention_heads=2,
            num_key_value_heads=1,
            head_dim=16,
            max_position_embeddings=1024,
            eos_token_id=toy_tokenizer.eos_token_id,
            pad_token_id=toy_tokenizer.pad_token_id,
        )
    )
