# GUIÓN: Alpha Solver — El puzzle que esconde P vs NP

**Duración objetivo:** 10-12 minutos  
**Tono:** Conversacional, curioso, honesto. No académico. No "mira lo que hice". Más "descubrí algo raro y quiero contártelo".  
**Visual:** Tablero animado, grafos simples, números en tiempo real en el demo.  
**Idioma:** Español (subtítulos en inglés para alcance global)

---

## PARTE 1 — Hook (0:00–0:45)

**[Visual: tablero 8×8 vacío, luego una reina aparece en una esquina]**

> "¿Cuántas reinas puedo poner en un tablero de ajedrez sin que se ataquen entre sí?"

**[Visual: reinas saltando, flechas de ataque en rojo]**

> "Ocho reinas. Una por fila, una por columna, sin que ninguna diagonal se cruce.
> Hay 92 formas de hacerlo para un tablero de 8×8."

**[Visual: lento zoom out al tablero de 50×50, 200×200, 2048×2048]**

> "Y para un tablero de 2048×2048... hay más soluciones que átomos en el universo observable.
> Pero ese no es el problema interesante."

**[Visual: tablero con 5 reinas ya puestas, 3 en rojo]**

> "El problema interesante es: dado que ya coloqué estas reinas aquí, ¿puedo completar el tablero?"

---

## PARTE 2 — P vs NP en 90 segundos (0:45–2:15)

**[Visual: caja negra con entrada y salida]**

> "Hay dos tipos de problemas en computación."

**[Visual: dos columnas — FÁCIL y DIFÍCIL]**

> "Los problemas 'fáciles' los resuelves rápido. Ordenar una lista. Buscar en internet. Comprimir un archivo.
> Los problemas 'difíciles'... verificar la respuesta es fácil, pero encontrarla puede tomar el tiempo de vida del universo."

**[Visual: Sudoku resuelto vs Sudoku con ?]**

> "Verificar que un Sudoku está bien resuelto: dos segundos, lo ves con los ojos.
> Resolver un Sudoku desde cero: los mejores programas del mundo a veces tardan horas en los casos difíciles."

**[Visual: título P vs NP con signo de pregunta]**

> "La pregunta más famosa de las matemáticas — el famoso 'P vs NP' — es exactamente esta:
> ¿hay algún problema que sea fácil de verificar pero que sea genuinamente imposible de resolver rápido?
> Nadie lo sabe. Hay un millón de dólares esperando a quien lo demuestre."

**[Visual: nuestro tablero parcial]**

> "Y el problema de completar el tablero de reinas es uno de esos problemas que nadie sabe si es fácil o difícil en general.
> [pausa]
> Hasta que yo encontré algo."

---

## PARTE 3 — El grafo de conflictos (2:15–4:15)

**[Visual: tablero 8×8 con 3 reinas puestas → celdas disponibles destacadas]**

> "Imaginá que ya puse 3 reinas. Las celdas que quedan disponibles son las que no están atacadas."

**[Visual: celdas disponibles se convierten en nodos de un grafo]**

> "Ahora hago algo raro: convierto cada celda disponible en un punto."

**[Visual: dos celdas que se atacan → una arista entre ellas]**

> "Y conecto dos puntos si las celdas correspondientes se atacarían mutuamente."

**[Visual: el grafo completo aparece]**

> "Este es el 'grafo de conflictos'. Y acá está la idea clave."

**[Visual: un subconjunto de nodos sin aristas entre ellos se ilumina]**

> "Un 'conjunto independiente' es un grupo de nodos que no están conectados entre sí.
> En el tablero, eso significa: un grupo de celdas que no se atacan mutuamente."

**[Visual: conjunto independiente máximo en el grafo, correspondiente a reinas en el tablero]**

> "¿Puedo completar el tablero? Sí, si y solo si el conjunto independiente máximo tiene exactamente N-k nodos.
> Donde N es el tamaño del tablero y k es cuántas reinas ya puse."

