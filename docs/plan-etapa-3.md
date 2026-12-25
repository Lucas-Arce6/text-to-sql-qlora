# Etapa 3: el grande en Google Colab y la tabla completa (plan de implementación)

> **Para agentes:** usar superpowers:executing-plans (ejecución nativa, como en las etapas 1 y 2) tarea
> por tarea, con tests primero. Los pasos usan casillas (`- [ ]`) para seguir el avance.

**Objetivo:** darle a Qwen3-8B el mismo curso que al chico, en una placa T4 gratis de Google Colab, y
tomarle los mismos dos exámenes antes y después.

**Arquitectura:** un cuaderno (`colab/train_8b.ipynb`) corre los mismos programas de las etapas 1 y 2.
El código viaja en un `.zip` que arma `colab/pack.py`. El curso aprende a **guardar la partida** cada
tanto en el Drive de Lucas y a seguir desde ahí, porque Colab puede cortar la sesión. Las respuestas
vuelven a la compu y se corrigen con el corrector de siempre.

**Stack:** el de la etapa 2, con las mismas versiones. En Colab, el PyTorch que ya trae (2.14.1 con
CUDA). Ninguna instalación nueva en la compu.

**Spec:** `proyectos/p05_sql/docs/diseno.md`

## Medido o averiguado antes del plan (23/12)
- **La hoja es la misma para los dos modelos:** las 300 preguntas dan exactamente las mismas fichas con
  el tokenizador del 1,7B y con el del 8B. La más larga ocupa 501.
- **El curso del chico tardó 64 minutos** en la 2060. El grande tiene 4,8 veces más números y la T4 es
  una placa parecida: **entre 5 y 8 horas, estimado, no medido**. Colab gratis no promete tanto seguido.
  Por eso la partida guardada es lo central de esta etapa.
- Colab trae Python 3.13 y las mismas versiones de peft y accelerate. Hay que ponerle transformers, trl,
  datasets y bitsandbytes.
- El Colab CLI oficial de Google no anda en Windows: el cuaderno se corre desde el navegador.
- El `.zip` con los ejercicios adentro pesa unos 6,5 MB.

## Decisiones técnicas
- **La receta no se toca:** la de `quince-mil` (15.000 ejercicios, una pasada, `rank` 16, `lr` 0,0002,
  tandas de 4 de a 4). Se eligió con el chico. Si al grande se le buscara una propia, la tabla
  compararía dos cosas a la vez: el tamaño y la receta.
- **El libro tampoco:** tiene el vicio de cruzar tablas de más, ya anotado en la etapa 2. Se decide acá,
  antes de rendir: mismo libro para los dos, y se mira si el grande también se lo pega.
- **Cada examen se rinde una sola vez:** `grande-base`, `grande-base-3` (con 3 casos a la vista) y
  `grande` (después del curso). Sin nota en el camino (`score_sample=0`): cuesta tiempo de placa.
- **Una partida vale si está entera.** Al guardarla se anota qué archivos tiene y cuánto pesa cada uno.
  Drive sube los archivos de a uno y sin orden: si la sesión muere a mitad de la subida, esa partida se
  saltea y se usa la anterior. Por eso se conservan tres. Si ninguna está entera, el programa frena y no
  borra nada.
- **Correr el cuaderno de nuevo siempre es seguro:** lo que ya está hecho se saltea.
- Si en la T4 no entra o va mucho más lento que lo estimado: Unsloth, y después Qwen3-4B (el orden del
  diseño). No se paga nada sin preguntar.

## Restricciones globales
- Las de la etapa 2 (fp16, nunca bf16; `use_kernels=False`; `report_to="none"`; castellano en
  comentarios; tests en CPU y sin internet).
- Modelo: `Qwen/Qwen3-8B`, versión `b968826d9c46dd6066d109eabc6255188de91218`.
- Huellas de la hoja: oficial `88864f416225`, tienda `57055fa4c9aa`; con 3 casos, `e57b63effea1` y
  `d3379e0e5c99`. Si en Colab dan otra cosa, no se rinde.
- Un curso guardado y seguido tiene que dar lo mismo que uno sin cortes.

## Lo que más puede fallar sin que lo note una tarea (Review Focus)
1. **Una partida a medio subir:** se saltea y se usa la anterior (tarea 1).
2. **Seguir con otras perillas:** corta y dice cuál cambió (tarea 2).
3. **Olvidarse `--resume` con una partida guardada:** no la borra; avisa (tarea 2).
4. **Quedarse sin memoria en la hora 4:** el error no se lleva puesta la partida (tarea 2).
5. **Un paso del cuaderno falla y los siguientes siguen igual:** el cuaderno se frena ahí (tarea 4).

## Tareas

### Tarea 1: guardar la partida y seguir (`text2sql/training.py`, `text2sql/config.py`)
**Produce:** `TrainConfig.save_every: int = 0` (cada cuántas correcciones; 0, nunca);
`saved_game(folder: Path) -> Path | None`, la última partida entera; `train(..., resume: bool = False)`,
que sigue desde ella si hay. `Watcher` guarda y recupera miradas, mejor momento, minutos y memoria en
`checkpoint-N/watcher.json`, y cada 5 minutos avisa por dónde va y cuánto falta.

- [x] Tests que fallan (`tests/test_p05_resume.py`): `test_cortado_y_seguido_da_lo_mismo` (mismas miradas,
  mismo mejor momento y mismos post-its que sin cortes, cortando a mitad de una pasada);
  `test_una_partida_a_medio_subir_no_cuenta` (falta un archivo; un archivo más corto);
  `test_seguir_sin_partida_empieza_de_cero`; `test_cortado_justo_al_final_no_repite_nada`;
  `test_quedan_tres_partidas`; `test_en_la_placa_tambien` (se saltea sin GPU);
  `test_avisa_por_donde_va`. En `test_p05_config.py`: `save_every=-1` avisa.
