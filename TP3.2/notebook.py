import marimo

__generated_with = "0.25.2"
app = marimo.App(width="medium")

with app.setup:
    import math
    import marimo as mo
    from pysmt.shortcuts import (
        And,
        BV,
        BVAdd,
        BVMul,
        BVULE,
        BVULT,
        BVUGT,
        BVZExt,
        Equals,
        Not,
        Or,
        Solver,
        Symbol,
    )
    from pysmt.typing import BVType



@app.cell(hide_code=True)
def _():
    mo.md(r"""
    # Exercício 2 - Raiz quadrada inteira como SFOTS

    ## 1. Problema e objetivo

    ```text
    INPUT n
    assume 0 <= n < B
    r, s, t = 0, 1, 1
    while s <= n:
        r, t = r + 1, t + 2
        s = s + t
    OUTPUT r
    ```

    ### Estrutura do modelo

    Um **SFOTS** (sistema de transições de primeira ordem com estados finitos)
    descreve um programa com três ingredientes, exatamente como nas fichas:

    | ingrediente | em código | significado |
    |---|---|---|
    | estados | `declare(i)` | um dicionário de variáveis, uma cópia por passo `i` |
    | estado inicial | `init(st)` | fórmula que diz como o programa começa |
    | transição | `trans(a, b)` | fórmula que relaciona o estado `a` com o seguinte `b` |

    Usamos **BitVecs de `w` bits**, porque o enunciado fala de overflow.
    Se usássemos inteiros matemáticos, o overflow nunca aconteceria.
    """)
    return


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    ## 2. CFA

     O programa tem 4 locais, guardados na variável `pc` (2 bits):

    ```text
    INIT --(n < B; r,s,t := 0,1,1)--> LOOP
    LOOP --(s <= n, sem overflow; r,t,s := r+1,t+2,s+t+2)--> LOOP
    LOOP --(s > n)--> STOP
    LOOP --(s <= n, com overflow)--> ERROR
    STOP, ERROR: ficam parados (para a transição ser total)
    ```

    Note-se que `s = s + t` usa o `t` **já atualizado**, logo
    `s' = s + t + 2`, onde `t` é o valor antigo.
    """)
    return


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    ## 3. Modelo SFOTS

    A classe `Raiz` instancia o CFA com estados `BitVec` e fornece as
    operações de inicialização, transição, deteção de overflow e as
    propriedades usadas nas verificações seguintes.
    """)
    return


