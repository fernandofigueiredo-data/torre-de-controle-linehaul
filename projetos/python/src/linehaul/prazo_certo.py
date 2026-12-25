"""O Prazo Certo acerta? Confere as respostas com o gabarito em meses que a regra não viu.

    uv run python -m linehaul.prazo_certo

A regra foi definida olhando só janeiro a junho; a conferência usa julho a setembro. Monta um PostgreSQL
temporário nesta máquina e nunca usa a DB_URL do .env.

Saídas em saidas/prazo_certo/: respostas.csv (o que cada rota tem hoje) e conferencia.csv (o teste)
"""
import pandas as pd
import psycopg

from linehaul import config, limites

INICIO_PROVA = "2025-07-01"

# causa do gabarito -> etapa. Trânsito e chuva entram no prazo: é ele que precisa caber o dia comum.
ETAPA = {"tt_mal_calibrado": "prazo", "transito_chuva": "prazo", "saida_atrasada": "saida", "fila_descarga": "doca",
         "desvio_rotograma": "estrada", "incidente_via": "estrada", "retencao_fiscal": "estrada",
         "quebra_veiculo": "estrada"}


def conferir(v: pd.DataFrame, prazos: pd.Series) -> pd.DataFrame:
    """Por rota: a etapa mais comum na análise e no gabarito, e quantas viagens novas couberam no prazo calculado."""
    linhas = []
    for rota, g in v.groupby("rota"):
        atrasos = g[~g["no_prazo"]]
        verdade = atrasos["causa_principal"].map(ETAPA)
        linhas.append({
            "rota": rota, "viagens": len(g), "atrasos": len(atrasos),
            "etapa_analise": atrasos["etapa_do_atraso"].mode().iat[0], "etapa_gabarito": verdade.mode().iat[0],
            "atrasos_na_etapa_certa": int((atrasos["etapa_do_atraso"] == verdade).sum()),
            "prazo_calculado_min": int(prazos[rota]),
            "cobertura_pct": round(100 * float((g["total_min"].astype(float) <= float(prazos[rota])).mean()), 1)})
    return pd.DataFrame(linhas)


def main():
    destino = config.RAIZ / "saidas" / "prazo_certo"
    destino.mkdir(parents=True, exist_ok=True)
    with limites.banco_temporario() as (url, _), psycopg.connect(url) as con:
        respostas = limites._ler(con, (config.RAIZ / "projetos/sql/analises/06_prazo_certo.sql").read_text())
        v = limites._ler(con, f"""select r.hub_nome as rota, e.no_prazo, e.etapa_do_atraso, e.total_min, g.causa_principal
                                    from mart.fct_viagem_etapa e join mart.dim_rota r using (rota_id)
                                    join gabarito.viagem g using (viagem_id)
                                   where e.data_operacao >= '{INICIO_PROVA}'""")
        prazos = limites._ler(con, f"""select r.hub_nome as rota, p.prazo_operacao_atual_min as prazo
                                         from mart.mart_prazo_certo p join mart.dim_rota r using (rota_id)
                                        where p.referencia = '{INICIO_PROVA}'""").set_index("rota")["prazo"]
    prova = conferir(v, prazos)
    respostas.to_csv(destino / "respostas.csv", index=False)
    prova.to_csv(destino / "conferencia.csv", index=False)
    print(respostas.to_string(index=False), prova.to_string(index=False), sep="\n\n")
    print(f"\nEtapa principal certa: {(prova['etapa_analise'] == prova['etapa_gabarito']).sum()} de {len(prova)} rotas")
    print(f"Atrasos na etapa certa: {prova['atrasos_na_etapa_certa'].sum()} de {prova['atrasos'].sum()}")
    print(f"Prazo cobriu de 85% a 95%: {prova['cobertura_pct'].between(85, 95).sum()} de {len(prova)} rotas")


if __name__ == "__main__":
    main()
