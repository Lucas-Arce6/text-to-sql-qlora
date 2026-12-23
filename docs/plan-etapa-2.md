# Etapa 2: el curso en la RTX 2060 y la nota del "después" (plan de implementación)

> **Para agentes:** usar superpowers:executing-plans (ejecución nativa, como en la etapa 1) tarea por
> tarea, con tests primero. Los pasos usan casillas (`- [ ]`) para seguir el avance.

**Objetivo:** ajustar Qwen3-1.7B con QLoRA (4 bits, fp16) en la RTX 2060, elegir la receta mirando
solo el simulacro, y tomarle los mismos dos exámenes de la etapa 1.

**Arquitectura:** `text2sql/training.py` arma los renglones de estudio (el mismo pedido del examen más
la consulta) y corre el curso con TRL; `train_lora.py` es el programa. `text2sql/model.py` suma
cargar los post-its arriba del modelo, y apagarlos para ver el "antes" sin otro modelo en memoria.
`text2sql/plots.py` dibuja la curva. Rendir y corregir no cambian.

**Stack:** el de la etapa 1, más peft 0.22.0, trl 1.20.0, datasets 5.2.0 (ya instalados) y matplotlib
3.11.2 (ya está en el taller; entra en `requirements.txt`). Ninguna instalación nueva.

**Spec:** `proyectos/p05_sql/docs/diseno.md`

## Medido antes del plan (23/12)
- Los ejemplos son más cortos de lo que se temía: la mitad ocupa menos de 169 fichas, y el más largo
  de 5.000 sorteados, 420.
- Memoria y velocidad (5 pasos, post-its de tamaño 16):

| Tanda | Recalcular en vez de guardar (*checkpointing*) | Pico de memoria | Ejemplos por segundo |
|---|---|---|---|
| **4** | sí | 2,9 GB | 4,5 |
| 8 | sí | 4,1 a 5,1 GB | 4,8 |
| 2 | no | 2,3 GB | 2,9 |
| 4 | no | no entra | |

  Va la de 4: casi tan rápida como la de 8 y con lugar de sobra. 5.000 ejemplos, unos 19 minutos.
- **Dos trampas de TRL:** si no se le dice nada prende bf16 (la 2060 no lo tiene) y rellena cada tanda
  hasta un múltiplo de 128 fichas (15 % más lento acá). Van apagadas a mano.
- **Sin tope, la placa se desborda sin avisar:** en la primera prueba pidió 10,5 GB, Windows le prestó
  memoria común y tardó el doble. Con un tope propio corta con un error claro.

## Decisiones técnicas
- **El renglón de estudio se arma acá, no en TRL:** pedido + consulta + "terminé" (`<|im_end|>`), con
  las mismas funciones que usa el examen. Solo la consulta y el "terminé" llevan nota (`labels`); el
  resto va tapado con -100. Así estudia exactamente con la hoja que después le toman.
- **Un ejemplo que no entra en `max_tokens` se descarta, no se corta:** cortado, enseñaría a dejar las
  consultas por la mitad.
- **Los ejemplos salen en orden del estudio, que ya está mezclado:** los 500 están adentro de los
  5.000. Comparar cantidades compara eso y nada más.
- **El mejor se elige por el error en el simulacro** (500 preguntas), en 5 miradas repartidas. En la
  curva va también la mirada de antes de empezar. En cada mirada se mide igual una muestra fija de 500
  del estudio (corrección de la revisión: el error que informa TRL mientras entrena es de preguntas que
  todavía no estudió, y con una sola pasada nunca mostraría que memoriza).
- **Receta de arranque:** 5.000 ejemplos, una pasada, `rank` 16, `lr` 0,0002 con 5 % de calentamiento
  y bajada suave, tandas de 4 acumuladas de a 4, post-its en todas las capas lineales, sin dropout.
- **Los exámenes se rinden una sola vez, con la receta ya elegida.** Orden escrito de antemano: (1) el
  curso de arranque; (2) las perillas, medidas en el simulacro; (3) gana la de menor error en el
  simulacro, y si la diferencia es menor a 0,01 queda la más barata; (4) recién ahí, el oficial y la
  tienda. Si la tienda no sube, se informa así: no se vuelve a elegir mirando los exámenes.