@app.cell
def _():
    # Locais do CFA (valores guardados em pc)
    INIT, LOOP, STOP, ERROR = 0, 1, 2, 3


    class Raiz:
        """
        SFOTS do programa da raiz quadrada inteira.

        Parâmetros
        ----------
        w : int
            Largura em bits dos inteiros (n, r, s, t).
        B : int
            Limite superior da entrada: assume-se 0 <= n < B.

        Variáveis de estado (todas BitVecs)
        -----------------------------------
        pc : local do CFA (2 bits)
        n  : entrada (nunca muda)
        r  : candidato a raiz
        s  : (r+1)^2   -- o "quadrado seguinte"
        t  : 2r+1      -- diferença entre quadrados consecutivos
        """

        def __init__(self, w=8, B=None):
            self.w = w
            self.M = 2**w - 1                      # maior valor representável
            self.B = B if B is not None else 0     # por omissão, nenhum n é válido
            self.vars = ["n", "r", "s", "t"]       # variáveis de dados

        # ------------------------------------------------------------
        # Auxiliares pequenos
        # ------------------------------------------------------------
        def _pc(self, st, local):
            """Fórmula: o estado st está no local dado."""
            return Equals(st["pc"], BV(local, 2))

        def _manter(self, a, b, nomes):
            """Fórmula: as variáveis em `nomes` ficam iguais de a para b."""
            return And([Equals(b[v], a[v]) for v in nomes])

        def _ext(self, x, bits):
            """Alarga x com `bits` bits a zero (conta sem wraparound)."""
            return BVZExt(x, bits)

        # ------------------------------------------------------------
        # Os três ingredientes do SFOTS
        # ------------------------------------------------------------
        def declare(self, i):
            """Cria as variáveis do estado número i (a 'cópia' do passo i)."""
            st = {"pc": Symbol(f"pc_{i}", BVType(2))}
            for v in self.vars:
                st[v] = Symbol(f"{v}_{i}", BVType(self.w))
            return st

        def init(self, st):
            """Começa em INIT e com 0 <= n < B."""
            return And(self._pc(st, INIT), BVULT(st["n"], BV(self.B, self.w)))

        def overflow(self, st):
            """
            s + t + 2 > 2^w - 1  (o valor que s teria depois de atualizar).
            A soma é feita com 2 bits extra, para não dar a volta.
            """
            e = lambda x: self._ext(x, 2)
            soma = BVAdd(BVAdd(e(st["s"]), e(st["t"])), BV(2, self.w + 2))
            return BVUGT(soma, BV(self.M, self.w + 2))

        def trans(self, a, b):
            """Relação de transição: a -> b (uma aresta do CFA por disjunto)."""
            w = self.w
            guarda = BVULE(a["s"], a["n"])         # s <= n
            novo_t = BVAdd(a["t"], BV(2, w))       # t + 2
            return Or(
                # INIT -> LOOP : r, s, t = 0, 1, 1
                And(self._pc(a, INIT), self._pc(b, LOOP),
                    self._manter(a, b, ["n"]),
                    Equals(b["r"], BV(0, w)),
                    Equals(b["s"], BV(1, w)),
                    Equals(b["t"], BV(1, w))),
                # LOOP -> LOOP : corpo do ciclo
                And(self._pc(a, LOOP), guarda, Not(self.overflow(a)),
                    self._pc(b, LOOP),
                    self._manter(a, b, ["n"]),
                    Equals(b["r"], BVAdd(a["r"], BV(1, w))),
                    Equals(b["t"], novo_t),
                    Equals(b["s"], BVAdd(a["s"], novo_t))),
                # LOOP -> STOP : o ciclo termina
                And(self._pc(a, LOOP), Not(guarda), self._pc(b, STOP),
                    self._manter(a, b, self.vars)),
                # LOOP -> ERROR : a soma s + t + 2 faz overflow
                And(self._pc(a, LOOP), guarda, self.overflow(a),
                    self._pc(b, ERROR),
                    self._manter(a, b, self.vars)),
                # STOP e ERROR ficam parados
                And(Or(self._pc(a, STOP), self._pc(a, ERROR)),
                    self._manter(a, b, ["pc"] + self.vars)),
            )

        def erro(self, st):
            """Estado de erro: pc = ERROR."""
            return self._pc(st, ERROR)

        # ------------------------------------------------------------
        # Verificação
        # ------------------------------------------------------------
        def bmc_erro(self, k):
            """
            BMC: existe um traço com exatamente k passos que acaba em ERROR?
            Devolve True/False.
            """
            sts = [self.declare(i) for i in range(k + 1)]
            with Solver(name="z3") as solver:
                solver.add_assertion(self.init(sts[0]))
                for i in range(k):
                    solver.add_assertion(self.trans(sts[i], sts[i + 1]))
                solver.add_assertion(self.erro(sts[k]))
                return solver.solve()

        def erro_alcancavel(self, kmax):
            """ERROR é alcançável em algum k <= kmax?"""
            return any(self.bmc_erro(k) for k in range(1, kmax + 1))

        def kinduction_always(self, prop, k):
            """
            k-indução para 'prop vale sempre' (formato da ficha 8).

            - caso base : init + k-1 transições  =>  prop em todos os k estados
            - passo     : prop em k estados seguidos + 1 transição => prop no seguinte
            Devolve True se ambos os casos são válidos.
            """
            # caso base: estados 0..k-1
            sts = [self.declare(i) for i in range(k)]
            with Solver(name="z3") as solver:
                solver.add_assertion(self.init(sts[0]))
                for i in range(k - 1):
                    solver.add_assertion(self.trans(sts[i], sts[i + 1]))
                solver.add_assertion(Or([Not(prop(s)) for s in sts]))
                if solver.solve():
                    return False                    # contra-exemplo no caso base

            # passo: estados 0..k (k+1 estados), sem usar init
            sts = [self.declare(i) for i in range(k + 1)]
            with Solver(name="z3") as solver:
                for i in range(k):
                    solver.add_assertion(self.trans(sts[i], sts[i + 1]))
                    solver.add_assertion(prop(sts[i]))
                solver.add_assertion(Not(prop(sts[k])))
                return not solver.solve()           # sem contra-exemplo => válido

        # ------------------------------------------------------------
        # Propriedades a provar
        # ------------------------------------------------------------
        def invariante(self, st):
            """
            Invariante exato: fora de INIT, s = (r+1)^2 e t = 2r+1.
            As contas fazem-se com bits a mais para não haver wraparound.
            """
            b = 2 * self.w + 2
            r = self._ext(st["r"], b - self.w)
            s = self._ext(st["s"], b - self.w)
            t = self._ext(st["t"], b - self.w)
            r1 = BVAdd(r, BV(1, b))
            return Or(
                self._pc(st, INIT),
                And(Equals(s, BVMul(r1, r1)),
                    Equals(t, BVAdd(BVMul(r, BV(2, b)), BV(1, b)))),
            )

        def seguranca(self, st):
            """Propriedade de segurança, reforçada com o invariante e n < B."""
            return And(Not(self.erro(st)),
                       self.invariante(st),
                       BVULT(st["n"], BV(self.B, self.w)))
    return Raiz,

