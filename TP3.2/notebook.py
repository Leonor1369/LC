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
    assert r^2 <= n < (r+1)^2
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

    Para a **alcançabilidade de overflow**, usamos a pré-condição existencial
    `W(error) = True` e `W(stop) = False`. O programa pode chegar a `error`
    se `W(init)` for satisfazível. Denotamos esta análise de alcançabilidade
    por `W`, para a distinguir do wp da asserção:

    | local | pré-condição para chegar a `ERROR` |
    |---|---|
    | `error` (overflow alcançado) | `True` |
    | `stop` (sem overflow) | `False` |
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

    **wp da asserção final.** Para a pós-condição
    `A ≡ r² <= n < (r+1)²`, o transformador é:

    ```text
    wp(error) = False
    wp(stop)  = A
    wp(loop)  = (s <= n ∧ ¬ovf ∧ wp(loop)[r+1,t+2,s+t+2/r,t,s])
                ∨ (s > n ∧ A)
    wp(init)  = 0 <= n < B ∧ wp(loop)[0,1,1/r,s,t]
    ```

    O ramo de overflow conduz a `ERROR`, onde a pós-condição é falsa.
    `W_k` é a análise limitada de alcançabilidade de `ERROR`; o wp acima
    verifica separadamente a asserção em `STOP`.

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
        """Devolve n que chega a error, None se impossível, e falha em unknown."""
        sol = z3.Solver()
        sol.add(self.wp("init", k))
        resultado = sol.check()
        if resultado == z3.sat:
            return sol.model()[self.n].as_long()
        if resultado == z3.unsat:
            return None
        raise RuntimeError(f"Z3 não decidiu a alcançabilidade: {sol.reason_unknown()}")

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

    O sistema de pós-condições é seguro sse existe `Inv` com:

    1. `Init ⇒ Inv`
    2. `Inv ∧ Tr ⇒ Inv'`
    3. `Inv ∧ Bad ⇒ False`

    O Spacer procura o `Inv`: `sat` = seguro, `unsat` = inseguro, `unknown` = não decidiu.

    - **Pós-condições:** o sistema normal (`Init` = entrada, `Bad` = `error`), `Inv` = estados alcançáveis.
    - **Pré-condições:** usamos o sistema inverso (`Init := Bad`, `Bad := Init`, `Tr` ao contrário), `Inv` = estados que chegam a `error`.

    O sistema inverso é uma formulação por relação de estados com o `pc`;
    é equivalente à análise para trás, mas não é a apresentação explícita
    com um predicado `W_local` por cada local do CFA. O `wp` local está
    definido na secção 1; os resultados abaixo comparam os dois sistemas
    de CHCs usados neste notebook.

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

        **Limites observados:** resultados e tempos dependem da versão do Z3,
        da máquina, da codificação e do timeout. `unknown` é um limite
        experimental, não uma conclusão de segurança ou insegurança. A tabela
        regista o resultado efetivamente obtido; não se presume que `Int` ou
        `BitVec` decida sempre nem que as duas formulações tenham o mesmo
        desempenho.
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

    Como `w` é par, escrevendo `a = 2^(w/2)`, temos `M = a²−1` e
    `q = a−1`. A fórmula pedida em função de `w` fica
    **`B_max = (2^(w/2) − 1)²`**. A prova simbólica abaixo usa um `a`
    inteiro arbitrário com `a >= 2`, não apenas larguras concretas.

    **Verificação.** Provamos segurança para `B_max` com um invariante,
    verificamos a asserção em `STOP` e usamos `n = B_max` como testemunha
    de overflow para o limite `B_max + 1`. Para qualquer `a >= 2`, depois de
    `a−2` iterações seguras, `r = a−2`, `s = (a−1)²` e `t = 2a−3`.
    Com `n = B_max = (a−1)²`, a guarda ainda é verdadeira, mas
    `s+t+2 = a² > M = a²−1`. As iterações anteriores são seguras porque
    os valores de `s` seguintes não excedem `(a−1)² <= M`.

    O invariante é `I ≡ s = (r+1)² ∧ t = 2r+1 ∧ r >= 0 ∧ r² <= n`.
    As obrigações são:

    1. `init ⇒ I`
    2. `I ∧ guarda ∧ ¬ovf ⇒ I'` (porque `(r+2)² = (r+1)² + (2r+1) + 2`)
    3. `I ∧ s <= n ⇒ ¬ovf` (para `B = B_max`)
    4. `I ∧ s > n ⇒ r² <= n < (r+1)²` (asserção em `STOP`)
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


    def valido(f):
        sol = z3.Solver()
        sol.add(z3.Not(f))
        resultado = sol.check()
        if resultado == z3.unsat:
            return True
        if resultado == z3.sat:
            return False
        raise RuntimeError(f"Z3 não decidiu a obrigação: {sol.reason_unknown()}")


    def prova_seguro(w, B):
        """Prova init, preservação, ausência de overflow e assert em STOP."""
        M = 2**w - 1
        n, r, s, t = z3.Ints("n r s t")
        I = lambda r, s, t: z3.And(
            s == (r + 1) * (r + 1), t == 2 * r + 1, r >= 0, r * r <= n
        )
        dom = z3.And(n >= 0, n < B)
        guarda, ovf = s <= n, s + t + 2 > M
        um, zero = z3.IntVal(1), z3.IntVal(0)
        return (
            valido(z3.Implies(dom, I(zero, um, um))),
            valido(z3.Implies(z3.And(dom, I(r, s, t), guarda, z3.Not(ovf)),
                              I(r + 1, s + t + 2, t + 2))),
            valido(z3.Implies(z3.And(dom, I(r, s, t), guarda), z3.Not(ovf))),
            valido(z3.Implies(z3.And(dom, I(r, s, t), s > n),
                               z3.And(r * r <= n, n < (r + 1) * (r + 1)))),
        )

    def prova_formula_w_par():
        """Prova as obrigações para todo a=2**(w/2), com a inteiro >= 2."""
        a, n, r, s, t = z3.Ints("a n r s t")
        M, B = a * a - 1, (a - 1) * (a - 1)
        dom = z3.And(a >= 2, n >= 0, n < B)
        I = z3.And(s == (r + 1) * (r + 1), t == 2 * r + 1,
                   r >= 0, r * r <= n)
        I_init = z3.And(1 == (0 + 1) * (0 + 1), 1 == 2 * 0 + 1,
                        0 >= 0, 0 * 0 <= n)
        I_next = z3.And(
            s + t + 2 == (r + 2) * (r + 2),
            t + 2 == 2 * (r + 1) + 1,
            r + 1 >= 0,
            (r + 1) * (r + 1) <= n,
        )
        witness = z3.And(
            (a - 1) * (a - 1) <= (a - 1) * (a - 1),
            (a - 1) * (a - 1) + (2 * a - 3) + 2 > M,
        )
        return (
            valido(z3.Implies(dom, I_init)),
            valido(z3.Implies(
                z3.And(dom, I, s <= n, s + t + 2 <= M), I_next
            )),
            valido(z3.Implies(z3.And(dom, I, s <= n), s + t + 2 <= M)),
            valido(z3.Implies(
                z3.And(dom, I, s > n),
                z3.And(r * r <= n, n < (r + 1) * (r + 1))
            )),
            valido(z3.Implies(a >= 2, witness)),
        )

    return da_erro, prova_formula_w_par, prova_seguro


