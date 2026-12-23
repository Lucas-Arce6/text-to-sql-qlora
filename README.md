# text-to-sql-qlora

**Work in progress.** A small open LLM takes a short course (QLoRA, on a 6 GB gaming GPU) to turn
English questions into SQL. Same exam before and after, graded by running the queries.

*[Resumen en español más abajo](#resumen-en-español).*

| Stage | | |
|---|---|---|
| 1 | The exam and the "before": the model as it comes | **done** |
| 2 | The course: Qwen3-1.7B fine-tuned on an RTX 2060 | next |
| 3 | The same recipe for Qwen3-8B on a free Colab GPU | |
| 4 | A page to see both answer side by side | |
| 5 | Release: adapters, model card and demo | |

## The "before"

Qwen3-1.7B in 4 bits, exactly as published. Score out of 100: does the query return what was asked?
(In parentheses, the strict score.)

| | Common | Hard | Coffee shop |
|---|---|---|---|
| As it comes | **80** (66) | **71** (65) | **52** (49) |
| With 3 solved examples in the prompt | **86** (78) | **79** (73) | **54** (52) |
| After the course | stage 2 | stage 2 | stage 2 |

It already knows a fair amount of SQL, and examples help on the public exam (+7 points over its 200
questions, 95% range +1 to +13). On a database with four linked tables it gets half of the answers
wrong, and examples barely move that. Typical mistakes: forgetting to group, filtering by a value it
saw in the sample rows, and looking for a column in the wrong table
([more](docs/experiments/p05_antes.md), in Spanish).

## How it is measured

- **By running the queries.** There are many right ways to write the same query, so the grader
  compares the rows they return, not the text (`text2sql/grading.py`). The main score asks whether
  the answer contains what was asked; the strict one also wants the same columns in the same order.
- **Two exams, closed before any model answered them.** 200 reviewed questions from a public dataset
  (100 common, 100 hard: joins, groups, nested queries) and 100 written for this project about an
  invented coffee shop. The dataset's answer key has mistakes, so Claude read 337 questions one by one
  and discarded 137, each with its reason ([rules and list](exams/README.md)).
- **A fair "before".** The prompt was chosen on a separate rehearsal set, and the model is also
  measured with three solved examples in the prompt. If that were enough, fine-tuning would not be
  needed.
- **How much is luck.** Every difference comes with a 95% range from a paired bootstrap over the same
  questions.
- **Model output is untrusted.** Queries run in memory, read-only, one at a time, with limits on
  time, rows and size (`text2sql/sandbox.py`).

## Run it

Python 3.13 and an NVIDIA GPU with 6 GB (only `answer_exam.py` and `ask.py` need it).

```bash
pip install -r requirements.txt --extra-index-url https://download.pytorch.org/whl/cu132
python get_data.py                                    # 33 MB; writes data/p05/
python ask.py "How many customers live in Paris?"     # downloads Qwen3-1.7B (3.8 GB) the first time
python answer_exam.py base --exam official shop
python answer_exam.py base-3 --exam official shop --set shots=3
python grade_exam.py base base-3
python -m pytest
```

## Credits

[Qwen3-1.7B](https://huggingface.co/Qwen/Qwen3-1.7B) (Apache 2.0) ·
[gretelai/synthetic_text_to_sql](https://huggingface.co/datasets/gretelai/synthetic_text_to_sql)
(Apache 2.0). The code is [MIT](LICENSE). Built with [Claude Code](https://claude.com/claude-code):
I direct, review the results and decide; Claude writes the code.

## Resumen en español

Un modelo abierto chico hace un curso corto (QLoRA, en una placa de 6 GB) para pasar preguntas en
inglés a SQL. El mismo examen antes y después, corregido corriendo las consultas. Está en marcha: la
etapa 1 (el examen y la nota del "antes") está terminada. El recorrido por el código, pieza por pieza,
está en [docs/tour-etapa-1.md](docs/tour-etapa-1.md).