@app.cell(hide_code=True)
def _():
    mo.md(r"""
    ## 4. Verificações por BMC e k-indução

    1. **BMC** procura um traço até `ERROR` e pode encontrar contra-exemplos.
    2. **k-indução do invariante** verifica que `s = (r+1)^2` e `t = 2r+1`
       se mantêm ao longo das transições.
    3. **k-indução da segurança** verifica a inacessibilidade de `ERROR`
       para `B = 225`, no exemplo com `w = 8`.

    O BMC só encontra erros até um certo `k`; não prova ausência de erros.
    A k-indução é uma prova não limitada quando os casos base e indutivo
    são ambos válidos.
    """)
    return


@app.cell
def _(Raiz):
    _K = 40
    _linhas = []
    for _B in (225, 226):
        _p = Raiz(w=8, B=_B)
        _linhas.append({"B": _B, "ERROR alcançável (BMC, k<=40)": _p.erro_alcancavel(_K)})
    mo.ui.table(_linhas)
    return


@app.cell
def _(Raiz):
    _p = Raiz(w=8, B=225)
    _res = {k: (_p.kinduction_always(_p.invariante, k),
                _p.kinduction_always(_p.seguranca, k)) for k in (1, 2, 3)}
    mo.ui.table([{"k": k, "invariante": a, "segurança (B=225)": b}
                 for k, (a, b) in _res.items()])
    return 

@app.cell(hide_code=True)
def _():
    mo.md(r"""
    ## 5. Invariante do ciclo e limite de segurança

    Depois de `k` iterações sem overflow, temos:

    \[
    r = k,\qquad t = 2k+1,\qquad s = (k+1)^2.
    \]

    A demonstração é por indução:

    - para `k = 0`: `(r,s,t) = (0,1,1)`;
    - se `s = (k+1)^2` e `t = 2k+1`, então
      `t' = 2k+3` e
      `s' = s+t' = (k+1)^2 + 2k+3 = (k+2)^2`.

    Este é também o predicado que se obtém ao aplicar repetidamente o
    `wp` da ficha 11 às atribuições da transição do ciclo.
    """)
    return




@app.cell
def _():
    def limite_uint(w):
        """Maior valor representável por um inteiro sem sinal de w bits."""
        if w <= 0 or w % 2:
            raise ValueError("w deve ser um inteiro positivo e par")
        return (1 << w) - 1


    def maior_B_seguro(w):
        """
        Maior B tal que todo n com 0 <= n < B evita overflow.

        Se M = 2^w - 1 e q = floor(sqrt(M)), então Bmax = q^2.
        """
        q = math.isqrt(limite_uint(w))
        return q * q


    def primeiro_n_inseguro(w):
        """O menor n para o qual existe uma execução com overflow."""
        return maior_B_seguro(w)


    resultados = []
    for _w in (4, 8, 16, 32, 64):
        m = limite_uint(_w)
        q = math.isqrt(m)
        resultados.append(
            {
                "w": _w,
                "M = 2^w - 1": m,
                "q = floor(sqrt(M))": q,
                "B máximo seguro": maior_B_seguro(_w),
                "primeiro n inseguro": primeiro_n_inseguro(_w),
            }
        )

    mo.md(
        "A fórmula candidata é "
        r"""
        \[
        \boxed{B_{\max}(w)=\left\lfloor\sqrt{2^w-1}\right\rfloor^2}.
        \]
        """
    ), mo.ui.table(resultados)
    return limite_uint, maior_B_seguro


