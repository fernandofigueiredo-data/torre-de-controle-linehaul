"""Verificações de coerência dos dados simulados (rodar depois de `python -m linehaul.simulacao`)."""
import json

import numpy as np
import pandas as pd
import pytest

from linehaul import config, geo
from linehaul.simulacao import CAUSAS

S = config.SIMULADO


@pytest.fixture(scope="module")
def v():
    return pd.read_parquet(S / "viagens.parquet").merge(pd.read_parquet(S / "gabarito.parquet"), on="viagem_id")


def _tempo_base():
    rotas = pd.read_parquet(config.REFERENCIA / "rotas_osrm.parquet").query("variante == 'principal'")
    return rotas.set_index("rota_id")["min_osrm"] * config.carregar()["fator_caminhao"]


@pytest.fixture(scope="module")
def tel():
    return pd.read_parquet(S / "telemetria.parquet")


def test_atraso_fecha_com_a_soma_das_causas(v):
    soma = v[CAUSAS].sum(axis=1) + v["manobra_min"] - v["folga_min"]
    assert (soma - v["atraso_min"]).abs().max() <= 1.5  # arredondamento ao minuto


def test_cronologia(v):
    assert (v["saida_real"] >= v["saida_planejada"]).all()
    assert (v["chegada_portaria"] > v["saida_real"]).all()
    assert (v["inicio_descarga"] >= v["chegada_portaria"]).all()
    assert (v["fim_descarga"] > v["inicio_descarga"]).all()


def test_doca_nunca_tem_mais_descargas_que_docas(v):
    docas = pd.read_parquet(S / "dim_hub.parquet").set_index("hub_id")["docas"]
    for hub, g in v.groupby("hub_id"):
        eventos = pd.concat([pd.Series(1, g["inicio_descarga"]), pd.Series(-1, g["fim_descarga"])]).sort_index(kind="stable")
        ocupacao = eventos.groupby(level=0).sum().cumsum()
        assert ocupacao.max() <= docas[hub], hub


def test_causa_principal_so_em_atraso(v):
    assert (v.loc[v["no_prazo"], "causa_principal"] == "no_prazo").all()
    assert set(v.loc[~v["no_prazo"], "causa_principal"]) <= set(CAUSAS)


def test_retencao_fiscal_so_em_rotas_de_mg(v):
    mg = {"LM-UBA", "LM-UDI"}
    assert (v.loc[~v["hub_id"].isin(mg), "retencao_fiscal"] == 0).all()
    assert (v.loc[v["hub_id"].isin(mg), "retencao_fiscal"] > 0).mean() == pytest.approx(0.15, abs=0.04)


def test_gross_da_malha_realista(v):
    assert 0.86 <= v["no_prazo"].mean() <= 0.94


def test_pings_dentro_da_viagem(v, tel):
    t = tel.merge(v[["viagem_id", "saida_real", "fim_descarga"]], on="viagem_id")
    folga = pd.Timedelta(minutes=1)
    assert (t["data_hora"] >= t["saida_real"] - folga).all()
    assert (t["data_hora"] <= t["fim_descarga"] + folga).all()
    assert t["velocidade_kmh"].max() < 140


def test_pings_seguem_o_rotograma(v, tel):
    rotas = pd.read_parquet(S / "dim_rota.parquet").set_index("rota_id")
    paradas = pd.read_parquet(S / "paradas_reais.parquet")
    limpas = v[(v["variante"] == "principal") & ~v["viagem_id"].isin(paradas["viagem_id"])]
    amostra = limpas.sample(200, random_state=1)
    t = tel[tel["viagem_id"].isin(amostra["viagem_id"])].merge(amostra[["viagem_id", "rota_id"]], on="viagem_id")
    for rota_id, g in t.groupby("rota_id"):
        linha = geo.Polilinha(json.loads(rotas.loc[rota_id, "geometria"]))
        dist, _ = linha.projetar(g["lat"].to_numpy(), g["lon"].to_numpy())
        assert np.quantile(dist, 0.99) < 100, rota_id


def test_placa_so_sai_de_novo_depois_de_voltar_ao_cd(v):
    volta = pd.to_timedelta(v["rota_id"].map(_tempo_base()), unit="min")
    s = v.assign(livre=v["fim_descarga"] + volta).sort_values(["saida_real", "viagem_id"])
    anterior = s.groupby("placa")["livre"].shift()
    assert not (anterior > s["saida_real"] + pd.Timedelta(minutes=1)).any()  # horários arredondados ao minuto


def test_placa_pertence_a_uma_transportadora(v):
    assert (v.groupby("placa")["transportadora_id"].nunique() == 1).all()
