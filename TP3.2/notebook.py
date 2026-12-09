import marimo

__generated_with = "0.26.0"
app = marimo.App(width="medium")

with app.setup:
    import math
    import time
    import marimo as mo
    import z3

    # locais do CFA (usados por mk_ts e pelos testes)
    INIT, LOOP, STOP, ERROR = 0, 1, 2, 3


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

    **wp da asserção final.** O método `wp_assert(local, k)` implementa
    este transformador limitado, agora com `wp_assert(error)=False` e
    `wp_assert(stop)=A`, para `A ≡ r² <= n < (r+1)²`:

    ```text
    wp_assert(error) = False
    wp_assert(stop)  = A
    wp_assert(loop)  = (s <= n ∧ ¬ovf ∧ wp_assert(loop)[r+1,t+2,s+t+2/r,t,s])
                ∨ (s > n ∧ A)
    wp_assert(init)  = 0 <= n < B ∧ wp_assert(loop)[0,1,1/r,s,t]
    ```

    No `LOOP`, a transição de overflow conduz a `ERROR` e não satisfaz a
    pós-condição; a transição segura continua o ciclo e a transição com
    `s > n` chega a `STOP`, onde se verifica `A`. `wp` continua a ser a
    análise de alcançabilidade de `ERROR`; `wp_assert` verifica a asserção.

    **O que é a cota `k` e para que serve?** `W_k` só olha caminhos com no
    máximo `k` arestas. Sem limite, a recursão do `wp` teria de desenrolar o
    ciclo indefinidamente. Uma cota que cobre todos os caminhos até `STOP` ou
    `ERROR` transforma essa aproximação limitada numa verificação completa
    para este programa.

    Seja `q = ⌊√M⌋`. Uma volta segura deixa `s' = (r+2)² <= M`, pelo que há,
    no máximo, `q−1` atualizações seguras do ciclo. O caminho mais longo até
    uma saída tem então no máximo `q+1` arestas: uma `INIT→LOOP`, até `q−1`
    arestas `LOOP→LOOP` e uma aresta final para `STOP` ou `ERROR`.
    O método usa a cota ligeiramente mais folgada `k = q+2`; o passo extra
    não altera a resposta, apenas garante que a busca inclui o caminho máximo.
    Se `W_k(init)` for satisfazível, o modelo dá a entrada `n` que alcança
    `ERROR`; se for insatisfazível, não existe caminho de erro para qualquer
    entrada considerada.
    """)


@app.class_definition
class CFA:
    """Modela os locais e as transições do programa para analisar overflow."""

    def __init__(self, w, B):
        """Cria o CFA para largura `w` e domínio de entrada `0 <= n < B`."""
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
        """Constrói `W_k(local)`: estados com caminho até `error` em até `k` arestas.

        Cada aresta acrescenta a guarda e substitui as variáveis pelas
        atribuições; `k` limita o desenrolamento do ciclo.
        """
        if local == "error":
            return z3.BoolVal(True)
        if local == "stop" or k == 0:
            return z3.BoolVal(False)
        partes = []
        for origem, guarda, atrib, destino in self.arestas:
            if origem == local:
                seguinte = self.wp(destino, k - 1)
                if atrib:
                    seguinte = z3.substitute(seguinte, *atrib.items()) 
                partes.append(z3.And(guarda, seguinte))
        return z3.Or(partes)

    def wp_assert(self, local, k):
        """Calcula a pré-condição limitada para terminar sem erro e validar o assert."""
        n, r, s, t = z3.Ints("n r s t")
        if local == "error":
            return z3.BoolVal(False)
        if local == "stop":
            return z3.And(r * r <= n, n < (r + 1) * (r + 1))
        if k == 0:
            return z3.BoolVal(False)

        partes = []
        for origem, guarda, atribuicoes, destino in self.arestas:
            if origem == local:
                seguinte = self.wp_assert(destino, k - 1)
                if atribuicoes:
                    seguinte = z3.substitute(seguinte, *atribuicoes.items())
                partes.append(z3.And(guarda, seguinte))
        return z3.Or(partes)

    def contra_exemplo(self, k):
        """Devolve uma entrada que alcança `error`, `None` se não existir, ou erro em `unknown`."""
        sol = z3.Solver()
        sol.add(self.wp("init", k))
        resultado = sol.check()
        if resultado == z3.sat:
            return sol.model()[self.n].as_long()
        if resultado == z3.unsat:
            return None
        raise RuntimeError(f"Z3 não decidiu a alcançabilidade: {sol.reason_unknown()}")

    def k_cobre_tudo(self):
        """Cota para o wp: `q+2` arestas, com `q=floor(sqrt(M))`.

        `k` conta arestas, não iterações nem valores de `n`; `q+2` cobre o
        máximo provado de `q+1` arestas e deixa uma aresta de margem.
        """
        return math.isqrt(self.M) + 2

    def seguro(self):
        """Verifica se alguma entrada `0 <= n < B` alcança `error`, usando a cota completa."""
        return self.contra_exemplo(self.k_cobre_tudo()) is None

    def menor_k_inseguro(self):
        """Procura o menor `k` com contraexemplo e devolve `(k, n)`, ou `None`."""
        for k in range(1, self.k_cobre_tudo() + 1):
            n = self.contra_exemplo(k)
            if n is not None:
                return k, n
        return None


@app.cell
def _():
    """Executa exemplos do CFA e apresenta testemunhas e limites de passos."""
    _linhas = []
    for _w in (4, 6, 8, 12):
        _q = math.isqrt(2**_w - 1)
        for _B, _rotulo in ((_q * _q, "B_max"), (_q * _q + 1, "B_max + 1")):
            _c = CFA(_w, _B)
            _ins = _c.menor_k_inseguro()
            _wp_solver = z3.Solver()
            _n = z3.Int("n")
            _wp_solver.add(
                _n >= 0,
                _n < _B,
                z3.Not(_c.wp_assert("init", _c.k_cobre_tudo())),
            )
            _wp_result = _wp_solver.check()
            if _wp_result == z3.unsat:
                _wp_text = "Válido"
            elif _wp_result == z3.sat:
                _wp_text = "Contraexemplo"
            else:
                _wp_text = "Não decidido"
            _linhas.append({
                "w": _w, "B": _B, "qual": _rotulo,
                "k usado": _c.k_cobre_tudo(),
                "W_k(init) insatisfazível? (seguro)": " seguro" if _c.seguro() else " inseguro",
                "wp da asserção em INIT": _wp_text,
                "n do contra-exemplo": _ins[1] if _ins else "-",
                "arestas até error": _ins[0] if _ins else "-",
            })

    mo.vstack([
        mo.md("""
        ### Prova da parte 1 com o `CFA`

        **Como interpretar a cota:** `k` conta arestas do CFA, não o valor de
        `n` nem o número de voltas. `q+2` limita o desenrolamento do ciclo;
        há no máximo `q+1` arestas num caminho completo. Assim, a tabela
        consegue encontrar qualquer caminho até `error`, sem depender de
        escolher um número de voltas à mão.

        Para `B_max`, o wp da asserção em `INIT` deve ser válido; em `B_max+1`,
        há uma execução que chega a `ERROR`, pelo que a asserção não é garantida.
        `W_k(init)` insatisfazível com `k = q + 2` significa que não há caminho
        de overflow dentro do domínio.
        Para `B_max + 1` o solver devolve `n = B_max` com um contra-exemplo.
        """),
        mo.ui.table(_linhas, selection=None),
    ])


@app.cell
def _():
    """Mostra as primeiras aproximações simbólicas W_1 e W_2 de loop."""
    _c = CFA(4, 9)   # w = 4: M = 15; B = B_max = floor(sqrt(15))² = 9
    _txt = "\n\n".join(
        f"W_{k}(loop) = " + str(z3.simplify(_c.wp("loop", k))).replace("\n", " ")
        for k in (1, 2)
    )
    mo.md(
        "### wp simbólico de `loop` (`w = 4`)\n\n"
        "`W_1`: error em 1 aresta (`s <= n` e overflow). \n `W_2` acrescenta os estados "
        "que dão uma volta sem overflow e depois overflow.\n\n"
        "```\n" + _txt + "\n```"
    )


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    ### Para que serve cada método do `CFA`?

    | método | o que faz | para que é usado |
    |---|---|---|
    | `CFA(w, B)` | Constrói os locais, as arestas, as guardas e as atribuições do programa. | Dá ao restante código a descrição do fluxo de controlo. |
    | `wp(local, k)` | Desenrola caminhos a partir de `local` até `error`, limitados a `k` arestas. | Cria a fórmula que o Z3 verifica para procurar um caminho de erro. |
    | `wp_assert(local, k)` | Desenrola até `STOP` e verifica `r² <= n < (r+1)²`; `ERROR` é falso. | Verifica se a execução limitada termina sem overflow e satisfaz o assert. |
    | `contra_exemplo(k)` | Pergunta ao Z3 se `W_k(init)` tem solução e lê `n` do modelo. | Devolve uma entrada que causa overflow, ou `None` se não existir caminho nesse limite. |
    | `k_cobre_tudo()` | Calcula `q+2`, onde `q=floor(sqrt(M))`. | Escolhe um limite de desenrolamento que cobre qualquer execução; `k` conta arestas, não o valor de `n`. |
    | `seguro()` | Verifica `W_k(init)` usando a cota completa. | Decide se alguma entrada `0 <= n < B` chega a `error`. |
    | `menor_k_inseguro()` | Aumenta `k` desde 1 até encontrar uma solução. | Mostra a menor profundidade e uma entrada que chegam a `error`. |

    A cota é necessária porque o ciclo poderia, em princípio, ser desenrolado
    para sempre. Neste programa, `s` aumenta pelo menos 3 em cada volta segura
    e não pode ultrapassar `M`; por isso existe um máximo finito de voltas.
    Usamos `q+2` como limite superior simples, com uma aresta de margem sobre
    o máximo `q+1` demonstrado acima.
    """)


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

    O predicado `Inv` começa sem uma definição concreta; o Spacer tenta
    encontrar uma interpretação que satisfaça as cláusulas. A célula de
    exemplo abaixo executa um caso seguro e mostra o modelo que o solver
    devolve. A forma desse modelo pode variar entre versões do Z3. No sistema
    inverso, `Inv` representa estados que podem chegar a `error`.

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


