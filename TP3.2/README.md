# TP3.2 — Raiz quadrada inteira como SFOTS

Este trabalho modela o programa de raiz quadrada inteira como um sistema
de transições finitas (SFOTS), com inteiros sem sinal de `w` bits. O
objetivo principal do notebook é estudar o overflow na atualização de `s`
e determinar o maior limite `B` para o qual o estado `ERROR` não é
alcançável.

## Programa modelado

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

Como `t` é atualizado antes de `s`, a atualização do ciclo é
`t' = t + 2` e `s' = s + t' = s + t + 2`. O modelo usa BitVecs e alarga
as somas da guarda de overflow para detetar o wraparound explicitamente.

## Conteúdo do notebook

O ficheiro [`notebook.py`](./notebook.py) está organizado nesta sequência:

1. **Problema e objetivo** — programa e semântica da atualização.
2. **CFA** — locais `INIT`, `LOOP`, `STOP` e `ERROR` e as suas transições.
3. **Modelo SFOTS** — estados, inicialização, overflow e propriedades.
4. **Verificações** — BMC para procurar erros e k-indução para verificar
   o invariante e a propriedade de segurança.
5. **Invariante e limite** — derivação de
   `r = k`, `t = 2k + 1` e `s = (k + 1)^2`, seguida da fórmula
   `B_max = floor(sqrt(2^w - 1))^2`.
6. **Demonstrações executáveis** — traços para a fronteira segura e
   insegura, argumentos matemáticos de maximalidade e enumeração
   independente para larguras pequenas.

## Executar

Instale Marimo, PySMT e o binding de Z3 no ambiente Python escolhido:

```bash
python -m pip install marimo pysmt z3-solver
```

Se PySMT não detetar o backend Z3 nesse ambiente, execute
`pysmt-install --z3`. Para abrir o notebook a partir da raiz do
repositório:

```bash
marimo edit TP3.2/notebook.py
```

O notebook não precisa do executável Graphviz: as verificações e os
traços são apresentados como resultados e tabelas.

## Âmbito atual

O notebook implementa o modelo BitVec, BMC, k-indução, a fórmula do maior
`B` seguro e as demonstrações da fronteira. Ainda não implementa os dois
sistemas de CHCs (orientado a pré-condições e a pós-condições), a
comparação com `Int` no Spacer, nem uma prova de terminação por função de
ranking ou look-aheads. O BMC é limitado pelo número de passos escolhido;
por si só, não prova segurança para todos os comprimentos de execução.
