"""Testes: exclusão mútua num anel com testemunho.

"""
import pytest
import z3


# funções auxiliares
def satisfazivel(*formulas):
    s = z3.Solver()
    s.add(*formulas)
    return s.check() == z3.sat


def tudo_verdadeiro(verificacao):
    """verifica_invariante devolve um dicionário com 3 condições; todas têm de ser True."""
    return all(verificacao.values())


# alínea 1: o modelo
@pytest.mark.parametrize("N", [2, 3, 4])
def test_estado_inicial_nao_e_erro(nb, N):
    S = nb["Anel"](N)
    s = S.estado("t")
    assert satisfazivel(S.init(s))                       # existe estado inicial
    assert not satisfazivel(S.init(s), S.erro(s))        # e não é de erro


@pytest.mark.parametrize("N", [2, 3])
def test_estado_inicial_unico(nb, N):
    """Só há um estado inicial: todos inativos e só o processo 0 com testemunho."""
    S = nb["Anel"](N)
    s = S.estado("t")
    sol = z3.Solver()
    sol.add(S.init(s))
    assert sol.check() == z3.sat
    m = sol.model()
    sol.add(z3.Or([v != m.eval(v, model_completion=True) for v in S.vars(s)]))
    assert sol.check() == z3.unsat


@pytest.mark.parametrize("N", [2, 3, 4])
def test_sucessores_do_inicial(nb, N):
    """A partir do estado inicial só são possíveis pedir_i (para cada i) e passar_0."""
    S = nb["Anel"](N)
    s, p = S.estado("a"), S.estado("b")
    possiveis = [nome for nome, f in S.regras(s, p) if satisfazivel(S.init(s), f)]
    esperado = ["pedir%d" % i for i in range(N)] + ["passar0"]
    assert sorted(possiveis) == sorted(esperado)


@pytest.mark.parametrize("N", [2, 3])
def test_cada_regra_move_um_so_processo(nb, N):
    """Em cada regra, as variáveis dos outros processos não mudam
    (exceto o testemunho do vizinho em 'sair' e 'passar')."""
    S = nb["Anel"](N)
    s, p = S.estado("a"), S.estado("b")
    for nome, f in S.regras(s, p):
        i = int(nome[-1])
        vizinho = "t%d" % ((i + 1) % N)
        for n in S.nomes:
            if n.endswith(str(i)) or (n == vizinho and nome.startswith(("sair", "passar"))):
                continue
            # é impossível a regra mudar a variável n
            assert not satisfazivel(f, s[n] != p[n]), (nome, n)


def test_regra_entrar_exige_testemunho(nb):
    S = nb["Anel"](3)
    s, p = S.estado("a"), S.estado("b")
    entrar1 = dict(S.regras(s, p))["entrar1"]
    assert not satisfazivel(entrar1, z3.Not(s["t1"]))


def test_regra_sair_passa_testemunho(nb):
    S = nb["Anel"](3)
    s, p = S.estado("a"), S.estado("b")
    sair2 = dict(S.regras(s, p))["sair2"]                  # o vizinho de 2 é 0
    assert not satisfazivel(sair2, z3.Or(p["t2"], z3.Not(p["t0"]), p["c2"]))


@pytest.mark.parametrize("N", [2, 3, 4, 5])
def test_invariante_manual(nb, N):
    S = nb["Anel"](N)
    assert tudo_verdadeiro(nb["verifica_invariante"](S, S.invariante_manual))


@pytest.mark.parametrize("N", [2, 3])
def test_bmc_nao_encontra_erro(nb, N):
    assert nb["bmc"](nb["Anel"](N), 10) is None


# alínea 2: k-indução
def test_k_inducao_falha_com_k_pequeno(nb):
    S = nb["Anel"](2)
    for k in range(1, 5):
        resultado, _ = nb["k_inducao"](S, k)
        assert resultado == "passo falha", k


def test_k_inducao_n2_prova_com_k5(nb):
    resultado, _ = nb["k_inducao"](nb["Anel"](2), 5)
    assert resultado == "provado"


@pytest.mark.parametrize("k", [1, 5, 10])
def test_k_inducao_n3_continua_a_falhar(nb, k):
    resultado, _ = nb["k_inducao"](nb["Anel"](3), k)
    assert resultado == "passo falha"


@pytest.mark.parametrize("N", [2, 3])
def test_contra_exemplo_nao_e_acessivel(nb, N):
    """O primeiro estado do contra-exemplo ao passo viola o invariante, logo não é acessível."""
    S = nb["Anel"](N)
    resultado, cex = nb["k_inducao"](S, 1)
    assert resultado == "passo falha"
    m, X = cex["modelo"], cex["estados"]
    assert z3.is_false(m.eval(S.invariante_manual(X[0]), model_completion=True))
    assert z3.is_true(m.eval(S.erro(X[1]), model_completion=True))       # e o seguinte é erro


