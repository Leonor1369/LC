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
   Temos $N$ processos dispostos em anel que partilham um recurso, a **secção crítica**,
onde só pode estar um processo de cada vez. Para o garantir existe **um único testemunho**:
só o processo que o tem pode entrar e, ao sair, passa-o ao vizinho $(i+1) \bmod N$.

A pergunta: O sistema garante exclusão mútua? Ou seja, é impossível dois processos
estarem ao mesmo tempo na secção crítica?

 Modelamos o sistema como um **SFOTS** $\langle X, I, T, E\rangle$ em Z3 e usamos
as técnicas de verificação do Capítulo 4:

| Alínea | O que se faz | Ideia principal |
|---|---|---|
| 1 | Construir o modelo em Z3, para qualquer $N$ | estados, estado inicial, regras e erro |
| 2 | Tentar provar com $k$-indução | falha: a propriedade "não há erro" não é indutiva sozinha |
| 3 | Provar com PDR e com interpolantes (via CHCs) | os algoritmos descobrem um **invariante** que prova a segurança |
| 4 | Juntar a regra "regenerar testemunho" | o sistema fica **inseguro**; o BMC mostra o traço de erro |
| 5 | Comparar PDR, interpolantes e Spacer para $N$ crescente | o Spacer é o mais rápido e dá o invariante mais pequeno |

**A ideia-chave.** : A segurança assenta num invariante simples:
*"existe no máximo um testemunho, e quem está na secção crítica tem o testemunho"*,

$$\bigwedge_{i<j}\neg(t_i\land t_j)\;\land\;\bigwedge_i (c_i\to t_i)$$

Como este invariante é verdade no início, nunca deixa de ser verdade e exclui o erro,
dois processos nunca podem estar juntos na secção crítica.

**Notação dos estados.** Cada processo escreve-se com uma letra: `I` (inativo), `W` (à espera),
`C` (na secção crítica), e `*` se tem o testemunho. Por exemplo, `C* W I` quer dizer que o processo 0
está na secção crítica com o testemunho, o 1 está à espera e o 2 está inativo.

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
@app.cell
def _(z3):
    def mostra(S, m, s):
        """Estado legível: I (inativo), W (à espera), C (secção crítica), '*' = tem testemunho."""
        partes = []
        for i in range(S.N):
            def v(n):
                return z3.is_true(m.eval(s[n + str(i)], model_completion=True))
            e = "I"
            if v("w"):
                e = "W"
            if v("c"):
                e = "WC" if v("w") else "C"
            partes.append(e + ("*" if v("t") else ""))
        return " ".join(partes)

    def regra_usada(S, m, s, p):
        """Nome da regra que o modelo m usa na transição s -> p."""
        for nome, f in S.regras(s, p):
            if z3.is_true(m.eval(f, model_completion=True)):
                return nome

    def valido(f):
        """f é tautologia sse SAT(¬f) = ∅."""
        sol = z3.Solver()
        sol.add(z3.Not(f))
        return sol.check() == z3.unsat

    def verifica_invariante(S, inv):
        """Verificação independente de um invariante inv (função estado -> fórmula):
        I → inv,  inv ∧ T → inv',  inv → ¬E."""
        s, p = S.estado("va"), S.estado("vb")
        return {"I → Inv": valido(z3.Implies(S.init(s), inv(s))),
                "Inv ∧ T → Inv'": valido(z3.Implies(z3.And(inv(s), S.trans(s, p)), inv(p))),
                "Inv → ¬E": valido(z3.Implies(inv(s), z3.Not(S.erro(s))))}

    def tamanho(f):
        """Dimensão de uma fórmula: número de nós distintos (DAG)."""
        vistos, pilha = set(), [f]
        while pilha:
            e = pilha.pop()
            if e.get_id() not in vistos:
                vistos.add(e.get_id())
                pilha.extend(e.children())
        return len(vistos)

    return mostra, regra_usada, tamanho, valido, verifica_invariante


@app.cell
def _(mostra, regra_usada, z3):
    def bmc(S, kmax=20):
        """BMC: traço de erro mais curto com até kmax transições."""
        E = [S.estado(0)]
        sol = z3.Solver()
        sol.add(S.init(E[0]))
        for k in range(kmax + 1):
            sol.push()
            sol.add(S.erro(E[k]))
            if sol.check() == z3.sat:
                m = sol.model()
                traco = [{"passo": 0, "regra": "(início)", "estado": mostra(S, m, E[0])}]
                for i in range(k):
                    traco.append({"passo": i + 1, "regra": regra_usada(S, m, E[i], E[i + 1]),
                                  "estado": mostra(S, m, E[i + 1])})
                return traco
            sol.pop()
            E.append(S.estado(k + 1))
            sol.add(S.trans(E[k], E[k + 1]))
        return None

    return (bmc,)
