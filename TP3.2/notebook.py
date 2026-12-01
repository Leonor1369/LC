import marimo

app = marimo.App(width="medium")

with app.setup:
    import math
    import marimo as mo
    import z3
    from pysmt.shortcuts import (
        Symbol, Int, Equals, NotEquals, GE, GT, LE, LT, Plus, Times, Minus,
        And, Or, Not, Implies, Solver, simplify, is_sat, is_unsat, get_model,
    )
    from pysmt.typing import INT


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    # Exercício 2 — Raiz quadrada inteira (SFOTS, wp, CHCs, maior `B`)

    ```text
    INPUT n
    assume 0 <= n < B
    r, s, t = 0, 1, 1
    while s <= n:
        r, t = r + 1, t + 2
        s = s + t
    OUTPUT r
    ```

    Seguimos o estilo das fichas 9 a 11: estados como dicionários
    (`genState`), predicados `init`, `trans`, `error`, BMC com `k` a crescer,
    k-indução e o `wp` calculado por substituição, aumentando o número de
    tentativas.

    Notação: `M = 2^w - 1` é o maior inteiro sem sinal de `w` bits e
    `ovf(s,t) = s + t + 2 > M` é o **overflow** da soma do ciclo.
    (O `t` já foi incrementado: `s' = s + (t+2)`.)

    Nas partes 1, 3 e 4 usamos `INT` do pySMT (como nas fichas) com a guarda
    de overflow escrita explicitamente. Na parte 2 comparamos `BitVec` com `Int`.
    """)
    return


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    ## 1. O CFA

    Locais (guardados em `pc`): `INIT = 0`, `LOOP = 1`, `STOP = 2`, `ERROR = 3`.

    ```text
    INIT --(n < B ; r,s,t := 0,1,1)---------------------> LOOP
    LOOP --(s <= n, ¬ovf ; r,t,s := r+1,t+2,s+t+2)------> LOOP
    LOOP --(s > n)--------------------------------------> STOP
    LOOP --(s <= n, ovf)--------------------------------> ERROR
    ```

    `STOP` e `ERROR` ficam parados (para a transição ser total).
    """)
    return


@app.cell
def _():
    INIT, LOOP, STOP, ERROR = 0, 1, 2, 3
    VARS = ['pc', 'n', 'r', 's', 't']


    def genState(vars, s, i):
        """i-ésima cópia das variáveis do estado, com etiqueta s (como na ficha 9)."""
        state = {}
        for v in vars:
            state[v] = Symbol(v + '!' + s + str(i), INT)
        return state


    def modelo(w, B):
        """
        Devolve (init, trans, error) do SFOTS para inteiros de w bits e limite B.
        Cada função recebe estados (dicionários) como na ficha 9.
        """
        M = 2**w - 1

        def ovf(s):
            return GT(Plus(s['s'], s['t'], Int(2)), Int(M))

        def init(s):
            return And(
                Equals(s['pc'], Int(INIT)),
                GE(s['n'], Int(0)),
                LT(s['n'], Int(B)),
            )

        def error(s):
            return Equals(s['pc'], Int(ERROR))

        def trans(s, p):
            guarda = LE(s['s'], s['n'])
            fica = lambda vs: And([Equals(p[v], s[v]) for v in vs])
            return Or(
                # INIT -> LOOP : r, s, t = 0, 1, 1
                And(Equals(s['pc'], Int(INIT)), Equals(p['pc'], Int(LOOP)),
                    Equals(p['n'], s['n']), Equals(p['r'], Int(0)),
                    Equals(p['s'], Int(1)), Equals(p['t'], Int(1))),
                # LOOP -> LOOP : r, t, s = r+1, t+2, s+t+2
                And(Equals(s['pc'], Int(LOOP)), guarda, Not(ovf(s)),
                    Equals(p['pc'], Int(LOOP)), Equals(p['n'], s['n']),
                    Equals(p['r'], Plus(s['r'], Int(1))),
                    Equals(p['t'], Plus(s['t'], Int(2))),
                    Equals(p['s'], Plus(s['s'], s['t'], Int(2)))),
                # LOOP -> STOP : s > n
                And(Equals(s['pc'], Int(LOOP)), Not(guarda),
                    Equals(p['pc'], Int(STOP)), fica(['n', 'r', 's', 't'])),
                # LOOP -> ERROR : s <= n e overflow
                And(Equals(s['pc'], Int(LOOP)), guarda, ovf(s),
                    Equals(p['pc'], Int(ERROR)), fica(['n', 'r', 's', 't'])),
                # STOP -> STOP e ERROR -> ERROR
                And(Or(Equals(s['pc'], Int(STOP)), Equals(s['pc'], Int(ERROR))),
                    fica(VARS)),
            )

        return init, trans, error


    def genTrace(vars, init, trans, n):
        """Gera um traço com n transições (como na ficha 9) e devolve-o como lista."""
        with Solver(name="z3") as solver:
            X = [genState(vars, 'X', i) for i in range(n + 1)]
            I = init(X[0])
            Tks = [trans(X[i], X[i + 1]) for i in range(n)]
            if solver.solve([I, And(Tks)]):
                return [{v: solver.get_py_value(X[i][v]) for v in vars}
                        for i in range(n + 1)]
        return None


    def bmc_error(vars, init, trans, error, K):
        """
        BMC (ficha 12): tenta k = 1, 2, ..., K. Devolve (k, traço) se encontrar
        um traço que acaba em error, ou None.
        """
        for k in range(1, K + 1):
            with Solver(name="z3") as solver:
                X = [genState(vars, 'X', i) for i in range(k + 1)]
                solver.add_assertion(init(X[0]))
                for i in range(k):
                    solver.add_assertion(trans(X[i], X[i + 1]))
                solver.add_assertion(error(X[k]))
                if solver.solve():
                    return k, [{v: solver.get_py_value(X[i][v]) for v in vars}
                               for i in range(k + 1)]
        return None


    def k_induction(vars, init, trans, prop, k):
        """
        k-indução (ficha 8): caso base com k estados, passo com k+1 estados.
        Devolve True se prop é válida em todos os estados alcançáveis.
        """
        # caso base: estados 0..k-1, partindo de init
        with Solver(name="z3") as solver:
            X = [genState(vars, 'X', i) for i in range(k)]
            solver.add_assertion(init(X[0]))
            for i in range(k - 1):
                solver.add_assertion(trans(X[i], X[i + 1]))
            solver.add_assertion(Or([Not(prop(x)) for x in X]))
            if solver.solve():
                return False
        # passo: estados 0..k, sem init; prop nos k primeiros => prop no último
        with Solver(name="z3") as solver:
            X = [genState(vars, 'Y', i) for i in range(k + 1)]
            for i in range(k):
                solver.add_assertion(trans(X[i], X[i + 1]))
                solver.add_assertion(prop(X[i]))
            solver.add_assertion(Not(prop(X[k])))
            if solver.solve():
                return False
        return True
    return (
        ERROR, INIT, LOOP, STOP, VARS, bmc_error, genState, genTrace,
        k_induction, modelo,
    )