- [x] Implementar con `save_strategy="steps"`, `save_total_limit=3` y `resume_from_checkpoint`.
- [x] Tests en verde, commit.

### Tarea 2: `train_lora.py --resume`
**Produce:** con `--resume`: si el curso está terminado, lo dice y sale bien; si hay partida, sigue; si no,
empieza. La carpeta `NOMBRE-a-medias` lleva `settings.json` con las perillas.

- [x] Tests que fallan (`tests/test_p05_train_lora.py`): `test_seguir_un_curso_cortado`;
  `test_seguir_uno_terminado_no_hace_nada`; `test_seguir_con_otras_perillas_avisa`;
  `test_sin_resume_no_borra_una_partida`; `test_un_error_no_borra_la_partida`;
  `test_al_terminar_no_quedan_partidas`.
- [x] Implementar, tests en verde, commit.

### Tarea 3: `answer_exam.py --once` y la hoja congelada
**Produce:** `--once` saltea lo ya rendido, y no carga el modelo si no queda nada. `PAPERS`, las huellas
esperadas: rendir el oficial o la tienda con la hoja de fábrica y otra huella corta antes de cargar el
modelo.

- [x] Tests que fallan (`tests/test_p05_answer_exam.py`): `test_once_no_rinde_dos_veces`;
  `test_la_hoja_es_la_del_antes` (las cuatro huellas); `test_otra_hoja_corta_antes_de_cargar`.
- [x] Implementar, tests en verde, commit.

### Tarea 4: el paquete y el cuaderno (`colab/pack.py`, `colab/requirements.txt`, `colab/train_8b.ipynb`)
**Produce:** `python colab/pack.py` deja en `runs/p05/colab/` el `.zip` y el cuaderno. El cuaderno: placa y
Drive, paquete (lo busca en Drive; si no está, lo pide), librerías, tests, antes, curso, después, nota, y
soltar la placa. Su `run(orden)` muestra la salida, la copia a `colab-log.txt` en Drive y corta si falla.

- [x] Tests que fallan (`tests/test_p05_colab.py`): `test_el_paquete_trae_lo_justo` (código, exámenes,
  tests y ejercicios; nada de `checkpoints`, `runs` ni `docs`); `test_las_versiones_son_las_mismas`;
  `test_el_cuaderno_pide_una_t4_y_no_trae_salidas`; `test_las_ordenes_del_cuaderno_existen` (cada orden
  pasa por el lector de argumentos de su programa); `test_un_paso_que_falla_frena_el_cuaderno`.
- [x] Implementar, tests en verde, commit.

### Tarea 5: el ensayo general en la compu
- [x] Descomprimir el paquete en una carpeta vacía y correr las celdas ahí, con un Drive de mentira, el
  modelo de 1,7B y un curso de 96 ejercicios: cortarlo por la mitad y correr todo de nuevo.
- [x] En la 2060: cortado y seguido, contra el mismo curso sin cortes.
  Da casi lo mismo, no idéntico: en 6 correcciones, el error del simulacro se separó 0,0007 después del
  corte y 0,0002 al final. Dos cursos sin cortes también difieren un poco entre sí (0,0001).
- [x] Revisión del agente `revisor`, arreglos, commit.

### Tarea 6: Colab
- [x] Antes, medir sin tocar los exámenes: modelo solo, 6,1 GB; pico del curso, 7,5 GB; unos 14,5 segundos
  por corrección, o sea unas 4 horas y media. Aparecieron dos diferencias con la compu, ya arregladas: el
  SQLite de Colab (3.45.1) no lee `31_191_000`, y un test confundía un modelo bajado a medias con uno
  entero. Las 15.500 hojas (estudio y simulacro) dan la misma huella en las dos máquinas: `584fb0dee3d8`.
- [x] Correr el cuaderno. Mirar en los primeros minutos la velocidad y la memoria: si no entra o el curso
  pasa de 10 horas, frenar y decidir.
  Primera sesión, noche del 23/12: 234 tests bien, los cuatro exámenes de antes rendidos, 7,9 GB de pico y
  14,7 segundos por corrección. Colab cortó en la corrección 709, después de 3 h 16 de curso, y no da otra
  placa gratis por ahora. Error del simulacro: 0,904 al empezar, 0,170, 0,165 y 0,159 con 9.008 ejercicios.
  Se sigue desde la partida 700.
  Segunda sesión, 25/12 a las 3:43: siguió desde la 700 y terminó a las 4:52. En total 4 h 10 de curso.
  Simulacro final: 0,150. El examen de después, rendido una sola vez.
- [x] Traer las respuestas a `runs/p05/answers/` y la historia a `runs/p05/training/`.

### Tarea 7: la tabla, el tour y el PR
- [x] Corregir en la compu; la tabla completa y cuánto puede ser suerte, también del chico al grande.
- [x] Leer los errores: ¿el grande también cruza tablas de más? Sí, más suave: de 1 a 7 de 65.
- [x] `experimentos/p05_grande.md`, `docs/tour-etapa-3.md`, README, `launch.json`.
- [x] Exportar al repo `text-to-sql-qlora`, rama `etapa-3`, y PR.
- [ ] Con Lucas: un resumen corto de qué se construyó y cómo salió, y su OK para el merge. Sin perillas ni
  chequeo: el 24/12 pidió más implementación y menos estudio. El ensayo de cortar el curso es opcional.