@app.cell
def _(mo):
    n_ui = mo.ui.slider(2, 6, value=3, label="N (alíneas 1–4)", show_value=True)
    n_ui
    return (n_ui,)


@app.cell
def _(Anel, bmc, mo, n_ui, verifica_invariante):
    S1 = Anel(n_ui.value)
    _s, _p = S1.estado(0), S1.estado(1)
    mo.md(f"""
    **N = {S1.N}**: {len(S1.nomes)} variáveis de estado, {len(S1.regras(_s, _p))} regras.

    * BMC até 12 transições: {"nenhum erro encontrado" if bmc(S1, 12) is None else "ERRO"}
    * Verificação do invariante manual
      $\\bigwedge_{{i<j}}\\neg(t_i\\land t_j)\\land\\bigwedge_i (c_i\\to t_i)$: `{verifica_invariante(S1, S1.invariante_manual)}`
    """)
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## 2. A $k$-indução falha para $k$ pequeno

    Condições do Capítulo 4 para provar $\mathsf{G}\,\mathsf{P}$ com $\mathsf{P}\equiv\neg\mathsf{E}$:

    * **base:** $\mathsf{SAT}(\mathsf{I}\land\mathsf{T}^{k-1}\land\neg\mathsf{P}^k)=\emptyset$
    * **passo:** $\mathsf{SAT}(\mathsf{P}^k\land\mathsf{T}^k\land\neg\mathsf{P}^{k+1})=\emptyset$

    Os $k+1$ estados são distintos dois a dois. Sem esta condição a $k$-indução nunca terminaria num sistema com ciclos.
    """)
    return


@app.cell
def _(mostra, regra_usada, z3):
    def k_inducao(S, k, simples=True, reforco=None):
        """Devolve ('provado', None), ('base falha', None) ou ('passo falha', contra-exemplo)."""
        X = [S.estado("k%d" % i) for i in range(k + 1)]
        # base: I ∧ T^(k-1) ∧ ¬P^k
        b = z3.Solver()
        b.add(S.init(X[0]))
        for i in range(1, k):
            b.add(S.trans(X[i - 1], X[i]))
        b.add(z3.Or([S.erro(X[i]) for i in range(k)]))
        if b.check() == z3.sat:
            return "base falha", None
        # passo: P^k ∧ T^k ∧ ¬P(X_k)
        p = z3.Solver()
        for i in range(k):
            p.add(z3.Not(S.erro(X[i])), S.trans(X[i], X[i + 1]))
        p.add(S.erro(X[k]))
        if simples:
            for i in range(k + 1):
                for j in range(i + 1, k + 1):
                    p.add(z3.Or([X[i][n] != X[j][n] for n in S.nomes]))
        if reforco is not None:
            p.add([reforco(x) for x in X])
        if p.check() == z3.unsat:
            return "provado", None
        m = p.model()
        cex = [mostra(S, m, X[0])]
        for i in range(k):
            cex.append("--" + regra_usada(S, m, X[i], X[i + 1]) + "--> " + mostra(S, m, X[i + 1]))
        return "passo falha", {"traço": cex, "modelo": m, "estados": X}

    return (k_inducao,)


@app.cell
def _(Anel, k_inducao, mo):
    _linhas = []
    for _N in [2, 3]:
        _S = Anel(_N)
        for _k in [1, 2, 3, 4, 5, 6, 8, 10, 15, 20]:
            _r, _d = k_inducao(_S, _k)
            _linhas.append({"N": _N, "k": _k, "resultado": _r,
                            "contra-exemplo ao passo": "  ".join(_d["traço"]) if _d else ""})
            if _r == "provado":
                break
    mo.vstack([mo.md("**k-indução com traços simples**"), mo.ui.table(_linhas, selection=None, page_size=20)])
    return


@app.cell
def _(Anel, k_inducao, mo, mostra, z3):
    S2 = Anel(3)
    _r, _d = k_inducao(S2, 1)
    _x0 = _d["estados"][0]
    _m = _d["modelo"]
    # o primeiro estado do contra-exemplo viola o invariante?
    _viola = z3.is_false(_m.eval(S2.invariante_manual(_x0), model_completion=True))
    _r2, _ = k_inducao(S2, 1, reforco=S2.invariante_manual)
    def _val(n):
        return z3.is_true(_m.eval(_x0[n], model_completion=True))
    _sem_t = [i for i in range(S2.N) if _val("c%d" % i) and not _val("t%d" % i)]
    _com_t = [i for i in range(S2.N) if _val("t%d" % i)]
    mo.md(f"""
    **Contra-exemplo ao passo indutivo (N = 3, k = 1):** `{"  ".join(_d["traço"])}`

    O estado de partida é `{mostra(S2, _m, _x0)}`: os processos {_sem_t} estão na secção
    crítica **sem testemunho** e o testemunho está nos processos {_com_t}. Não satisfaz o erro (só há um `C`), mas um passo
    depois o processo que tem o testemunho entra e ficam dois na secção crítica.
     O invariante $\\mathsf{{Inv}}\\equiv\\bigwedge_{{i<j}}\\neg(t_i\\land t_j)\\land\\bigwedge_i(c_i\\to t_i)$ verifica
    $\\mathsf{{I}}\\to\\mathsf{{Inv}}$ e $\\mathsf{{Inv}}\\land\\mathsf{{T}}\\to\\mathsf{{Inv}}'$ (alínea 1), por isso contém
    todos os estados acessíveis $R$. O estado de partida viola-o (`viola Inv = {_viola}`), logo
    está fora de $R$. Intuitivamente, o número de testemunhos nunca muda: `entrar` só
    acontece com testemunho, `sair` larga a secção crítica e o testemunho no mesmo passo,
    `passar` só acontece fora da secção crítica.

     O passo indutivo só usa $\\mathsf{{P}}=\\neg\\mathsf{{E}}$, que é
    satisfeito por muitos estados inacessíveis: com dois testemunhos, com `c` sem `t`, com
    `w` e `c` ao mesmo tempo. Para o passo valer, todos os traços simples dentro dessa região
    que acabam no erro têm de ter menos de $k$ estados. Para N = 2 isso dá $k = 5$, mas para
    N = 3 já há caminhos simples com mais de 40 estados nessa região (o espaço tem $2^9 = 512$
    estados e só 36 são acessíveis). Com o invariante como reforço, $k = 1$ chega: `{_r2}`.
    """)
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## 3. Verificação da segurança

    ### 3a. PDR do repositório (`pdr_lia.py`)

    O PDR do repositório trabalha sobre um **CFA com variáveis inteiras** (CHCs lineares). A
    tradução é direta:

    * cada booleano $b$ passa a inteiro com $0 \le b \le 1$ e $b \mapsto (b = 1)$;
    * locais `system → run → error`:
      $\tau_{\mathsf{system},\mathsf{run}} \equiv \mathsf{I}(X')$,
      $\tau_{\mathsf{run},\mathsf{run}} \equiv \mathsf{T}(X,X')$,
      $\tau_{\mathsf{run},\mathsf{error}} \equiv \mathsf{E}(X)\land X'=X$.

    """)
    return


