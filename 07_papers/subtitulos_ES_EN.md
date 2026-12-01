# Subtítulos ES / EN — Alpha Solver

**Uso:** narración en español; estos son los subtítulos en pantalla. Columna ES =
transcripción (para auto-alinear el timing en CapCut/DaVinci a partir del audio);
columna EN = subtítulo para alcance global. El timing final se ajusta contra el audio
grabado — las ventanas de cada parte vienen del guion.

Formato: cada línea es un subtítulo (1–2 renglones en pantalla, ~lectura 3–5 s).

---

## Parte 1 — Hook (0:00–0:45)

| ES | EN |
|---|---|
| ¿Cuántas reinas puedo poner en un tablero de ajedrez sin que se ataquen entre sí? | How many queens can I place on a chessboard without any of them attacking each other? |
| Ocho reinas. Una por fila, una por columna, sin diagonales que se crucen. | Eight queens. One per row, one per column, no diagonals crossing. |
| Hay 92 formas de hacerlo en un tablero de 8×8. | There are 92 ways to do it on an 8×8 board. |
| Y para un tablero de 2048×2048, hay más soluciones que átomos en el universo observable. | And for a 2048×2048 board, there are more solutions than atoms in the observable universe. |
| Pero ese no es el problema interesante. | But that's not the interesting problem. |
| El problema interesante es: dado que ya coloqué estas reinas, ¿puedo completar el tablero? | The interesting problem is: given that I've already placed these queens, can I complete the board? |

## Parte 2 — P vs NP en 90 segundos (0:45–2:15)

| ES | EN |
|---|---|
| Hay dos tipos de problemas en computación. | There are two kinds of problems in computing. |
| Los "fáciles" los resuelves rápido: ordenar una lista, buscar en internet, comprimir un archivo. | The "easy" ones you solve fast: sorting a list, searching the web, compressing a file. |
| Los "difíciles": verificar la respuesta es fácil, pero encontrarla puede tomar la vida del universo. | The "hard" ones: checking the answer is easy, but finding it can take the lifetime of the universe. |
| Verificar que un Sudoku está bien resuelto: dos segundos, lo ves con los ojos. | Checking that a Sudoku is correctly solved: two seconds, you see it with your eyes. |
| Resolverlo desde cero: los mejores programas del mundo a veces tardan horas en los casos difíciles. | Solving it from scratch: the world's best programs sometimes take hours on the hard cases. |
| La pregunta más famosa de las matemáticas —"P vs NP"— es exactamente esta: | The most famous question in mathematics —"P vs NP"— is exactly this: |
| ¿hay algún problema fácil de verificar pero genuinamente imposible de resolver rápido? | is there a problem that's easy to verify but genuinely impossible to solve fast? |
| Nadie lo sabe. Hay un millón de dólares esperando a quien lo demuestre. | Nobody knows. There's a million dollars waiting for whoever proves it. |
| Completar el tablero de reinas es uno de esos problemas que nadie sabe si es fácil o difícil. | Completing the queens board is one of those problems nobody knows is easy or hard. |
| Hasta que encontré algo. | Until I found something. |

## Parte 3 — El grafo de conflictos (2:15–4:15)

| ES | EN |
|---|---|
| Imaginá que ya puse 3 reinas. Las celdas disponibles son las que no están atacadas. | Imagine I've placed 3 queens. The available cells are the ones not under attack. |
| Ahora hago algo raro: convierto cada celda disponible en un punto. | Now I do something strange: I turn each available cell into a dot. |
| Y conecto dos puntos si las celdas se atacarían mutuamente. | And I connect two dots if the cells would attack each other. |
| Este es el "grafo de conflictos". Y acá está la idea clave. | This is the "conflict graph." And here's the key idea. |
| Un "conjunto independiente" es un grupo de nodos que no están conectados entre sí. | An "independent set" is a group of nodes with no connections between them. |
| En el tablero: un grupo de celdas que no se atacan mutuamente. | On the board: a group of cells that don't attack each other. |
| ¿Puedo completar el tablero? Sí, si y solo si el conjunto independiente máximo tiene N−k nodos. | Can I complete the board? Yes, if and only if the maximum independent set has N−k nodes. |
| N es el tamaño del tablero; k, cuántas reinas ya puse. | N is the board size; k, how many queens I already placed. |
| Completar el tablero es exactamente igual a encontrar el conjunto independiente más grande del grafo. | Completing the board is exactly the same as finding the largest independent set in the graph. |

