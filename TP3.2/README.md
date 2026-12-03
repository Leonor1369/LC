# TP3.2 — Raiz quadrada inteira como CFA/SFOTS

O notebook modela e verifica o programa de raiz quadrada inteira para
inteiros sem sinal de `w` bits:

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

Como `t` é atualizado antes de `s`, uma iteração calcula
`t' = t + 2` e `s' = s + t + 2`. Seja `M = 2^w - 1`; ocorre overflow
quando `s + t + 2 > M`.

## Conteúdo implementado

O ficheiro [`notebook.py`](./notebook.py) está organizado pelas quatro
partes do enunciado:

1. **CFA e wp**
   - Locais `INIT`, `LOOP`, `STOP` e `ERROR`, com guardas e atribuições.
   - `wp(local, k)` calcula, para um limite de `k` arestas, os estados que
     conseguem chegar a `ERROR`. O Z3 procura entradas contraexemplo.

2. **CHCs com Spacer**
   - Gera as cláusulas de inicialização, indução e segurança.
   - Testa o sistema normal (pós-condições) e o sistema inverso
     (pré-condições), ambos com `Int` e com `BitVec`.
   - Os testes usam `w = 4, 6, 8` e timeout de 5 segundos por resolução.
     `unknown` significa que o solver não decidiu dentro dos limites;
     os tempos e resultados podem variar com as versões do Z3 e a máquina.

   **Porque usar os dois tipos?** `BitVec(w)` representa palavras de
   largura fixa e as operações fazem wraparound. O modelo alarga a soma
   para detetar overflow antes do wraparound e encaminha essa transição
   para `ERROR`. `Int` usa aritmética matemática e representa o mesmo
   limite através da guarda explícita `s + t + 2 > M` e da restrição
   `0 <= n < B`. Assim, `BitVec` aproxima-se diretamente da representação
   do programa e `Int` permite comparar o comportamento do Spacer com
   aritmética inteira.

3. **Maior limite seguro**
   - Deriva e testa
     `B_max = floor(sqrt(2^w - 1))^2`.
   - Verifica as três condições do invariante
     `s = (r + 1)^2`, `t = 2r + 1`, `r >= 0`.
   - Apresenta a testemunha `n = B_max` para mostrar que `B_max + 1` é
     inseguro. Inclui exemplos e provas para larguras pequenas e maiores.

4. **Terminação**
   - Usa o ranking `f(s) = M - s`, não negativo e estritamente decrescente
     em cada volta do ciclo.
   - Codifica as condições do ranking como cláusulas adicionais e testa-as
     com Spacer para `w = 4, 6, 8`, em `Int` e `BitVec`.
   - Não implementa a alternativa de look-aheads, pois a prova apresentada
     usa a função de ranking.

O BMC/wp é limitado a um número de passos; a conclusão de segurança usa
um limite que cobre todas as execuções. Os experimentos do Spacer são
execuções limitadas por timeout, não uma garantia de que todas as versões
do solver terão os mesmos tempos ou resultados `unknown`.

## Executar

No ambiente Python escolhido, instale as dependências:

```bash
python -m pip install marimo z3-solver
```

A partir da raiz do repositório, abra o notebook com:

```bash
marimo edit TP3.2/notebook.py
```

O notebook não usa PySMT nem requer o executável Graphviz.