@app.cell
def _(ast, time, z3):
    def carrega_pdr(caminho="pdr_lia.py"):
        """Executa as células de pdr_lia.py que só dependem de z3 (e das anteriores)."""
        arvore = ast.parse(open(caminho, encoding="utf-8").read())
        ns = {"z3": z3, "time": time}
        for no in arvore.body:
            if isinstance(no, ast.FunctionDef) and no.decorator_list:
                args = [a.arg for a in no.args.args]
                if "mo" in args or not all(a in ns for a in args):
                    continue            # células de interface (marimo) ficam de fora
                corpo = [c for c in no.body if not isinstance(c, ast.Return)]
                exec(compile(ast.Module(body=corpo, type_ignores=[]), caminho, "exec"), ns)
        return ns

    def cfa_do_anel(S, CFA):
        """O SFOTS como CFA de inteiros 0/1 (system → run → error)."""
        cfa = CFA(S.nomes, {}, "anel N=%d" % S.N)
        X = dict(zip(S.nomes, cfa.X))
        Xp = dict(zip(S.nomes, cfa.Xp))
        def B(d):
            return {n: d[n] == 1 for n in S.nomes}
        def dom(d):
            return z3.And([z3.And(d[n] >= 0, d[n] <= 1) for n in S.nomes])
        cfa.ramos = {
            ("system", "run"): z3.And(dom(Xp), S.init(B(Xp))),
            ("run", "run"): z3.And(dom(X), dom(Xp), S.trans(B(X), B(Xp))),
            ("run", "error"): z3.And(dom(X), S.erro(B(X)), *[Xp[n] == X[n] for n in S.nomes]),
        }
        cfa.locais = ["system", "run", "error"]
        return cfa

    def corre_pdr(S, P, max_N=30, max_passos=20000):
        """Corre o PDR de pdr_lia.py. P = espaço de nomes devolvido por carrega_pdr."""
        cfa = cfa_do_anel(S, P["CFA"])
        pdr = P["PDR"](cfa, max_N=max_N, max_passos=max_passos)
        t0 = time.time()
        r, w = pdr.resolve()
        res = {"resultado": {"sat": "seguro", "unsat": "inseguro"}.get(r, "unknown"),
               "tempo": time.time() - t0, "frames": pdr.N, "obrigações": pdr.passos}
        if r == "sat":
            f = z3.simplify(w["run"])
            res["invariante_int"] = f
            res["lemas"] = len(f.children()) if z3.is_and(f) else 1
            res["e_modelo (pdr_lia)"] = P["e_modelo"](cfa, w)
            # de volta aos booleanos: x ↦ If(b, 1, 0)
            def inv(s, f=f, X=cfa.X):
                return z3.substitute(f, *[(x, z3.If(s[n], z3.IntVal(1), z3.IntVal(0)))
                                          for x, n in zip(X, S.nomes)])
            res["invariante"] = inv
        else:
            res["caminho"] = w
        return res

    PDR_NS = carrega_pdr()
    return PDR_NS, corre_pdr