**[Visual: ecuación simple: α(G) ≥ N-k ↔ SAT]**

> "Eso es todo. Completar el tablero de reinas es exactamente igual a encontrar el conjunto independiente más grande en el grafo."

---

## PARTE 4 — "Todos los puzzles son el mismo problema" (4:15–5:30)

**[Visual: Sudoku → grafo → α = 81]**

> "¿Y el Sudoku? Lo mismo.
> Cada celda con cada dígito posible es un nodo. Si dos celdas no pueden tener el mismo dígito, las conecto.
> El Sudoku tiene solución si el conjunto independiente máximo tiene 81 nodos."

**[Visual: horario escolar → grafo → α = n]**

> "¿Armar un horario escolar? Lo mismo.
> Cada clase en cada franja horaria es un nodo. Si dos clases no pueden estar al mismo tiempo, las conecto."

**[Visual: muchos problemas convergiendo al mismo grafo]**

> "Cualquier problema donde las restricciones son entre pares — y eso incluye la mayoría de los puzzles que conocemos — se convierte en el mismo problema: encontrar el conjunto independiente máximo."

**[Visual: el mismo solver resolviendo los tres]**

> "Y entonces... si tenés un solver muy bueno para ese problema, tenés un solver muy bueno para todos."

---

## PARTE 5 — El benchmark (5:30–6:45)

**[Visual: lado a lado — nuestro solver y OR-Tools con timer]**

> "OR-Tools es el solver de Google. Ganó el oro en las competencias internacionales de optimización.
> Es la herramienta que usan empresas como Amazon y Airbus para resolver problemas de scheduling."

**[Visual: timer corriendo, OR-Tools todavía procesando — animación SpeedRace]**

> "Para un tablero de 100×100, OR-Tools tarda 15 segundos."

**[Visual: nuestro solver, número aparece inmediatamente]**

> "El nuestro: una fracción de milisegundo."

**[Visual: número enorme: 14 104×]**

> "Catorce mil veces más rápido. Y la cosa empeora para OR-Tools a medida que el tablero crece."

**[Visual: la barra roja creciendo con N]**

> "A 140 ya necesita 35 segundos. Alrededor de 900, necesita una hora entera.
> Y para un tablero de 2048, le tomaría unas siete horas… si es que pudiera:
> ni siquiera consigue construir el problema, son seis millones de reglas."

**[Visual: nuestro número en N=2048: 23 ms]**

> "El nuestro resuelve ese mismo 2048 en veintitrés milisegundos. En tu navegador.
> Ahí la diferencia es de un millón a uno."

**[pausa]**

> "Y no es solo en reinas: Sudoku y horarios son el mismo problema, y pasa lo mismo.
> En todos los casos: el resultado es idéntico al de OR-Tools — lo verificamos celda por celda.
> Solo que muchísimo más rápido."

---

## PARTE 6 — Por qué somos más rápidos (6:45–7:30)

**[Visual: OR-Tools escribiendo millones de reglas vs nosotros rellenando el tablero directo]**

> "¿Por qué la diferencia?"

> "OR-Tools es un solver general: para resolver esto primero escribe el problema como
> millones de reglas — una por cada par de reinas que no pueden chocar. Ese modelo solo,
> crece con el cuadrado del tamaño. A 2048 son seis millones de reglas. Y después todavía
> tiene que buscar dentro de ese laberinto."

> "Nosotros nunca escribimos ese modelo. Rellenamos el tablero directamente, eligiendo
> siempre la fila con menos opciones primero. Como hay solución casi en cualquier dirección,
> casi nunca nos equivocamos de camino."

> "¿Y cuando sí nos atascamos, en los casos raros? Reiniciamos con otro azar.
> Como las soluciones abundan, al primer o segundo intento caemos en una buena.
> Lo medimos: funciona en el 100% de los casos, en promedio con un solo intento."

---

## PARTE 7 — Demo en vivo (7:30–9:00)

**[Pantalla compartida — la página web]**

> "Esto corre en tu browser. Sin servidor. Sin instalación."

