# text-to-sql-qlora

**A small open LLM (Qwen3-1.7B) fine-tuned on a 6 GB gaming card to turn English questions into SQL. It took
the same exam before and after, and every answer is graded by running the query.**

By **Lucas Arce** · [LinkedIn](https://www.linkedin.com/in/arce-lucas) ·
[See the exam](https://lucas-arce6.github.io/text-to-sql-qlora/) ·
[Model on Hugging Face](https://huggingface.co/Lucas-Arce6/qwen3-1.7b-text-to-sql-qlora) ·
[Resumen en español](#resumen-en-español)

- **From 151 to 183 right out of 200** on public questions that were not in its course: 64 minutes of QLoRA on an
  RTX 2060. That matches a model almost five times its size with no training.
- **On a new database the gain could be luck,** and there size wins. I gave Qwen3-8B the same course too, and
  for that one it is not worth it: three examples in the prompt do about as well, and better on the new database.
- **The course also taught it a bad habit.** The page shows the questions it fixed and the ones it broke.

![The page: the exam is one sheet with 300 questions, each with a tick or a cross. A ruler slides down it, and above the ruler the marks change to the ones the model got after the course: 63 fixed in green, 21 broken in pink. Then someone opens a broken one, a question about customers from Argentina, and sees both queries](docs/media/exam.gif)

*All 300 questions on one sheet. Above the ruler, how the model did after the course; below it, before. The course
fixed 63 and broke 21. [Watch it answering live on an RTX 2060](docs/media/live.mp4) (video).*

**[▶ Open the whole exam in your browser](https://lucas-arce6.github.io/text-to-sql-qlora/)**: 300 questions with what
each model answered before and after. Those answers are recorded, because the model needs a GPU. To ask it
your own questions, [run it](#run-it).

PyTorch · Transformers, PEFT, TRL and bitsandbytes (QLoRA in fp16) · FastAPI · SQLite · GitHub Actions ·
plain JavaScript.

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

Python 3.13 and an NVIDIA GPU with 6 GB. Without a GPU, `python serve.py --recorded` opens the page with the
answers both models gave in the exam.

```bash
pip install -r requirements.txt --extra-index-url https://download.pytorch.org/whl/cu132
hf download Lucas-Arce6/qwen3-1.7b-text-to-sql-qlora --local-dir checkpoints/p05/quince-mil    # 67 MB
python serve.py               # the page, with the model answering live: http://127.0.0.1:8000
```

The first time, it downloads Qwen3-1.7B (3.8 GB). To do the whole thing yourself, exam and course included:

```bash
python get_data.py                                    # 33 MB; writes data/p05/
python answer_exam.py base --exam official shop
python answer_exam.py base-3 --exam official shop --set shots=3
python train_lora.py my-course --set examples=15000   # the course: about an hour
python answer_exam.py my-course --exam official shop --set adapter=checkpoints/p05/my-course
python grade_exam.py base base-3 my-course
python ask.py --set adapter=checkpoints/p05/my-course     # ask it anything, before and after
python -m pytest
```

The page (`text2sql/app/`) keeps one copy of the model on the GPU, about 2.4 GB, and turns the adapter off and on
to answer as before and as after the course. The exam it shows is `exam.json`,
which `record_exam.py` built by grading the answer sheets of both models.

The 8B does not fit in 6 GB, so it studies in [`colab/train_8b.ipynb`](colab/train_8b.ipynb).
`python colab/pack.py` builds the notebook and the zip it asks for. Colab can close a free session at any
time, so the course saves its state to Google Drive every 100 steps and *Run all* picks it up from there.
It happened here: the session was cut at step 709 of 938 and the course went on from 700 a day later.

## Credits

[Qwen3-1.7B](https://huggingface.co/Qwen/Qwen3-1.7B) and
[Qwen3-8B](https://huggingface.co/Qwen/Qwen3-8B) (Apache 2.0) ·
[gretelai/synthetic_text_to_sql](https://huggingface.co/datasets/gretelai/synthetic_text_to_sql)
(Apache 2.0). The code is [MIT](LICENSE), and the adapter is Apache 2.0, like the model it goes on.
The page is set in [Archivo](https://github.com/Omnibus-Type/Archivo),
[Courier Prime](https://github.com/quoteunquoteapps/CourierPrime) and
[Reenie Beanie](https://github.com/google/fonts/tree/main/ofl/reeniebeanie) (SIL Open Font License, kept next to
[the fonts](text2sql/app/static/fonts)).
Built with [Claude Code](https://claude.com/claude-code): I direct, review the results and decide; Claude
writes the code.

## Resumen en español

Dos modelos abiertos, uno chico y uno grande, hacen el mismo curso corto (QLoRA) para pasar preguntas en
inglés a SQL. El mismo examen antes y después, corregido corriendo las consultas. Con una hora de curso
en una placa de 6 GB, el chico pasó de 80 a 94 en las preguntas comunes y de 71 a 89 en las difíciles, a
la altura del grande sin curso. En la base nueva que probamos gana el tamaño: el grande sin curso saca 86
y el chico con curso, 62. Y al grande el curso no le conviene: lo mejora en el examen público, pero
mostrarle tres ejemplos rinde casi lo mismo sin entrenar, y más en la base nueva.

[Una página](https://lucas-arce6.github.io/text-to-sql-qlora/) muestra las 300 preguntas con sus respuestas de antes y
de después, y tiene botón a castellano. El modelo ajustado está en
[Hugging Face](https://huggingface.co/Lucas-Arce6/qwen3-1.7b-text-to-sql-qlora); con una placa de 6 GB, `serve.py` lo pone a
contestar en vivo. El recorrido por el código, pieza por pieza, está en los tours de las etapas
[1](docs/tour-etapa-1.md), [2](docs/tour-etapa-2.md), [3](docs/tour-etapa-3.md) y [4](docs/tour-etapa-4.md).
