import marimo

__generated_with = "0.26.0"
app = marimo.App(width="medium")

with app.setup:
    import math
    import time
    import marimo as mo
    import z3


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    # Exercício 2 — Raiz quadrada inteira

    ```text
    INPUT n
    assume 0 <= n < B
    r, s, t = 0, 1, 1
    while s <= n:
        r, t = r + 1, t + 2
        s = s + t
    OUTPUT r
    ```

    **Notação.** `w` = nº de bits, `M = 2^w - 1` = maior inteiro sem sinal.
    Como `t` é atualizado antes de `s`, a soma do ciclo é `s' = s + t + 2`.
    Há **overflow** quando `ovf ≡ s + t + 2 > M`.
    """)


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    ## 1. O CFA e o wp

    **Locais:** `INIT`, `LOOP`, `STOP`, `ERROR`.

    | transição | condição | efeito |
    |---|---|---|
    | `INIT → LOOP` | `0 <= n < B` | `r, s, t := 0, 1, 1` |
    | `LOOP → LOOP` | `s <= n ∧ ¬ovf` | `r, t, s := r+1, t+2, s+t+2` |
    | `LOOP → STOP` | `s > n` | — |
    | `LOOP → ERROR` | `s <= n ∧ ovf` | — |

    **wp** (forma "existencial": `error ≡ True`, `stop ≡ False`; o programa é
    inseguro se `W(init)` for satisfazível). O wp de uma atribuição é uma substituição:

    | local | transformador de predicados |
    |---|---|
    | `error` | `True` |
    | `stop` | `False` |
    | `loop` | `W(loop) = (s<=n ∧ ovf) ∨ (s<=n ∧ ¬ovf ∧ W(loop)[r+1, t+2, s+t+2/r,t,s])` |
    | `init` | `0<=n<B ∧ W(loop)[0,1,1/r,s,t]` |

    `W(loop)` é recursivo (por causa do ciclo), logo só se calcula como limite
    de aproximações: `W_k(l)` = estados de `l` que chegam a `error` em **no máximo `k` arestas**.

    **Intuição:** começamos no destino (`error = True`, `stop = False`) e
    percorremos as arestas para trás. Para cada aresta, juntamos a sua guarda
    à condição do destino; se houver atribuições, substituímos as variáveis
    pelos valores novos. No `loop`, há erro se a guarda do ciclo e `ovf`
    forem verdadeiros agora, **ou** se a iteração for segura e o estado
    atualizado puder chegar ao erro. `wp("init", k)` aplica ainda a guarda
    `0 <= n < B` e a inicialização `r,s,t = 0,1,1`. O solver procura um `n`
    que satisfaça essa fórmula: se encontrar, temos um contraexemplo.

    **Como se prova com o solver.** `B` é seguro sse `W_k(init)` é insatisfazível
    para um `k` que cubra todas as execuções. Cada volta sem overflow exige `(r+2)² <= M`,
    logo há no máximo `q - 1` voltas (`q = ⌊√M⌋`) e qualquer execução tem no máximo
    `q + 1` arestas (`init→loop`, as voltas, e a aresta final). Usamos `k = q + 2`.
    Se `W_k(init)` for satisfazível, o modelo dá o `n` do contra-exemplo.
    """)


