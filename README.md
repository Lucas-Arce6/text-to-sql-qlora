# text-to-sql-qlora

**Work in progress.** A small open LLM takes a short course (QLoRA, on a 6 GB gaming GPU) to turn
English questions into SQL. Same exam before and after, graded by running the queries.

*[Resumen en español más abajo](#resumen-en-español).*

| Stage | | |
|---|---|---|
| 1 | The exam and the "before": the model as it comes | **done** |
| 2 | The course: Qwen3-1.7B fine-tuned on an RTX 2060 | **done** |
| 3 | The same recipe for Qwen3-8B on a free Colab GPU | next |
| 4 | A page to see both answer side by side | |
| 5 | Release: adapters, model card and demo | |

## Before and after

Qwen3-1.7B in 4 bits, before and after studying 15,000 solved questions for 64 minutes on an RTX 2060.
Score out of 100: does the query return what was asked? (In parentheses, the strict score.)

| | Common | Hard | Coffee shop |
|---|---|---|---|
| As it comes | 80 (66) | 71 (65) | 52 (49) |
| With 3 solved examples in the prompt | 86 (78) | 79 (73) | 54 (52) |
| **After the course** | **94** (93) | **89** (85) | **62** (61) |

- **On the public exam the course works:** +16 points over its 200 questions (95% range +10 to +22), and
  +9 (+4 to +14) over just showing it examples.
- **On a database unlike the ones it studied, the gain is not proven.** The coffee shop goes up 10
  points, but the range is -3 to +22: it fixed 26 questions and broke 16.
- **It also picked up a bad habit from the dataset.** When a practice question has several tables, the
  solution uses all of them 89% of the time. So the model got better at questions that need a join (9 to
  19 right out of 35) and now joins tables it does not need in some that do not (43 of 65, before and
  after).

The recipe was chosen on a separate rehearsal set and committed before the final exams, which were
taken once. [Full results](docs/experiments/p05_despues.md), in Spanish.

![Learning curves: 15,000 questions once, and 500 questions ten times](docs/learning-curves.png)

On the left, the course that was used: both errors fall together. On the right, only 500 questions
studied ten times: it learns those answers by heart and gets worse at the rest.

| Knob (one at a time, from 5,000 questions, rank 16, lr 2e-4) | Rehearsal error | Rehearsal score |
|---|---|---|
| Before the course | 1.047 | 62 |
| Starting recipe | 0.192 | 73 |
| **15,000 questions** | **0.173** | **75** |
| 500 questions, 10 epochs | 0.235 | 68 |
| rank 4 / rank 64 | 0.199 / 0.187 | 70 / 73 |
| lr 2e-5 / lr 2e-3 | 0.217 / 0.234 | 70 / 69 |

## How it is measured

- **By running the queries.** There are many right ways to write the same query, so the grader
  compares the rows they return, not the text (`text2sql/grading.py`). The main score asks whether
  the answer contains what was asked; the strict one also wants the same columns in the same order.
- **Two exams, closed before any model answered them.** 200 reviewed questions from a public dataset
  (100 common, 100 hard: joins, groups, nested queries) and 100 written for this project about an
  invented coffee shop. The dataset's answer key has mistakes, so Claude read 337 questions one by one
  and discarded 137, each with its reason ([rules and list](exams/README.md)).
- **The same sheet for studying and for the exam.** The course refuses to start if the prompt is
  different or if a practice question is in an exam (`train_lora.py`).
- **A fair "before".** The prompt was chosen on a separate rehearsal set, and the model is also
  measured with three solved examples in the prompt. If that were enough, fine-tuning would not be
  needed.
- **How much is luck.** Every difference comes with a 95% range from a paired bootstrap over the same
  questions.
- **Model output is untrusted.** Queries run in memory, read-only, one at a time, with limits on
  time, rows and size (`text2sql/sandbox.py`).

## Run it

Python 3.13 and an NVIDIA GPU with 6 GB (only `train_lora.py`, `answer_exam.py` and
`ask.py` need it).

```bash
pip install -r requirements.txt --extra-index-url https://download.pytorch.org/whl/cu132
python get_data.py                                    # 33 MB; writes data/p05/
python ask.py "How many customers live in Paris?"     # downloads Qwen3-1.7B (3.8 GB) the first time
python answer_exam.py base --exam official shop
python answer_exam.py base-3 --exam official shop --set shots=3
python train_lora.py quince-mil --set examples=15000  # the course: about an hour
python answer_exam.py quince-mil --exam official shop --set adapter=checkpoints/p05/quince-mil
python grade_exam.py base base-3 quince-mil
python ask.py --set adapter=checkpoints/p05/quince-mil    # the answer before and after the course
python -m pytest
```

## Credits

[Qwen3-1.7B](https://huggingface.co/Qwen/Qwen3-1.7B) (Apache 2.0) ·
[gretelai/synthetic_text_to_sql](https://huggingface.co/datasets/gretelai/synthetic_text_to_sql)
(Apache 2.0). The code is [MIT](LICENSE). Built with [Claude Code](https://claude.com/claude-code):
I direct, review the results and decide; Claude writes the code.

## Resumen en español

Un modelo abierto chico hace un curso corto (QLoRA, en una placa de 6 GB) para pasar preguntas en
inglés a SQL. El mismo examen antes y después, corregido corriendo las consultas. Con una hora de curso
pasó de 80 a 94 en las preguntas comunes y de 71 a 89 en las difíciles. En una base distinta a las que
estudió subió de 52 a 62, y eso todavía puede ser suerte. Está en marcha: sigue el modelo grande. El
recorrido por el código, pieza por pieza, está en [docs/tour-etapa-1.md](docs/tour-etapa-1.md) y
[docs/tour-etapa-2.md](docs/tour-etapa-2.md).
