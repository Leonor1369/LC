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
    """Apresenta o programa de entrada e fixa a notação usada no notebook."""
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
    """Documenta o CFA, a análise de alcançabilidade e o wp da asserção."""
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
    """Representa o CFA e calcula caminhos limitados até ao local de erro.

    Um CFA (control-flow automaton) é aqui descrito por locais e arestas.
    Cada aresta guarda a condição de passagem, as atribuições simultâneas e
    o local de destino. Os métodos permitem desenrolar essas arestas e pedir
    ao Z3 se existe uma entrada que chega a `error`.
    """

    def __init__(self, w, B):
        """Constrói os locais e arestas para palavras de w bits e limite B.

        Args:
            w: largura das palavras; M é calculado como 2**w - 1.
            B: limite exclusivo da entrada, isto é, 0 <= n < B.

        O objeto guarda `locais`, `arestas`, a variável simbólica `n` e
        os valores `w`, `B` e `M` para os métodos seguintes.
        """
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
        """Calcula W_k(local), os estados que chegam a error em até k arestas.

        É uma pré-condição existencial de alcançabilidade com profundidade
        limitada; não é, por si só, a prova total da asserção.

        A recursão percorre as arestas cuja origem é `local`. Para cada uma,
        combina a guarda com a pré-condição do destino; se a aresta atribui
        valores, substitui as variáveis pelas expressões novas. `error` é a
        base verdadeira e `stop` ou profundidade zero são falsas.

        Args:
            local: local do Control Flow Automation a partir do qual se procura o caminho.
            k: número máximo de arestas a considerar; cada chamada recursiva
               que atravessa uma aresta reduz `k` em um.

        Returns:
            Uma expressão booleana Z3. Satisfazê-la significa que existe um
            caminho, limitado por `k`, desse local até `error`.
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
                    # explica
                    seguinte = z3.substitute(seguinte, *atrib.items()) 
                partes.append(z3.And(guarda, seguinte))
        return z3.Or(partes)

    def contra_exemplo(self, k):
        """Procura uma entrada que chega a error em até k arestas.

        Acrescenta W_k(init) ao solver. Em `sat`, devolve o valor de `n` do
        modelo; em `unsat`, devolve None. Em `unknown`, lança RuntimeError
        para não confundir falta de decisão com prova de segurança.

        Args:
            k: profundidade máxima do caminho, em número de arestas.

        Returns:
            Um inteiro `n` que satisfaz `0 <= n < B` e alcança `error`, ou
            None se o solver provar que não existe tal entrada nessa
            profundidade.
        """
        sol = z3.Solver()
        sol.add(self.wp("init", k))
        resultado = sol.check()
        if resultado == z3.sat:
            return sol.model()[self.n].as_long()
        if resultado == z3.unsat:
            return None
        raise RuntimeError(f"Z3 não decidiu a alcançabilidade: {sol.reason_unknown()}")

    def k_cobre_tudo(self):
        """Devolve uma cota segura para o número de arestas de uma execução.

        A cota usa q = floor(sqrt(M)); reserva passos para a inicialização,
        o ciclo e a transição terminal, cobrindo assim a execução completa
        na aproximação limitada de wp. É um limite superior para a busca,
        não é o valor de `B` nem uma contagem exata de iterações.

        Returns:
            `floor(sqrt(M)) + 2`, limite em arestas passado a `wp`.

        Para que serve:
            O `wp` desenrola o ciclo apenas até `k`. Usar um `k` que cobre
            todos os caminhos completos garante que nenhum caminho até
            `STOP` ou `ERROR` fica por analisar. O valor tem uma margem de
            uma aresta: a prova mostra no máximo `q+1` arestas, e o código
            escolhe `q+2` por simplicidade.
        """
        return math.isqrt(self.M) + 2

    def seguro(self):
        """Verifica se nenhuma entrada admitida por B alcança error.

        Usa `contra_exemplo` com a cota completa de `k_cobre_tudo`. True
        significa que a fórmula de alcançabilidade é insatisfazível; se o
        solver não decidir, a exceção de `contra_exemplo` é propagada.

        Returns:
            True quando o solver prova que nenhuma entrada do domínio
            `0 <= n < B` alcança `error`; False se encontrar contraexemplo.
        """
        return self.contra_exemplo(self.k_cobre_tudo()) is None

    def menor_k_inseguro(self):
        """Encontra a primeira profundidade com um caminho até error.

        Tenta sucessivamente k=1 até à cota completa. Se encontrar um modelo,
        devolve `(k, n)`, isto é, o número mínimo de arestas e uma entrada
        testemunha; se não houver caminho, devolve None.

        Returns:
            Tuplo `(k, n)` do primeiro contraexemplo encontrado, ou None se
            todos os limites até à cota forem insatisfazíveis.
        """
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
            _linhas.append({
                "w": _w, "B": _B, "qual": _rotulo,
                "k usado": _c.k_cobre_tudo(),
                "W_k(init) insatisfazível? (seguro)": "seguro" if _c.seguro() else "inseguro",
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

        `seguro` = `W_k(init)` insatisfazível com `k = q + 2`.
        Para `B_max + 1` o solver devolve `n = B_max` com um contra-exemplo.
        """),
        mo.ui.table(_linhas, selection=None),
    ])