@app.class_definition
class CFA:
    """CFA do programa: locais, arestas (guarda + atribuições) e wp."""

    def __init__(self, w, B):
        self.w, self.B, self.M = w, B, 2**w - 1
        n, r, s, t = z3.Ints("n r s t")
        self.n = n
        ovf = s + t + 2 > self.M
        self.locais = ["init", "loop", "stop", "error"]
        # (origem, guarda, atribuições simultâneas, destino)
        self.arestas = [
            ("init", z3.And(n >= 0, n < B), {r: z3.IntVal(0), s: z3.IntVal(1), t: z3.IntVal(1)}, "loop"),
            ("loop", z3.And(s <= n, z3.Not(ovf)), {r: r + 1, t: t + 2, s: s + t + 2}, "loop"),
            ("loop", s > n, {}, "stop"),
            ("loop", z3.And(s <= n, ovf), {}, "error"),
        ]

    def wp(self, local, k):
        """W_k(local): chega a error em <= k arestas. error = True, stop = False."""
        if local == "error":
            return z3.BoolVal(True)
        if local == "stop" or k == 0:
            return z3.BoolVal(False)
        partes = []
        for origem, guarda, atrib, destino in self.arestas:
            if origem == local:
                seguinte = self.wp(destino, k - 1)
                if atrib:
                    seguinte = z3.substitute(seguinte, *atrib.items())  # wp = substituição
                partes.append(z3.And(guarda, seguinte))
        return z3.Or(partes)

    def contra_exemplo(self, k):
        """Devolve um n < B que chega a error em <= k arestas, ou None."""
        sol = z3.Solver()
        sol.add(self.wp("init", k))
        if sol.check() == z3.sat:
            return sol.model()[self.n].as_long()
        return None

    def k_cobre_tudo(self):
        """Majorante do nº de arestas de qualquer execução (ver texto)."""
        return math.isqrt(self.M) + 2

    def seguro(self):
        """Prova: nenhum n < B chega a error."""
        return self.contra_exemplo(self.k_cobre_tudo()) is None

    def menor_k_inseguro(self):
        """Menor k para o qual W_k(init) é satisfazível (dá o n e o nº de arestas)."""
        for k in range(1, self.k_cobre_tudo() + 1):
            n = self.contra_exemplo(k)
            if n is not None:
                return k, n
        return None


@app.cell
def _():
    _linhas = []
    for _w in (4, 6, 8, 12):
        _q = math.isqrt(2**_w - 1)
        for _B, _rotulo in ((_q * _q, "B_max"), (_q * _q + 1, "B_max + 1")):
            _c = CFA(_w, _B)
            _ins = _c.menor_k_inseguro()
            _linhas.append({
                "w": _w, "B": _B, "qual": _rotulo,
                "k usado": _c.k_cobre_tudo(),
                "W_k(init) insatisfazível? (seguro)": "✓ seguro" if _c.seguro() else "✗ inseguro",
                "n do contra-exemplo": _ins[1] if _ins else "-",
                "arestas até error": _ins[0] if _ins else "-",
            })

    mo.vstack([
        mo.md("""
        ### Prova da parte 1 com o `CFA`

        `✓ seguro` = `W_k(init)` insatisfazível com `k = q + 2`, que cobre todas as execuções.
        Para `B_max + 1` o solver devolve `n = B_max` com um contra-exemplo.
        """),
        mo.ui.table(_linhas, selection=None),
    ])