@app.cell
def _(mo):
    pdr_ui = mo.ui.run_button(label="Correr o PDR (N = 2: ~2 s; N = 3: ~30 s)")
    npdr_ui = mo.ui.dropdown(["2", "3"], value="2", label="N para o PDR")
    mo.hstack([npdr_ui, pdr_ui], justify="start")
    return npdr_ui, pdr_ui


@app.cell
def _(Anel, PDR_NS, corre_pdr, mo, npdr_ui, pdr_ui, tamanho, verifica_invariante):
    mo.stop(not pdr_ui.value, mo.md("_Carregue no botão para correr o PDR._"))
    _S = Anel(int(npdr_ui.value))
    R_PDR = corre_pdr(_S, PDR_NS)
    mo.md(f"""
    **PDR, N = {_S.N}: {R_PDR["resultado"]}** em {R_PDR["tempo"]:.1f} s,
    {R_PDR["frames"]} frames, {R_PDR["obrigações"]} obrigações tratadas,
    {R_PDR["lemas"]} lemas no frame do ponto fixo ({tamanho(R_PDR["invariante_int"])} nós).

    Verificação independente do invariante extraído (`P_run`):

    * com a função `e_modelo` do repositório (CHCs do CFA): `{R_PDR["e_modelo (pdr_lia)"]}`
    * traduzido de volta para booleanos e testado no SFOTS: `{verifica_invariante(_S, R_PDR["invariante"])}`

    ```
    P_run ≡ {R_PDR["invariante_int"]}
    ```
    """)
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ### 3b. Interpolantes e invariantes 

    $$\mathsf{R}_n\equiv\mathsf{I}\land\mathsf{T}^n,\qquad
    \mathsf{U}_m\equiv\mathsf{E}\land(\mathsf{T}^{-1})^m,\qquad
    \mathsf{Q}_{n,m}\equiv\mathsf{R}_n\land(X_n=Y_m)\land\mathsf{U}_m$$

    1. $n=m=0$, $\mathsf{R}_0\equiv\mathsf{I}$, $\mathsf{U}_0\equiv\mathsf{E}$.
    2. Se $\mathsf{Q}_{n,m}$ é SAT: **unsafe**.
    3. Senão $C(Y_m)$ é o interpolante de $A\equiv\mathsf{R}_n\land(X_n=Y_m)$ e $B\equiv\mathsf{U}_m$.
    4. Se $C\land\mathsf{T}\land\neg C'$ é UNSAT: **safe**.
    5. Senão procura-se o majorante $S\supseteq C$: (a) $S\gets C$; (b) $A\equiv S(X_n)\land\mathsf{T}(X_n,Y_m)$;
       se $A\land\mathsf{U}_m$ é SAT a rotina falha; (c) $C^*$ é o interpolante de $(A,\mathsf{U}_m)$;
       (d) se $C^*\land\neg S$ é UNSAT, $S$ é invariante: **safe**; (e) senão $S\gets S\lor C^*$ e volta a (b).
    6. Senão incrementa-se **um** dos índices (alternadamente $n$ e $m$) e volta-se a 2.

    **Interpolantes via CHCs.** Para $A(x,w)$ e $B(w,y)$ com $A\land B$ insatisfazível:

    $$\forall x,w\cdot A(x,w)\to P(w)\qquad\qquad \forall w,y\cdot P(w)\land B(w,y)\to\mathtt{False}$$

    Um modelo de $P$ dado pelo Spacer é um interpolante: $A\to P$ e $P\land B$ é UNSAT. Se o
    sistema de CHCs não tem modelo, então $A\land B$ é SAT. Assim, **uma só chamada** resolve
    os passos 2 e 3 (e (b)–(c)). O modelo pode trazer $\exists$ e, como as variáveis são
    booleanas, elimina-se com a tática `qe`.
    """)
    return


@app.cell
def _(z3):
    def variaveis_livres(f):
        """Constantes não interpretadas que ocorrem em f."""
        res, vistos, pilha = {}, set(), [f]
        while pilha:
            e = pilha.pop()
            if e.get_id() in vistos:
                continue
            vistos.add(e.get_id())
            if z3.is_const(e) and e.decl().kind() == z3.Z3_OP_UNINTERPRETED:
                res[str(e)] = e
            else:
                pilha.extend(e.children())
        return res

    def sem_quantificadores(f):
        """Elimina os ∃ do modelo do Spacer e simplifica."""
        g = z3.Then("qe", "simplify", "ctx-solver-simplify")(f)
        return z3.simplify(z3.Or([z3.And(*sg) for sg in g]) if len(g) != 1 else z3.And(*g[0]))

    def interpolante_chc(A, B, W, timeout=60000):
        """Interpolante de (A, B) nas variáveis comuns W.
        Devolve (C, None), ou (None, 'sat') se A ∧ B é satisfazível."""
        P = z3.Function("P", *[z3.BoolSort()] * len(W), z3.BoolSort())
        nomes_W = {str(v) for v in W}
        xa = [v for n, v in variaveis_livres(A).items() if n not in nomes_W]
        yb = [v for n, v in variaveis_livres(B).items() if n not in nomes_W]
        sol = z3.SolverFor("HORN")
        sol.set("timeout", timeout)
        sol.add(z3.ForAll(xa + W, z3.Implies(A, P(*W))))
        sol.add(z3.ForAll(W + yb, z3.Implies(z3.And(P(*W), B), False)))
        r = sol.check()
        if r == z3.sat:
            return sem_quantificadores(sol.model().eval(P(*W))), None
        if r == z3.unsat:
            return None, "sat"
        return None, "unknown: " + sol.reason_unknown()

    return (interpolante_chc,)


@app.cell
def _(interpolante_chc, time, valido, z3):
    def interpolantes_invariantes(S, max_passos=40, max_majorante=50):
        """Algoritmo de interpolantes e invariantes do Capítulo 4."""
        t0 = time.time()
        n_interp = 0
        log = []
        X = [S.estado("x0")]
        Y = [S.estado("y0")]
        R = S.init(X[0])                          # R_0 ≡ I
        U = S.erro(Y[0])                          # U_0 ≡ E
        n = m = 0

        def sub(f, a, b):                         # f{a/b}
            return z3.substitute(f, *[(a[k], b[k]) for k in S.nomes])

        def fim(resultado, inv=None, Ym=None):
            r = {"resultado": resultado, "n": n, "m": m, "interpolantes": n_interp,
                 "tempo": time.time() - t0, "log": log}
            if inv is not None:
                r["inv_formula"] = inv
                r["invariante"] = lambda s: sub(inv, Ym, s)
            return r

        for _ in range(max_passos):
            Xn, Ym = X[-1], Y[-1]
            igual = z3.And([Xn[k] == Ym[k] for k in S.nomes])
            # passos 2 e 3
            C, falha = interpolante_chc(z3.And(R, igual), U, S.vars(Ym))
            n_interp += 1
            if falha == "sat":
                log.append({"n": n, "m": m, "acontecimento": "Q_{n,m} SAT → unsafe"})
                return fim("inseguro")
            if falha:
                log.append({"n": n, "m": m, "acontecimento": falha})
                return fim("unknown")
            # passo 4
            a, b = S.estado("ia"), S.estado("ib")
            if valido(z3.Implies(z3.And(sub(C, Ym, a), S.trans(a, b)), sub(C, Ym, b))):
                log.append({"n": n, "m": m, "acontecimento": "C é invariante → safe"})
                return fim("seguro", C, Ym)
            # passo 5: majorante S ⊇ C
            Sm = C
            Xs = S.estado("s")
            sucesso = False
            for it in range(max_majorante):
                A = z3.And(sub(Sm, Ym, Xs), S.trans(Xs, Ym))          # (b)
                Cs, falha = interpolante_chc(A, U, S.vars(Ym))         # (c)
                n_interp += 1
                if falha:
                    break                                               # A ∧ U_m SAT
                if valido(z3.Implies(Cs, Sm)):                          # (d)
                    sucesso = True
                    break
                Sm = z3.simplify(z3.Or(Sm, Cs))                         # (e)
            if sucesso:
                log.append({"n": n, "m": m,
                            "acontecimento": "majorante S invariante após %d iterações → safe" % (it + 1)})
                return fim("seguro", Sm, Ym)
            log.append({"n": n, "m": m, "acontecimento": "C não é invariante e o majorante falhou"})
            # passo 6: incrementa um índice
            if n <= m:
                X.append(S.estado("x%d" % (n + 1)))
                R = z3.And(R, S.trans(X[-2], X[-1]))
                n += 1
            else:
                Y.append(S.estado("y%d" % (m + 1)))
                U = z3.And(U, S.trans(Y[-1], Y[-2]))   # B(Y_m, Y_{m+1}) ≡ T(Y_{m+1}, Y_m)
                m += 1
        return fim("unknown")

    def conta_estados(S, f, var):
        """Número de estados que satisfazem f (enumeração com SAT+)."""
        v = S.vars(var)
        sol = z3.Solver()
        sol.add(f)
        c = 0
        while sol.check() == z3.sat:
            mod = sol.model()
            c += 1
            sol.add(z3.Or([x != mod.eval(x, model_completion=True) for x in v]))
        return c

    return conta_estados, interpolantes_invariantes


@app.cell
def _(Anel, conta_estados, interpolantes_invariantes, mo, n_ui, tamanho, verifica_invariante):
    S3 = Anel(n_ui.value)
    R_ITP = interpolantes_invariantes(S3)
    _var = S3.estado("y%d" % R_ITP["m"])
    _txt = f"""
    **Interpolantes e invariantes, N = {S3.N}: {R_ITP["resultado"]}** em {R_ITP["tempo"]:.2f} s,
    $(n,m) = ({R_ITP["n"]},{R_ITP["m"]})$, {R_ITP["interpolantes"]} interpolantes calculados.

    * Verificação independente do invariante $S$: `{verifica_invariante(S3, R_ITP["invariante"])}`
    * Dimensão: {tamanho(R_ITP["inv_formula"])} nós; satisfeito por
      **{conta_estados(S3, R_ITP["inv_formula"], _var) if S3.N <= 4 else "(não contado)"}** estados
      (estados acessíveis: $3N\\cdot2^{{N-1}} = {3 * S3.N * 2 ** (S3.N - 1)}$).

    O Spacer devolve o interpolante mais forte possível (a imagem de $A$). Por isso a rotina do
    majorante faz pesquisa em largura exata: $S$ acaba igual ao conjunto $R$ dos estados
    acessíveis, o **menor invariante** de que falam as notas. É correto, mas escrito como uma
    disjunção de estados, e cresce exponencialmente com $N$ (alínea 5).
    """
    mo.vstack([mo.md(_txt), mo.ui.table(R_ITP["log"], selection=None)])
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ### 3c. Spacer (usado na alínea 5 e como referência)

    Um único predicado $\mathsf{Inv}(X)$ e três CHCs:
    $\mathsf{I}\to\mathsf{Inv}$, $\;\mathsf{Inv}\land\mathsf{T}\to\mathsf{Inv}'$, $\;\mathsf{Inv}\land\mathsf{E}\to\mathtt{False}$.
    """)
    return


