"""
animations.py — Animaciones manim para el video (sin LaTeX; usa Text unicode).

Render (calidad baja/rápida para preview):
    manim -ql animations.py SpeedRace
    manim -ql animations.py QueensToGraph
Calidad alta para el video final (1080p60):
    manim -qh --fps 60 animations.py SpeedRace

Escenas implementadas:
  - SpeedRace      : carrera de velocidad vs OR-Tools (Parte 5 del guion). VIRAL.
  - QueensToGraph  : tablero -> celdas libres -> grafo -> conjunto independiente (Parte 3).
Pendientes (se pueden añadir): PvsNP (Parte 2), AllPuzzles Sudoku/horario (Parte 4).
"""
from manim import *

LIGHT="#f0d9b5"; DARK="#b58863"; FIXED="#5c7cfa"; FOUND="#37b24d"
RED_="#e03131"; GOLD="#ffd43b"; PANEL="#25262b"; INK="#1a1b1e"

# ───────────────────────────────────────────────────────────────────────────
class SpeedRace(Scene):
    def construct(self):
        self.camera.background_color = INK
        title = Text("Mismo problema. Mismo resultado.", font_size=40, color=WHITE)
        sub   = Text("¿Cuánto tarda cada uno?", font_size=28, color=GREY_B).next_to(title, DOWN, 0.3)
        self.play(Write(title)); self.play(FadeIn(sub, shift=UP*0.2))
        self.wait(0.6)
        self.play(FadeOut(title), FadeOut(sub))

        BARX = -2.6   # borde izquierdo de las barras
        def contender(name, color, y):
            lab = Text(name, font_size=26, color=color)
            lab.move_to([0, y, 0]).align_to([BARX-0.3, y, 0], RIGHT)
            bar = RoundedRectangle(width=0.2, height=0.5, corner_radius=0.1,
                                   fill_color=color, fill_opacity=1, stroke_width=0)
            bar.align_to([BARX, y, 0], LEFT).set_y(y)
            val = Text("", font_size=28, color=WHITE).move_to([5.0, y, 0])
            return lab, bar, val

        ol, ob, ov = contender("OR-Tools (Google)", RED_, 1.3)
        al, ab, av = contender("Alpha (navegador)", FOUND, -0.3)
        nlabel = Text("N = 100 reinas", font_size=26, color=GREY_B).move_to([0, 2.4, 0])
        self.play(FadeIn(nlabel), Write(ol), Write(al), FadeIn(ob), FadeIn(ab))

        # OR-Tools: barra crece "15.4 s"; Alpha: destello instantáneo
        ot_full = RoundedRectangle(width=6.6, height=0.5, corner_radius=0.1,
                                   fill_color=RED_, fill_opacity=1, stroke_width=0)
        ot_full.align_to([BARX,1.3,0], LEFT).set_y(1.3)
        t = ValueTracker(0.0)
        ov.add_updater(lambda m: m.become(Text(f"{t.get_value():0.1f} s", font_size=28, color=RED_).move_to([5.0,1.3,0])))
        self.add(ov)
        self.play(Transform(ob, ot_full), t.animate.set_value(15.4), run_time=3, rate_func=linear)
        ov.clear_updaters()

        # Alpha: casi nada
        ab_full = RoundedRectangle(width=0.18, height=0.5, corner_radius=0.09,
                                   fill_color=FOUND, fill_opacity=1, stroke_width=0).align_to([BARX,-0.3,0], LEFT).set_y(-0.3)
        self.play(Transform(ab, ab_full), FadeIn(av.become(Text("0.1 ms", font_size=28, color=FOUND).move_to([5.0,-0.3,0]))), run_time=0.25)
        self.wait(0.4)

        factor = Text("14 104×  más rápido", font_size=48, color=GOLD, weight=BOLD).move_to([0,-1.8,0])
        self.play(Write(factor)); self.wait(0.8)

        # Salto a N=2048
        self.play(FadeOut(factor),
                  nlabel.animate.become(Text("N = 2048 reinas", font_size=26, color=GREY_B).move_to([0,2.4,0])),
                  ov.animate.become(Text("≈ 7 horas", font_size=28, color=RED_).move_to([5.0,1.3,0])),
                  av.animate.become(Text("23 ms", font_size=28, color=FOUND).move_to([5.0,-0.3,0])))
        f2 = Text("≈ 1 000 000×", font_size=56, color=GOLD, weight=BOLD).move_to([0,-1.8,0])
        self.play(Write(f2)); self.wait(0.6)
        note = Text("OR-Tools ni siquiera construye el problema a ese tamaño",
                    font_size=22, color=GREY_B).move_to([0,-2.9,0])
        self.play(FadeIn(note)); self.wait(1.2)


