---
license: apache-2.0
language:
- en
base_model: Qwen/Qwen3-1.7B
base_model_relation: adapter
library_name: peft
pipeline_tag: text-generation
datasets:
- gretelai/synthetic_text_to_sql
tags:
- text-to-sql
- sql
- sqlite
- qlora
- lora
- trl
---

# Qwen3-1.7B, fine-tuned to turn English questions into SQL

A QLoRA adapter (67 MB) for [Qwen3-1.7B](https://huggingface.co/Qwen/Qwen3-1.7B). You give it the tables of
a SQLite database and a question in English, and it writes one query. It was trained in 64 minutes on a
6 GB gaming card, an RTX 2060.

By **Lucas Arce** · [See all 300 exam answers, before and after](https://lucas-arce6.github.io/text-to-sql-qlora/) ·
[Code, exams and grader](https://github.com/Lucas-Arce6/text-to-sql-qlora)

## Results

Right answers out of 100, graded by running each query and comparing the rows it returns. In parentheses,
the strict score: the same columns, in the same order.

| Qwen3-1.7B | Common | Hard | Coffee shop |
|---|---|---|---|
| as it comes | 80 (66) | 71 (65) | 52 (49) |
| with 3 solved examples in the prompt | 86 (78) | 79 (73) | 54 (52) |
| **with this adapter** | **94** (93) | **89** (85) | 62 (61) |

- **Common and Hard** are 200 questions from the test split of the dataset it studied. Claude reviewed them one by one, because
  the dataset has mistakes in its answers ([rules and list](https://github.com/Lucas-Arce6/text-to-sql-qlora/tree/main/exams)). No question
  or table is repeated from the training examples, but the style is the same. The gain is +16 points,
  with a 95% range of +10 to +22.
- **Coffee shop** is 100 questions written for this project, about a database unlike the ones it studied. The
  gain there (+10, range -3 to +22) could be luck.
- **If a bigger model fits on your card, use it.** Qwen3-8B, with no training and three solved examples in the
  prompt, scores 92, 90 and 91.

## How to use it

It needs an NVIDIA card with about 2.5 GB free. These are the versions it was measured with, on Python 3.13:

```bash
pip install torch==2.15.0 transformers==5.27.1 accelerate==1.16.0 bitsandbytes==0.51.0 peft==0.22.0 --extra-index-url https://download.pytorch.org/whl/cu132
```

Write the prompt exactly like this one, with the first 3 rows of each table (or fewer, if there are not that many):
it is the sheet the model studied with.

```python
import torch
from peft import PeftModel
from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig

BASE = "Qwen/Qwen3-1.7B"
REVISION = "70d244cc86ccca08cf5af4e1e306ecf908b1ad5e"
ADAPTER = "Lucas-Arce6/qwen3-1.7b-text-to-sql-qlora"

messages = [
    {
        "role": "system",
        "content": "You are an expert in SQLite. You answer each question with one SQL query and nothing else.",
    },
    {
        "role": "user",
        "content": """CREATE TABLE customers (id INTEGER, name TEXT, country TEXT);
-- first rows:
-- (1, 'Ana Ruiz', 'Argentina')
-- (2, 'Tom Baker', 'France')

CREATE TABLE orders (id INTEGER, customer_id INTEGER, ordered_on TEXT, total REAL);
-- first rows:
-- (1, 2, '2024-03-05', 38.5)
-- (2, 1, '2024-03-09', 41.25)

Question: How much did customers from each country spend in 2024?

Write one SQLite query that returns exactly what the question asks for.""",
    },
]

tokenizer = AutoTokenizer.from_pretrained(BASE, revision=REVISION)
model = AutoModelForCausalLM.from_pretrained(
    BASE,
    revision=REVISION,
    dtype=torch.float16,
    device_map={"": 0},
    quantization_config=BitsAndBytesConfig(
        load_in_4bit=True,
        bnb_4bit_quant_type="nf4",
        bnb_4bit_use_double_quant=True,
        bnb_4bit_compute_dtype=torch.float16,
    ),
    use_safetensors=True,
    use_kernels=False,  # do not download and run extra code from the Hub
)
model = PeftModel.from_pretrained(model, ADAPTER).eval()

text = tokenizer.apply_chat_template(
    messages, tokenize=False, add_generation_prompt=True, enable_thinking=False
)
inputs = tokenizer(text, return_tensors="pt").to(model.device)
output = model.generate(**inputs, max_new_tokens=256, do_sample=False)
print(tokenizer.decode(output[0, inputs["input_ids"].shape[1] :], skip_special_tokens=True))
```

It prints:

```sql
SELECT c.country, SUM(o.total) as total_spent FROM customers c JOIN orders o ON c.id = o.customer_id WHERE o.ordered_on BETWEEN '2024-01-01' AND '2024-12-31' GROUP BY c.country;
```

To see what the course changed, generate again inside `with model.disable_adapter():`. Without the adapter, the
same question gets the dates wrong. It asks for everything from March 2024 on, the month in the sample rows:

```sql
SELECT country, SUM(total) AS total_spent
FROM customers
JOIN orders ON customers.id = orders.customer_id
WHERE ordered_on >= '2024-03-01'
GROUP BY country;
```

## What it gets wrong

- **It joins tables it does not need.** In the 65 coffee shop questions that need a single table, it used an
  extra one in 19, against 10 before the course. It probably learned that from the dataset: when an example has
  several tables, 89% of the solutions use them all.
- **It got worse at grouping by month in SQLite.** The four coffee shop questions that add things up by month were
  right before the course and wrong after it.
- **Read the query before you trust the answer,** and run it with read-only access. The
  [sandbox](https://github.com/Lucas-Arce6/text-to-sql-qlora/blob/main/text2sql/sandbox.py) in the repo shows one way.
- English questions, SQLite and small databases only: nothing else was measured.

## Training

15,000 examples of [gretelai/synthetic_text_to_sql](https://huggingface.co/datasets/gretelai/synthetic_text_to_sql)
(Apache 2.0, synthetic), read once. Only queries that read data, run on SQLite and return something were
kept, and anything that repeated a question or a table from the exams was removed.

| | |
|---|---|
| Method | QLoRA: base in 4 bits (nf4, double quantization), rank 16, alpha 32, all linear layers of each block |
| Trainable parameters | 17.4 million |
| Learning rate | 2e-4, cosine decay, 5% warm-up |
| Batch | 4, accumulated 4 times |
| Precision | fp16 |
| Longest example | 512 tokens |
| Time and memory | 64 minutes, 3.8 GB at the peak |
| Libraries | PEFT 0.22.0, TRL 1.20.0, Transformers 5.27.1, PyTorch 2.15.0, bitsandbytes 0.51.0 |

The recipe was chosen on a separate rehearsal set, and the exams were closed before any model answered them and
taken once. Built with [Claude Code](https://claude.com/claude-code): I direct, review the results and
decide; Claude writes the code.