## Parte 4 — Todos los puzzles son el mismo problema (4:15–5:30)

| ES | EN |
|---|---|
| ¿Y el Sudoku? Lo mismo. | And Sudoku? The same. |
| Cada celda con cada dígito posible es un nodo. Si dos no pueden tener el mismo dígito, las conecto. | Each cell with each possible digit is a node. If two can't share a digit, I connect them. |
| El Sudoku tiene solución si el conjunto independiente máximo tiene 81 nodos. | The Sudoku is solvable if the maximum independent set has 81 nodes. |
| ¿Armar un horario escolar? Lo mismo. | Building a school timetable? The same. |
| Cada clase en cada franja es un nodo. Si dos no pueden coincidir, las conecto. | Each class in each time slot is a node. If two can't overlap, I connect them. |
| Cualquier problema con restricciones entre pares se convierte en el mismo problema. | Any problem with pairwise constraints becomes the same problem. |
| Encontrar el conjunto independiente máximo. | Finding the maximum independent set. |
| Si tenés un solver muy bueno para ese problema, lo tenés para todos. | If you have a great solver for that one problem, you have one for all of them. |

## Parte 5 — El benchmark (5:30–6:45)

| ES | EN |
|---|---|
| OR-Tools es el solver de Google. Ganó el oro en las competencias internacionales de optimización. | OR-Tools is Google's solver. It won gold at the international optimization competitions. |
| Lo usan empresas como Amazon y Airbus para problemas de scheduling. | Companies like Amazon and Airbus use it for scheduling problems. |
| Para un tablero de 100×100, OR-Tools tarda 15 segundos. | For a 100×100 board, OR-Tools takes 15 seconds. |
| El nuestro: una fracción de milisegundo. | Ours: a fraction of a millisecond. |
| Catorce mil veces más rápido. Y empeora para OR-Tools a medida que el tablero crece. | Fourteen thousand times faster. And it gets worse for OR-Tools as the board grows. |
| A 140 ya necesita 35 segundos. Cerca de 900, una hora entera. | At 140 it already needs 35 seconds. Around 900, a full hour. |
| Para un tablero de 2048 le tomaría unas siete horas… si pudiera: son seis millones de reglas. | For a 2048 board it would take about seven hours… if it could: that's six million rules. |
| El nuestro resuelve ese mismo 2048 en veintitrés milisegundos. En tu navegador. | Ours solves that same 2048 in twenty-three milliseconds. In your browser. |
| Ahí la diferencia es de un millón a uno. | There the difference is a million to one. |
| Y no es solo en reinas: Sudoku y horarios son el mismo problema, y pasa lo mismo. | And it's not just queens: Sudoku and timetables are the same problem, and the same thing happens. |
| El resultado es idéntico al de OR-Tools —lo verificamos celda por celda— solo que muchísimo más rápido. | The result is identical to OR-Tools —we checked it cell by cell— just vastly faster. |

## Parte 6 — Por qué somos más rápidos (6:45–7:30)

| ES | EN |
|---|---|
| ¿Por qué la diferencia? | Why the difference? |
| OR-Tools es un solver general: primero escribe el problema como millones de reglas. | OR-Tools is a general solver: first it writes the problem as millions of rules. |
| Una por cada par de reinas que no pueden chocar. Ese modelo crece con el cuadrado del tamaño. | One for each pair of queens that can't collide. That model grows with the square of the size. |
| A 2048 son seis millones de reglas. Y después todavía tiene que buscar en ese laberinto. | At 2048 that's six million rules. And then it still has to search that maze. |
| Nosotros nunca escribimos ese modelo. Rellenamos el tablero directamente. | We never write that model. We fill the board directly. |
| Eligiendo siempre la fila con menos opciones primero. Casi nunca nos equivocamos de camino. | Always picking the row with the fewest options first. We almost never take a wrong turn. |
| ¿Y cuando nos atascamos, en los casos raros? Reiniciamos con otro azar. | And when we do get stuck, in the rare cases? We restart with new randomness. |
| Como las soluciones abundan, al primer o segundo intento caemos en una buena. | Since solutions are abundant, on the first or second try we land on a good one. |
| Lo medimos: funciona en el 100% de los casos, en promedio con un solo intento. | We measured it: it works 100% of the time, on average in a single attempt. |

## Parte 7 — Demo en vivo (7:30–9:00)

