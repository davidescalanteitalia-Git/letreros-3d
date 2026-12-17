# Corte escalonado y medida exterior objetivo Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Que el corte de una placa/caja de luz con varias líneas de texto pase
por un hueco entre letras en cada línea (no por una letra), y que el usuario
pueda pedir una medida exterior objetivo (ancho × alto) que el motor resuelva
solo (altura de letra + margen).

**Architecture:** `Letra` lleva ahora el rango Y de cada línea de texto
(`renglones`), calculado una vez en `conjunto.py` y reutilizado tanto por
`conjunto.placa()` como por `caja_luz.construir_caja_luz()`. `division.py`
gana un camino nuevo que, cuando hay más de un renglón, corta cada uno por su
cuenta (reusando la búsqueda de "sección más estrecha" ya existente) forzando
el mismo número de piezas en todos, y une las franjas resultantes en regiones
de borde escalonado. Para la medida objetivo, un módulo nuevo mide el
contorno en 3 puntos de prueba (altura, margen) y resuelve el sistema lineal
2×2 exacto antes de construir el letrero de verdad.

**Tech Stack:** Python 3.14, shapely 2, manifold3d, pytest (igual que el resto
del motor; sin dependencias nuevas).

**Spec:** `docs/superpowers/specs/2026-12-17-corte-escalonado-design.md`

## Global Constraints
- No romper ninguna de las 255 pruebas actuales (224 motor + 31 servidor).
- Español en código, mensajes, avisos y commits.
- Todo en mm; mallas siempre manifold; cada pieza dentro de la cama.
- Rama `feat/corte-escalonado` (ya creada desde `main`); commits pequeños,
  un commit por tarea; PR al final, sin fusionar ni desplegar.
- Sin cambios a `config/PERFIL_A2L_PETG.md` ni a infraestructura.

## Review Focus
- Letrero de una sola línea (o `renglones` vacío/con 1 elemento): el camino
  nuevo no debe cambiar el resultado de hoy — mismo plan, mismas regiones.
- Dos líneas cuyos huecos entre letras caen en x muy distintos (caso
  "APERTO/BENVENUTO" del diseño): cada corte debe caer en material vacío de
  SU línea, aunque eso signifique que la otra línea se corte lejos de su
  propio hueco óptimo si fuera necesario para mantener el mismo número de
  piezas — no debe nunca partir una letra por la mitad.
- Forzar el mismo número de cortes en una línea que, por su ancho, no tiene
  sitio para tantos sin astillas (< 6 mm): debe avisar (`avisos`), no lanzar
  excepción ni producir una pieza inválida.
- Medida exterior objetivo que pide un margen negativo (ancho/alto objetivo
  más pequeño que el texto a la altura mínima): debe avisar y no construir
  con margen negativo (usar 0 como piso).
- `placa_forma="ondulada"` con medida objetivo: el festoneado no es
  perfectamente lineal con el margen; la segunda pasada de refinamiento debe
  dejarlo dentro de ~1 mm del objetivo, y si no, avisar en vez de fallar
  silenciosamente.

---

### Task 1: `Letra.renglones` y el cálculo compartido por línea

**Files:**
- Modify: `motor/letreros_motor/texto.py` (campo nuevo en `Letra`)
- Modify: `motor/letreros_motor/conjunto.py` (helper + uso en `placa()`)
- Modify: `motor/letreros_motor/caja_luz.py` (uso en `construir_caja_luz()`)
- Test: `motor/tests/test_v11.py`

**Interfaces:**
- Produce: `Letra.renglones: tuple[tuple[float, float], ...] = ()` (campo
  nuevo, por defecto vacío = sin información de líneas).
- Produce: `conjunto.renglones_de(unidades: list[Letra]) -> tuple[tuple[float, float], ...]`
  — un rango `(y_min, y_max)` por valor distinto de `u.linea` presente en
  `unidades`, ordenados de arriba hacia abajo (y_max descendente). Si todas
  las unidades están en la misma línea, devuelve una tupla de longitud 1.

- [ ] **Step 1: Escribir la prueba que falla**

