
# Exercício 1

## Pâncreas artificial.

Uma bomba de insulina controla a glicemia de um doente com diabetes tipo 1. O controlador lê o sensor de glicose a cada Δ = 10 minutos e decide com base na glicose prevista (a estimativa do valor a que a glicose vai descer quando toda a insulina presente tiver atuado) dada por

                                $$\,G_p \equiv G - (a/b)\cdot I$$

sendo $$\,G\;$$a glicose e $$\;I\;$$ a insulina ativa. 
O parâmetro $$\,L_s\;$$ é o limiar de suspensão: quando $$\;G_p < L_s\;$$ o controlador suspende a infusão de insulina, antecipando a hipoglicemia em vez de reagir a ela. 
A entrada de glicose $$\;r\in [0,r_\text{max}]$$  é não determinista: em cada passo pode tomar qualquer valor desse intervalo (modela refeições imprevisíveis) e as propriedades têm de ser válidas para todas as escolhas possíveis. Entre leituras, a dinâmica é dada por

                                $$\frac{dG}{dt} = r - a\,I\quad$$ e $$\quad \frac{dI}{dt} = u - b\,I$$

 onde $$u$$ é a taxa de infusão do modo atual, e é aproximada por um único passo de Euler de duração Δ: 

                  $$\;G' = G + \Delta\,(r - a\,I)\quad$$   e $$\quad I' = I + \Delta\,(u - b\,I)$$  

O autómato tem quatro modos:

- BASAL: infusão basal; passa a SUSP se $$\,G_p < L_s$$ , ou a BOLUS se $$\;G > 180\;$$;
- BOLUS: infusão reforçada; passa a SUSP se  $$\;G_p < L_s\;$$ ou a BASAL ao fim de $$\;T_B\;$$ minutos ou se $$\;G \leq 140\;$$;
- SUSP: infusão suspensa; volta a BASAL se $$\;G > 100\;$$ e já passaram $$\;T_S\;$$ minutos;
- ALARME: glicose fora do intervalo $$\;[50, 300]\;$$ ; é um modo absorvente.

Pretende-se:

1. Desenhar o autómato híbrido: modos, invariantes, fluxos, guardas e resets.
2. Codificá-lo como FOTS em pySMT, com transições não temporizadas (mudança de modo) e temporizadas (um passo de Euler), garantindo a urgência das transições discretas.
3. Mostrar por BMC que, até 20 transições, nunca há hipoglicemia ($$\;G\geq 70\;$$) e o modo ALARME é inalcançável.
4. Mostrar que a k-indução falha para $$\;G \geq 70\;$$ e encontrar um invariante indutivo mais forte que prove as duas propriedades para qualquer número de passos.
5. Determinar, após uma refeição, durante quanto tempo no pior caso se mantém $$\;G > 180\;$$.
6. Repetir a verificação com $$\;L_s = 72\;$$, interpretar o contraexemplo e deduzir uma condição de segurança sobre os parâmetros.