@app.class_definition
class Ts:
    """Guarda estados pré/pós e as fórmulas Init, Tr e Bad do sistema."""

    def __init__(self, pre, post, Init, Tr, Bad):
        """Guarda as fórmulas e variáveis do sistema."""
        self.pre, self.post = pre, post
        self.Init, self.Tr, self.Bad = Init, Tr, Bad


@app.function
def mk_ts(w, B, tipo="int"):
    """Codifica o CFA para Spacer, usando aritmética `int` ou `bv`."""
    M = 2**w - 1
    bv = tipo == "bv"
    S = z3.BitVecSort(w) if bv else z3.IntSort()
    Spc = z3.BitVecSort(2) if bv else z3.IntSort()

    val = (lambda x: z3.BitVecVal(x, w)) if bv else z3.IntVal
    loc = (lambda x: z3.BitVecVal(x, 2)) if bv else z3.IntVal

    le = z3.ULE if bv else (lambda a, b: a <= b)
    lt = z3.ULT if bv else (lambda a, b: a < b)

    # O * desempacota os quatro elementos gerados para n, r, s e t.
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
        z3.And(pc == loc(INIT), pc_ == loc(LOOP), n_ == n, r_ == val(0), s_ == val(1), t_ == val(1)),
        z3.And(pc == loc(LOOP), guarda, z3.Not(ovf), pc_ == loc(LOOP), n_ == n, r_ == r + val(1), t_ == t + val(2), s_ == s + t + val(2)),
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