```python
# motor/tests/test_v11.py
def test_renglones_de_agrupa_por_linea():
    from letreros_motor.conjunto import renglones_de
    from letreros_motor.texto import Letra
    from shapely.geometry import MultiPolygon, box
    arriba = Letra(1, "A", MultiPolygon([box(0, 100, 20, 140)]), 0, linea=0)
    abajo = Letra(2, "B", MultiPolygon([box(0, 0, 20, 40)]), 0, linea=1)
    rengs = renglones_de([arriba, abajo])
    assert len(rengs) == 2
    assert rengs[0][0] > rengs[1][1]  # el renglón de arriba va primero y no se solapa con el de abajo
```

- [ ] **Step 2: Ejecutar y comprobar que falla**

Run: `PYTHONPATH=motor pytest motor/tests/test_v11.py::test_renglones_de_agrupa_por_linea -v`
Expected: FAIL (`ImportError` o `AttributeError`: `renglones_de` no existe)

- [ ] **Step 3: Añadir el campo y el helper**

En `texto.py`, añadir `renglones: tuple = ()` al final de los campos con
valor por defecto de `Letra` (junto a `salida`). En `conjunto.py`, añadir
`renglones_de(unidades)` agrupando por `u.linea`, calculando
`min`/`max` de `u.forma.bounds[1]`/`[3]` por grupo, y devolviendo la tupla
ordenada por `y_max` descendente.

- [ ] **Step 4: Ejecutar y comprobar que pasa**

Run: `PYTHONPATH=motor pytest motor/tests/test_v11.py::test_renglones_de_agrupa_por_linea -v`
Expected: PASS

- [ ] **Step 5: Usar el helper en `placa()` y `construir_caja_luz()`**

En `conjunto.placa()`, al construir `Letra(0, "base", contorno, contorno.bounds[0])`
añadir `renglones=renglones_de(unidades)`. En `caja_luz.construir_caja_luz()`,
igual para `Letra(1, "caja", contorno, contorno.bounds[0])`, importando
`renglones_de` desde `.conjunto` (ya importa `contorno_placa` de ahí).

- [ ] **Step 6: Ejecutar toda la batería para comprobar que no rompió nada**

Run: `PYTHONPATH=motor pytest -q motor/tests servidor/tests`
Expected: 255 passed (más la nueva de este paso)

- [ ] **Step 7: Commit**

```bash
git add motor/letreros_motor/texto.py motor/letreros_motor/conjunto.py motor/letreros_motor/caja_luz.py motor/tests/test_v11.py
git commit -m "motor: Letra.renglones y renglones_de() por línea de texto"
```

---

### Task 2: Corte escalonado en `division.planificar`

**Files:**
- Modify: `motor/letreros_motor/division.py`
- Test: `motor/tests/test_v11.py`

**Interfaces:**
- Consumes: `renglones_de()` de Task 1 (tupla de rangos Y).
- Modifica: `planificar(forma: MultiPolygon, cama, macizo: bool, holgura: float, puntos, renglones: tuple = ()) -> Plan`
  — nuevo parámetro opcional al final; con `renglones` vacía o de longitud
  ≤ 1 el comportamiento es idéntico al de hoy.
- Produce: `_plan_1d_escalonado(forma, lim, macizo, holgura, evitar_x, renglones) -> tuple[list, list, list]`
  — misma forma de retorno que `_plan_1d` (cortes representativos, regiones,
  hembras), pero con las franjas de cada renglón cortadas de forma
  independiente y unidas por columna.
- Modifica: `empalmes(huecos, juntas, holgura) -> list[MultiPolygon]` para
  aceptar juntas cuyo `LineString` tenga más de 2 puntos (trazo escalonado).

- [ ] **Step 1: Escribir la prueba que falla (caso "APE|RTO" / "BENV|ENUTO")**

