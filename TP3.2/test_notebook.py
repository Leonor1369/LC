"""Testes essenciais do modelo CFA, das provas e das CHCs do notebook."""

import importlib.util
import os
import sys
from pathlib import Path

import pytest
import z3

_NOTEBOOK = Path(
    os.environ.get(
        "TP32_NOTEBOOK",
        Path(__file__).resolve().with_name("notebook.py"),
    )
)
_spec = importlib.util.spec_from_file_location("tp32_notebook", _NOTEBOOK)
if _spec is None or _spec.loader is None:
    raise ImportError(f"Não foi possível carregar o notebook: {_NOTEBOOK}")
nb = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = nb
_spec.loader.exec_module(nb)

CFA = nb.CFA
mk_ts, vc_gen, spacer = nb.mk_ts, nb.vc_gen, nb.spacer
inverso, vc_termina = nb.inverso, nb.vc_termina
da_erro, prova_seguro, prova_formula_w_par = (
    nb.da_erro,
    nb.prova_seguro,
    nb.prova_formula_w_par,
)


def b_max(w):
    """Maior limite seguro para uma largura par."""
    return (2 ** (w // 2) - 1) ** 2


@pytest.mark.parametrize("w", [2, 4, 6])
def test_fronteira_segura_e_primeira_entrada_com_overflow(w):
    limite = b_max(w)
    assert CFA(w, limite).seguro()
    cfa_inseguro = CFA(w, limite + 1)
    assert not cfa_inseguro.seguro()
    assert cfa_inseguro.contra_exemplo(cfa_inseguro.k_cobre_tudo()) == limite


@pytest.mark.parametrize("w", [2, 4, 6])
def test_simulacao_confirma_a_fronteira(w):
    limite = b_max(w)
    assert all(not da_erro(w, n) for n in range(limite))
    assert da_erro(w, limite)


@pytest.mark.parametrize("w", [2, 4])
def test_invariante_prova_segurança_e_assert(w):
    assert prova_seguro(w, b_max(w)) == (True, True, True, True)


def test_formula_simbolica_prova_todas_as_larguras_pares():
    assert prova_formula_w_par() == (True, True, True, True, True, True)


@pytest.mark.parametrize(("w", "B", "esperado"), [(4, 9, z3.unsat), (4, 10, z3.sat)])
def test_wp_da_assert_em_init(w, B, esperado):
    cfa = CFA(w, B)
    sol = z3.Solver()
    n = z3.Int("n")
    sol.add(n >= 0, n < B, z3.Not(cfa.wp_assert("init", cfa.k_cobre_tudo())))
    assert sol.check() == esperado


@pytest.mark.parametrize("tipo", ["int", "bv"])
def test_chc_direto_e_inverso(tipo):
    sistema = mk_ts(4, b_max(4), tipo)
    _, clausulas = vc_gen(sistema)
    ao_contrario = inverso(sistema)

    assert len(clausulas) == 3
    assert ao_contrario.Init.eq(sistema.Bad)
    assert ao_contrario.Bad.eq(sistema.Init)


@pytest.mark.parametrize(
    ("resultado", "esperado"),
    [(z3.sat, "safe"), (z3.unsat, "unsafe"), (z3.unknown, "unknown")],
)
def test_spacer_classifica_resultados(monkeypatch, resultado, esperado):
    class SolverFalso:
        def set(self, *_):
            pass

        def add(self, *_):
            pass

        def check(self):
            return resultado

        def model(self):
            return "modelo de teste"

    monkeypatch.setattr(z3, "SolverFor", lambda *_: SolverFalso())
    assert spacer([], timeout=100) == esperado
    estado, modelo = nb.spacer_com_modelo([], timeout=100)
    assert estado == esperado
    assert modelo == ("modelo de teste" if resultado == z3.sat else None)


@pytest.mark.parametrize("tipo", ["int", "bv"])
def test_chc_de_terminacao_inclui_as_duas_condicoes_do_ranking(tipo):
    clausulas = vc_termina(mk_ts(4, b_max(4), tipo))
    assert len(clausulas) == 4
    assert all(z3.is_quantifier(clausula) for clausula in clausulas)