@app.cell
def _():
    _c = CFA(4, 9)   # w = 4: M = 15
    _txt = "\n\n".join(
        f"W_{k}(loop) = " + str(z3.simplify(_c.wp("loop", k))).replace("\n", " ")
        for k in (1, 2)
    )
    mo.md(
        "### wp simbólico de `loop` (`w = 4`)\n\n"
        "`W_1`: error em 1 aresta (`s <= n` e overflow). `W_2` acrescenta os estados "
        "que dão uma volta sem overflow e depois overflow.\n\n"
        "```\n" + _txt + "\n```"
    )


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    ## 2. Sistemas de CHCs (Spacer)

    O sistema é seguro sse existe `Inv` com:

    1. `Init ⇒ Inv`
    2. `Inv ∧ Tr ⇒ Inv'`
    3. `Inv ∧ Bad ⇒ False`

    O Spacer procura o `Inv`: `sat` = seguro, `unsat` = inseguro, `unknown` = não decidiu.

    - **Pós-condições:** o sistema normal (`Init` = entrada, `Bad` = `error`), `Inv` = estados alcançáveis.
    - **Pré-condições:** o sistema **inverso** (`Init := Bad`, `Bad := Init`, `Tr` ao contrário), `Inv` = estados que chegam a `error`.

    **Por que testar `Int` e `BitVec`?** `BitVec(w)` representa diretamente
    palavras de `w` bits: as operações aritméticas fazem wraparound. Para
    detetar o overflow antes desse wraparound, o modelo alarga `s` e `t`
    temporariamente e compara a soma com `M`; a transição para `ERROR`
    representa esse caso. Já `Int` representa inteiros matemáticos, por isso
    o mesmo comportamento tem de ser modelado explicitamente com a guarda
    `s + t + 2 > M` e com a restrição `0 <= n < B`. Mantemos os dois: `BitVec`
    aproxima-se diretamente da representação do enunciado, enquanto `Int`
    permite comparar se a aritmética inteira facilita a resolução pelo
    Spacer. Se derem resultados diferentes, é preciso verificar a codificação
    e os limites de tempo; não se deve concluir que o programa mudou de
    comportamento.
    """)


@app.cell
def _():
    INIT, LOOP, STOP, ERROR = 0, 1, 2, 3


    class Ts:
        """Sistema de transições: variáveis pre/post, Init, Tr, Bad."""

        def __init__(self, pre, post, Init, Tr, Bad):
            self.pre, self.post = pre, post
            self.Init, self.Tr, self.Bad = Init, Tr, Bad


    def mk_ts(w, B, tipo="int"):
        """Ts do programa, com Int ou BitVec de w bits."""
        M = 2**w - 1
        bv = tipo == "bv"
        S = z3.BitVecSort(w) if bv else z3.IntSort()
        Spc = z3.BitVecSort(2) if bv else z3.IntSort()
        val = (lambda x: z3.BitVecVal(x, w)) if bv else z3.IntVal
        loc = (lambda x: z3.BitVecVal(x, 2)) if bv else z3.IntVal
        le = z3.ULE if bv else (lambda a, b: a <= b)
        lt = z3.ULT if bv else (lambda a, b: a < b)

        pc, n, r, s, t = z3.Const("pc", Spc), *[z3.Const(v, S) for v in "nrst"]
        pc_, n_, r_, s_, t_ = z3.Const("pc'", Spc), *[z3.Const(v + "'", S) for v in "nrst"]

        if bv:  # 2 bits extra para a soma não dar a volta
            ovf = z3.UGT(z3.ZeroExt(2, s) + z3.ZeroExt(2, t) + z3.BitVecVal(2, w + 2),
                         z3.BitVecVal(M, w + 2))
        else:
            ovf = s + t + 2 > M
        guarda = le(s, n)
        fica = z3.And(n_ == n, r_ == r, s_ == s, t_ == t)

        Init = z3.And(pc == loc(INIT), lt(n, val(B)))
        if not bv:
            Init = z3.And(Init, n >= 0)
        Tr = z3.Or(
            z3.And(pc == loc(INIT), pc_ == loc(LOOP), n_ == n,
                   r_ == val(0), s_ == val(1), t_ == val(1)),
            z3.And(pc == loc(LOOP), guarda, z3.Not(ovf), pc_ == loc(LOOP), n_ == n,
                   r_ == r + val(1), t_ == t + val(2), s_ == s + t + val(2)),
            z3.And(pc == loc(LOOP), z3.Not(guarda), pc_ == loc(STOP), fica),
            z3.And(pc == loc(LOOP), guarda, ovf, pc_ == loc(ERROR), fica),
            z3.And(z3.Or(pc == loc(STOP), pc == loc(ERROR)), pc_ == pc, fica),
        )
        Bad = pc == loc(ERROR)

        T = Ts([pc, n, r, s, t], [pc_, n_, r_, s_, t_], Init, Tr, Bad)
        # para a parte 4: uma volta do ciclo, e o ranking f(s) = M - s
        T.volta = z3.And(pc == loc(LOOP), pc_ == loc(LOOP))
        T.limitado = le(s, val(M))                       # f(s) >= 0
        T.decresce = lt(val(M) - s_, val(M) - s)         # f(s') < f(s)
        return T


    def inverso(T):
        """Troca Init/Bad e pre/post em Tr."""
        troca = list(zip(T.pre, T.post)) + list(zip(T.post, T.pre))
        return Ts(T.pre, T.post, T.Bad, z3.substitute(T.Tr, *troca), T.Init)


    def vc_gen(T):
        """As 3 CHCs do princípio da indução."""
        Inv = z3.Function("Inv", *[v.sort() for v in T.pre], z3.BoolSort())
        todas = T.pre + T.post
        return Inv, [
            z3.ForAll(todas, z3.Implies(T.Init, Inv(*T.pre))),
            z3.ForAll(todas, z3.Implies(z3.And(Inv(*T.pre), T.Tr), Inv(*T.post))),
            z3.ForAll(todas, z3.Implies(z3.And(Inv(*T.pre), T.Bad), z3.BoolVal(False))),
        ]


    def spacer(chc, timeout=5000):
        s = z3.SolverFor("HORN")
        s.set("engine", "spacer")
        s.set("timeout", timeout)
        s.add(chc)
        res = s.check()
        return "safe" if res == z3.sat else "unsafe" if res == z3.unsat else "unknown"

    return inverso, mk_ts, spacer, vc_gen


@app.cell
def _(inverso, mk_ts, spacer, vc_gen):
    def _medir(T, esperado):
        t0 = time.time()
        r = spacer(vc_gen(T)[1])
        icone = "✅" if r == esperado else ("⚠️" if r == "unknown" else "❌")
        return f"{icone} {r} ({time.time() - t0:.1f}s)"


    _linhas = []
    for _w in (4, 6, 8):
        _q = math.isqrt(2**_w - 1)
        for _B, _esp in ((_q * _q, "safe"), (_q * _q + 1, "unsafe")):
            for _tipo in ("int", "bv"):
                _T = mk_ts(_w, _B, _tipo)
                _linhas.append({
                    "w": _w, "B": _B, "tipo": _tipo, "esperado": _esp,
                    "pós-condições": _medir(_T, _esp),
                    "pré-condições (inverso)": _medir(inverso(_T), _esp),
                })

    mo.vstack([
        mo.md("""
        ### Resultados (timeout 5 s por sistema)

        `B` é o `B_max` e `B_max + 1` da parte 3.

        **Limites observados** (podem variar com a máquina/versão do Z3):
        com `Int` o Spacer decide sempre; com `BitVec` o tempo cresce depressa com `w`
        e em `w = 8` o sistema de pós-condições já dá `unknown` em 5 s
        (o das pré-condições ainda resolve). Os dois sistemas concordam sempre que decidem.
        """),
        mo.ui.table(_linhas, selection=None),
    ])


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    ## 3. O maior `B` seguro

    **Ideia.** O programa é determinístico: para cada `n` ou dá `error` ou não.
    Logo `B` é seguro sse **nenhum** `n < B` dá `error`, e

    > `B_max` = o **menor** `n` que dá `error`.

    **Fórmula.** Depois de `k` voltas: `r = k`, `t = 2k+1`, `s = (k+1)²`.
    Na volta seguinte `s + t + 2 = (r+2)²`. Seja `q = ⌊√M⌋`:

    - há `error` sse existe `r` com `(r+1)² <= n` e `(r+2)² > M`, isto é, sse `n >= q²`;
    - portanto **`B_max = q² = ⌊√(2^w − 1)⌋²`**.

    **Verificação.** (a) Procuramos o menor `n` com `error` executando o programa;
    (b) provamos com o solver que `B_max` é seguro (invariante `I`);
    (c) `B_max + 1` é inseguro porque `n = B_max < B_max + 1` dá `error` (testemunha).

    O invariante é `I ≡ s = (r+1)² ∧ t = 2r+1 ∧ r >= 0`. Provas (para todo o `n < B`):

    1. `init ⇒ I`
    2. `I ∧ guarda ∧ ¬ovf ⇒ I'` (porque `(r+2)² = (r+1)² + (2r+1) + 2`)
    3. `I ∧ s <= n ⇒ ¬ovf` (dá a ausência de `error`)
    """)