@app.cell
def _(VARS, bmc_error, genTrace, modelo):
    _nome_pc = {0: "INIT", 1: "LOOP", 2: "STOP", 3: "ERROR"}

    # (a) Um traço de 5 transições com w = 4 e B = 9, só para ver o modelo a andar
    _init, _trans, _err = modelo(4, 9)
    _tr = genTrace(VARS, _init, _trans, 5)
    _tabela_traco = [
        {"passo": i, "local": _nome_pc[st["pc"]], "n": st["n"],
         "r": st["r"], "s": st["s"], "t": st["t"]}
        for i, st in enumerate(_tr)
    ]

    # (b) BMC: B_max = 9 (seguro) e B_max + 1 = 10 (inseguro) para w = 4
    _tabela_bmc = []
    for _B, _rotulo in ((9, "B_max (seguro)"), (10, "B_max + 1 (inseguro)")):
        _i, _t, _e = modelo(4, _B)
        _res = bmc_error(VARS, _i, _t, _e, 10)
        _tabela_bmc.append({
            "B": _B,
            "qual é este B": _rotulo,
            "o BMC encontrou error?": "sim" if _res else "não (até 10 passos)",
            "em quantos passos": _res[0] if _res else "-",
            "n do contra-exemplo": _res[1][0]["n"] if _res else "-",
        })

    mo.vstack([
        mo.md("""
        ### Teste do modelo (w = 4)

        **(a) Um traço do SFOTS.** Cada linha é um estado; o `local` diz em que
        ponto do CFA estamos. O solver escolhe um `n < 9` qualquer.
        """),
        mo.ui.table(_tabela_traco, selection=None),
        mo.md("""
        **(b) BMC à procura de `error`.** Para cada `B` o BMC tenta 1, 2, 3, ...
        passos. Se encontra, mostra em quantos passos e qual o `n` que causa o overflow.
        """),
        mo.ui.table(_tabela_bmc, selection=None),
    ])
    return


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    ## 1b. Transformadores de predicados (wp) — ficha 11

    Como na ficha 11, o wp de uma atribuição é uma **substituição** e o wp de
    uma aresta com guarda `G` é `G ∧ ...` (usamos a forma "existencial" da ficha,
    onde `error ≡ True` e `stop ≡ False`, e o sistema é inseguro se `system` é
    satisfazível).

    | local | predicado |
    |---|---|
    | `error` | `True` |
    | `stop` | `False` |
    | `loop` | `W(loop) = (s<=n ∧ ovf) ∨ (s<=n ∧ ¬ovf ∧ W(loop)[r+1, t+2, s+t+2]) ∨ (s>n ∧ False)` |
    | `system` (início) | `0 <= n < B ∧ W(loop)[r,s,t := 0,1,1]` |

    `W(loop)` é recursivo (por causa do ciclo), por isso **iteramos**:
    `W_0 = s<=n ∧ ovf`, `W_{i+1} = (s<=n ∧ ovf) ∨ (s<=n ∧ ¬ovf ∧ W_i[...])`.
    Em cada tentativa verificamos se `system` é satisfazível.
    """)
    return


@app.cell
def _():
    def wp_inseguro(w, B, N):
        """
        Aproxima wp*(error) com até N tentativas (ficha 11, ex. 3).
        Devolve ('unsafe', i, n) se existir um n < B que chega a error em i
        voltas; ou ('sem erro', N, None).
        """
        M = 2**w - 1
        n, r, s, t = [Symbol(v, INT) for v in ('n', 'r', 's', 't')]
        guarda = LE(s, n)
        ovf = GT(Plus(s, t, Int(2)), Int(M))
        erro_aqui = And(guarda, ovf)

        wp = erro_aqui                                   # W_0
        for i in range(N + 1):
            system = And(GE(n, Int(0)), LT(n, Int(B)),
                         wp.substitute({r: Int(0), s: Int(1), t: Int(1)}))
            with Solver(name="z3") as solver:
                solver.add_assertion(system)
                if solver.solve():
                    return 'unsafe', i, solver.get_py_value(n)
            passo = wp.substitute({r: Plus(r, Int(1)),
                                   t: Plus(t, Int(2)),
                                   s: Plus(s, t, Int(2))})
            wp = simplify(Or(erro_aqui, And(guarda, Not(ovf), passo)))
        return 'sem erro', N, None


    def verifica_invariante(w, B):
        """
        I -> wp(loop, I), com I: s=(r+1)^2, t=2r+1, r>=0, 0<=n<B.
        wp(loop, I) = (s<=n ∧ ¬ovf → I[r+1,t+2,s+t+2]) ∧ ¬(s<=n ∧ ovf).
        Devolve (indutivo, estabelecido_por_init).
        """
        M = 2**w - 1
        n, r, s, t = [Symbol(v, INT) for v in ('n', 'r', 's', 't')]
        guarda = LE(s, n)
        ovf = GT(Plus(s, t, Int(2)), Int(M))

        I = And(Equals(s, Times(Plus(r, Int(1)), Plus(r, Int(1)))),
                Equals(t, Plus(Times(Int(2), r), Int(1))),
                GE(r, Int(0)), GE(n, Int(0)), LT(n, Int(B)))
        I_prox = I.substitute({r: Plus(r, Int(1)), t: Plus(t, Int(2)),
                               s: Plus(s, t, Int(2))})
        wp_loop = And(Implies(And(guarda, Not(ovf)), I_prox),
                      Not(And(guarda, ovf)))
        indutivo = is_unsat(And(I, Not(wp_loop)))
        inicial = is_unsat(And(GE(n, Int(0)), LT(n, Int(B)),
                               Not(I.substitute({r: Int(0), s: Int(1), t: Int(1)}))))
        return indutivo, inicial
    return verifica_invariante, wp_inseguro


@app.cell
def _(verifica_invariante, wp_inseguro):
    _tabela_wp = []
    for _w in (4, 6, 8):
        _q = math.isqrt(2**_w - 1)
        for _B, _rotulo in ((_q * _q, "B_max"), (_q * _q + 1, "B_max + 1")):
            _estado, _voltas, _n = wp_inseguro(_w, _B, 2**(_w // 2) + 2)
            _tabela_wp.append({
                "w": _w,
                "B": _B,
                "qual é este B": _rotulo,
                "conclusão": ("INSEGURO: existe n que chega a error"
                              if _estado == "unsafe"
                              else "nenhum erro encontrado (só até ao limite de tentativas)"),
                "tentativas usadas": _voltas,
                "n que dá overflow": _n if _n is not None else "-",
            })

    mo.vstack([
        mo.md("""
        ### wp por tentativas (ficha 11)

        Cada tentativa alarga em 1 volta do ciclo o conjunto de estados que
        chegam a `error`. **Se aparece um `n < B` nesse conjunto, o programa é
        inseguro.** Se não aparece, só sabemos que não há erro *até ao limite de
        tentativas*: isto **não prova** segurança. A prova vem da k-indução (parte 3)
        e do invariante (secção seguinte).
        """),
        mo.ui.table(_tabela_wp, selection=None),
    ])
    return


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    ## 1c. O invariante do ciclo, explicado

    **O que o invariante diz.** Depois de `k` voltas sem overflow:

    ```text
    r = k        t = 2k + 1        s = (k+1)²
    ```

    ou, escrito só com as variáveis do estado:

    ```text
    I  ≡  s = (r+1)²  ∧  t = 2r + 1  ∧  r >= 0  ∧  0 <= n < B     (quando pc ≠ INIT)
    ```

    **A ideia.** `s` é o *próximo quadrado perfeito* acima de `r²`, e `t` é a
    diferença entre quadrados consecutivos. Em cada volta, `s` salta para o quadrado
    seguinte: `s' = s + t + 2 = (r+1)² + (2r+1) + 2 = (r+2)²`. Por isso `s` percorre
    1, 4, 9, 16, 25, ... e o ciclo para quando `s > n`, isto é, com `r = ⌊√n⌋`.

    **Para que serve (porque é preciso).** Queremos provar *"nunca há overflow"*,
    mas essa propriedade sozinha **não é indutiva**: o solver pode partir de um
    estado `loop` qualquer, inalcançável na prática (por exemplo `s = M`, `t = M`),
    onde a próxima soma estoura. O invariante exclui esses estados, e com ele a
    prova fecha em 3 passos:

    1. **Início:** `init ⇒ I`, porque `r, s, t = 0, 1, 1` e `1 = (0+1)²`, `1 = 2·0+1`.
    2. **Preservação:** `I ∧ transição ⇒ I'`, porque `(r+2)² = (r+1)² + (2r+1) + 2`.
    3. **Segurança:** `I ∧ s <= n ⇒ s + t + 2 <= M`. Com `B = q²` (`q = ⌊√M⌋`):
       `s = (r+1)² <= n < q²` dá `r + 1 < q`, logo `s + t + 2 = (r+2)² <= q² <= M`.
       Se `B = q² + 1`, o `n = q²` passa a ser permitido e dá `(q+1)² > M`: overflow.

    As duas tabelas abaixo mostram isto na prática com `w = 4` (`M = 15`, `q = 3`,
    `B_max = 9`): primeiro duas execuções concretas, depois a verificação com o solver.
    """)
    return