@app.cell
def _(time, z3):
    def spacer(S, timeout=120000):
        a, b = S.estado("a"), S.estado("b")
        X, Xp = S.vars(a), S.vars(b)
        Inv = z3.Function("Inv", *[z3.BoolSort()] * len(X), z3.BoolSort())
        sol = z3.SolverFor("HORN")
        sol.set("timeout", timeout)
        sol.add(z3.ForAll(X, z3.Implies(S.init(a), Inv(*X))))
        sol.add(z3.ForAll(X + Xp, z3.Implies(z3.And(Inv(*X), S.trans(a, b)), Inv(*Xp))))
        sol.add(z3.ForAll(X, z3.Implies(z3.And(Inv(*X), S.erro(a)), False)))
        t0 = time.time()
        r = sol.check()
        st = {k: v for k, v in sol.statistics()}
        res = {"resultado": {"sat": "seguro", "unsat": "inseguro"}.get(str(r), "unknown"),
               "tempo": time.time() - t0, "nível": st.get("SPACER max depth")}
        if str(r) == "sat":
            f = sol.model().eval(Inv(*X))
            res["inv_formula"] = f
            res["invariante"] = lambda s, f=f: z3.substitute(f, *[(a[k], s[k]) for k in S.nomes])
        return res

    return (spacer,)


