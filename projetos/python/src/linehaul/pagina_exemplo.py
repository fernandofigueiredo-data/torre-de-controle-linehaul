"""Gera o exemplo da página Prazo Certo: as viagens simuladas dos 90 dias que o README usa.

    uv run python -m linehaul.pagina_exemplo

Monta um PostgreSQL temporário nesta máquina e nunca usa a DB_URL do .env. O teste test_pagina.py confere se a
página, com este exemplo, responde o mesmo que o dbt gravou em saidas/prazo_certo/respostas.csv.
"""
import psycopg

from linehaul import config, limites

DESTINO = config.RAIZ / "projetos" / "pagina" / "exemplo.js"

VIAGENS = """
select r.hub_nome as rota, f.saida_planejada, f.saida_real, f.chegada_planejada,
       f.chegada_hub_gps as chegada_no_hub, f.inicio_descarga,
       f.parada_fiscal_min + f.parada_incidente_min + f.parada_fora_rota_min + f.parada_nao_prevista_min
           as parada_na_estrada_min
  from mart.fct_viagem f join mart.dim_rota r using (rota_id)
"""
JANELA = " where f.data_operacao > (select max(data_operacao) - 90 from mart.fct_viagem)"
ORDEM = " order by f.saida_planejada, f.viagem_id"


def em_csv(viagens) -> str:
    return viagens.to_csv(index=False, date_format="%Y-%m-%d %H:%M:%S", lineterminator="\n")


def main():
    with limites.banco_temporario() as (url, _), psycopg.connect(url) as con:
        csv = em_csv(limites._ler(con, VIAGENS + JANELA + ORDEM))
    DESTINO.write_text("// Gerado por linehaul.pagina_exemplo: viagens simuladas, sem dado real de empresa.\n"
                       f"window.EXEMPLO_CSV = `{csv}`;\n", encoding="utf-8")
    print(f"{DESTINO.relative_to(config.RAIZ)}: {csv.count(chr(10)) - 1} viagens, {len(csv) // 1024} KB")


if __name__ == "__main__":
    main()