@app.cell
def _():
    def _execucao(w, n):
        """Executa o programa à mão (inteiros Python) e regista o invariante."""
        M = 2**w - 1
        r, s, t, k = 0, 1, 1, 0
        linhas = []
        while True:
            guarda = s <= n
            prox = s + t + 2
            overflow = guarda and prox > M
            linhas.append({
                "volta k": k, "r": r, "s": s, "t": t,
                "(r+1)²": (r + 1) ** 2, "2r+1": 2 * r + 1,
                "I vale?": "sim" if (s == (r + 1) ** 2 and t == 2 * r + 1) else "NÃO",
                "s <= n?": "sim" if guarda else "não",
                "s+t+2": prox if guarda else "-",
                "overflow (> M)?": ("SIM" if overflow else "não") if guarda else "-",
                "próximo local": ("ERROR" if overflow else "LOOP") if guarda else "STOP",
            })
            if not guarda or overflow:
                return linhas
            r, t, s, k = r + 1, t + 2, prox, k + 1

    mo.vstack([
        mo.md("""
        ### O invariante numa execução (w = 4, M = 15)

        **`n = 8`** (permitido com `B = 9`): `s` percorre 1, 4, 9 e o programa
        pára em `STOP` com `r = 2 = ⌊√8⌋`. Em todas as linhas `I` vale e nunca há overflow.
        """),
        mo.ui.table(_execucao(4, 8), selection=None),
        mo.md("""
        **`n = 9`** (só permitido com `B = 10 = B_max + 1`): na volta 2 temos `s = 9 <= n`
        e a soma seguinte seria `9 + 5 + 2 = 16 > 15`. É o overflow que torna `B_max + 1`
        inseguro. Repara que `I` ainda vale na linha onde o erro acontece: o invariante
        descreve os estados, e `n = 9` é que já não cabe no limite `B`.
        """),
        mo.ui.table(_execucao(4, 9), selection=None),
    ])
    return