@app.cell
def _(da_erro, prova_formula_w_par, prova_seguro):
    _ok = lambda b: "✓" if b else "✗"
    _formula = prova_formula_w_par()
    _linhas = []
    for _w in (2, 4, 6, 8, 12):
        _B = (2 ** (_w // 2) - 1) ** 2
        _p = prova_seguro(_w, _B)
        _todos_seguro = all(not da_erro(_w, _n) for _n in range(_B))
        _linhas.append({
            "w": _w,
            "B_max = (2^(w/2)−1)²": _B,
            "todos n < B sem overflow": _ok(_todos_seguro),
            "1. init ⇒ I": _ok(_p[0]),
            "2. I preservado": _ok(_p[1]),
            "3. I ⇒ sem overflow": _ok(_p[2]),
            "4. assert em STOP": _ok(_p[3]),
            "B_max + 1 inseguro (n=B_max)": _ok(da_erro(_w, _B)),
        })

    # Para larguras maiores, evitamos enumerar todas as entradas.
    _grandes = []
    for _w in (16, 32):
        _B = (2 ** (_w // 2) - 1) ** 2
        _p = prova_seguro(_w, _B)
        _grandes.append({"w": _w, "B = ⌊√(2^w−1)⌋²": _B,
                         "provas 1, 2, 3, assert": " ".join(_ok(x) for x in _p),
                         "B + 1 inseguro (n = B dá error)": _ok(da_erro(_w, _B))})

    mo.vstack([
        mo.md("### Resultado da parte 3\n\n"
              "**Provas simbólicas para todo `w` par** "
              "(com `a = 2^(w/2)`; por ordem: inicialização, preservação, "
              "ausência de overflow, assert em STOP e testemunha de "
              "`B_max+1`): " + " ".join(_ok(x) for x in _formula)
              + "\n\nA tabela testa instâncias concretas; nos `w` pequenos, "
              "também enumera todas as entradas `n < B`. Estes testes são "
              "confirmações executáveis, não substituem a prova simbólica."),
        mo.ui.table(_linhas, selection=None),
        mo.md("Para `w` maior, a fórmula `B = q²` e as mesmas provas:"),
        mo.ui.table(_grandes, selection=None),
    ])


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    ## 4. Terminação

    **Ranking:** `f(s) = M − s`.

    - `f >= 0`: em cada estado alcançável de `LOOP`, `s <= M`;
    - `f` decresce: `t = 2r+1 >= 1`, logo em cada volta segura
      `s' = s + t + 2 > s` e `f(s') < f(s)`.

    Um valor natural que decresce estritamente a cada volta não pode decrescer
    para sempre: o ciclo dá um nº finito de voltas e o programa acaba em `stop` ou `error`.

    **Em CHCs:** acrescentamos às cláusulas 1 e 2 do Spacer duas cláusulas do ranking
    (valem só nas voltas do ciclo):

    - `Inv ∧ Tr ∧ volta ⇒ f(s) >= 0`
    - `Inv ∧ Tr ∧ volta ⇒ f(s') < f(s)`

    Se o Spacer devolver `safe`, existe um `Inv` que satisfaz as obrigações
    codificadas. `unsafe` ou `unknown` **não provam não-terminação**: indicam,
    respetivamente, que esta codificação não encontrou um ranking válido ou
    que o solver não decidiu.

    O argumento do ranking não depende do limite seguro `B`: para `Int`, cada
    entrada finita acaba em `STOP` ou chega ao estado terminal `ERROR`; para
    `BitVec`, o valor do limite tem de ser representável na largura escolhida.
    A tabela testa `B_max` e `B_max+1`, incluindo a terminação de uma execução
    que termina em `ERROR`.

    O look-ahead é mais trabalhoso aqui. A ideia é desenrolar o ciclo `k` vezes e provar que ao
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
            for _B in (_q * _q, _q * _q + 1):
                _r = spacer(vc_termina(mk_ts(_w, _B, _tipo)))
                _linhas.append({
                    "w": _w, "B": _B, "tipo": _tipo, "Spacer": _r,
                    "ranking provado?": {
                        "safe": "sim", "unsafe": "não provado",
                        "unknown": "não decidido",
                    }[_r],
                })

    mo.vstack([
        mo.md("### Resultado da terminação (`B = B_max` e `B_max + 1`)"),
        mo.ui.table(_linhas, selection=None),
    ])


@app.cell(hide_code=True)
def _():
    mo.md("""
    ## Utilização de LLM

    - **Claude** — utilizado como apoio para compreender o enunciado, os CHCs
      e o funcionamento do Spacer.
      [Conversa partilhada](https://claude.ai/share/fc243a5b-d02a-4e10-86f4-7e9ca4f854e9)

    - **Claude** - pedi para me ajudar a perceber o que falta onde existe erros etc 
        [Conversa](https://claude.ai/share/277b8e35-e174-49b4-bb57-36eb102be043)
    """)

if __name__ == "__main__":
    app.run()