@app.cell
def _(limite_uint):
    def executar(_w, n, max_iter=10_000):
        """
        Executa o programa com overflow explícito.

        Retorna um dicionário com o local final e o traço dos estados
        matemáticos antes do eventual overflow.
        """
        m = limite_uint(_w)
        r, s, t = 0, 1, 1
        trace = [(r, s, t)]

        for _ in range(max_iter):
            if s > n:
                assert r * r <= n < (r + 1) * (r + 1)
                return {"local": "stop", "trace": trace, "r": r, "s": s, "t": t}

            novo_r = r + 1
            novo_t = t + 2
            novo_s = s + novo_t
            if novo_s > m:
                return {
                    "local": "error",
                    "trace": trace,
                    "r": r,
                    "s": s,
                    "t": t,
                    "soma": novo_s,
                }

            r, s, t = novo_r, novo_s, novo_t
            trace.append((r, s, t))

        raise RuntimeError("limite de iterações atingido")


    def tabela_trace(resultado):
        return mo.ui.table(
            [
                {"k": k, "r": r, "s": s, "t": t}
                for k, (r, s, t) in enumerate(resultado["trace"])
            ]
        )


    return executar, tabela_trace


@app.cell
def _(executar, limite_uint, maior_B_seguro, tabela_trace):
    w_demo = 8
    _b = maior_B_seguro(w_demo)
    _seguro = executar(w_demo, _b - 1)
    _inseguro = executar(w_demo, _b)

    assert _seguro["local"] == "stop"
    assert _inseguro["local"] == "error"

    mo.md(
        f"""
        ## 6. Teste da fronteira para `w = {w_demo}`

        Para `w = {w_demo}`:

        - `2^w - 1 = {limite_uint(w_demo)}`;
        - `B_max = {_b}`;
        - no domínio seguro, `n = B_max - 1 = {_b - 1}`;
        - no domínio inseguro, `n = B_max = {_b}`.

        Assim, `B = B_max` significa `0 <= n < B_max`, enquanto
        `B = B_max + 1` já permite escolher `n = B_max`.
        """
    ), mo.md("**Execução com `B = B_max`:** local final `" + _seguro["local"] + "`"), tabela_trace(_seguro), mo.md(
        "**Execução com `B = B_max + 1`:** local final `" + _inseguro["local"] + "`"
    ), tabela_trace(_inseguro)
    return


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    ## 7. Prova de segurança para `B_max`

    Seja `M = 2^w - 1` e `q = floor(sqrt(M))`. Pela definição de raiz
    inteira:

    \[
    q^2 \leq M < (q+1)^2.
    \]

    Para `B = q^2`, qualquer entrada satisfaz `n < q^2`.
    Durante uma iteração sem overflow, o valor de `s` é um quadrado:

    \[
    s=(k+1)^2.
    \]

    Se a iteração fosse executada com `s <= n`, então:

    \[
    (k+1)^2=s\leq n<q^2,
    \]

    logo `k+1 < q`. O novo valor de `s` seria:

    \[
    s'=(k+2)^2\leq q^2\leq M.
    \]

    Portanto, a soma não pode provocar overflow. Como isto vale para
    todas as iterações, `error` é inacessível para `B = B_max`.
    """)
    return


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    ## 8. Prova de que `B_max + 1` é inseguro

    Escolha:

    \[
    n=q^2=B_{\max}.
    \]

    Este valor é permitido quando `B=B_max+1`, pois `n < B`.
    Antes da última iteração do ciclo, o estado é:

    \[
    r=q-1,\qquad s=q^2,\qquad t=2q-1.
    \]

    A guarda `s <= n` é verdadeira. Depois da atualização:

    \[
    s'=s+(t+2)=q^2+2q+1=(q+1)^2.
    \]

    Como `M < (q+1)^2`, temos `s' > M`; logo ocorre overflow.
    Portanto, `error` é alcançável para `B=B_max+1`.

    Conclusão:

    \[
    \boxed{B_{\max}(w)=
    \left\lfloor\sqrt{2^w-1}\right\rfloor^2}
    \]

    é simultaneamente seguro para `B_max` e maximal, porque
    `B_max+1` é inseguro.
    """)
    return


@app.cell
def _(executar, maior_B_seguro):
    # Verificação independente por enumeração para vários w pequenos.
    verificacoes = []
    for _w in (2, 4, 6, 8, 10, 12):
        _b = maior_B_seguro(_w)
        _seguro = all(executar(_w, n)["local"] == "stop" for n in range(_b))
        _contraexemplo = executar(_w, _b)["local"] == "error"
        verificacoes.append(
            {
                "w": _w,
                "B_max": _b,
                "todos n < B_max seguros": _seguro,
                "n = B_max produz error": _contraexemplo,
            }
        )

    assert all(row["todos n < B_max seguros"] for row in verificacoes)
    assert all(row["n = B_max produz error"] for row in verificacoes)
    mo.md(
        "## 9. Verificação por enumeração\n\n"
        "A enumeração independente confirma a fórmula para larguras pequenas:"
    ), mo.ui.table(verificacoes)
    return


if __name__ == "__main__":
    app.run()