@pytest.mark.parametrize("N", [2, 3, 4])
def test_k_inducao_com_reforco_prova_com_k1(nb, N):
    S = nb["Anel"](N)
    resultado, _ = nb["k_inducao"](S, 1, reforco=S.invariante_manual)
    assert resultado == "provado"


# alínea 3: interpolantes
def test_interpolante_chc_propriedades(nb):
    """A ≡ x ∧ (x = y),  B ≡ ¬y ∧ z.  Variável comum: y. O interpolante C tem de verificar
    A -> C,  C ∧ B insatisfazível,  e só usar y."""
    x, y, z = z3.Bools("x y z")
    A = z3.And(x, x == y)
    B = z3.And(z3.Not(y), z)
    C, falha = nb["interpolante_chc"](A, B, [y])
    assert falha is None
    assert not satisfazivel(A, z3.Not(C))
    assert not satisfazivel(C, B)
    nomes = {str(v) for v in z3.z3util.get_vars(C)}
    assert nomes <= {"y"}


def test_interpolante_chc_detecta_sat(nb):
    x, y = z3.Bools("x y")
    C, falha = nb["interpolante_chc"](z3.And(x, y), y, [y])
    assert C is None and falha == "sat"


@pytest.mark.parametrize("N", [2, 3])
def test_interpolantes_invariantes_seguro(nb, N):
    S = nb["Anel"](N)
    r = nb["interpolantes_invariantes"](S)
    assert r["resultado"] == "seguro"
    assert tudo_verdadeiro(nb["verifica_invariante"](S, r["invariante"]))


def test_invariante_dos_interpolantes_e_o_conjunto_acessivel(nb):
    """Com N = 2, o invariante S tem exatamente os 3N·2^(N-1) = 12 estados acessíveis."""
    S = nb["Anel"](2)
    r = nb["interpolantes_invariantes"](S)
    var = S.estado("y%d" % r["m"])
    assert nb["conta_estados"](S, r["inv_formula"], var) == 12


@pytest.mark.parametrize("N", [2, 3, 4])
def test_spacer_seguro(nb, N):
    S = nb["Anel"](N)
    r = nb["spacer"](S)
    assert r["resultado"] == "seguro"
    assert tudo_verdadeiro(nb["verifica_invariante"](S, r["invariante"]))


@pytest.mark.lento
def test_pdr_seguro_n2(nb):
    S = nb["Anel"](2)
    r = nb["corre_pdr"](S, nb["PDR_NS"])
    assert r["resultado"] == "seguro"
    assert r["e_modelo (pdr_lia)"]                                      
    assert tudo_verdadeiro(nb["verifica_invariante"](S, r["invariante"]))  


# alínea 4: variante insegura
def test_variante_bmc_traco_de_5_passos(nb):
    S = nb["Anel"](2, recuperacao=True)
    traco = nb["bmc"](S, 10)
    assert traco is not None
    assert len(traco) - 1 == 5                                   # 5 transições
    assert any(p["regra"].startswith("regenerar") for p in traco)
    assert traco[-1]["estado"].count("C") == 2                   # dois na secção crítica


def test_variante_sem_traco_mais_curto(nb):
    """O BMC até 4 transições não encontra erro: 5 é mesmo o mínimo."""
    assert nb["bmc"](nb["Anel"](2, recuperacao=True), 4) is None


@pytest.mark.parametrize("N", [2, 3])
def test_variante_interpolantes_inseguro(nb, N):
    r = nb["interpolantes_invariantes"](nb["Anel"](N, recuperacao=True))
    assert r["resultado"] == "inseguro"
    assert r["n"] + r["m"] == 5


def test_variante_spacer_inseguro(nb):
    assert nb["spacer"](nb["Anel"](2, recuperacao=True))["resultado"] == "inseguro"


def test_variante_invariante_manual_deixa_de_valer(nb):
    S = nb["Anel"](2, recuperacao=True)
    assert not nb["verifica_invariante"](S, S.invariante_manual)["Inv ∧ T → Inv'"]


@pytest.mark.lento
def test_variante_pdr_inseguro(nb):
    r = nb["corre_pdr"](nb["Anel"](2, recuperacao=True), nb["PDR_NS"])
    assert r["resultado"] == "inseguro"
    assert r["caminho"][0] == "system" and r["caminho"][-1] == "error"
    