## Restricciones globales
- Las de la etapa 1 (carpeta autocontenida, versiones fijas, castellano en comentarios, sin azar al
  contestar, tests en CPU y sin internet).
- fp16, nunca bf16. `use_kernels=False`. Nada se sube a ningún lado (`report_to="none"`).
- Perillas en `TrainConfig`, con `--set campo=valor`.
- Post-its en `checkpoints/p05/NOMBRE/`, la historia de cada curso en `runs/p05/training/NOMBRE.json`,
  resumen en `experimentos/p05_despues.md`.
- El examen no cambia: la huella de la hoja tiene que dar `88864f416225` en el oficial, como en el
  "antes".

## Lo que más puede fallar sin que lo note una tarea (Review Focus)
1. **Estudiar con una hoja distinta de la del examen** (falta el bloque vacío de "pensar", sobra un
   salto): test con el tokenizador real, si está en la compu (tarea 1).
2. **No aprender a parar:** si el "terminé" queda tapado, contesta bien y sigue escribiendo. Test: la
   última ficha con nota es el "terminé" (tarea 1).
3. **Que se haya estudiado una pregunta o una tabla del examen:** el programa lo revisa antes de
   arrancar y corta (tarea 1).
4. **Error `nan`:** el curso corta y lo dice, en vez de seguir media hora sin aprender (tarea 2).
5. **Post-its de otro modelo**, o un nombre ya usado: error claro, sin pisar nada (tareas 3 y 4).

## Tareas

### Tarea 1: los renglones de estudio (`text2sql/training.py`, `text2sql/config.py`, `text2sql/model.py`)
**Produce:** `chat_text(tokenizer, messages, thinking=False) -> str` en `model.py`, que usan `answer`
y el estudio; `TrainConfig(examples=5000, epochs=1, rank=16, lr=2e-4, batch_size=4, accumulate=4,
max_tokens=512, looks=5, score_sample=200, seed=0)`; `encode(tokenizer, example, prompt) -> dict` con
`input_ids` y `labels`; `encode_all(tokenizer, examples, prompt, max_tokens) -> list[dict]`;
`pick_study(study, count) -> list[Example]`; `check_unseen(study, exams) -> None`.

- [x] Tests que fallan (`tests/test_p05_training.py`):
  `test_estudia_con_la_misma_hoja_del_examen` (lo tapado, decodificado, es igual a `chat_text`);
  `test_solo_la_consulta_y_el_termine_llevan_nota`; `test_lo_que_no_entra_se_descarta_entero`;
  `test_los_pocos_estan_adentro_de_los_muchos`; `test_pedir_mas_de_los_que_hay_avisa`;
  `test_corta_si_hay_algo_del_examen_en_el_estudio` (misma pregunta, y misma tabla con otras filas);
  `test_con_el_tokenizador_de_verdad` (se saltea si no está). En `test_p05_config.py`: `lr=0`,
  `rank=0` y `looks=0` avisan.
- [x] Implementar, tests en verde, commit.

### Tarea 2: el curso (`text2sql/training.py`)
**Produce:** `Look(step, seen, study, rehearsal, score)`; `train(model, tokenizer, study, rehearsal,
config, folder, score=None) -> Course(looks, best_step, minutes, peak_gb)`, que deja los post-its del
mejor momento en `folder`. `study` y `rehearsal` son renglones ya armados; `score(model) -> float` se
llama en cada mirada si está. `CourseError` cuando da `nan` o no entra en la placa, con qué perilla
tocar.

- [x] Tests que fallan, con un Qwen3 de juguete al azar en CPU:
  `test_solo_cambian_los_post_its` (el modelo de abajo queda igual, número por número);
  `test_el_error_baja_y_hay_una_mirada_antes_de_empezar` (`looks + 1` miradas);
  `test_guarda_el_mejor_momento`; `test_un_nan_corta_y_dice_que_tocar`;
  `test_sin_lugar_en_la_placa_dice_que_tocar`; `test_nunca_bf16`;
  `test_fp16_aprende_en_la_placa` (se saltea sin GPU).