@app.cell
def _():
    def da_erro(w, n):
        """Executa o programa com a entrada n; True se chega a error."""
        M = 2**w - 1
        s, t = 1, 1
        while s <= n:
            if s + t + 2 > M:
                return True
            t, s = t + 2, s + t + 2
        return False


    def menor_n_com_erro(w):
        n = 0
        while not da_erro(w, n):
            n += 1
        return n


    def valido(f):
        sol = z3.Solver()
        sol.add(z3.Not(f))
        return sol.check() == z3.unsat


    def prova_seguro(w, B):
        """As 3 provas do invariante, para todo o n com 0 <= n < B."""
        M = 2**w - 1
        n, r, s, t = z3.Ints("n r s t")
        I = lambda r, s, t: z3.And(s == (r + 1) * (r + 1), t == 2 * r + 1, r >= 0)
        dom = z3.And(n >= 0, n < B)
        guarda, ovf = s <= n, s + t + 2 > M
        um, zero = z3.IntVal(1), z3.IntVal(0)
        return (
            valido(z3.Implies(dom, I(zero, um, um))),
            valido(z3.Implies(z3.And(dom, I(r, s, t), guarda, z3.Not(ovf)),
                              I(r + 1, s + t + 2, t + 2))),
            valido(z3.Implies(z3.And(dom, I(r, s, t), guarda), z3.Not(ovf))),
        )

    return da_erro, menor_n_com_erro, prova_seguro


