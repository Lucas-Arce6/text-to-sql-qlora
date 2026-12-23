# The two exams

Both exams were closed (committed) **before any model answered them**, and they do not change.

| Exam | Questions | Where they come from |
|---|---|---|
| `official.jsonl` | 200: 100 drawn from all usable questions, 100 drawn from the hard ones | The test split of [gretelai/synthetic_text_to_sql](https://huggingface.co/datasets/gretelai/synthetic_text_to_sql) (Apache 2.0), revision `740ab23` |
| `shop.jsonl` | 100: 50 easy, 50 hard | Written for this project, about an invented coffee shop (`text2sql/shop.py`) |

"Hard" means the reference query joins tables, groups rows or nests another query.

## Why the official exam had to be reviewed

The dataset was written by another AI and its answer key has mistakes: some reference queries do not
answer their question. Grading against a wrong key measures nothing, so every drawn question was
read, one by one, against the rules below. **The reviewer was Claude, not a person.** Rejected
questions were dropped, never rewritten, and the next one in the same random draw took their place.
They are all in `discarded.jsonl` with the reason.

| Half | Read | Kept | `ambiguous` | `hidden_form` | `wrong_key` | `missing_data` |
|---|---|---|---|---|---|---|
| Common | 156 | 100 | 14 | 19 | 15 | 8 |
| Hard | 181 | 100 | 25 | 21 | 27 | 8 |

The hard draw skips the first 200 places of the common one, so no question appears twice. Many of
the databases are tiny (some tables have a single row), so a wrong query can be right by luck. That
helps the model before and after training alike, and it is one reason to look at the shop exam too.

## The rules

A question stays only if all of these hold. When in doubt, it goes out.

1. **The query answers the question.** It returns what is asked, filters by everything the question
   mentions, and adds no filter the question does not mention. (`wrong_key`)
2. **There is one reasonable reading.** Two careful people would return the same information: what
   to count, which rows, how many. (`ambiguous`)
3. **The tables can answer it.** The data needed is there, and the values in the question can be
   matched to the ones in the tables. (`missing_data`)
4. **The form is fair.** The reference does not round, format, or limit in a way the question does
   not say. Extra columns in the reference that the question does not ask for also break this rule.
   (`hidden_form`)

Automatic checks run first: the query only reads, runs on SQLite, returns something other than
nothing, all nulls or a single 0, and has no hidden tie.

**En castellano:** los dos exámenes se cerraron antes de que un modelo los contestara. Las preguntas
del oficial las revisó Claude una por una con estas cuatro reglas, porque la hoja de respuestas
original tiene errores. Las descartadas están en `discarded.jsonl`, con su motivo.