```python
# motor/tests/test_v11.py
def test_planificar_escalonado_no_corta_letras():
    """Una forma con dos renglones cuyos huecos entre letras caen en x
    distintos: el corte de cada renglón debe caer en SU hueco, no en material."""
    from shapely.geometry import MultiPolygon, box
    from letreros_motor.division import planificar

    # Renglón de arriba: dos bloques (letras) con un hueco en x=71..73.
    arriba = [box(0, 100, 71, 140), box(73, 100, 150, 140)]
    # Renglón de abajo: hueco en x=77..79 (desplazado respecto al de arriba).
    abajo = [box(0, 0, 77, 40), box(79, 0, 150, 40)]
    forma = MultiPolygon([*arriba, *abajo])
    renglones = ((100.0, 140.0), (0.0, 40.0))

    # cama=(90,400,325) con macizo=True → lim = 90 - 2 (margen) - 8 (cola) = 80 mm;
    # ancho total 150 mm → un corte, con 10 mm de margen de búsqueda [70, 80]
    # donde caen los dos huecos (en x distintos).
    plan = planificar(forma, cama=(90.0, 400.0, 325.0), macizo=True, holgura=0.25,
                       puntos=[], renglones=renglones)

    for region in plan.regiones:
        interseccion_arriba = region.intersection(MultiPolygon(arriba))
        interseccion_abajo = region.intersection(MultiPolygon(abajo))
        # cada región debe o no tocar cada bloque, o cubrirlo entero: nunca
        # partirlo por la mitad.
        for bloque in [*arriba, *abajo]:
            trozo = region.intersection(bloque)
            assert trozo.is_empty or trozo.area > bloque.area - 1.0
```

- [ ] **Step 2: Ejecutar y comprobar que falla**

Run: `PYTHONPATH=motor pytest motor/tests/test_v11.py::test_planificar_escalonado_no_corta_letras -v`
Expected: FAIL (`TypeError`: `planificar()` no acepta `renglones`, o la
aserción falla porque hoy corta con un único x)

- [ ] **Step 3: Implementar `_plan_1d_escalonado` y cablearlo en `planificar`**

En `planificar`, cuando `lim = limite_ancho(...) > 0` (cabe en una fila por
alto) y `len(renglones) > 1`, llamar a `_plan_1d_escalonado(forma, lim,
macizo, holgura, evitar_x, renglones)` en vez de `_plan_1d(forma, lim, ...)`;
el resto de `planificar` (nombres, `juntas`, retorno de `Plan`) sigue igual.

Algoritmo de `_plan_1d_escalonado` (fijar este, no hay una forma "obvia"
única):
1. `minx, _, maxx, _ = forma.bounds`; si `maxx - minx <= lim`, devolver como
   `_plan_1d` el caso trivial (una sola franja, sin cortes).
2. Igual que `_plan_1d`, buscar el primer `n` (empezando en
   `max(2, ceil((maxx-minx)/lim))`, incrementando si falla) para el que
   **todos** los renglones acepten `n` piezas:
   para cada `(y0, y1)` en `renglones`, recortar `forma` a una franja que
   llegue hasta la mitad del hueco con el renglón vecino (`box(minx-60,
   y0-margen_inferior, maxx+60, y1+margen_superior)`, donde el margen hacia
   cada vecino es la mitad de la distancia a su `y0`/`y1`; hacia afuera,
   `60` como ya hace `_plan_1d`), y llamar a
   `_elegir_cortes(franja_renglon, minx, maxx, lim, n, evitar_x)`. Si algún
   renglón devuelve `None`, pasar a `n + 1` (tope 6 intentos, igual que
   `_plan_1d`; si se agota, `ErrorEntrada` igual que hoy).
3. Con los cortes de cada renglón ya elegidos para ese `n`, construir las
   regiones de cada renglón con `_regiones(franja_renglon, cortes_renglon,
   macizo, holgura)` (función ya existente, reusada tal cual) y unir
   (`unary_union`) la región/hembra de la columna `j` de cada renglón para
   obtener la región/hembra final de esa columna (una franja por columna,
   con el borde escalonado donde los `x` difieren entre renglones).
4. Devolver `(cortes, regiones, hembras)` con `cortes` = los cortes del
   renglón más ancho (el que fijó `n`), solo para etiquetar — las regiones
   ya llevan el escalón real.