@app.function
def inverso(T):
    """Inverte as transições e troca Init com Bad, sem alterar `T`."""
    troca = list(zip(T.pre, T.post)) + list(zip(T.post, T.pre))
    return Ts(T.pre, T.post, T.Bad, z3.substitute(T.Tr, *troca), T.Init)


@app.function
def vc_gen(T):
    """Gera as CHCs de inicialização, preservação do invariante e segurança."""
    # O * passa cada sort como argumento separado à assinatura do predicado Inv.
    Inv = z3.Function("Inv", *[v.sort() for v in T.pre], z3.BoolSort())
    todas = T.pre + T.post
    return Inv, [
        z3.ForAll(todas, z3.Implies(T.Init, Inv(*T.pre))), # inicialização 
        z3.ForAll(todas, z3.Implies(z3.And(Inv(*T.pre), T.Tr), Inv(*T.post))), # preservaçao 
        z3.ForAll(todas, z3.Implies(z3.And(Inv(*T.pre), T.Bad), z3.BoolVal(False))), # segurança inv e bad => false 
    ]


@app.function
def spacer_com_modelo(chc, timeout=5000):
    """Resolve as CHCs e devolve o resultado e o modelo, se houver."""
    s = z3.SolverFor("HORN")
    s.set("engine", "spacer")
    s.set("timeout", timeout)
    s.add(chc)
    res = s.check()
    estado = "safe" if res == z3.sat else "unsafe" if res == z3.unsat else "unknown"
    modelo = str(s.model()) if res == z3.sat else None
    return estado, modelo