@app.cell
def _(Anel, mo, spacer, tamanho, verifica_invariante):
    _S = Anel(3)
    _r = spacer(_S)
    mo.md(f"""
    **Spacer, N = 3:** {_r["resultado"]} em {_r["tempo"]:.2f} s, {tamanho(_r["inv_formula"])} nós,
    verificação: `{verifica_invariante(_S, _r["invariante"])}`

    ```
    {_r["inv_formula"]}
    ```
    O Spacer encontra a forma compacta do invariante: no máximo um dos átomos
    $\\{{t_i\\}}\\cup\\{{c_i\\}}$ pode valer, exceto o par $c_i,t_i$ do mesmo processo.
    """)
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## 4. Variante com recuperação de perda: insegura

    Junta-se a regra $\mathsf{regenerar}_i\equiv w_i\land\neg t_i\land t_i'$ (o resto fica igual). Um
    processo à espera que não tem testemunho pode criá-lo, mesmo que já exista outro. Passam a
    poder existir dois testemunhos e, com eles, dois processos na secção crítica.
    """)
    return


@app.cell
def _(Anel, PDR_NS, bmc, corre_pdr, interpolantes_invariantes, mo, spacer):
    S4 = Anel(2, recuperacao=True)
    _itp = interpolantes_invariantes(S4)
    _pdr = corre_pdr(S4, PDR_NS)
    _sp = spacer(S4)
    _traco = bmc(S4)
    mo.vstack([
        mo.md(f"""
        **N = 2 com recuperação**

        * Interpolantes e invariantes: **{_itp["resultado"]}**: $\\mathsf{{Q}}_{{{_itp["n"]},{_itp["m"]}}}$
          é SAT ($n + m = {_itp["n"] + _itp["m"]}$ transições), {_itp["interpolantes"]} interpolantes, {_itp["tempo"]:.2f} s
        * PDR (`pdr_lia.py`): **{_pdr["resultado"]}**, caminho `{" → ".join(_pdr["caminho"])}`
          ({_pdr["frames"]} frames, {_pdr["obrigações"]} obrigações, {_pdr["tempo"]:.1f} s)
        * Spacer: **{_sp["resultado"]}**

        **Traço de erro mais curto (BMC)**, com {len(_traco) - 1} transições:
        """),
        mo.ui.table(_traco, selection=None),
        mo.md("""
        O processo 1 regenera um testemunho enquanto o 0 ainda tem o seu. Ficam dois
        testemunhos e cada processo entra na secção crítica com o seu.
        Os três algoritmos concordam no comprimento: 5 transições.
        """),
    ])
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## 5. Comparação para $N$ crescente

    Medido numa máquina Linux (Python 3.11, z3-solver via pip). Limite de 300 s por execução, sem
    paralelismo. "Iterações" quer dizer: **PDR** = obrigações de prova tratadas (frames entre
    parênteses); **interpolantes** = interpolantes calculados (chamadas ao Spacer); **Spacer** =
    nível máximo dos frames (`SPACER max depth`). "Dimensão" = nós distintos da fórmula do
    invariante. Todos os invariantes foram verificados de forma independente.
    """)
    return