5. Si algún renglón no tiene sitio para `n` piezas sin astilla incluso en el
   último intento, en vez de `ErrorEntrada` añadir (vía un `avisos: list`
   que `_plan_1d_escalonado` recibe por referencia o devuelve como cuarto
   elemento) un aviso y usar el mejor corte que `_elegir_cortes` haya
   encontrado aunque deje una astilla, para no reventar la construcción.

- [ ] **Step 4: Generalizar `empalmes()` para un trazo escalonado**

Sustituir la construcción actual de `zona_caja` (si `x1-x0 < 1e-6` → vertical,
si no → horizontal) por `seg.buffer(EMPALME_ANCHO / 2, cap_style=2)`
intersecado con `huecos` — un `LineString` recto produce el mismo rectángulo
de antes; uno con 4 puntos (vertical-horizontal-vertical del escalón)
produce la banda correcta siguiendo el trazo real.

- [ ] **Step 5: Ejecutar y comprobar que la prueba de Task 2 pasa**

Run: `PYTHONPATH=motor pytest motor/tests/test_v11.py -v`
Expected: PASS

- [ ] **Step 6: Ejecutar toda la batería**

Run: `PYTHONPATH=motor pytest -q motor/tests servidor/tests`
Expected: 255 passed + las nuevas de este plan (ninguna regresión en las
pruebas de `empalmes`/división existentes, p. ej. `test_v05.py`,
`test_v08.py` si tocan empalmes)

- [ ] **Step 7: Commit**

```bash
git add motor/letreros_motor/division.py motor/tests/test_v11.py
git commit -m "motor: corte escalonado por línea en division.planificar"
```

---

### Task 3: Enchufar `renglones` en la construcción real y prueba de extremo a extremo

**Files:**
- Modify: `motor/letreros_motor/estructuras.py`
- Test: `motor/tests/test_v11.py`

**Interfaces:**
- Consumes: `Letra.renglones` (Task 1), `planificar(..., renglones=)` (Task 2).

- [ ] **Step 1: Escribir la prueba de extremo a extremo que falla**

```python
# motor/tests/test_v11.py
def test_letrero_dos_lineas_no_corta_letras_reales():
    """Letrero de dos líneas real (tipo APERTO/BENVENUTO) dividido para la
    cama de la A2L: ninguna pieza debe partir una letra por la mitad."""
    from letreros_motor.diseno import Diseno, validar
    from letreros_motor.proyecto import generar_letrero
    d, _ = validar(Diseno(texto="APERTO\nBENVENUTO", altura=110, estructura="caja",
                          conjunto="placa", fuente="bebas-neue"))
    proyecto = generar_letrero(d)
    base = next(r for r in proyecto.resultados if r.letra.caracter == "base")
    # Cada pieza de la placa, recortada a la silueta real de las letras, debe
    # coincidir en área con la unión de letras que contiene (sin astillas de
    # una letra partida entre dos piezas).
    ...
```

(El implementador fija el resto de la aserción con el mismo criterio de
Task 2 — Step 1: para cada letra real del letrero, su forma debe quedar
entera dentro de una sola pieza de la placa, no repartida entre dos.)

- [ ] **Step 2: Ejecutar y comprobar que falla**

Run: `PYTHONPATH=motor pytest motor/tests/test_v11.py::test_letrero_dos_lineas_no_corta_letras_reales -v`
Expected: FAIL (hoy `_dividir` no pasa `renglones` a `planificar`)

- [ ] **Step 3: Pasar `renglones` en `_dividir`**

En `estructuras._dividir`, cambiar la llamada
`plan = planificar(forma, d.cama, macizo, d.holgura, puntos)` a
`plan = planificar(forma, d.cama, macizo, d.holgura, puntos, renglones=getattr(letra, "renglones", ()))`.

- [ ] **Step 4: Ejecutar y comprobar que pasa**

Run: `PYTHONPATH=motor pytest motor/tests/test_v11.py -v`
Expected: PASS

- [ ] **Step 5: Ejecutar toda la batería**