| ES | EN |
|---|---|
| Esto corre en tu browser. Sin servidor. Sin instalación. | This runs in your browser. No server. No install. |
| Coloco algunas reinas. Presiono "Resolver". | I place a few queens. I press "Solve." |
| Resuelto. Fracción de milisegundo. Abajo ves lo que tardaría OR-Tools, proyectado. | Solved. A fraction of a millisecond. Below you see what OR-Tools would take, projected. |
| Subámoslo a dos mil cuarenta y ocho. Pongo unas reinas al azar. | Let's push it to two thousand forty-eight. I drop some queens at random. |
| Veintitrés milisegundos. En la misma pantalla: OR-Tools, siete horas proyectadas. | Twenty-three milliseconds. On the same screen: OR-Tools, seven hours projected. |
| Fíjate en el sello "verificado": la página comprueba la solución celda por celda. | Notice the "verified" badge: the page checks the solution cell by cell. |
| No te pide que confíes en mí. | It doesn't ask you to trust me. |
| ¿Funciona siempre así de rápido? Para menos del 43% del tablero —lo normal— sí, casi siempre al primer intento. | Does it always run this fast? For under 43% of the board —the normal case— yes, almost always on the first try. |
| Los casos límite, cuando llenas casi la mitad exacta, pueden ser genuinamente difíciles. | The edge cases, when you fill almost exactly half, can be genuinely hard. |
| Son rarísimos en la práctica, pero existen. No te voy a decir que resolví P contra NP, porque no es así. | They're very rare in practice, but they exist. I won't tell you I solved P versus NP, because I didn't. |

## Parte 8 — Las preguntas abiertas (9:00–10:00)

| ES | EN |
|---|---|
| Hay cosas que demostramos y cosas que aún no entendemos. | There are things we proved and things we still don't understand. |
| Funciona para todos los tableros de 8×8 que existen: los 118.812. | It works for every 8×8 board that exists: all 118,812 of them. |
| También para 9×9. Para tableros mayores, lo verificamos en muchos casos, no en todos: sería imposible. | Also for 9×9. For larger boards we verified many cases, not all: that would be impossible. |
| El teorema central lo probamos para tableros pequeños y lo conjeturamos para todos. | The central theorem we proved for small boards and conjecture for all. |
| Una cosa más interesante. | One more interesting thing. |
| En tableros de 12×12 con exactamente 3 reinas, encontramos algo. | On 12×12 boards with exactly 3 queens, we found something. |
| A veces la relajación matemática dice "sí se puede completar", pero en realidad no se puede. | Sometimes the mathematical relaxation says "yes, it can be completed," but it actually can't. |
| Es el primer caso donde el método más sofisticado falla. | It's the first case where the most sophisticated method fails. |
| ¿Por qué falla exactamente ahí? No lo sé. Es un problema abierto. | Why does it fail exactly there? I don't know. It's an open problem. |

## Parte 9 — Cierre (10:00–11:00)

| ES | EN |
|---|---|
| No soy matemático. No soy programador de carrera. | I'm not a mathematician. I'm not a career programmer. |
| Tuve una idea que parecía rara —que todos los puzzles podían verse como el mismo problema— y la seguí. | I had an idea that seemed strange —that all puzzles could be seen as the same problem— and I followed it. |
| Lo que pasaba es que funcionaba. Y mejor que lo que hacen los equipos de Google. | What happened is that it worked. And better than what Google's teams do. |
| Eso no significa que P=NP. No resolvimos el problema más difícil de las matemáticas. | That doesn't mean P=NP. We didn't solve the hardest problem in mathematics. |
| Significa que para esta familia de problemas, la estructura del grafo hace que el caso difícil sea rarísimo. | It means that for this family of problems, the graph's structure makes the hard case extremely rare. |
| El código está en GitHub. El paper, en la descripción. La demo, en el link. Probalo. | The code is on GitHub. The paper's in the description. The demo's at the link. Try it. |

---

## Notas de localización

- Cifras: en EN usar coma de miles (118,812 / 14,000×); en ES punto o espacio (118.812 / 14 104×). Ya aplicado.
- "Probalo" (voseo) → "Try it." Mantener el tono informal en EN (contracciones: don't, it's, we're).
- Sincronizar el gran número **14,104×** y **"a million to one"** con el golpe visual de `SpeedRace.mp4`.
- Cuando tengas la URL del demo, reemplazar "the link" por la URL real en el subtítulo de cierre.