@app.cell
def _(verifica_invariante):
    _tabela_inv = []
    for _w in (4, 6, 8, 16):
        _q = math.isqrt(2**_w - 1)
        _ind, _ini = verifica_invariante(_w, _q * _q)
        _tabela_inv.append({
            "w": _w,
            "B = B_max": _q * _q,
            "1. início: init ⇒ I": "✓" if _ini else "✗",
            "2. preservação: I ⇒ wp(loop, I)": "✓" if _ind else "✗",
        })
    mo.vstack([
        mo.md("""
        ### Verificação do invariante com o solver

        `✓` = o solver provou (a fórmula negada é insatisfazível). `wp(loop, I)`
        junta as duas condições: *"se o ciclo corre, `I` mantém-se"* e *"o ciclo nunca
        vai para `error`"*, por isso o passo 2 inclui a prova de ausência de overflow
        (passo 3).
        """),
        mo.ui.table(_tabela_inv, selection=None),
    ])
    return


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    ## 2. Sistemas de CHCs (como na ficha do Spacer)

    A ficha descreve um sistema de transições `Ts` com `Init`, `Tr` e `Bad`, e
    o **princípio da indução**: o sistema é seguro sse existe `Inv(v)` tal que

    1. (initiation) `Init ⇒ Inv`
    2. (induction)  `Inv ∧ Tr ⇒ Inv'`
    3. (safety)     `Inv ∧ Bad ⇒ False`

    O Spacer procura ele próprio o invariante: `sat` = seguro (e dá o `Inv`),
    `unsat` = inseguro. Usamos o `Ts`, o `vc_gen` e o `solve_horn` da ficha.

    - **Orientado às pós-condições:** o `Ts` do programa (parte dos estados
      iniciais e avança). `Inv` aproxima os estados **alcançáveis**.
    - **Orientado às pré-condições:** o `Ts` **inverso** (`Init := Bad`,
      `Bad := Init`, `Tr` com pré e pós trocados). `Inv` aproxima os estados
      **inseguros** (que chegam a `error`).

    O tipo é `"bv"` (BitVec de `w` bits; a soma do overflow usa 2 bits extra)
    ou `"int"`. Se o Spacer não decide no tempo dado, o resultado é `unknown`
    (é o limite a documentar).
    """)
    return


@app.cell
def _():
    # ---------- copiado/simplificado da ficha ----------
    class Ts(object):
        """Sistema de transições: variáveis (pre, post), Init, Tr, Bad."""

        def __init__(self, name='Ts'):
            self.name = name
            self._vars = []
            self._named_vars = dict()
            self.Tr = z3.BoolVal(True)
            self.Init = z3.BoolVal(True)
            self.Bad = z3.BoolVal(False)

        def add_var(self, sort, name):
            """Devolve o par (pre, post) da variável."""
            v_in = z3.Const(name, sort)
            v_out = z3.Const(name + "'", sort)
            self._vars.append((v_in, v_out))
            self._named_vars[name] = (v_in, v_out)
            return (v_in, v_out)

        def pre_vars(self):
            return [u for (u, v) in self._vars]

        def post_vars(self):
            return [v for (u, v) in self._vars]

        def all(self):
            return self.pre_vars() + self.post_vars()

        def sig(self):
            return [v.sort() for (u, v) in self._vars]

        def __repr__(self):
            return ('Transition System: ' + self.name + '\n\tInit: ' + str(self.Init)
                    + '\n\tBad: ' + str(self.Bad) + '\n\tTr: ' + str(self.Tr))


    def vc_gen(T):
        """As 3 CHCs do princípio da indução (da ficha)."""
        Inv = z3.Function('Inv', *(T.sig() + [z3.BoolSort()]))
        InvPre = Inv(*T.pre_vars())
        InvPos = Inv(*T.post_vars())
        all_vars = T.all()
        vc_init = z3.ForAll(all_vars, z3.Implies(T.Init, InvPre))
        vc_ind = z3.ForAll(all_vars, z3.Implies(z3.And(InvPre, T.Tr), InvPos))
        vc_bad = z3.ForAll(all_vars, z3.Implies(z3.And(InvPre, T.Bad), z3.BoolVal(False)))
        return [vc_init, vc_ind, vc_bad], InvPre


    def solve_horn(chc, timeout=5000, max_unfold=0):
        """Resolve CHCs com o Spacer (como na ficha) com timeout em ms."""
        s = z3.SolverFor('HORN')
        s.set('engine', 'spacer')
        s.set('spacer.order_children', 2)
        s.set('xform.inline_eager', False)
        s.set('xform.inline_linear', False)
        s.set('xform.slice', False)
        if max_unfold > 0:
            s.set('spacer.max_level', max_unfold)
        s.set('timeout', timeout)
        s.add(chc)
        res = s.check()
        return res, (s.model() if res == z3.sat else None)


    def inverso(T):
        """Ts inverso: Init := Bad, Bad := Init e Tr com pre/post trocados."""
        R = Ts(T.name + '_inv')
        for (u, v) in T._vars:
            R.add_var(u.sort(), u.decl().name())
        trocas = [(u, v) for (u, v) in T._vars] + [(v, u) for (u, v) in T._vars]
        R.Init = T.Bad
        R.Bad = T.Init
        R.Tr = z3.substitute(T.Tr, *trocas)
        return R


    # ---------- o Ts do programa da raiz inteira ----------
    INIT_, LOOP_, STOP_, ERROR_ = 0, 1, 2, 3


    def mk_ts(w, B, tipo="int"):
        """Ts do programa. Devolve (T, ops) com as operações usadas na terminação."""
        M = 2**w - 1
        bv = (tipo == "bv")
        S = z3.BitVecSort(w) if bv else z3.IntSort()
        Spc = z3.BitVecSort(2) if bv else z3.IntSort()
        val = (lambda x: z3.BitVecVal(x, w)) if bv else z3.IntVal
        loc = (lambda x: z3.BitVecVal(x, 2)) if bv else z3.IntVal
        le = z3.ULE if bv else (lambda a, b: a <= b)
        lt = z3.ULT if bv else (lambda a, b: a < b)

        T = Ts('Raiz')
        pc, pc_ = T.add_var(Spc, 'pc')
        n, n_ = T.add_var(S, 'n')
        r, r_ = T.add_var(S, 'r')
        s, s_ = T.add_var(S, 's')
        t, t_ = T.add_var(S, 't')

        if bv:   # s + t + 2 > M, com 2 bits extra para não dar a volta
            ovf = z3.UGT(z3.ZeroExt(2, s) + z3.ZeroExt(2, t) + z3.BitVecVal(2, w + 2),
                         z3.BitVecVal(M, w + 2))
        else:
            ovf = s + t + 2 > M
        guarda = le(s, n)
        fica = z3.And(n_ == n, r_ == r, s_ == s, t_ == t)

        T.Init = z3.And(pc == loc(INIT_), lt(n, val(B)))
        if not bv:
            T.Init = z3.And(T.Init, n >= 0)
        T.Tr = z3.Or(
            # INIT -> LOOP
            z3.And(pc == loc(INIT_), pc_ == loc(LOOP_), n_ == n,
                   r_ == val(0), s_ == val(1), t_ == val(1)),
            # LOOP -> LOOP
            z3.And(pc == loc(LOOP_), guarda, z3.Not(ovf), pc_ == loc(LOOP_), n_ == n,
                   r_ == r + val(1), t_ == t + val(2), s_ == s + t + val(2)),
            # LOOP -> STOP
            z3.And(pc == loc(LOOP_), z3.Not(guarda), pc_ == loc(STOP_), fica),
            # LOOP -> ERROR
            z3.And(pc == loc(LOOP_), guarda, ovf, pc_ == loc(ERROR_), fica),
            # STOP e ERROR ficam parados
            z3.And(z3.Or(pc == loc(STOP_), pc == loc(ERROR_)), pc_ == pc, fica),
        )
        T.Bad = (pc == loc(ERROR_))

        ops = {
            # uma volta do ciclo (para a terminação)
            "volta": z3.And(pc == loc(LOOP_), pc_ == loc(LOOP_)),
            # ranking f(s) = M - s ; decresce estritamente
            "decresce": lt(val(M) - s_, val(M) - s),
        }
        return T, ops


    def vc_termina(T, ops):
        """
        CHCs da terminação: initiation + induction (como vc_gen) e
        Inv ∧ Tr ∧ volta ⇒ rank(v') < rank(v)   (o ranking decresce).
        """
        vcs, InvPre = vc_gen(T)
        Inv = InvPre.decl()
        InvPre = Inv(*T.pre_vars())
        rank_vc = z3.ForAll(T.all(), z3.Implies(
            z3.And(InvPre, T.Tr, ops["volta"]), ops["decresce"]))
        return [vcs[0], vcs[1], rank_vc], InvPre


    def resultado(res):
        return "safe" if res == z3.sat else "unsafe" if res == z3.unsat else "unknown"
    return Ts, inverso, mk_ts, resultado, solve_horn, vc_gen, vc_termina


@app.cell
def _(inverso, mk_ts, resultado, solve_horn, vc_gen):
    import time

    def _medir(T, esperado):
        """Corre o Spacer e devolve um texto: ícone, resultado e tempo."""
        t0 = time.time()
        vc, _ = vc_gen(T)
        res, _ans = solve_horn(vc)
        r = resultado(res)
        icone = "✅" if r == esperado else ("⚠️" if r == "unknown" else "❌")
        return f"{icone} {r} ({time.time() - t0:.1f}s)"

    _tabela_chc = []
    for _w in (4, 6, 8):
        _q = math.isqrt(2**_w - 1)
        for _B, _rotulo, _esp in ((_q * _q, "B_max", "safe"),
                                  (_q * _q + 1, "B_max + 1", "unsafe")):
            for _tipo in ("int", "bv"):
                _T, _ = mk_ts(_w, _B, _tipo)
                _tabela_chc.append({
                    "w": _w, "B": _B, "qual é este B": _rotulo,
                    "tipo": _tipo,
                    "resultado esperado": _esp,
                    "pós-condições (Ts)": _medir(_T, _esp),
                    "pré-condições (Ts inverso)": _medir(inverso(_T), _esp),
                })

    mo.vstack([
        mo.md("""
        ### Resultados dos CHCs (timeout de 5 s por sistema)

        Cada linha corre os **dois** sistemas para o mesmo `w`, `B` e tipo.

        - **`safe`**: o Spacer encontrou um invariante `Inv` (`sat`), logo `error` é inacessível.
        - **`unsafe`**: o Spacer provou que não há invariante (`unsat`): existe execução com overflow.
        - **`unknown`**: o Spacer não decidiu no tempo dado. **É o limite a documentar.**
        - ✅ = coincide com o resultado esperado; ⚠️ = `unknown`; ❌ = contradiz o esperado.
        - `int` = inteiros matemáticos (overflow escrito à mão); `bv` = `BitVec` de `w` bits.
        """),
        mo.ui.table(_tabela_chc, selection=None),
    ])
    return


@app.cell
def _(mk_ts, solve_horn, vc_gen):
    # O invariante que o Spacer encontra (w = 4, B = 9, Int), como na ficha
    _T, _ = mk_ts(4, 9, "int")
    _vc, _inv = vc_gen(_T)
    _res, _ans = solve_horn(_vc)
    mo.md(
        "### O invariante que o Spacer descobre (`w = 4`, `B = 9`, `Int`)\n\n"
        "Fórmula devolvida por `ans.eval(Inv)` (pode variar um pouco com a versão do Z3):\n\n"
        "```\n" + str(_ans.eval(_inv)) + "\n```\n\n"
        + """
**Como se lê.** É uma conjunção de cláusulas. Uma cláusula
`Or(Not(A), Not(B), Not(C))` equivale a `¬(A ∧ B ∧ C)`: diz que a região `A ∧ B ∧ C`
**não é alcançável**. Com `pc >= 1` a significar "já saímos de `INIT`" e `pc >= 3` a
significar "estamos em `ERROR`", as cláusulas dividem-se em três tipos:

1. **`Not(n >= 9)`**: a entrada respeita `n < B`.
2. **`Not(pc >= 3)`**: nunca se está em `ERROR`. É a propriedade de segurança.
3. **Desigualdades entre `n`, `s`, `t` com `pc >= 1`**: excluem os estados de `loop`
   a partir dos quais a próxima soma excederia `M = 15`. São o que torna a
   segurança *indutiva*.

**Diferença para o invariante à mão (secção 1c).** O do Spacer **não fala em
quadrados perfeitos**: é um conjunto de desigualdades lineares com constantes que
dependem de `w` e `B` (aparecem 14, 10, 12 e 9, que vêm de `M = 15` e `B = 9`).
Funciona para este caso concreto, mas não explica *porquê* é seguro nem
generaliza para outros `w`. O invariante `s = (r+1)²`, `t = 2r+1` é mais curto,
vale para qualquer `w` e dá a prova matemática da parte 3.
"""
    )
    return


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    ## 3. Maior `B` para o qual `error` é inacessível

    **Tentativa e erro com o BMC:** para um dado `B` procuramos um traço até `error`
    com `k` até `K` (cada volta do ciclo faz 1 passo, e o ciclo dá menos de
    `2^(w/2)` voltas). Vamos ajustando `B` (por bissecção) até encontrar o maior `B` sem erro.

    **Conjetura:** `B_max(w) = ⌊√(2^w − 1)⌋²`.

    **Prova de segurança para `B_max`:** k-indução (ficha 8) do predicado
    `P = ¬error ∧ n < B ∧ I`, onde `I: pc ≠ INIT → s=(r+1)² ∧ t=2r+1 ∧ r≥0`.
    A segurança sozinha não é indutiva; o invariante `I` fortalece-a.

    **Prova de insegurança para `B_max + 1`:** o BMC encontra um contra-exemplo
    (`n = B_max` chega a `error`).
    """)
    return


