import marimo

__generated_with = "0.25.2"
app = marimo.App(width="medium")


@app.cell
def _():
    import marimo as mo
    import z3
    import time
    import ast
    return ast, mo, time, z3


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    # Exclusão mútua num anel com testemunho

    $N$ processos estão dispostos em anel. O processo $i$ tem três variáveis booleanas:
    $w_i$ (à espera), $c_i$ (na secção crítica) e $t_i$ (tem o testemunho).
    Um processo está **inativo** quando $\neg w_i \land \neg c_i$.

    Seguimos a notação do Capítulo 4: um SFOTS é
    $\;\Sigma \equiv \langle\,\mathsf{X},\,\mathsf{next},\,\mathsf{I},\,\mathsf{T},\,\mathsf{E}\,\rangle\;$
    e o sistema é **seguro** se nenhum estado é simultaneamente acessível e inseguro.

    | componente | definição |
    |---|---|
    | $\mathsf{X}$ | $\{w_i, c_i, t_i \mid 0 \le i < N\}$ (booleanas, lógica proposicional) |
    | $\mathsf{I}$ | $\bigwedge_i \neg w_i \land \neg c_i \;\land\; t_0 \land \bigwedge_{i>0}\neg t_i$ |
    | $\mathsf{T}$ | $\bigvee_i\; \mathsf{pedir}_i \lor \mathsf{entrar}_i \lor \mathsf{sair}_i \lor \mathsf{passar}_i$ |
    | $\mathsf{E}$ | $\bigvee_{i<j} c_i \land c_j$ |

    Com $j = (i+1) \bmod N$ e "o resto fica igual" em cada regra:

    * $\mathsf{pedir}_i \equiv \neg w_i \land \neg c_i \land w_i' \land \neg c_i'$
    * $\mathsf{entrar}_i \equiv w_i \land t_i \land \neg w_i' \land c_i'$
    * $\mathsf{sair}_i \equiv c_i \land \neg w_i' \land \neg c_i' \land \neg t_i' \land t_j'$
    * $\mathsf{passar}_i \equiv \neg w_i \land \neg c_i \land t_i \land \neg t_i' \land t_j'$
    * (alínea 4) $\mathsf{regenerar}_i \equiv w_i \land \neg t_i \land t_i'$


    """)
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## 1. O SFOTS em Z3, parametrizado por $N$

    A classe `Anel` guarda $N$ e sabe construir $\mathsf{I}$, $\mathsf{T}$ e $\mathsf{E}$ sobre
    qualquer cópia ("clone") das variáveis. O operador $\mathsf{next}$ é implementado por
    `estado(suf)`: cria as variáveis `w0_suf, c0_suf, t0_suf, ...`. Como o nome depende só do
    sufixo, `estado(3)` dá sempre as mesmas variáveis: é determinístico.
    """)
    return

@app.cell
def _(z3):
    class Anel:
        """SFOTS proposicional do anel com N processos.
        recuperacao=True junta a regra 'regenerar' (alínea 4)."""

        def __init__(self, N, recuperacao=False):
            assert N >= 2
            self.N = N
            self.recuperacao = recuperacao
            # nomes das variáveis base: w0, c0, t0, w1, c1, t1, ...
            self.nomes = [v + str(i) for i in range(N) for v in "wct"]

        def estado(self, suf):
            """Operador next: cópia das variáveis com sufixo suf (dicionário nome -> Bool)."""
            return {n: z3.Bool(n + "_" + str(suf)) for n in self.nomes}

        def vars(self, s):
            """Lista das variáveis de uma cópia, sempre pela mesma ordem."""
            return [s[n] for n in self.nomes]

        def init(self, s):
            """I: todos inativos, só o processo 0 tem o testemunho."""
            conds = []
            for i in range(self.N):
                conds.append(z3.Not(s["w" + str(i)]))
                conds.append(z3.Not(s["c" + str(i)]))
                if i == 0:
                    conds.append(s["t0"])
                else:
                    conds.append(z3.Not(s["t" + str(i)]))
            return z3.And(conds)

        def erro(self, s):
            """E: dois processos na secção crítica."""
            pares = []
            for i in range(self.N):
                for j in range(i + 1, self.N):
                    pares.append(z3.And(s["c" + str(i)], s["c" + str(j)]))
            return z3.Or(pares)

        def mantem(self, s, p, mudam):
            """As variáveis que não estão em 'mudam' ficam com o mesmo valor."""
            return [p[n] == s[n] for n in self.nomes if n not in mudam]

        def regras(self, s, p):
            """Lista de pares (nome da regra, fórmula T_regra(s, p))."""
            R = []
            for i in range(self.N):
                w, c, t = s["w%d" % i], s["c%d" % i], s["t%d" % i]
                wp, cp, tp = p["w%d" % i], p["c%d" % i], p["t%d" % i]
                tjp = p["t%d" % ((i + 1) % self.N)]
                inativo = z3.And(z3.Not(w), z3.Not(c))
                W, C, T, TJ = "w%d" % i, "c%d" % i, "t%d" % i, "t%d" % ((i + 1) % self.N)

                R.append(("pedir%d" % i,
                          z3.And(inativo, wp, z3.Not(cp), *self.mantem(s, p, {W, C}))))
                R.append(("entrar%d" % i,
                          z3.And(w, t, z3.Not(wp), cp, *self.mantem(s, p, {W, C}))))
                R.append(("sair%d" % i,
                          z3.And(c, z3.Not(wp), z3.Not(cp), z3.Not(tp), tjp,
                                 *self.mantem(s, p, {W, C, T, TJ}))))
                R.append(("passar%d" % i,
                          z3.And(inativo, t, z3.Not(tp), tjp, *self.mantem(s, p, {T, TJ}))))
                if self.recuperacao:
                    R.append(("regenerar%d" % i,
                              z3.And(w, z3.Not(t), tp, *self.mantem(s, p, {T}))))
            return R

        def trans(self, s, p):
            """T: disjunção de todas as regras (move-se um único processo)."""
            return z3.Or([f for _, f in self.regras(s, p)])

        def invariante_manual(self, s):
            """O invariante que se espera: no máximo um testemunho, e c_i → t_i."""
            conds = []
            for i in range(self.N):
                for j in range(i + 1, self.N):
                    conds.append(z3.Not(z3.And(s["t%d" % i], s["t%d" % j])))
                conds.append(z3.Implies(s["c%d" % i], s["t%d" % i]))
            return z3.And(conds)

    return (Anel,)