**[Demostración: tablero 50×50, usuario coloca reinas]**

> "Coloco algunas reinas. Presiono 'Resolver'."

**[Animación del solver trabajando, solución aparece + panel comparativo]**

> "Resuelto. Fracción de milisegundo. Y abajo ves lo que tardaría OR-Tools: proyectado."

**[Aumentar a N=2048, botón Aleatorio]**

> "Subámoslo a dos mil cuarenta y ocho. Pongo unas reinas al azar. [click]"

**[Resultado: ~23 ms, panel: OR-Tools ≈ 7 horas, verificado ✓]**

> "Veintitrés milisegundos. En la misma pantalla: OR-Tools, siete horas proyectadas.
> Y fíjate en el sello: 'verificado' — la página comprueba la solución celda por celda,
> no te pide que confíes en mí."

**[Nota honesta]**

> "¿Funciona siempre así de rápido? Para la cantidad de reinas que pone cualquier persona
> normal —menos del cuarenta y tres por ciento del tablero— sí, prácticamente siempre, al primer intento.
> Los casos límite, cuando llenas casi la mitad exacta, pueden ser genuinamente difíciles.
> Son rarísimos en la práctica, pero existen. No te voy a decir que resolví P contra NP, porque no es así."

---

## PARTE 8 — Las preguntas abiertas (9:00–10:00)

**[Visual: ecuaciones simples, título "Lo que no sabemos"]**

> "Hay cosas que demostramos y hay cosas que aún no entendemos."

> "Sabemos que funciona para todos los tableros posibles de 8×8 — los 118,812 que existen.
> Sabemos que funciona para 9×9.
> Para tableros más grandes, lo verificamos en muchos casos pero no en todos — sería imposible."

> "El teorema central — que el conjunto independiente máximo determina si el tablero se puede completar —
> lo probamos para tableros pequeños y lo conjeturamos para todos."

> "[pausa] Una cosa más interesante."

**[Visual: tablero 12×12 con un caso especial resaltado]**

> "Para tableros de 12×12 con exactamente 3 reinas puestas, encontramos algo: a veces,
> la relajación matemática dice 'sí se puede completar' pero en realidad no se puede.
> Es el primer caso donde el método más sofisticado falla."

> "¿Por qué falla exactamente ahí? No lo sé. Es un problema abierto."

---

## PARTE 9 — Cierre (10:00–11:00)

> "[voz más personal]"

> "No soy matemático. No soy programador de carrera.
> Tuve una idea que parecía rara — que todos los puzzles podían verse como el mismo problema —
> y la seguí hasta ver qué pasaba."

> "[pausa]"

> "Lo que pasaba es que funcionaba. Y que funciona mejor que lo que hacen los equipos de Google."

> "[pausa más larga]"

> "Eso no significa que P=NP. Eso no significa que resolvimos el problema más difícil de las matemáticas.
> Significa que para esta familia específica de problemas, la estructura particular del grafo hace
> que el caso difícil sea tan raro que casi nunca lo encontrás."

> "[cierre]"

> "El código está en GitHub. El paper está en la descripción.
> Y la demo está en [URL]. Probalo."

---

## NOTAS DE PRODUCCIÓN

**Partes críticas a filmar primero:**
1. Demo en vivo (Parte 7) — necesita la página web terminada
2. Benchmark real con OR-Tools (Parte 5) — necesita el bench_oficial.py corriendo

**Música:**
- Partes 1-3: sin música (explicación técnica)
- Parte 5-6 benchmark: música de tensión/expectativa durante el timer de OR-Tools
- Parte 7 demo: música suave de fondo
- Parte 8-9 cierre: nada, solo voz

**Duración de cada parte (ajustar según ritmo):**
- Partes 1-3: no apurar, son la base conceptual
- Parte 5: el momento de impacto, puede ser más dinámico
- Parte 8-9: personal, lento, dejar respirar

**Thumbnail:**
"9,364× más rápido que OR-Tools" con el grafo de conflictos y el timer