@app.cell
def _():
    # resultados medidos (ver a célula seguinte para os repetir)
    MEDIDOS = [
        # N, algoritmo, tempo (s), iterações, dimensão
        (2, "PDR", 2.2, "52 (6 frames)", 54), (3, "PDR", 30.4, "276 (8 frames)", 374),
        (4, "PDR", 827.1, "1738 (8 frames)", 2711),
        (2, "interpolantes", 0.09, 6, 62), (3, "interpolantes", 0.25, 8, 223),
        (4, "interpolantes", 0.97, 10, 1212), (5, "interpolantes", 3.9, 12, 4345),
        (6, "interpolantes", 15.9, 14, 14188), (7, "interpolantes", 71.5, 16, 43264),
        (8, "interpolantes", None, "timeout", None),
        (2, "Spacer", 0.02, 4, 13), (3, "Spacer", 0.07, 5, 25), (4, "Spacer", 0.12, 6, 41),
        (5, "Spacer", 0.39, 8, 61), (6, "Spacer", 0.40, 9, 85), (7, "Spacer", 0.82, 10, 113),
        (8, "Spacer", 2.1, 11, 145), (9, "Spacer", 3.0, 12, 181), (10, "Spacer", 4.2, 13, 221),
        (12, "Spacer", 10.4, 15, 313), (14, "Spacer", 30.0, 17, 421), (16, "Spacer", 57.1, 19, 545),
    ]
    return (MEDIDOS,)


@app.cell
def _(MEDIDOS, mo):
    import matplotlib.pyplot as plt
    _fig, (_a1, _a2) = plt.subplots(1, 2, figsize=(11, 4))
    for _alg, _cor in [("PDR", "#c0392b"), ("interpolantes", "#2471a3"), ("Spacer", "#1e8449")]:
        _pts = [(n, t, d) for n, a, t, _, d in MEDIDOS if a == _alg and t is not None]
        _a1.plot([p[0] for p in _pts], [p[1] for p in _pts], "o-", color=_cor, label=_alg)
        _a2.plot([p[0] for p in _pts], [p[2] for p in _pts], "o-", color=_cor, label=_alg)
    _a1.set(yscale="log", xlabel="N", ylabel="tempo (s)", title="Tempo de execução")
    _a2.set(yscale="log", xlabel="N", ylabel="nós da fórmula", title="Dimensão do invariante")
    for _a in (_a1, _a2):
        _a.grid(alpha=0.3)
        _a.legend()
    plt.tight_layout()
    mo.vstack([mo.ui.table([{"N": n, "algoritmo": a, "tempo (s)": t, "iterações": i, "dimensão": d}
                            for n, a, t, i, d in MEDIDOS], selection=None, page_size=25), _fig])
    return