@app.cell
def _():
    """Mostra as primeiras aproximações simbólicas W_1 e W_2 de loop."""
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
    """Resume para o leitor o papel dos métodos usados na análise do CFA."""
    mo.md(r"""
    ### Para que serve cada método do `CFA`?

    | método | o que faz | para que é usado |
    |---|---|---|
    | `CFA(w, B)` | Constrói os locais, as arestas, as guardas e as atribuições do programa. | Dá ao restante código a descrição do fluxo de controlo. |
    | `wp(local, k)` | Desenrola caminhos a partir de `local` até `error`, limitados a `k` arestas. | Cria a fórmula que o Z3 verifica para procurar um caminho de erro. |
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
    """Explica os CHCs de segurança e a diferença entre Int e BitVec."""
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
    """Define os sistemas de transição e as funções que geram e resolvem CHCs."""
    INIT, LOOP, STOP, ERROR = 0, 1, 2, 3


    class Ts:
        """Agrupa as fórmulas e variáveis de um sistema de transições.

        `pre` e `post` contêm as variáveis dos estados antes e depois de uma
        transição; `Init` caracteriza os estados iniciais, `Tr` as transições
        e `Bad` os estados proibidos. As fórmulas são expressões simbólicas Z3.

        Args:
            pre: lista de variáveis que representam o estado anterior.
            post: lista correspondente de variáveis do estado seguinte.
            Init: fórmula dos estados em que a execução pode começar.
            Tr: fórmula que relaciona um estado a um estado seguinte.
            Bad: fórmula que identifica o estado de erro a evitar.
        """

        def __init__(self, pre, post, Init, Tr, Bad):
            """Guarda as cinco partes da relação de transição.

            Este construtor apenas organiza as fórmulas; não chama o solver
            nem verifica que as fórmulas descrevem um sistema correto.
            """
            self.pre, self.post = pre, post
            self.Init, self.Tr, self.Bad = Init, Tr, Bad


    def mk_ts(w, B, tipo="int"):
        """Codifica o CFA num sistema de transições para o Spacer.

        Cria variáveis para local (`pc`) e para `n,r,s,t`, em versões
        pré/pós. `Init` restringe a entrada a 0 <= n < B e inicializa o
        programa; `Tr` codifica ciclo, paragem, overflow e estados terminais;
        `Bad` identifica ERROR. Com `tipo="int"` usa inteiros e uma guarda
        explícita de overflow; com `tipo="bv"` usa BitVec sem sinal e alarga
        a soma em dois bits antes de compará-la com M.

        Também anexa as expressões usadas na prova de ranking: uma volta do
        ciclo, não negatividade de M-s e decréscimo estrito desse valor.

        Args:
            w: largura, em bits, das variáveis do programa.
            B: limite exclusivo da entrada: 0 <= n < B.
            tipo: `"int"` para inteiros ou `"bv"` para vetores de bits.

        Returns:
            Um `Ts` que reúne variáveis pre/pós-estado, inicialização,
            transições, estado de erro e fórmulas usadas no ranking.
        """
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
        """Constrói o sistema de transições ao contrário.

        Os estados `Bad` tornam-se estados iniciais e `Init` passa a ser o
        alvo proibido. Em `Tr`, cada variável de estado pré é trocada pela
        correspondente pós e vice-versa. Assim, os estados seguros alcançáveis
        no sistema transformado representam estados dos quais se pode chegar
        ao erro no sistema original.

        Args:
            T: sistema de transições que será invertido.

        Returns:
            Um novo `Ts` com inicialização e alvo proibido trocados e com a
            relação de transição invertida. `T` não é alterado.
        """
        troca = list(zip(T.pre, T.post)) + list(zip(T.post, T.pre))
        return Ts(T.pre, T.post, T.Bad, z3.substitute(T.Tr, *troca), T.Init)


    def vc_gen(T):
        """Gera as três obrigações CHC para um invariante indutivo.

        A função uninterpreted `Inv` recebe todos os campos do estado. As
        cláusulas exigem que os estados iniciais satisfaçam `Inv`, que `Inv`
        seja preservado por cada transição e que nenhum estado `Bad` satisfaça
        o invariante. Devolve a função `Inv` e as fórmulas quantificadas.

        Args:
            T: sistema de transições a verificar.

        Returns:
            `(Inv, clausulas)`: o predicado invariante simbólico e uma lista
            com as obrigações de inicialização, indução e segurança.
        """
        Inv = z3.Function("Inv", *[v.sort() for v in T.pre], z3.BoolSort())
        todas = T.pre + T.post
        return Inv, [
            z3.ForAll(todas, z3.Implies(T.Init, Inv(*T.pre))),
            z3.ForAll(todas, z3.Implies(z3.And(Inv(*T.pre), T.Tr), Inv(*T.post))),
            z3.ForAll(todas, z3.Implies(z3.And(Inv(*T.pre), T.Bad), z3.BoolVal(False))),
        ]


    def spacer(chc, timeout=5000):
        """Resolve as cláusulas com o motor Spacer e devolve safe/unsafe/unknown.

        Configura um solver HORN com o engine Spacer, aplica o timeout em
        milissegundos e submete todas as cláusulas. Neste notebook, `safe`
        corresponde a `sat` (há invariante), `unsafe` a `unsat` e `unknown`
        a uma decisão inconclusiva; o último caso não é uma prova.

        Args:
            chc: lista de cláusulas Horn a resolver.
            timeout: limite de tempo em milissegundos.

        Returns:
            `"safe"`, `"unsafe"` ou `"unknown"`, segundo o resultado do Z3.
        """
        s = z3.SolverFor("HORN")
        s.set("engine", "spacer")
        s.set("timeout", timeout)
        s.add(chc)
        res = s.check()
        return "safe" if res == z3.sat else "unsafe" if res == z3.unsat else "unknown"

    return inverso, mk_ts, spacer, vc_gen


@app.cell
def _(inverso, mk_ts, spacer, vc_gen):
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
    """Apresenta a derivação do limite seguro e o invariante da asserção."""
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
    """Implementa simulação, obrigações do invariante e prova simbólica."""
    def da_erro(w, n):
        """Simula uma entrada e devolve True se ocorrer overflow.

        Mantém `s` e `t` como inteiros matemáticos. Antes de cada atualização,
        testa se a soma usada para obter o novo `s` excede M; se não exceder,
        atualiza `t` primeiro e depois `s`, respeitando as atribuições do
        programa. Quando a guarda do ciclo fica falsa, devolve False.

        Args:
            w: largura em bits, que determina M.
            n: entrada concreta do programa.

        Returns:
            True se a execução alcança `error`; False se chega a `stop`.
            É uma simulação de uma entrada, não uma prova para todas.
        """
        M = 2**w - 1
        s, t = 1, 1
        while s <= n:
            if s + t + 2 > M:
                return True
            t, s = t + 2, s + t + 2
        return False


    def valido(f):
        """Verifica universalmente uma obrigação booleana do Z3.

        Tenta satisfazer a negação de `f`: `unsat` prova que `f` é válida,
        `sat` fornece um contraexemplo e resulta em False, e `unknown` é
        propagado como RuntimeError para não ser confundido com validade.

        Args:
            f: fórmula booleana cuja validade universal se pretende verificar.

        Returns:
            True se não existe contraexemplo; False se a negação é satisfazível.
        """
        sol = z3.Solver()
        sol.add(z3.Not(f))
        resultado = sol.check()
        if resultado == z3.unsat:
            return True
        if resultado == z3.sat:
            return False
        raise RuntimeError(f"Z3 não decidiu a obrigação: {sol.reason_unknown()}")


    def prova_seguro(w, B):
        """Verifica as quatro obrigações do invariante para uma largura e B.

        Usa aritmética `Int` e o domínio `0 <= n < B`. O invariante liga `s`
        e `t` a `r` e mantém `r² <= n`. Os resultados, por ordem, verificam
        inicialização, preservação numa iteração segura, ausência de overflow
        ao entrar no ciclo e validade da asserção quando se chega a STOP.
        Devolve uma tupla de booleanos; `unknown` em qualquer obrigação lança
        RuntimeError através de `valido`.

        Args:
            w: largura em bits, usada para calcular M.
            B: limite exclusivo da entrada.

        Returns:
            Quatro resultados, por ordem: inicialização do invariante,
            preservação, ausência de overflow e validade do assert em STOP.
        """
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
        """Verifica simbolicamente as obrigações usando a forma fechada de B.

        Substitui `2**w` por `a²`, com `a >= 2`, e usa
        `B=(a-1)²`, que corresponde a larguras pares. Consulta o Z3 sobre a
        negação das condições de inicialização, preservação, segurança,
        asserção em STOP e testemunha de overflow em B. Devolve os cinco
        resultados na mesma ordem; a prova é de cada condição codificada.

        Returns:
            Cinco booleanos: inicialização, preservação, ausência de
            overflow, assert em STOP e testemunha simbólica de overflow
            para `B+1`.
        """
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
    """Apresenta provas simbólicas e verificações concretas de fronteira."""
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
    """Explica o ranking e as condições usadas para justificar terminação."""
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
    """Acrescenta as obrigações de ranking e mostra os resultados do Spacer."""
    def vc_termina(T):
        """Combina indução e ranking numa lista de cláusulas de verificação.

        Conserva as obrigações de inicialização e indução do sistema `T`;
        em cada transição que representa uma volta, exige ainda que o ranking
        seja não negativo no estado anterior e estritamente menor no seguinte.
        Devolve as fórmulas para serem submetidas a `spacer`.

        Args:
            T: sistema de transições criado por `mk_ts`.

        Returns:
            Lista de cláusulas com inicialização, indução e as duas
            propriedades do ranking: limite inferior e decréscimo estrito.
        """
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
    """Regista no notebook a utilização de modelos de linguagem."""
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