@app.function
def spacer(chc, timeout=5000):
    """Resolve as CHCs e devolve `safe`, `unsafe` ou `unknown` (não conclusivo)."""
    return spacer_com_modelo(chc, timeout)[0]


@app.cell
def _():
    """Executa um CHC seguro e mostra o modelo real produzido pelo Spacer."""
    _T_demo = mk_ts(4, 9, "int")
    _, _chc_demo = vc_gen(_T_demo)
    _estado_demo, _modelo_demo = spacer_com_modelo(_chc_demo)
    if _modelo_demo is None:
        _vista_demo = mo.md(
            "### Exemplo de invariante devolvido pelo Spacer\n\n"
            f"Resultado: **{_estado_demo}**. Não foi devolvido um modelo "
            "(por exemplo, o solver pode ter respondido `unknown`)."
        )
    else:
        _vista_demo = mo.md(
            "### Exemplo de invariante devolvido pelo Spacer\n\n"
            "Executando o sistema direto com `Int`, `w = 4` e `B = 9` "
            "(`B_max`), o resultado e o modelo desta execução são:\n\n"
            f"Resultado: **{_estado_demo}**\n\n"
            "```text\n"
            f"{_modelo_demo}\n"
            "```\n\n"
            "O modelo é a interpretação que o Spacer atribuiu a `Inv`; "
            "`Var(0)`, `Var(1)`, etc. são variáveis internas do Z3. "
            "A expressão pode mudar entre versões do solver."
        )
    _vista_demo


