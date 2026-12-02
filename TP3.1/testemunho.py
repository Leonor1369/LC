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

    > **Ficheiros.** Este notebook precisa do `pdr_lia.py` do repositório LC na mesma pasta.
    """)
    return