- [x] Implementar con `SFTTrainer` y `LoraConfig(target_modules="all-linear", lora_alpha=2 * rank)`.
- [x] Tests en verde, commit.

### Tarea 3: ponerle y sacarle los post-its (`text2sql/model.py`, `ask.py`)
**Produce:** `ModelConfig.adapter: str = ""`; `load_model` los pega si hay;
`without_adapter(model)`, un contexto que los apaga. `ask.py --set adapter=...` muestra las dos
respuestas, antes y después, con un solo modelo en memoria.

- [x] Tests que fallan: `test_los_post_its_vuelven_iguales_del_disco`;
  `test_apagarlos_devuelve_el_modelo_de_antes`; `test_los_de_otro_modelo_se_rechazan`;
  `test_una_carpeta_sin_post_its_avisa`.
- [x] Implementar, tests en verde, commit.

### Tarea 4: el programa y la curva (`train_lora.py`, `text2sql/plots.py`)
**Produce:** `train_lora.py NOMBRE --set examples=5000 rank=16` → `checkpoints/p05/NOMBRE/` y
`runs/p05/training/NOMBRE.json` (perillas, miradas, minutos, memoria);
`training_curves(records, path)`, un panel por curso, estudio contra simulacro.

- [x] Tests que fallan: de punta a punta con el modelo de juguete; `test_no_pisa_un_curso_hecho`;
  `test_la_curva_se_dibuja`.
- [x] Implementar, prueba corta en la placa (100 ejemplos), commit.

### Tarea 5: entrenar y elegir, mirando solo el simulacro
- [x] El curso de arranque.
- [x] Una perilla por vez, lo demás igual: `examples=500 epochs=10` (las mismas correcciones con pocos
  ejemplos: el síntoma de memorizar), `examples=15000`, `rank=4`, `rank=64`, `lr=0.00002`, `lr=0.002`.
- [x] La nota de cada uno en las 500 del simulacro, contra el "antes" (62). Elegir con la regla de
  arriba y anotarlo con un commit **antes** de rendir.

**La elegida (23/12/2026, antes de rendir los exámenes): `quince-mil`.** Todavía ningún modelo con
curso rindió el oficial ni la tienda.

| curso | qué cambia | error en el simulacro | nota en el simulacro | minutos |
|---|---|---|---|---|
| **`quince-mil`** | 15.000 ejercicios | **0,173** | **75** | 64 |
| `rank-64` | post-its cuatro veces más grandes | 0,187 | 73 | 27 |
| `curso` | la receta de arranque | 0,192 | 73 | 38 (con nota en cada mirada) |
| `rank-4` | post-its cuatro veces más chicos | 0,199 | 70 | 27 |
| `lr-bajo` | correcciones diez veces más suaves | 0,217 | 70 | 27 |
| `lr-alto` | correcciones diez veces más bruscas | 0,234 | 69 | 27 |
| `pocos-10-veces` | 500 ejercicios, diez pasadas | 0,235 | 68 | 27 |

Por la regla: tiene el menor error, y le saca 0,019 a la de arranque y 0,014 a `rank-64`, más que el
margen de 0,01. `rank-64` no le gana a la de arranque por ese margen (0,005).

### Tarea 6: la nota del "después"
- [x] `answer_exam.py quince-mil --exam official shop --set adapter=checkpoints/p05/quince-mil`, una vez.
- [x] `grade_exam.py base base-3 quince-mil` y `grade_exam.py base-3 quince-mil`. Leer los errores uno por uno y
  contar cuáles de los cuatro típicos del "antes" se arreglaron.
- [x] `experimentos/p05_despues.md`: la tabla, las perillas y qué cambió. Commit.

### Tarea 7: cierre
- [x] Todo el taller en verde, `ruff` limpio, revisión del agente `revisor`, botones en
  `.vscode/launch.json`, README, tour en `docs/tour-etapa-2.md`.
- [ ] Exportar a `publico/text-to-sql-qlora`, rama `etapa-2`, PR con la revisión como comentario.
