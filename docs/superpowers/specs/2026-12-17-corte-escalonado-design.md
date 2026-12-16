# Corte escalonado y medida exterior objetivo — diseño corto

## Intención y por qué
Letrero de ejemplo "APERTO / BENVENUTO" (caja de luz 600×350 mm, dos líneas de
texto): al dividir la placa/caja de luz en piezas para la cama de la A2L, el
corte recto de hoy (un solo x para toda la altura) atraviesa letras de alguna
de las dos líneas, porque cada línea tiene sus propios huecos entre letras en
x distintos. Se quiere que el corte "escalone" — un x propio por línea — para
que siempre caiga en un hueco real. Aparte, se quiere poder pedir una medida
exterior objetivo (ancho × alto) y que el motor calcule sola la altura de
letra que hace falta, en vez de que el usuario tantee la altura a ojo.

## Goals
- El corte de una placa/caja de luz con varias líneas de texto pasa por un
  hueco entre letras en cada línea, no por una letra.
- El usuario puede indicar un ancho × alto exterior objetivo y el motor
  resuelve la altura de letra y el margen correspondientes.

## No objetivos
- No tocar el conjunto "unidas" multilínea (hoy no existe como caso
  transversal) ni otras estructuras fuera de placa/caja_luz para el corte
  escalonado en esta tanda, aunque `division.py` quede preparado para
  aceptarlo en general.
- No cambiar el perfil de impresora (`config/PERFIL_A2L_PETG.md`), ni
  desplegar, ni fusionar en `main`.

## Restricciones
- No romper las 255 pruebas actuales (224 motor + 31 servidor).
- Rama `feat/corte-escalonado` (ya creada desde `main` al día); commits
  pequeños, PR al final, sin fusionar ni pedir Redeploy.
- Todo en mm; mallas siempre manifold; cada pieza dentro de la cama.
- Español en código, mensajes y commits (regla del proyecto).

## Enfoques considerados

1. **(Elegido) Corte por línea dentro de `division.planificar`.** Nuevo
   parámetro opcional `renglones: list[tuple[float, float]]` (rango Y de cada
   línea de texto, derivado de `Letra.linea` en `texto.py`). Cuando se pasa y
   la pieza no cabe en una sola fila por ancho, en vez de un x único para toda
   la altura se calcula un x independiente por línea (reutilizando
   `corte_estrecho`), forzando el **mismo número de cortes en todas las
   líneas** (el máximo que exija la línea más ancha), y uniendo verticalmente
   las franjas de cada línea por columna para formar regiones con el borde
   escalonado. El salto horizontal entre el x de una línea y el de la
   siguiente cae en el hueco vertical entre líneas (interlineado), donde no
   hay material.
2. **(Descartado) Tratar cada línea como fila de la rejilla existente** (el
   camino que ya usa `planificar` cuando la pieza no cabe por alto). Forzaría
   un corte horizontal real entre líneas (con cola de milano/empalme ahí),
   cuando hoy las dos líneas van en una sola pieza sin separación física entre
   ellas; cambiaría el resultado (más piezas, más juntas) sin necesidad.
3. **(Descartado) Cortes forzados precalculados fuera de `division.py`** (como
   ya permite `plan_forzado`). Pierde el criterio automático de "sección más
   estrecha" y la lógica de evitar astillas/puntos a evitar que ya existe y
   conviene reusar tal cual, solo aplicada línea por línea.

## Decisiones ya tomadas (con David)
- Mismo número de cortes en todas las líneas; una línea que por su ancho
  necesitaría menos cortes se ajusta igual al número máximo (en vez de
  quedarse con menos piezas que las demás).
- Medida exterior objetivo: render de prueba con una altura cualquiera, medir
  el resultado, escalar `altura` proporcionalmente (la tipografía escala
  linealmente con `escala`; el margen de placa — constante, no escala — es el
  único término no lineal, así que converge en ~2 pasadas; sin necesidad de
  un solver genérico).

## Lo que queda a cargo del que construye
- Nombre exacto de los campos nuevos en `Diseno` (p. ej. `ancho_objetivo_mm`,
  `alto_objetivo_mm`) y su rango en `_RANGOS` / `_NOMBRES`.
- Mapeo en `CAMPOS_EXTRA` de `web.py` y los inputs correspondientes en
  `index.html` (id en el array `ids`, valor en el `reset`).
- Caso de una sola línea de texto: el camino nuevo no debe cambiar nada frente
  a hoy (mismo resultado que el corte recto actual).
- Caso límite: si forzar el mismo número de cortes en todas las líneas no es
  geométricamente posible para alguna de ellas (p. ej. una línea muy corta no
  tiene sitio para tantos cortes sin astillas), avisar (`avisos`, como ya
  hace el resto del motor) en vez de fallar con excepción.
- Pruebas nuevas en `motor/tests/test_v11.py` (o el número de versión que
  corresponda al fusionar), cubriendo: letrero de una línea (sin cambios),
  letrero de dos líneas con huecos en x distintos (caso "APERTO/BENVENUTO"),
  y medida exterior objetivo con y sin varias líneas.