@app.cell
def _():
    """Compara o Spacer nas codificações direta e inversa."""
    def _medir(T):
        """Resolve um sistema CHC e formata o resultado para a tabela.

        Args:
            T: sistema de transições, na direção direta ou inversa.

        Returns:
            Texto com o estado do Spacer e o tempo decorrido em segundos.
        """
        t0 = time.time()
        r = spacer(vc_gen(T)[1])
        return f"{r} ({time.time() - t0:.1f}s)"


    _linhas = []
    for _w in (4, 6, 8):
        _q = math.isqrt(2**_w - 1)
        for _B, _esp in ((_q * _q, "safe"), (_q * _q + 1, "unsafe")):
            for _tipo in ("int", "bv"):
                _T = mk_ts(_w, _B, _tipo)
                _linhas.append({
                    "w": _w, "B": _B, "tipo": _tipo, "esperado": _esp,
                    "pós-condições": _medir(_T),
                    "pré-condições (inverso)": _medir(inverso(_T)),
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

    Para encontrar o maior limite seguro, procuramos a primeira entrada `n`
    que causa overflow. Depois de cada iteração, `s` é um quadrado perfeito:
    `1, 4, 9, 16, ...`. Se `q` é o maior inteiro cujo quadrado cabe em `w`
    bits, então `q² <= M`, mas `(q+1)² > M`. A primeira entrada que permite ao
    ciclo tentar esse quadrado seguinte é `n=q²`.

    Como o domínio é `0 <= n < B`, o limite `B=q²` ainda exclui essa entrada
    e é seguro. Já `B=q²+1` inclui `n=q²` e é inseguro. Portanto:

    ```text
    B_max = floor(sqrt(2^w - 1))^2
    ```

    Como `w` é par, isto simplifica-se para
    **`B_max = (2^(w/2) - 1)^2`**. Por exemplo, para `w=4`, `M=15` e
    `B_max=9`: as entradas até `8` são seguras, mas `n=9` tenta calcular `16`
    e provoca overflow.

    A prova de segurança usa o invariante
    `s=(r+1)^2`, `t=2r+1`, `r>=0` e `r^2<=n`. Para `B_max+1`, a entrada
    `n=B_max` é uma testemunha de overflow. As verificações simbólicas e
    concretas apresentadas a seguir confirmam estes dois resultados.
    """)


@app.function
def da_erro(w, n):
    """Simula a execução para `n`; devolve True em overflow e False em STOP."""
    M = 2**w - 1
    s, t = 1, 1
    while s <= n:
        if s + t + 2 > M:
            return True
        t, s = t + 2, s + t + 2
    return False


@app.function
def valido(f):
    """Verifica `f` por insatisfatibilidade da negação; lança erro em `unknown`."""
    sol = z3.Solver()
    sol.add(z3.Not(f))
    resultado = sol.check()
    if resultado == z3.unsat:
        return True
    if resultado == z3.sat:
        return False
    raise RuntimeError(f"Z3 não decidiu a obrigação: {sol.reason_unknown()}")


@app.function
def prova_seguro(w, B):
    """Verifica init, preservação, ausência de overflow e assert em STOP."""
    M = 2**w - 1
    n, r, s, t = z3.Ints("n r s t")
    I = lambda r, s, t: z3.And(
        s == (r + 1) * (r + 1), t == 2 * r + 1, r >= 0, r * r <= n
    )
    dom = z3.And(n >= 0, n < B)
    guarda, ovf = s <= n, s + t + 2 > M
    um, zero = z3.IntVal(1), z3.IntVal(0)
    return (
        valido(z3.Implies(dom, I(zero, um, um))), #  invariante é verdadeiro no início;
        valido(z3.Implies(z3.And(dom, I(r, s, t), guarda, z3.Not(ovf)), I(r + 1, s + t + 2, t + 2))), # invariante é preservado por uma volta segura
        valido(z3.Implies(z3.And(dom, I(r, s, t), guarda), z3.Not(ovf))), # nenhuma destas voltas provoca overflow
        valido(z3.Implies(z3.And(dom, I(r, s, t), s > n),   z3.And(r * r <= n, n < (r + 1) * (r + 1)))), # ao sair do ciclo em STOP, a asserção final é válida
    )


@app.function
def prova_formula_w_par():
    """Verifica seis obrigações simbólicas para `a=2^(w/2)`, `a>=2`."""
    a, n, r, s, t, j = z3.Ints("a n r s t j")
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
    prefix = z3.Implies(
        z3.And(a >= 2, j >= 0, j < a - 2),
        z3.And(
            (j + 1) * (j + 1) <= (a - 1) * (a - 1),
            (j + 2) * (j + 2) <= M,
            (j + 1) * (j + 1) + (2 * j + 1) + 2 == (j + 2) * (j + 2),
            (2 * j + 1) + 2 == 2 * (j + 1) + 1,
        ),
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
        valido(prefix),
        valido(z3.Implies(a >= 2, witness)),
    )


@app.cell
def _():
    """Apresenta provas simbólicas e verificações concretas de fronteira."""
    _ok = lambda b: "Válido" if b else "Inválido"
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
              "segurança, assert em STOP, prefixo seguro alcançável e "
              "overflow na testemunha de `B_max+1`): "
              + " ".join(_ok(x) for x in _formula)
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


@app.function
def vc_termina(T):
    """Acrescenta às CHCs as condições de não negatividade e descida do ranking."""
    Inv, (c_init, c_ind, _) = vc_gen(T)
    todas = T.pre + T.post
    base = z3.And(Inv(*T.pre), T.Tr, T.volta)
    return [c_init, c_ind,
            z3.ForAll(todas, z3.Implies(base, T.limitado)),
            z3.ForAll(todas, z3.Implies(base, T.decresce))]


@app.cell
def _():
    """Mostra os resultados do Spacer para as obrigações de ranking."""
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
