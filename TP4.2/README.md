# Exercicio 2

## Sincronização de relógios numa rede de sensores.

Um nó mestre difunde o seu relógio de P em P unidades de tempo. Dois sensores têm relógios locais que derivam com taxa em [1 − ρ, 1 + ρ] e acertam-nos ao receber a mensagem. O canal entrega-a com atraso em [d_min, d_max] e cada sensor pode recebê-la ou perdê-la. Um sensor que perca K mensagens seguidas fica DESSINC até voltar a receber. O sistema é a composição paralela de quatro autómatos híbridos, sincronizados por rótulos:

- envia: Mestre e Canal;
- entrega: Canal e os dois sensores;
- tempo(τ): todos os componentes, com o mesmo τ.

Pretende-se:

1. Desenhar cada componente como autómato híbrido e definir a composição por rótulos.
2. Codificar o sistema composto como FOTS, com uma variável de rótulo por passo e uma relação local por componente.
3. Verificar por BMC que, com os dois sensores sincronizados, o desvio entre os seus relógios não excede δ, com δ = 0,5 e δ = 1, e interpretar o contraexemplo.
4. Estimar por pesquisa binária o maior desvio alcançável e compará-lo com um majorante analítico.
5. Provar a propriedade de segurança para qualquer número de passos com um invariante indutivo.
6. Mostrar que, se o canal deixar de perder mensagens, um sensor DESSINC recupera em no máximo P + d_max unidades de tempo, e que o limite P não chega.
7. Com δ = 1 fixo, mostrar que P = 12 viola a especificação e explicar o contraexemplo.

## Estrutura da resolução

A implementação inicial está dividida no notebook [`notebook.py`](./notebook.py):

- declaração do estado do FOTS;
- estado inicial;
- relações locais dos três tipos de componente;
- composição paralela por rótulos;
- BMC para propriedades de segurança;
- zonas reservadas para pesquisa binária, invariante indutivo e casos `P = 12`;
- testes estruturais em [`test_notebook.py`](./test_notebook.py).

As relações locais, o BMC, a pesquisa binária, o majorante analítico, o limite
de recuperação e o cenário `P = 12` já estão implementados. O resultado
`base/passo` do invariante é mostrado explicitamente no notebook; o passo ainda
serve para identificar as hipóteses que precisam de ser fortalecidas no modelo
do canal quando se pretende uma prova ilimitada.

### Executar

```bash
cd TP4.2
python -m pytest test_notebook.py -v
marimo edit notebook.py
```