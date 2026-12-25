// Prazo Certo: a mesma regra de fct_viagem_etapa.sql e mart_prazo_certo.sql, sem tela nem arquivo.
// Os tempos ficam em décimos de minuto inteiros, para arredondar igual ao banco.
(function () {
  "use strict";

  // mesmos valores de dbt_project.yml; test_pagina.py confere
  const LIMITES = {
    tolerancia_saida_min: 10, manobra_min: 10, prazo_dias: 90, prazo_min_viagens: 20, meta_gross: 0.9,
  };
  const DIA = 86400000;
  const ETAPAS = ["prazo", "saida", "estrada", "doca"]; // em empate, vale a primeira

  const decimos = (ms) => Math.sign(ms) * Math.round(Math.abs(ms) / 6000);
  const diaDe = (ms) => Math.floor(ms / DIA);

  // Divide o atraso entre as quatro etapas; as parcelas somam exatamente o atraso.
  function dividir(v) {
    const atraso = decimos(v.inicioDescarga - v.chegadaPlanejada);
    const tt = decimos(v.chegadaPlanejada - v.saidaPlanejada);
    const saida = Math.max(decimos(v.saidaReal - v.saidaPlanejada) - LIMITES.tolerancia_saida_min * 10, 0);
    const estrada = Math.round((v.paradaMin || 0) * 10);
    const doca = v.chegadaHub == null ? null
      : Math.max(decimos(v.inicioDescarga - v.chegadaHub) - LIMITES.manobra_min * 10, 0);
    const prazo = doca == null ? null : atraso - saida - estrada - doca;
    const noPrazo = v.inicioDescarga <= v.chegadaPlanejada;
    let etapa = "no_prazo";
    if (!noPrazo) {
      const partes = { prazo, saida, estrada, doca };
      etapa = prazo == null ? "sem_gps"
        : ETAPAS.reduce((maior, e) => (partes[e] > partes[maior] ? e : maior));
    }
    return { rota: v.rota, dia: diaDe(v.saidaPlanejada), atraso, tt, saida, estrada, doca, noPrazo, etapa,
      total: atraso + tt, normal: prazo == null ? null : prazo + tt };
  }

  // Prazo que cobriria a meta, para cima de 5 em 5 minutos (percentile_cont do PostgreSQL).
  function prazoQueCobre(valores) {
    const v = valores.filter((x) => x != null).sort((a, b) => a - b);
    if (!v.length) return null;
    const posicao = Math.round(LIMITES.meta_gross * 10) * (v.length - 1);
    const i = Math.floor(posicao / 10);
    const resto = posicao % 10;
    const valor = Math.floor((10 * v[i] + resto * ((v[i + 1] ?? v[i]) - v[i]) + 5) / 10);
    return Math.ceil(valor / 50) * 5;
  }

  function responderRota(rota, viagens) {
    const n = viagens.length;
    const conta = (e) => viagens.filter((v) => v.etapa === e).length;
    const porEtapa = { prazo: conta("prazo"), saida: conta("saida"), estrada: conta("estrada"), doca: conta("doca") };
    const atrasos = viagens.filter((v) => !v.noPrazo).length;
    const gross = (n - atrasos) / n;
    const [maior, segunda] = [...ETAPAS].sort((a, b) => porEtapa[b] - porEtapa[a]);
    const abaixo = gross < LIMITES.meta_gross;
    const maiorEtapa = porEtapa[maior] > 0 ? maior : null;
    const resposta = !abaixo ? "dentro_do_esperado" : maiorEtapa || "sem_gps";
    // a segunda etapa só aparece quando a primeira explica menos da metade dos atrasos
    const segundaResposta = abaixo && porEtapa[maior] < 0.5 * atrasos && porEtapa[segunda] > 0 ? segunda : null;
    const ttMin = viagens.reduce((m, v) => Math.max(m, v.tt), 0) / 10;
    const prazoAtual = prazoQueCobre(viagens.map((v) => v.total));
    const prazoComum = Math.max(prazoAtual, ttMin);
    const resolvida = {
      prazo: (v) => v.total <= prazoComum * 10,
      saida: (v) => v.atraso - v.saida <= 0,
      estrada: (v) => v.atraso - v.estrada <= 0,
      doca: (v) => v.atraso - (v.doca || 0) <= 0,
    }[maiorEtapa] || ((v) => v.noPrazo);
    const meta = LIMITES.meta_gross;
    // firme: as diferenças são maiores que a variação normal do acaso
    const firme = Math.abs(gross - meta) >= Math.sqrt(meta * (1 - meta) / n)
      && (!abaixo || porEtapa[maior] - porEtapa[segunda] >= Math.sqrt(porEtapa[maior] + porEtapa[segunda]));
    return {
      rota, viagens: n, atrasos, gross, resposta, segundaResposta, maiorEtapa, porEtapa,
      semGps: conta("sem_gps"), firmeza: firme ? "firme" : "provisória",
      grossSeResolver: viagens.filter(resolvida).length / n,
      ttMin, prazoOperacaoAtual: prazoAtual, prazoViagemNormal: prazoQueCobre(viagens.map((v) => v.normal)),
      prazoSugerido: resposta === "prazo" || segundaResposta === "prazo" ? prazoComum : null,
    };
  }

  // Uma resposta por rota, com os 90 dias antes da referência (padrão: o dia seguinte à última viagem).
  function responder(viagens, referencia) {
    const divididas = viagens.map(dividir);
    const fim = referencia == null ? divididas.reduce((m, v) => Math.max(m, v.dia), -Infinity) + 1 : diaDe(referencia);
    const janela = divididas.filter((v) => v.dia < fim && v.dia >= fim - LIMITES.prazo_dias);
    const grupos = new Map();
    for (const v of janela) grupos.has(v.rota) ? grupos.get(v.rota).push(v) : grupos.set(v.rota, [v]);
    const rotas = [], poucas = [];
    for (const [rota, vs] of grupos) {
      if (vs.length < LIMITES.prazo_min_viagens) poucas.push({ rota, viagens: vs.length });
      else rotas.push(responderRota(rota, vs));
    }
    rotas.sort((a, b) => a.gross - b.gross || a.rota.localeCompare(b.rota, "pt-BR"));
    const dias = janela.map((v) => v.dia);
    return { rotas, poucas, viagens: janela.length, foraDaJanela: divididas.length - janela.length,
      inicio: dias.reduce((a, b) => Math.min(a, b), Infinity) * DIA,
      fim: dias.reduce((a, b) => Math.max(a, b), -Infinity) * DIA };
  }

  globalThis.PrazoCerto = Object.assign(globalThis.PrazoCerto || {}, { LIMITES, ETAPAS, dividir, responder });
})();
