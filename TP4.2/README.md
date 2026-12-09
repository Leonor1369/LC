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