@app.cell
def _(mo):
    bench_ui = mo.ui.run_button(label="Repetir as medições")
    nmax_ui = mo.ui.slider(2, 8, value=5, label="N máximo", show_value=True)
    com_pdr_ui = mo.ui.checkbox(value=False, label="incluir o PDR (só N ≤ 3)")
    mo.hstack([nmax_ui, com_pdr_ui, bench_ui], justify="start")
    return bench_ui, com_pdr_ui, nmax_ui


@app.cell
def _(Anel, PDR_NS, bench_ui, com_pdr_ui, corre_pdr, interpolantes_invariantes, mo, nmax_ui, spacer, tamanho, verifica_invariante):
    mo.stop(not bench_ui.value, mo.md("_Carregue no botão para repetir as medições._"))
    _linhas = []
    for _N in range(2, nmax_ui.value + 1):
        _S = Anel(_N)
        _r = spacer(_S)
        _linhas.append({"N": _N, "algoritmo": "Spacer", "tempo (s)": round(_r["tempo"], 2),
                        "iterações": _r["nível"], "dimensão": tamanho(_r["inv_formula"]),
                        "verificado": all(verifica_invariante(_S, _r["invariante"]).values())})
        _r = interpolantes_invariantes(_S)
        _linhas.append({"N": _N, "algoritmo": "interpolantes", "tempo (s)": round(_r["tempo"], 2),
                        "iterações": _r["interpolantes"], "dimensão": tamanho(_r["inv_formula"]),
                        "verificado": all(verifica_invariante(_S, _r["invariante"]).values())})
        if com_pdr_ui.value and _N <= 3:
            _r = corre_pdr(_S, PDR_NS)
            _linhas.append({"N": _N, "algoritmo": "PDR", "tempo (s)": round(_r["tempo"], 2),
                            "iterações": _r["obrigações"], "dimensão": tamanho(_r["invariante_int"]),
                            "verificado": all(verifica_invariante(_S, _r["invariante"]).values())})
    mo.ui.table(_linhas, selection=None)
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ### Análise

    **Spacer.** É o único que escala (N = 16 em ~1 min). O invariante cresce como $O(N^2)$:
    são as cláusulas binárias $\neg(t_i\land t_j)$, $\neg(c_i\land c_j)$, $\neg(c_i\land t_j)$.
    O número de níveis cresce linearmente ($\approx N+3$). O Spacer generaliza os lemas com
    indução relativa e com núcleos insatisfazíveis (IUC), e por isso chega logo às cláusulas
    curtas.

    **Interpolantes e invariantes.** Termina sempre em $(n,m)=(0,0)$, com $2N+2$ interpolantes:
    a rotina do majorante dá exatamente um passo de imagem por iteração e precisa de
    $2N+1$ passos para chegar ao ponto fixo. O invariante é o próprio conjunto $R$ dos estados acessíveis
    ($3N\cdot2^{N-1}$ estados), escrito como disjunção de cubos. Tanto o tamanho como o tempo
    crescem exponencialmente (cerca de ×4 no tempo por cada processo a mais), e com N = 8 já não termina em
    300 s. O problema não é o algoritmo, é o interpolante escolhido: um interpolante mais fraco
    (mais perto de $\neg\mathsf{U}_m$) daria um majorante menor, mas o Spacer não dá controlo
    sobre isso.

    **PDR didático (`pdr_lia.py`).** É o mais lento: 2 s, 30 s e 827 s para N = 2, 3 e 4. O
    número de frames estabiliza (6–8), mas as obrigações crescem muito. Há quatro razões:
    (i) trabalha com inteiros 0/1, e o MBP produz cubos com desigualdades em vez de literais
    booleanos; (ii) não usa indução relativa (a generalização só retira literais quando o
    cubo não tem predecessor em $F_{i-1}$, sem assumir $\neg s$); (iii) as obrigações são
    tratadas por uma pilha, sem prioridades nem reutilização; (iv) cada teste cria um solver
    novo. Os lemas que aprende são cubos longos que excluem poucos estados de cada vez
    (498 lemas para N = 4), em vez das cláusulas binárias do Spacer.

    **Conclusão.** Os três dão a resposta certa e invariantes verificáveis. Na versão insegura
    também concordam (traço de 5 transições). A diferença está na **generalização**: o Spacer
    encontra o invariante "lógico" de tamanho $O(N^2)$; os outros dois produzem descrições do
    conjunto de estados que crescem exponencialmente com $N$.
    """)
    return

@app.cell(hide_code=True)
def _():
    mo.md(r"""
    ## 10. Utilização de LLMs

    Declaração das ferramentas de IA usadas na realização deste trabalho, com as respetivas conversas:
   
    | Claude | melhor interpretação do enunciado | 
    | Claude | estrutura de pastas e ficheiros do projeto| [conversa] https://claude.ai/share/4764a5d4-1222-46e3-92c0-1a1375a51a7e

    """)
    return



if __name__ == "__main__":
    app.run()

