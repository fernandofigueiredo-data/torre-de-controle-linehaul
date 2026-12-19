"""Relatório semanal e teste de limites, com tabelas pequenas e sem banco."""
import pandas as pd

from linehaul import config, limites
from linehaul import relatorio_semanal as rs

FIM = pd.Timestamp("2025-09-28")


def _viagens(rota, n, atrasos, causa, dia="2025-09-25", transportadora="A", saiu=True):
    return pd.DataFrame({"data_operacao": dia, "rota": rota, "transportadora": transportadora,
                         "no_prazo": [False] * atrasos + [True] * (n - atrasos), "saiu_no_horario": saiu,
                         "causa_provavel": [causa] * atrasos + ["no_prazo"] * (n - atrasos), "horas_paradas": 0.1})


def test_rota_abaixo_da_meta_ganha_plano_da_sua_causa():
    texto = rs.montar(pd.concat([_viagens("Uberaba", 40, 8, "retencao_fiscal"),
                                 _viagens("Batatais", 40, 1, "fila_descarga")]), FIM)
    linha = next(x for x in texto.splitlines() if x.startswith("| Uberaba"))
    assert "crítica" in linha and "retenção fiscal (100% dos atrasos)" in linha and "conferir os documentos" in linha
    assert "| Batatais" not in texto


def test_poucos_atrasos_nao_viram_plano():
    texto = rs.montar(_viagens("Mococa", 20, 3, "fila_descarga"), FIM)
    linha = next(x for x in texto.splitlines() if x.startswith("| Mococa"))
    assert "acompanhar" in linha and "espaçar" not in linha


def test_causa_dividida_mostra_as_duas():
    causa, acao, quem = rs._plano({"transito_ou_tt": 0.4, "desvio_rotograma": 0.3}, 10)
    assert causa == "trânsito ou prazo curto (40% dos atrasos); desvio de rota (30% dos atrasos)"
    assert quem == "planejamento; transportadora"


def test_saida_so_pede_plano_com_diferenca_clara():
    assert [rs._saida(p) for p in (0.75, 0.869, 0.88)] == [
        "pedir plano de saída", "pouco abaixo do alvo, acompanhar", "no alvo de 87%"]


def test_compara_com_a_semana_anterior():
    v = pd.concat([_viagens("X", 100, 5, "fila_descarga"), _viagens("X", 100, 8, "fila_descarga", dia="2025-09-20")])
    assert "**95,0% das viagens no prazo**, 3,0 pontos acima da semana anterior" in rs.montar(v, FIM)


def test_toda_causa_do_dbt_tem_plano():
    sql = (config.RAIZ / "projetos/sql/dbt/models/marts/fct_viagem.sql").read_text()
    assert all(f"'{c}'" in sql for c in rs.PLANO)


def test_custo_usa_a_mesma_premissa_da_consulta():
    sql = (config.RAIZ / "projetos/sql/analises/05_custo_horas_paradas.sql").read_text()
    for valor, nome in ((rs.CAPACIDADE_T, "capacidade_t"), (rs.REAIS_TONELADA_HORA, "reais_tonelada_hora"),
                        (rs.MANOBRA_MIN, "manobra_min")):
        assert any(str(valor) in x and f"as {nome}" in x for x in sql.splitlines()), nome


def test_limites_conta_certas_e_inventadas():
    reais = pd.DataFrame({"viagem_id": [1, 2, 3], "tipo": ["parada_fora_rota", "quebra_veiculo", "quebra_veiculo"],
                          "duracao_min": [20, 30, 5]})
    achadas = pd.DataFrame({"viagem_id": [1, 2, 3, 9],
                            "tipo_parada": ["fora_rota", "fora_rota", "nao_prevista", "nao_prevista"]})
    assert limites.conferir_paradas(reais, achadas) == {"paradas_reais": 2, "paradas_achadas": 1,
                                                        "curtas_demais": 1, "paradas_inventadas": 1}
