# text-to-sql-qlora

**Work in progress.** Two open LLMs, a small one and a big one, take the same short course (QLoRA) to
turn English questions into SQL. Same exam before and after, graded by running the queries.

![The page: someone asks the coffee shop database two questions. For each one, the small model writes a query before the course and another one after it, and both get graded. The course fixes the first question and breaks the second](docs/media/live.gif)

*Qwen3-1.7B answering live on an RTX 2060, without and with what it learned in the course. The course fixes
the first question and breaks the second.*

*[Resumen en español más abajo](#resumen-en-español).*

| Stage | | |
|---|---|---|
| 1 | The exam and the "before": the model as it comes | **done** |
| 2 | The course: Qwen3-1.7B fine-tuned on an RTX 2060 | **done** |
| 3 | The same recipe for Qwen3-8B on a free Colab GPU | **done** |
| 4 | A page with the whole exam, before and after, and the small model answering live | **done** |
| 5 | Release: adapters, model card and demo | next |

## Before and after

Two models took the same course (15,000 solved questions, once) and the same exams. Score out of 100:
does the query return what was asked? (In parentheses, the strict score.)

| | Common | Hard | Coffee shop |
|---|---|---|---|
| **Qwen3-1.7B**, as it comes | 80 (66) | 71 (65) | 52 (49) |
| with 3 solved examples in the prompt | 86 (78) | 79 (73) | 54 (52) |
| after the course (64 min, RTX 2060) | **94** (93) | **89** (85) | 62 (61) |
| **Qwen3-8B**, as it comes | 91 (88) | 84 (82) | 86 (85) |
| with 3 solved examples in the prompt | 92 (90) | 90 (86) | **91** (90) |
| after the course (4 h 10 min, free Colab T4) | **96** (95) | **93** (90) | 82 (78) |

*Common* and *Hard* come from the same public dataset as the course. The coffee shop is a database
unlike the ones they studied.

- **The course lifts the small model to the level of the untrained big one, on familiar work.** +16
  points over the 200 public questions (95% range +10 to +22): 183 right, against 175 for the 8B as it
  comes and 182 with examples. Same dataset as the course, but no question or table is repeated.
- **On the new database we tried, size wins.** The 8B without any training scores 86 in the coffee shop. The
  trained 1.7B scores 62, and its own gain there (+10, range -3 to +22) is not proven.
- **For the 8B the course is not worth it.** It does improve the public exam (+7, range +2.5 to +11.5),
  but three examples in the prompt do about as well with no training (the course adds +3.5 to that, range
  -1 to +8), and better in the coffee shop (the course is 9 points lower, range -16 to -2).
- **Both picked up a bad habit, probably from the dataset.** When a practice question has several tables, the
  solution uses all of them 89% of the time. In the 65 shop questions that need a single table, using
  one that was not needed went from 10 to 19 in the small model and from 1 to 7 in the big one.

The recipe was chosen on a separate rehearsal set and committed before the final exams, which were
taken once. Full results, in Spanish: [the small model](docs/experiments/p05_despues.md) and
[the big one](docs/experiments/p05_grande.md).

![Learning curves: 15,000 questions once, and 500 questions ten times](docs/learning-curves.png)

The curves and the knobs are the small model's. On the left, the course that was used: both errors fall
together. On the right, only 500 questions studied ten times: it learns those answers by heart and gets
worse at the rest.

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

Python 3.13 and an NVIDIA GPU with 6 GB. To look at the page without a GPU, use `python serve.py --recorded`: it
shows the answers both models gave in the exam.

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
python serve.py               # the page, with the small model answering live: http://127.0.0.1:8000
python -m pytest
```

The page (`text2sql/app/`) keeps one copy of the model on the GPU, about 2.4 GB, and turns the adapter off and on
to answer as before and as after the course. `python record_exam.py` grades the answer sheets again and rebuilds
the exam it shows.

The 8B does not fit in 6 GB, so it studies in [`colab/train_8b.ipynb`](colab/train_8b.ipynb).
`python colab/pack.py` builds the notebook and the zip it asks for. Colab can close a free session at any
time, so the course saves its state to Google Drive every 100 steps and *Run all* picks it up from there.
It happened here: the session was cut at step 709 of 938 and the course went on from 700 a day later.

## Credits

[Qwen3-1.7B](https://huggingface.co/Qwen/Qwen3-1.7B) and
[Qwen3-8B](https://huggingface.co/Qwen/Qwen3-8B) (Apache 2.0) ·
[gretelai/synthetic_text_to_sql](https://huggingface.co/datasets/gretelai/synthetic_text_to_sql)
(Apache 2.0). The code is [MIT](LICENSE). Built with [Claude Code](https://claude.com/claude-code):
I direct, review the results and decide; Claude writes the code.

## Resumen en español

Dos modelos abiertos, uno chico y uno grande, hacen el mismo curso corto (QLoRA) para pasar preguntas en
inglés a SQL. El mismo examen antes y después, corregido corriendo las consultas. Con una hora de curso
en una placa de 6 GB, el chico pasó de 80 a 94 en las preguntas comunes y de 71 a 89 en las difíciles, a
la altura del grande sin curso. En la base nueva que probamos gana el tamaño: el grande sin curso saca 86
y el chico con curso, 62. Y al grande el curso no le conviene: lo mejora en el examen público, pero
mostrarle tres ejemplos rinde casi lo mismo sin entrenar, y más en la base nueva. Una página muestra las 300 preguntas con sus respuestas de antes y de después, y el chico contesta en vivo.
Está en marcha: sigue publicarlo. El recorrido por el código, pieza por pieza, está en los tours de las
etapas [1](docs/tour-etapa-1.md), [2](docs/tour-etapa-2.md), [3](docs/tour-etapa-3.md) y [4](docs/tour-etapa-4.md).
