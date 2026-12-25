"""Conferência do Prazo Certo, com tabelas pequenas e sem banco."""
import pandas as pd

from linehaul import prazo_certo
from linehaul.simulacao import CAUSAS


def test_toda_causa_injetada_tem_etapa():
    assert set(prazo_certo.ETAPA) == set(CAUSAS)


def test_conferencia_compara_etapa_e_cobertura():
    v = pd.DataFrame({
        "rota": "X", "no_prazo": [False, False, False, True],
        "etapa_do_atraso": ["doca", "doca", "prazo", "no_prazo"], "total_min": [80, 75, 70, 50],
        "causa_principal": ["fila_descarga", "quebra_veiculo", "fila_descarga", "no_prazo"]})
    r = prazo_certo.conferir(v, pd.Series({"X": 75})).iloc[0]
    assert (r["etapa_analise"], r["etapa_gabarito"], r["atrasos_na_etapa_certa"]) == ("doca", "doca", 1)
    assert r["cobertura_pct"] == 75.0  # três das quatro viagens cabem em 75 minutos