@app.cell
def _(INIT, VARS, bmc_error, k_induction, modelo):
    def inseguro(w, B):
        """B é inseguro se o BMC encontra um traço até error."""
        init, trans, error = modelo(w, B)
        K = 2**(w // 2) + 3
        return bmc_error(VARS, init, trans, error, K)


    def maior_B(w):
        """
        Tentativa e erro por bissecção: se B é seguro, qualquer B menor também é
        (há menos entradas). Mantemos lo seguro e hi inseguro.
        """
        lo, hi = 1, 2**w
        while hi - lo > 1:
            meio = (lo + hi) // 2
            if inseguro(w, meio):
                hi = meio
            else:
                lo = meio
        return lo


    def prop_seguranca(w, B):
        """P(s) = ¬error ∧ n<B ∧ I(s)  (I fortalece a propriedade)."""
        from pysmt.shortcuts import Equals, Int, And, Or, Not, Plus, Times, GE, LT
        from pysmt.shortcuts import Symbol  # noqa: F401

        def P(s):
            r1 = Plus(s['r'], Int(1))
            inv = Or(Equals(s['pc'], Int(INIT)),
                     And(Equals(s['s'], Times(r1, r1)),
                         Equals(s['t'], Plus(Times(Int(2), s['r']), Int(1))),
                         GE(s['r'], Int(0))))
            return And(Not(Equals(s['pc'], Int(3))), inv,
                       GE(s['n'], Int(0)), LT(s['n'], Int(B)))
        return P


    def seguro_por_inducao(w, B, kmax=3):
        init, trans, _ = modelo(w, B)
        for k in range(1, kmax + 1):
            if k_induction(VARS, init, trans, prop_seguranca(w, B), k):
                return k
        return None
    return inseguro, maior_B, seguro_por_inducao


@app.cell
def _(inseguro, maior_B, seguro_por_inducao):
    _tabela_b = []
    for _w in (4, 6, 8):
        _q = math.isqrt(2**_w - 1)
        _b = maior_B(_w)
        _ins = inseguro(_w, _b + 1)
        _k = seguro_por_inducao(_w, _b)
        _tabela_b.append({
            "w": _w,
            "B_max encontrado (BMC + bissecção)": _b,
            "fórmula ⌊√(2^w−1)⌋²": _q * _q,
            "coincidem?": "✓" if _b == _q * _q else "✗",
            "B_max é seguro? (k-indução)": f"✓ com k = {_k}" if _k else "✗ não provado",
            "B_max + 1 é inseguro? (BMC)":
                f"✓ error em {_ins[0]} passos" if _ins else "✗",
            "n do contra-exemplo": _ins[1][0]["n"] if _ins else "-",
        })

    # para w maior só fazemos a prova de segurança (o BMC ficaria demasiado longo)
    _tabela_grande = []
    for _w in (16, 32):
        _B = math.isqrt(2**_w - 1) ** 2
        _k = seguro_por_inducao(_w, _B)
        _tabela_grande.append({
            "w": _w,
            "B = ⌊√(2^w−1)⌋²": _B,
            "B é seguro? (k-indução)": f"✓ com k = {_k}" if _k else "✗ não provado",
        })

    mo.vstack([
        mo.md("""
        ### Resultado da parte 3

        - **B_max encontrado:** o BMC procura `error` para um `B` dado; a bissecção
          sobe/desce `B` até ao maior valor sem erro.
        - **B_max é seguro:** a k-indução prova (para todos os traços, não só até `k`
          passos) que `error` é inacessível. `k = 1` significa que o invariante é
          indutivo logo ao primeiro passo.
        - **B_max + 1 é inseguro:** o BMC encontra um traço até `error`; o `n` do
          contra-exemplo é sempre `B_max`.
        """),
        mo.ui.table(_tabela_b, selection=None),
        mo.md("""
        Para `w` maior só mostramos a prova de segurança (a k-indução é rápida;
        o BMC precisaria de `2^(w/2)` passos):
        """),
        mo.ui.table(_tabela_grande, selection=None),
    ])
    return


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    ## 4. Terminação

    **Função de ranking:** `f(s) = M − s`.

    - `f(s) >= 0` sempre (em `BitVec` sem sinal; em `Int` porque `¬ovf` garante `s' <= M`);
    - em cada volta do ciclo `s' = s + t + 2 > s` (porque `t >= 0`), logo `f(s') < f(s)`.

    Como `f` toma valores naturais e decresce estritamente a cada volta, o ciclo
    só dá um número finito de voltas: acaba em `stop` ou em `error`.

    Em CHCs, juntamos às cláusulas da ficha uma cláusula do ranking:

    1. `Init ⇒ Inv`
    2. `Inv ∧ Tr ⇒ Inv'`
    3. `Inv ∧ Tr ∧ (volta do ciclo) ⇒ f(s') < f(s)`

    Se o Spacer encontra `Inv` (`sat`), o ranking decresce sempre.
    A prova é independente de `B`.
    """)
    return


@app.cell
def _(mk_ts, resultado, solve_horn, vc_termina):
    _tabela_term = []
    for _w in (4, 6, 8):
        _q = math.isqrt(2**_w - 1)
        for _tipo in ("int", "bv"):
            _T, _ops = mk_ts(_w, _q * _q, _tipo)
            _vc, _ = vc_termina(_T, _ops)
            _res, _ = solve_horn(_vc)
            _r = resultado(_res)
            _tabela_term.append({
                "w": _w,
                "tipo": _tipo,
                "resultado do Spacer": _r,
                "o ranking M − s decresce sempre?":
                    "✅ sim (o ciclo termina)" if _r == "safe"
                    else "⚠️ o Spacer não decidiu" if _r == "unknown"
                    else "❌ não",
            })
    mo.vstack([
        mo.md("""
        ### Resultado da terminação

        Aqui `safe` quer dizer que o Spacer encontrou um `Inv` que cumpre também a
        cláusula do ranking, ou seja, `M − s` decresce estritamente a cada volta.
        A prova não depende de `B`; usámos `B = B_max` só para fixar um valor.
        """),
        mo.ui.table(_tabela_term, selection=None),
    ])
    return


if __name__ == "__main__":
    app.run()