@app.cell
def _(da_erro, menor_n_com_erro, prova_seguro):
    _ok = lambda b: "✓" if b else "✗"
    _linhas = []
    for _w in (4, 6, 8, 12):
        _q = math.isqrt(2**_w - 1)
        _B = menor_n_com_erro(_w)
        _p = prova_seguro(_w, _B)
        _linhas.append({
            "w": _w,
            "B_max (menor n com error)": _B,
            "⌊√(2^w−1)⌋²": _q * _q,
            "coincidem?": _ok(_B == _q * _q),
            "1. init ⇒ I": _ok(_p[0]),
            "2. I preservado": _ok(_p[1]),
            "3. I ⇒ sem overflow": _ok(_p[2]),
            "B_max + 1 inseguro (n = B_max dá error)": _ok(da_erro(_w, _B)),
        })

    # w grande: só as provas com o solver (a procura por execução demoraria)
    _grandes = []
    for _w in (16, 32):
        _B = math.isqrt(2**_w - 1) ** 2
        _p = prova_seguro(_w, _B)
        _grandes.append({"w": _w, "B = ⌊√(2^w−1)⌋²": _B,
                         "provas 1, 2, 3": " ".join(_ok(x) for x in _p),
                         "B + 1 inseguro (n = B dá error)": _ok(da_erro(_w, _B))})

    mo.vstack([
        mo.md("### Resultado da parte 3"),
        mo.ui.table(_linhas, selection=None),
        mo.md("Para `w` maior, a fórmula `B = q²` e as mesmas provas:"),
        mo.ui.table(_grandes, selection=None),
    ])


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    ## 4. Terminação

    **Ranking:** `f(s) = M − s`.

    - `f >= 0`: dentro do ciclo `s <= M` (garantido pelo invariante);
    - `f` decresce: em cada volta `s' = s + t + 2 > s`, logo `f(s') < f(s)`.

    Um valor natural que decresce estritamente a cada volta não pode decrescer
    para sempre: o ciclo dá um nº finito de voltas e o programa acaba em `stop` ou `error`.

    **Em CHCs:** acrescentamos às cláusulas 1 e 2 do Spacer duas cláusulas do ranking
    (valem só nas voltas do ciclo):

    - `Inv ∧ Tr ∧ volta ⇒ f(s) >= 0`
    - `Inv ∧ Tr ∧ volta ⇒ f(s') < f(s)`

    Se o Spacer devolver `sat`, existe um `Inv` que as satisfaz a todas. A prova não depende de `B`.

    O look-ahead seria:
    O look-ahead é mais trabalhoso aqui. A ideia é desenrolar o ciclo k vezes e provar que ao
    fim de k passos já se está em stop ou error. Isso exige escolher um k que depende de w (aqui q + 2),
    e a fórmula cresce com w. A prova também fica mais difícil de explicar no relatório.
    A classe CFA já tem a maior parte da maquinaria, mas seria código extra para chegar ao mesmo resultado.
    """)


@app.cell
def _(mk_ts, spacer, vc_gen):
    def vc_termina(T):
        Inv, (c_init, c_ind, _) = vc_gen(T)
        todas = T.pre + T.post
        base = z3.And(Inv(*T.pre), T.Tr, T.volta)
        return [c_init, c_ind,
                z3.ForAll(todas, z3.Implies(base, T.limitado)),
                z3.ForAll(todas, z3.Implies(base, T.decresce))]


    _linhas = []
    for _w in (4, 6, 8):
        _q = math.isqrt(2**_w - 1)
        for _tipo in ("int", "bv"):
            _r = spacer(vc_termina(mk_ts(_w, _q * _q, _tipo)))
            _linhas.append({
                "w": _w, "tipo": _tipo, "Spacer": _r,
                "termina?": {"safe": "sim", "unsafe": "não",
                             "unknown": "unknown"}[_r],
            })

    mo.vstack([
        mo.md("### Resultado da terminação (`B = B_max`)"),
        mo.ui.table(_linhas, selection=None),
    ])


if __name__ == "__main__":
    app.run()
