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
    # Teste do modelo: um traço com w = 4 e B = 9, e BMC com B = 9 e B = 10
    _init, _trans, _err = modelo(4, 9)
    _tr = genTrace(VARS, _init, _trans, 5)

    _linhas = []
    for _B in (9, 10):
        _i, _t, _e = modelo(4, _B)
        _res = bmc_error(VARS, _i, _t, _e, 10)
        _linhas.append({"w": 4, "B": _B,
                        "error alcançável (k<=10)": _res is not None,
                        "k": _res[0] if _res else None})

    mo.md("### Teste do modelo (w = 4)"), mo.ui.table(_tr), mo.ui.table(_linhas)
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
    _linhas = []
    for _w in (4, 6, 8):
        _q = math.isqrt(2**_w - 1)
        for _B in (_q * _q, _q * _q + 1):
            _res = wp_inseguro(_w, _B, 2**(_w // 2) + 2)
            _ind, _ini = verifica_invariante(_w, _q * _q)
            _linhas.append({"w": _w, "B": _B, "wp*(error) a partir de init": _res[0],
                            "voltas": _res[1], "n contra-exemplo": _res[2]})
    _inv = [{"w": _w, **dict(zip(("I -> wp(loop,I)", "init estabelece I"),
                                  verifica_invariante(_w, math.isqrt(2**_w - 1) ** 2)))}
            for _w in (4, 6, 8, 16)]
    mo.md("### wp por tentativas"), mo.ui.table(_linhas), \
        mo.md("### Invariante `s=(r+1)², t=2r+1` com `B = B_max`"), mo.ui.table(_inv)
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

    def _medir(T):
        t0 = time.time()
        vc, _ = vc_gen(T)
        res, _ans = solve_horn(vc)
        return f"{resultado(res)} ({time.time() - t0:.1f}s)"

    _linhas = []
    for _w in (4, 6, 8):
        _q = math.isqrt(2**_w - 1)
        for _B in (_q * _q, _q * _q + 1):
            for _tipo in ("bv", "int"):
                _T, _ = mk_ts(_w, _B, _tipo)
                _linhas.append({"w": _w, "B": _B, "tipo": _tipo,
                                "pós (Ts)": _medir(_T),
                                "pré (Ts inverso)": _medir(inverso(_T))})
    mo.md("""
    ### Resultados (timeout de 5 s)

    `safe` = Spacer encontrou `Inv` (`sat`), logo `error` é inacessível;
    `unsafe` = `unsat`, existe execução com overflow;
    `unknown` = o Spacer não decidiu no tempo dado.
    """), mo.ui.table(_linhas)
    return


@app.cell
def _(mk_ts, solve_horn, vc_gen):
    # O invariante que o Spacer encontra (w = 4, B = 9, Int), como na ficha
    _T, _ = mk_ts(4, 9, "int")
    _vc, _inv = vc_gen(_T)
    _res, _ans = solve_horn(_vc)
    mo.md("### Invariante encontrado pelo Spacer (`w=4`, `B=9`, `Int`)\n\n```\n"
          + str(_ans.eval(_inv)) + "\n```")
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
    _linhas = []
    for _w in (4, 6, 8):
        _q = math.isqrt(2**_w - 1)
        _b = maior_B(_w)
        _ins = inseguro(_w, _b + 1)
        _linhas.append({
            "w": _w,
            "B_max (BMC)": _b,
            "⌊√(2^w−1)⌋²": _q * _q,
            "k-indução prova B_max seguro (k)": seguro_por_inducao(_w, _b),
            "B_max+1: error em k passos": _ins[0] if _ins else None,
            "n do contra-exemplo": _ins[1][0]['n'] if _ins else None,
        })
    # para w maior, só a prova por k-indução (o BMC ficaria demasiado longo)
    _extra = [{"w": _w, "B = ⌊√(2^w−1)⌋²": math.isqrt(2**_w - 1) ** 2,
               "k-indução prova seguro (k)":
                   seguro_por_inducao(_w, math.isqrt(2**_w - 1) ** 2)}
              for _w in (16, 32)]
    mo.ui.table(_linhas), mo.md("Só a prova de segurança para `w` maior:"), mo.ui.table(_extra)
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
    A condição `f(s') < f(s)` é codificada em CHCs (cláusula `Falha`);
    se o Spacer mostra que `Falha` é inacessível, o ranking decresce sempre.
    A prova é independente de `B`.
    """)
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
    _linhas = []
    for _w in (4, 6, 8):
        _q = math.isqrt(2**_w - 1)
        for _tipo in ("int", "bv"):
            _T, _ops = mk_ts(_w, _q * _q, _tipo)
            _vc, _ = vc_termina(_T, _ops)
            _res, _ = solve_horn(_vc)
            _linhas.append({"w": _w, "tipo": _tipo,
                            "ranking decresce sempre": resultado(_res)})
    mo.ui.table(_linhas)
    return


if __name__ == "__main__":
    app.run()