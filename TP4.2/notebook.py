import marimo

__generated_with = "0.26.0"
app = marimo.App(width="medium")


with app.setup:
    import marimo as mo
    import z3

    ENVIA, ENTREGA, TEMPO = 0, 1, 2
    SINCRONIZADO, DESSINC = 1, 0

    def real(value):
        return z3.RealVal(str(value))

    def declare(i: int) -> dict:
        """Variáveis do estado no passo i."""
        names = {
            "master": z3.Real(f"master_{i}"),
            "clock1": z3.Real(f"clock1_{i}"),
            "clock2": z3.Real(f"clock2_{i}"),
            "phase": z3.Real(f"phase_{i}"),
            "since_sync": z3.Real(f"since_sync_{i}"),
            "drift1": z3.Real(f"drift1_{i}"),
            "drift2": z3.Real(f"drift2_{i}"),
            "age": z3.Real(f"age_{i}"),
            "message": z3.Real(f"message_{i}"),
            "pending": z3.Int(f"pending_{i}"),
            "miss1": z3.Int(f"miss1_{i}"),
            "miss2": z3.Int(f"miss2_{i}"),
            "sync1": z3.Int(f"sync1_{i}"),
            "sync2": z3.Int(f"sync2_{i}"),
            "label": z3.Int(f"label_{i}"),
            "tau": z3.Real(f"tau_{i}"),
        }
        return names

    def init(s: dict, P=10) -> z3.BoolRef:
        """Estado inicial: relógios alinhados e canal sem mensagem pendente."""
        return z3.And(
            s["master"] == 0,
            s["clock1"] == 0,
            s["clock2"] == 0,
            s["phase"] == 0,
            s["since_sync"] == 0,
            s["drift1"] == 0,
            s["drift2"] == 0,
            s["age"] == 0,
            s["message"] == 0,
            s["pending"] == 0,
            s["miss1"] == 0,
            s["miss2"] == 0,
            s["sync1"] == SINCRONIZADO,
            s["sync2"] == SINCRONIZADO,
            s["label"] == TEMPO,
            s["tau"] == 0,
        )

    def _common_parameters(s, p, rho, d_min, d_max, P):
        tau = p["tau"]
        return z3.And(
            tau >= 0,
            tau <= P - s["phase"],
            z3.Implies(s["pending"] == 1, tau <= d_max - s["age"]),
            p["master"] == s["master"] + tau,
            p["clock1"] >= s["clock1"] + (1 - rho) * tau,
            p["clock1"] <= s["clock1"] + (1 + rho) * tau,
            p["clock2"] >= s["clock2"] + (1 - rho) * tau,
            p["clock2"] <= s["clock2"] + (1 + rho) * tau,
            p["phase"] == s["phase"] + tau,
            p["since_sync"] == s["since_sync"] + tau,
            p["drift1"] == s["drift1"] + tau,
            p["drift2"] == s["drift2"] + tau,
            p["age"] == z3.If(s["pending"] == 1, s["age"] + tau, 0),
            p["pending"] == s["pending"],
            p["message"] == s["message"],
            p["miss1"] == s["miss1"],
            p["miss2"] == s["miss2"],
            p["sync1"] == s["sync1"],
            p["sync2"] == s["sync2"],
        )

    def local_mestre(s, p, P=10, rho=0.01, d_min=1, d_max=2):
        """Relação do Mestre no rótulo envia."""
        return z3.And(
            p["master"] == s["master"],
            p["phase"] == 0,
            p["since_sync"] == s["since_sync"],
            p["drift1"] == z3.If(p["clock1"] == s["message"], 0, s["drift1"]),
            p["drift2"] == z3.If(p["clock2"] == s["message"], 0, s["drift2"]),
            p["message"] == s["master"],
            p["pending"] == 1,
            p["age"] == 0,
            p["since_sync"] == z3.If(
                z3.And(
                    p["clock1"] == s["message"],
                    p["clock2"] == s["message"],
                ),
                0,
                s["since_sync"],
            ),
            p["drift1"] == z3.If(p["clock1"] == s["message"], 0, s["drift1"]),
            p["drift2"] == z3.If(p["clock2"] == s["message"], 0, s["drift2"]),
            p["tau"] == 0,
            p["clock1"] == s["clock1"],
            p["clock2"] == s["clock2"],
            p["miss1"] == s["miss1"],
            p["miss2"] == s["miss2"],
            p["sync1"] == s["sync1"],
            p["sync2"] == s["sync2"],
        )

    def local_canal(s, p, P=10, rho=0.01, d_min=1, d_max=2):
        """Canal: a mensagem fica pendente e pode ser entregue após o atraso."""
        return z3.And(
            p["pending"] == s["pending"],
            p["message"] == s["message"],
            p["age"] == s["age"],
        )

    def local_sensor(s, p, sensor, P=10, rho=0.01, d_min=1, d_max=2, receive=None):
        """Atualiza um sensor; receive=None representa perda não determinista."""
        clock, miss, sync = f"clock{sensor}", f"miss{sensor}", f"sync{sensor}"
        if receive is None:
            receive = z3.Int(f"receive_{sensor}_{p['label']}")
        return z3.And(
            z3.Or(receive == 0, receive == 1),
            z3.If(receive == 1,
                  z3.And(
                      p[clock] == s["message"],
                      p[miss] == 0,
                      p[sync] == SINCRONIZADO),
                  z3.And(
                      p[clock] == s[clock],
                      p[miss] == z3.If(s[miss] < 3, s[miss] + 1, 3),
                      p[sync] == z3.If(s[miss] + 1 >= 3, DESSINC, s[sync]))),
        )

    def trans(s, p, P=10, rho=0.01, d_min=1, d_max=2):
        """Composição paralela sincronizada pelo rótulo do passo."""
        envia = z3.And(
            s["label"] == ENVIA,
            local_mestre(s, p, P, rho, d_min, d_max),
            local_canal(s, p, P, rho, d_min, d_max),
            p["label"] == TEMPO,
        )
        entrega = z3.And(
            s["label"] == ENTREGA,
            s["pending"] == 1,
            s["age"] >= d_min,
            s["age"] <= d_max,
            local_sensor(s, p, 1, P, rho, d_min, d_max),
            local_sensor(s, p, 2, P, rho, d_min, d_max),
            p["pending"] == 0,
            p["age"] == 0,
            p["label"] == TEMPO,
            p["master"] == s["master"],
            p["phase"] == s["phase"],
            p["since_sync"] == s["since_sync"],
            p["message"] == s["message"],
            p["tau"] == 0,
        )
        tempo = z3.And(
            s["label"] == TEMPO,
            _common_parameters(s, p, rho, d_min, d_max, P),
            p["label"] == z3.If(p["phase"] >= P, ENVIA, TEMPO),
        )
        return z3.Or(envia, entrega, tempo)

    def clock_deviation(s):
        return z3.Abs(s["clock1"] - s["clock2"])

    def synchronized_property(delta):
        return lambda s: z3.Implies(
            z3.And(s["sync1"] == SINCRONIZADO, s["sync2"] == SINCRONIZADO),
            clock_deviation(s) <= real(delta),
        )

    def bmc_always(property_fn, K, P=10, rho=0.01, d_min=1, d_max=2):
        """Procura um estado inseguro em traços de comprimento até K."""
        for bound in range(K + 1):
            states = [declare(i) for i in range(bound + 1)]
            formula = [init(states[0], P)]
            formula += [
                trans(states[i], states[i + 1], P, rho, d_min, d_max)
                for i in range(bound)
            ]
            formula.append(z3.Or(*[z3.Not(property_fn(state)) for state in states]))
            with z3.Solver() as solver:
                solver.add(z3.And(*formula))
                if solver.check() == z3.sat:
                    return {"status": "unsafe", "bound": bound, "model": solver.model()}
        return {"status": "safe", "bound": K, "model": None}

    def binary_max_deviation(upper, K, P=10, rho=0.01, d_min=1, d_max=2, iterations=12):
        """Estima por BMC o maior delta que ainda cobre todos os estados."""
        low, high = 0.0, float(upper)
        for _ in range(iterations):
            middle = (low + high) / 2
            result = bmc_always(synchronized_property(middle), K, P, rho, d_min, d_max)
            if result["status"] == "safe":
                low = middle
            else:
                high = middle
        return low, high

    def analytic_majorant(P=10, rho=0.01, d_max=2, K=3):
        """Majorante enquanto ambos permanecem sincronizados.

        Podem ocorrer K-1 perdas consecutivas antes de a sincronização ser
        abandonada; a mensagem seguinte pode ainda demorar d_max.
        """
        return 2 * rho * (K * P + d_max)

    def invariant(s, P=10, rho=0.01, d_max=2, K=3):
        return z3.And(
            s["phase"] >= 0,
            s["phase"] <= P,
            s["since_sync"] >= 0,
            s["drift1"] >= 0,
            s["drift2"] >= 0,
            s["miss1"] >= 0,
            s["miss1"] <= K,
            s["miss2"] >= 0,
            s["miss2"] <= K,
            z3.Or(s["sync1"] == SINCRONIZADO, s["sync1"] == DESSINC),
            z3.Or(s["sync2"] == SINCRONIZADO, s["sync2"] == DESSINC),
            s["age"] >= 0,
            s["age"] <= d_max,
            clock_deviation(s) <= rho * (s["drift1"] + s["drift2"]),
        )

    def check_invariant(P=10, rho=0.01, d_max=2, K=3):
        s, p = declare(0), declare(1)
        with z3.Solver() as solver:
            solver.add(init(s, P), z3.Not(invariant(s, P, rho, d_max, K)))
            base = solver.check() == z3.unsat
        with z3.Solver() as solver:
            solver.add(invariant(s, P, rho, d_max, K), trans(s, p, P, rho, 1, d_max))
            solver.add(z3.Not(invariant(p, P, rho, d_max, K)))
            step = solver.check() == z3.unsat
        return {"base": base, "step": step, "proved": base and step}

    def recovery_bound(P=10, d_max=2):
        """Limite pedido para a recuperação após o canal ficar fiável."""
        return P + d_max

    def recovery_does_not_fit_in_P(d_max=2):
        """O limite P não basta quando existe atraso positivo."""
        return d_max > 0

    def p12_counterexample(K=24, rho=0.05, d_min=1, d_max=2):
        """Procura o contraexemplo da especificação com P=12 e delta=1."""
        return bmc_always(
            synchronized_property(1), K, P=12, rho=rho,
            d_min=d_min, d_max=d_max,
        )


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    # TP4.2 — Sincronização de relógios

    O modelo usa três rótulos: `envia`, `entrega` e `tempo(tau)`.
    O canal mantém uma mensagem pendente, com idade entre `d_min` e `d_max`;
    cada sensor escolhe independentemente receber ou perder a mensagem.
    """)


@app.cell
def _():
    bmc_05 = bmc_always(synchronized_property(0.5), 12)
    bmc_1 = bmc_always(synchronized_property(1), 12)
    binary = binary_max_deviation(2, 12)
    majorant = analytic_majorant()
    invariant_result = check_invariant()
    recovery = recovery_bound()
    p12 = p12_counterexample()
    mo.md(f"""
    **BMC δ=0,5:** `{bmc_05["status"]}`  
    **BMC δ=1:** `{bmc_1["status"]}`  
    **Pesquisa binária:** `[{binary[0]:.4f}, {binary[1]:.4f}]`  
    **Majorante analítico:** `{majorant}`  
    **Invariante (base/passo):** `{invariant_result}`  
    **Recuperação:** no máximo `{recovery}` unidades de tempo; `P` chega? `{not recovery_does_not_fit_in_P()}`  
    **P=12, δ=1:** `{p12["status"]}` no passo `{p12["bound"]}`
    """)


if __name__ == "__main__":
    app.run()