Run: `PYTHONPATH=motor pytest -q motor/tests servidor/tests`
Expected: todo en verde

- [ ] **Step 6: Commit**

```bash
git add motor/letreros_motor/estructuras.py motor/tests/test_v11.py
git commit -m "motor: usar renglones de la letra al dividir piezas"
```

---

### Task 4: Campos `Diseno` para la medida exterior objetivo

**Files:**
- Modify: `motor/letreros_motor/diseno.py`
- Test: `motor/tests/test_v11.py`

**Interfaces:**
- Produce: `Diseno.ancho_objetivo_mm: float = 0.0`, `Diseno.alto_objetivo_mm: float = 0.0`
  (0 = desactivado, se usa `altura` como hoy).
- Produce: entradas en `_RANGOS` — `(50.0, 2000.0)` para cada uno (igual
  orden de magnitud que `cama`) — y en `_NOMBRES` ("Ancho exterior objetivo
  (mm)", "Alto exterior objetivo (mm)") siguiendo el patrón de los campos
  existentes.
- Modifica: `validar()` — si solo uno de los dos está activo (> 0) y el otro
  es 0, aviso "Pon ancho Y alto objetivo (o ninguno): con uno solo no hay
  bastante para resolver la altura y el margen." y se desactivan los dos
  (vuelven a 0) para esa construcción.

- [ ] **Step 1: Escribir la prueba que falla**

```python
# motor/tests/test_v11.py
def test_medida_objetivo_requiere_los_dos_campos():
    from letreros_motor.diseno import Diseno, validar
    d, avisos = validar(Diseno(texto="HOLA", ancho_objetivo_mm=600.0))
    assert d.ancho_objetivo_mm == 0.0 and d.alto_objetivo_mm == 0.0
    assert any("ancho Y alto objetivo" in a for a in avisos)
```

- [ ] **Step 2: Ejecutar y comprobar que falla**

Run: `PYTHONPATH=motor pytest motor/tests/test_v11.py::test_medida_objetivo_requiere_los_dos_campos -v`
Expected: FAIL (`TypeError`: `ancho_objetivo_mm` no es un campo de `Diseno`)

- [ ] **Step 3: Añadir los campos, rangos, nombres y la validación cruzada**

- [ ] **Step 4: Ejecutar y comprobar que pasa**

Run: `PYTHONPATH=motor pytest motor/tests/test_v11.py::test_medida_objetivo_requiere_los_dos_campos -v`
Expected: PASS

- [ ] **Step 5: Ejecutar toda la batería**

Run: `PYTHONPATH=motor pytest -q motor/tests servidor/tests`
Expected: todo en verde

- [ ] **Step 6: Commit**

```bash
git add motor/letreros_motor/diseno.py motor/tests/test_v11.py
git commit -m "motor: campos ancho_objetivo_mm / alto_objetivo_mm en Diseno"
```

---

### Task 5: Resolver la altura y el margen a partir de la medida objetivo

**Files:**
- Create: `motor/letreros_motor/medida_objetivo.py`
- Modify: `motor/letreros_motor/proyecto.py`
- Test: `motor/tests/test_v11.py`

**Interfaces:**
- Consumes: `Diseno.ancho_objetivo_mm` / `alto_objetivo_mm` (Task 4),
  `texto.maquetar(...)`, `conjunto.contorno_placa(formas, d)`.
- Produce: `resolver(d: Diseno) -> tuple[Diseno, list[str]]` — si los dos
  campos objetivo están activos, devuelve una copia de `d` con `altura` y
  `placa_margen` ajustados; si no, devuelve `d` sin tocar y `[]`.

- [ ] **Step 1: Escribir la prueba que falla**

```python
# motor/tests/test_v11.py
def test_resolver_medida_objetivo_ancho_alto_exactos():
    from letreros_motor.diseno import Diseno, validar
    from letreros_motor.medida_objetivo import resolver
    from letreros_motor.conjunto import contorno_placa
    from letreros_motor.texto import maquetar
    d, _ = validar(Diseno(texto="HOLA", estructura="caja", conjunto="placa",
                          placa_forma="rect", ancho_objetivo_mm=400.0, alto_objetivo_mm=120.0))
    resuelto, avisos = resolver(d)
    letras = maquetar(resuelto.texto, resuelto.fuente, resuelto.altura, resuelto.espaciado,
                      resuelto.tolerancia, resuelto.interlineado, resuelto.alineacion)
    from shapely.ops import unary_union
    contorno = contorno_placa(unary_union([l.forma for l in letras]), resuelto)
    minx, miny, maxx, maxy = contorno.bounds
    assert abs((maxx - minx) - 400.0) < 1.0
    assert abs((maxy - miny) - 120.0) < 1.0


def test_resolver_medida_objetivo_ondulada_converge_o_avisa():
    """placa_forma='ondulada' no es perfectamente lineal con el margen: debe
    quedar dentro de ~1 mm tras el refinamiento, o avisar en vez de fallar."""
    from letreros_motor.diseno import Diseno, validar
    from letreros_motor.medida_objetivo import resolver
    from letreros_motor.conjunto import contorno_placa
    from letreros_motor.texto import maquetar
    from shapely.ops import unary_union
    d, _ = validar(Diseno(texto="HOLA", estructura="caja", conjunto="placa",
                          placa_forma="ondulada", ancho_objetivo_mm=400.0, alto_objetivo_mm=120.0))
    resuelto, avisos = resolver(d)
    letras = maquetar(resuelto.texto, resuelto.fuente, resuelto.altura, resuelto.espaciado,
                      resuelto.tolerancia, resuelto.interlineado, resuelto.alineacion)
    contorno = contorno_placa(unary_union([l.forma for l in letras]), resuelto)
    minx, miny, maxx, maxy = contorno.bounds
    dentro_de_tolerancia = abs((maxx - minx) - 400.0) < 1.0 and abs((maxy - miny) - 120.0) < 1.0
    assert dentro_de_tolerancia or any("No se alcanza la medida exacta" in a for a in avisos)
```

- [ ] **Step 2: Ejecutar y comprobar que falla**

Run: `PYTHONPATH=motor pytest motor/tests/test_v11.py::test_resolver_medida_objetivo_ancho_alto_exactos motor/tests/test_v11.py::test_resolver_medida_objetivo_ondulada_converge_o_avisa -v`
Expected: FAIL (`ModuleNotFoundError`: no existe `medida_objetivo`)

- [ ] **Step 3: Implementar `resolver()`**

Algoritmo (fijar este): con `a0 = d.altura or 100.0`, `m0 = d.placa_margen`,
`Δ = 50.0`, medir con una función interna `medir(altura, margen) -> (w, h)`
(compone con `maquetar`, calcula `contorno_placa` con esa `altura`/`margen`,
devuelve `bounds` como ancho/alto) en tres puntos:

```
w0, h0 = medir(a0, m0)
w1, h1 = medir(a0 + Δ, m0)
w2, h2 = medir(a0, m0 + Δ)
```

Resolver el sistema lineal 2×2 para `(Δa, Δm)`:

```
[(w1-w0)/Δ   (w2-w0)/Δ] [Δa]   [ancho_objetivo - w0]
[(h1-h0)/Δ   (h2-h0)/Δ] [Δm] = [alto_objetivo  - h0]
```

(con `numpy.linalg.solve`, ya es dependencia del motor). `altura_final =
max(10.0, a0 + Δa)`; `margen_final = m0 + Δm`; si `margen_final < 0`, aviso
"La medida exterior pedida es menor que el texto sin margen; sube el
objetivo o acorta el texto." y usar `margen_final = 0.0`. Medir una vez más
en `(altura_final, margen_final)`; si el error en ancho o alto supera 1 mm
(caso `placa_forma` no lineal), repetir el paso de arriba UNA vez más
tomando ese punto como nuevo `(a0, m0)`; si tras esa segunda vuelta sigue
sin estar dentro de 1 mm, aviso "No se alcanza la medida exacta con esta
forma de placa; queda a Xmm × Ymm." y seguir con el resultado más cercano.
Devolver `replace(d, altura=altura_final, placa_margen=margen_final), avisos`.

- [ ] **Step 4: Ejecutar y comprobar que pasa**

Run: `PYTHONPATH=motor pytest motor/tests/test_v11.py::test_resolver_medida_objetivo_ancho_alto_exactos motor/tests/test_v11.py::test_resolver_medida_objetivo_ondulada_converge_o_avisa -v`
Expected: PASS

- [ ] **Step 5: Cablear en `generar_letrero`**

En `proyecto.generar_letrero`, justo tras `d, avisos = validar(diseno)`,
añadir `d, avisos_medida = resolver(d); avisos += avisos_medida` (import
`from .medida_objetivo import resolver` arriba del archivo).

- [ ] **Step 6: Ejecutar toda la batería**

Run: `PYTHONPATH=motor pytest -q motor/tests servidor/tests`
Expected: todo en verde

- [ ] **Step 7: Commit**

```bash
git add motor/letreros_motor/medida_objetivo.py motor/letreros_motor/proyecto.py motor/tests/test_v11.py
git commit -m "motor: resolver altura y margen desde medida exterior objetivo"
```

---

### Task 6: Campos en la web (`web.py` + `index.html`)

**Files:**
- Modify: `motor/letreros_motor/web.py`
- Modify: `index.html`

**Interfaces:**
- Consumes: `Diseno.ancho_objetivo_mm` / `alto_objetivo_mm` (Task 4).

- [ ] **Step 1: Mapear los campos en `CAMPOS_EXTRA` de `web.py`**

Seguir el patrón ya usado para los demás campos numéricos opcionales de
`CAMPOS_EXTRA` (mismo módulo, mismo estilo de entrada JSON → `Diseno`).

- [ ] **Step 2: Añadir los inputs en `index.html`**

Dos campos numéricos ("Ancho exterior objetivo (mm)", "Alto exterior
objetivo (mm)") junto a "Altura de letra", con su id en el array `ids` y su
valor en el `reset`, siguiendo el patrón documentado en el propio
`CLAUDE.md` del repo ("Cómo fluye un campo nuevo").

- [ ] **Step 3: Probar a mano en local**

Run: `$env:PYTHONPATH="motor"; uvicorn servidor.app:app --port 8000` y
abrir `http://localhost:8000`; rellenar ambos campos para un letrero de dos
líneas y comprobar en el visor 3D que el tamaño final coincide con lo
pedido (dentro de ~1 mm) y que no aparece ningún aviso de error.

- [ ] **Step 4: Commit**

```bash
git add motor/letreros_motor/web.py index.html
git commit -m "web: campos de medida exterior objetivo en el editor"
```

---

### Task 7: Documentación y PR

**Files:**
- Modify: `README.md`
- Modify: `CLAUDE.md`

**Interfaces:**
- Ninguna (solo documentación).

- [ ] **Step 1: Actualizar `CLAUDE.md`**

Añadir una entrada "v0.11" en "REALIDAD VERIFICADA" describiendo el corte
escalonado y la medida exterior objetivo, con el número de pruebas final
(255 + las nuevas de `test_v11.py`), y "Sin verificar aún en pieza física"
igual que las entradas anteriores.

- [ ] **Step 2: Actualizar `README.md`**

Añadir las dos funciones nuevas a la lista de funciones/estado del proyecto.

- [ ] **Step 3: Ejecutar toda la batería una última vez**

Run: `PYTHONPATH=motor pytest -q motor/tests servidor/tests`
Expected: todo en verde

- [ ] **Step 4: Commit**

```bash
git add README.md CLAUDE.md
git commit -m "docs: documenta v0.11 (corte escalonado y medida exterior objetivo)"
```

- [ ] **Step 5: Abrir el PR (sin fusionar)**

```bash
git push -u origin feat/corte-escalonado
gh pr create --title "Corte escalonado y medida exterior objetivo" --body "..."
```

No fusionar ni pedir Redeploy en Coolify: eso lo decide David.
