"""O antes e depois só vale se, sem ação nenhuma, a simulação refeita for igual à original."""
import pandas as pd
import pytest

from linehaul import cenarios
from linehaul.simulacao import CAUSAS


@pytest.fixture(scope="module")
def malha():
    return cenarios.Malha()


def _por_viagem(v):
    return v.set_index("viagem_id").sort_index()


def test_sem_acao_nada_muda(malha):
    a, d = _por_viagem(malha.antes), _por_viagem(malha.depois())
    for col in ("saida_real", "inicio_descarga", "fim_descarga", "no_prazo"):
        assert (a[col] == d[col]).all(), col
    assert (a[CAUSAS] - d[CAUSAS]).abs().to_numpy().max() < 1e-6


@pytest.mark.parametrize("acao, coluna, valor", [
    ("saida", "transportadora_id", "LH-B"),
    ("descarga", "hub_id", "LM-RPS"),
    ("documentos", "hub_id", "LM-UBA"),
    ("desvio", "transportadora_id", "LH-C"),
])
def test_acao_so_mexe_no_seu_alvo(malha, acao, coluna, valor):
    """Fora do alvo, trajeto e paradas ficam iguais. A fila pode mudar para quem divide a doca."""
    a, d = _por_viagem(malha.antes), _por_viagem(malha.depois({acao}))
    fora = a[coluna] != valor
    assert (a.loc[fora, "t_portaria"] - d.loc[fora, "t_portaria"]).abs().max() < 1e-6
    assert (a.loc[~fora, "inicio_descarga"] != d.loc[~fora, "inicio_descarga"]).any()


def test_atraso_fecha_com_a_soma_das_causas(malha):
    v = malha.depois(set(cenarios.ACOES))
    soma = v[CAUSAS].sum(axis=1) + v["manobra_min"] - v["folga_min"]
    assert (soma - v["atraso_min"]).abs().max() <= 1.5


def test_tt_maior_so_muda_franca_e_araraquara(malha):
    v = malha.antes
    mudou = cenarios.no_prazo(v) != cenarios.no_prazo(v, tt_novo=True)
    assert set(v.loc[mudou, "hub_id"]) == {"LM-FRA", "LM-ARQ"}
    assert pd.Series(cenarios.TT_EXTRA).eq(10).all()
