"""Configuração comum dos testes: corre o notebook uma vez e partilha as definições."""
import importlib.util
import os
import pathlib

import pytest

PASTA_TP = pathlib.Path(__file__).resolve().parent.parent   # pasta TP3.1
NOTEBOOK = PASTA_TP / "testemunho.py"


@pytest.fixture(scope="session")
def nb():
    """Executa o notebook uma só vez e devolve as suas definições (Anel, bmc, k_inducao, ...)."""
    pasta_antiga = os.getcwd()
    os.chdir(PASTA_TP)                     # o notebook procura o pdr_lia.py na pasta atual
    try:
        spec = importlib.util.spec_from_file_location("testemunho", NOTEBOOK)
        modulo = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(modulo)
        _, defs = modulo.app.run()
    finally:
        os.chdir(pasta_antiga)
    return defs