# ───────────────────────────────────────────────────────────────────────────
class QueensToGraph(Scene):
    def construct(self):
        self.camera.background_color = INK
        N=6; cell=0.78
        fixed=[(1,1),(3,4)]   # 2 reinas
        def pos(r,c): return [(c-N/2+0.5)*cell - 3.2, (N/2-0.5-r)*cell, 0]

        squares={}
        board=VGroup()
        for r in range(N):
            for c in range(N):
                col = LIGHT if (r+c)%2==0 else DARK
                sq=Square(side_length=cell, fill_color=col, fill_opacity=1, stroke_width=1, stroke_color=GREY_D).move_to(pos(r,c))
                squares[(r,c)]=sq; board.add(sq)
        title=Text("El tablero → un grafo", font_size=34, color=WHITE).to_edge(UP)
        self.play(FadeIn(board), Write(title))

        qdots=VGroup()
        for (r,c) in fixed:
            d=Dot(pos(r,c), radius=0.2, color=FIXED); qdots.add(d)
        self.play(*[GrowFromCenter(d) for d in qdots])
        self.wait(0.3)

        # celdas atacadas vs libres
        pr={r for r,c in fixed}; pc={c for r,c in fixed}
        pd1={r-c for r,c in fixed}; pd2={r+c for r,c in fixed}
        free=[]
        atks=[]
        for r in range(N):
            for c in range(N):
                if (r,c) in fixed: continue
                if r in pr or c in pc or (r-c) in pd1 or (r+c) in pd2:
                    atks.append((r,c))
                else:
                    free.append((r,c))
        self.play(*[squares[(r,c)].animate.set_fill(RED_, 0.35) for (r,c) in atks], run_time=0.8)
        self.play(*[squares[(r,c)].animate.set_fill(FOUND, 0.55) for (r,c) in free], run_time=0.8)
        self.wait(0.3)

        # celdas libres -> nodos a la derecha (layout circular)
        import math
        nodes={}; ng=VGroup()
        cx, cy, R = 3.3, 0.0, 2.1
        for i,(r,c) in enumerate(free):
            ang = 2*math.pi*i/len(free)+math.pi/2
            p=[cx+R*math.cos(ang), cy+R*math.sin(ang), 0]
            nd=Dot(p, radius=0.13, color=FOUND); nodes[(r,c)]=nd; ng.add(nd)
        self.play(*[TransformFromCopy(squares[k], nodes[k]) for k in free], run_time=1.2)

        # aristas: dos celdas libres que se atacarían entre sí
        edges=VGroup()
        for i in range(len(free)):
            for j in range(i+1,len(free)):
                (r1,c1),(r2,c2)=free[i],free[j]
                if r1==r2 or c1==c2 or abs(r1-r2)==abs(c1-c2):
                    e=Line(nodes[free[i]].get_center(), nodes[free[j]].get_center(),
                           stroke_width=1.5, stroke_color=GREY).set_z_index(-1)
                    edges.add(e)
        self.play(Create(edges), run_time=1.5)
        cap=Text("une dos celdas si se atacarían", font_size=22, color=GREY_B).to_edge(DOWN)
        self.play(FadeIn(cap)); self.wait(0.5)

        # conjunto independiente máximo (greedy para la demo visual)
        chosen=[]; used=set()
        adj={k:set() for k in free}
        for i in range(len(free)):
            for j in range(len(free)):
                if i==j: continue
                (r1,c1),(r2,c2)=free[i],free[j]
                if r1==r2 or c1==c2 or abs(r1-r2)==abs(c1-c2):
                    adj[free[i]].add(free[j])
        for k in free:
            if all(n not in chosen for n in adj[k]):
                chosen.append(k)
        self.play(*[nodes[k].animate.set_color(GOLD).scale(1.4) for k in chosen],
                  *[squares[k].animate.set_fill(GOLD,0.9) for k in chosen], run_time=1.0)
        eq=Text("conjunto independiente máximo  α  =  reinas que caben",
                font_size=24, color=GOLD).to_edge(DOWN)
        self.play(FadeOut(cap), FadeIn(eq)); self.wait(1.0)
        concl=Text("α = N − k   ⇔   el tablero se puede completar",
                   font_size=28, color=WHITE).next_to(title, DOWN, 0.3)
        self.play(Write(concl)); self.wait(1.5)


# ───────────────────────────────────────────────────────────────────────────
class PvsNP(Scene):
    def construct(self):
        self.camera.background_color = INK
        title = Text("Dos tipos de problemas", font_size=40, color=WHITE).to_edge(UP)
        self.play(Write(title))

        # columna FÁCIL
        easy_box = RoundedRectangle(width=5.3, height=3.0, corner_radius=0.2,
                                    stroke_color=FOUND, stroke_width=2, fill_color=PANEL, fill_opacity=1).move_to([-3.3,-0.3,0])
        easy_t = Text("VERIFICAR", font_size=30, color=FOUND, weight=BOLD).move_to([-3.3,0.9,0])
        easy_s = Text("¿la respuesta está bien?", font_size=22, color=GREY_B).move_to([-3.3,0.35,0])
        easy_ex= Text("Sudoku resuelto:\nlo ves en 2 segundos", font_size=22, color=WHITE,
                      line_spacing=0.8).move_to([-3.3,-0.7,0])
        # columna DIFÍCIL
        hard_box = RoundedRectangle(width=5.3, height=3.0, corner_radius=0.2,
                                    stroke_color=RED_, stroke_width=2, fill_color=PANEL, fill_opacity=1).move_to([3.3,-0.3,0])
        hard_t = Text("RESOLVER", font_size=30, color=RED_, weight=BOLD).move_to([3.3,0.9,0])
        hard_s = Text("encontrarla desde cero", font_size=22, color=GREY_B).move_to([3.3,0.35,0])
        hard_ex= Text("Sudoku difícil:\nhoras, incluso para\nlos mejores programas", font_size=22, color=WHITE,
                      line_spacing=0.8).move_to([3.3,-0.8,0])

        self.play(FadeIn(easy_box), Write(easy_t)); self.play(FadeIn(easy_s), FadeIn(easy_ex))
        self.play(FadeIn(hard_box), Write(hard_t)); self.play(FadeIn(hard_s), FadeIn(hard_ex))
        self.wait(0.8)

        self.play(FadeOut(VGroup(easy_box,easy_t,easy_s,easy_ex,hard_box,hard_t,hard_s,hard_ex)))
        q = Text("P vs NP", font_size=72, color=GOLD, weight=BOLD).move_to([0,0.6,0])
        self.play(Write(q))
        sub = Text("¿Hay problemas fáciles de verificar\npero imposibles de resolver rápido?",
                   font_size=28, color=WHITE, line_spacing=0.8).move_to([0,-1.1,0])
        self.play(FadeIn(sub, shift=UP*0.2)); self.wait(0.8)
        prize = Text("Nadie lo sabe.  US$ 1 000 000 a quien lo demuestre.",
                     font_size=24, color=GREY_B).move_to([0,-2.5,0])
        self.play(FadeIn(prize)); self.wait(1.2)


# ───────────────────────────────────────────────────────────────────────────
class AllPuzzles(Scene):
    def construct(self):
        self.camera.background_color = INK
        title = Text("Todos son el mismo problema", font_size=40, color=WHITE).to_edge(UP)
        self.play(Write(title))

        def mini_grid(n, pos, color):
            g=VGroup(); s=0.22
            for r in range(n):
                for c in range(n):
                    sq=Square(side_length=s, stroke_width=1, stroke_color=color,
                              fill_opacity=0).move_to([pos[0]+(c-n/2+0.5)*s, pos[1]+(n/2-0.5-r)*s,0])
                    g.add(sq)
            return g
        sudoku = mini_grid(3,[-4.8,1.4,0], FOUND); sud_l=Text("Sudoku", font_size=22, color=GREY_B).next_to(sudoku,DOWN,0.2)
        sched  = mini_grid(3,[-4.8,-0.3,0], FIXED); sch_l=Text("Horarios", font_size=22, color=GREY_B).next_to(sched,DOWN,0.2)
        chess  = mini_grid(3,[-4.8,-2.0,0], GOLD);  ch_l=Text("N-Reinas", font_size=22, color=GREY_B).next_to(chess,DOWN,0.2)
        self.play(*[Create(x) for x in (sudoku,sched,chess)], *[FadeIn(x) for x in (sud_l,sch_l,ch_l)])
        self.wait(0.4)

        # grafo central
        import math
        center=[2.2,-0.3,0]; R=1.3; M=7
        nodes=VGroup(); pts=[]
        for i in range(M):
            a=2*math.pi*i/M+math.pi/2
            p=[center[0]+R*math.cos(a), center[1]+R*math.sin(a),0]; pts.append(p)
            nodes.add(Dot(p, radius=0.11, color=WHITE))
        edges=VGroup()
        import random as _r; _r.seed(3)
        for i in range(M):
            for j in range(i+1,M):
                if _r.random()<0.45:
                    edges.add(Line(pts[i],pts[j], stroke_width=1.5, stroke_color=GREY).set_z_index(-1))
        glabel=Text("un grafo", font_size=24, color=WHITE).next_to(nodes, DOWN, 0.3)

        arrows=VGroup(
            Arrow([-4.0,1.4,0], [center[0]-R-0.2,0.2,0], buff=0.1, stroke_width=3, color=GREY_B),
            Arrow([-4.0,-0.3,0],[center[0]-R-0.2,-0.3,0], buff=0.1, stroke_width=3, color=GREY_B),
            Arrow([-4.0,-2.0,0],[center[0]-R-0.2,-0.8,0], buff=0.1, stroke_width=3, color=GREY_B),
        )
        self.play(*[GrowArrow(a) for a in arrows])
        self.play(Create(nodes), Create(edges), FadeIn(glabel))
        self.wait(0.6)
        punch=Text("Resuelve uno → los resuelves todos", font_size=30, color=GOLD, weight=BOLD).to_edge(DOWN)
        self.play(Write(punch)); self.wait(1.3)
