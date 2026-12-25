// Lê CSV e .xlsx no próprio navegador, acha as colunas e separa as linhas que não servem.
(function () {
  "use strict";

  const CAMPOS = [
    { id: "rota", nome: "Rota ou destino", obrigatorio: true,
      nomes: ["rota", "nome da rota", "destino", "hub", "hub destino", "trecho", "linha", "route"] },
    { id: "saidaPlanejada", nome: "Saída planejada", obrigatorio: true, data: true,
      nomes: ["saida planejada", "saida prevista", "saida programada", "partida planejada", "partida prevista", "std"] },
    { id: "saidaReal", nome: "Saída real", obrigatorio: true, data: true,
      nomes: ["saida real", "saida realizada", "saida efetiva", "partida real", "partida realizada", "atd"] },
    { id: "chegadaPlanejada", nome: "Chegada planejada", obrigatorio: true, data: true,
      nomes: ["chegada planejada", "chegada prevista", "chegada programada", "prazo de chegada", "sta"] },
    { id: "chegadaHub", nome: "Chegada real no destino", obrigatorio: true, data: true,
      nomes: ["chegada no hub", "chegada hub", "chegada hub gps", "chegada real", "chegada realizada", "chegada na portaria",
        "chegada no destino", "chegada efetiva", "ata"] },
    { id: "inicioDescarga", nome: "Início da descarga", obrigatorio: true, data: true,
      nomes: ["inicio descarga", "inicio da descarga", "inicio de descarga", "inicio descarregamento",
        "inicio do descarregamento", "descarga inicio"] },
    { id: "paradaMin", nome: "Minutos parados na estrada", obrigatorio: false,
      nomes: ["parada na estrada min", "parada na estrada", "minutos parados", "minutos parados na estrada",
        "tempo parado", "tempo parado min", "paradas min", "parada min"] },
  ];
  const LIMITE_ARQUIVO = 30 * 1024 * 1024;
  const LIMITE_ABERTO = 300 * 1024 * 1024;
  const DIA = 86400000;

  const simples = (t) => String(t).normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase()
    .replace(/[^a-z0-9]+/g, " ").trim();

  // ---------- CSV ----------
  function textoDe(bytes) {
    if (bytes[0] === 0xff && bytes[1] === 0xfe) return new TextDecoder("utf-16le").decode(bytes);
    try {
      return new TextDecoder("utf-8", { fatal: true }).decode(bytes);
    } catch {
      return new TextDecoder("windows-1252").decode(bytes); // CSV salvo pelo Excel em português
    }
  }

  function separador(texto) {
    const inicio = texto.slice(0, 5000).replace(/"[^"]*"/g, "");
    const conta = (c) => inicio.split(c).length;
    return [";", "\t", ","].reduce((a, b) => (conta(b) > conta(a) ? b : a));
  }

  function lerCsv(texto) {
    texto = texto.replace(/^\ufeff/, "");
    const sep = separador(texto);
    const linhas = [];
    let celulas = [], valor = "", aspas = false, numero = 1, inicio = 1;
    const fecharLinha = () => {
      celulas.push(valor);
      if (celulas.some((c) => c.trim() !== "")) linhas.push({ numero: inicio, celulas });
      celulas = []; valor = "";
    };
    for (let i = 0; i < texto.length; i++) {
      const c = texto[i];
      if (c === "\n") numero++;
      if (aspas) {
        if (c !== '"') valor += c;
        else if (texto[i + 1] === '"') { valor += '"'; i++; } else aspas = false;
      } else if (c === '"' && valor === "") aspas = true;
      else if (c === sep) { celulas.push(valor); valor = ""; }
      else if (c === "\n") { fecharLinha(); inicio = numero; }
      else if (c !== "\r") valor += c;
    }
    fecharLinha();
    return linhas;
  }

  // ---------- .xlsx: um zip com XML dentro ----------
  async function abrirZip(bytes) {
    const dv = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
    let fim = bytes.length - 22;
    while (fim >= 0 && dv.getUint32(fim, true) !== 0x06054b50) fim--;
    if (fim < 0) throw new Error("O arquivo .xlsx está incompleto. Salve de novo e tente outra vez.");
    const partes = new Map();
    let p = dv.getUint32(fim + 16, true);
    for (let i = dv.getUint16(fim + 10, true); i > 0; i--) {
      const nome = dv.getUint16(p + 28, true);
      partes.set(new TextDecoder().decode(bytes.subarray(p + 46, p + 46 + nome)),
        { metodo: dv.getUint16(p + 10, true), tamanho: dv.getUint32(p + 20, true), local: dv.getUint32(p + 42, true) });
      p += 46 + nome + dv.getUint16(p + 30, true) + dv.getUint16(p + 32, true);
    }
    let aberto = 0;
    return async (nome) => {
      const parte = partes.get(nome);
      if (!parte) return "";
      const dados = parte.local + 30 + dv.getUint16(parte.local + 26, true) + dv.getUint16(parte.local + 28, true);
      const bruto = bytes.subarray(dados, dados + parte.tamanho);
      if (parte.metodo === 0) return new TextDecoder().decode(bruto);
      const leitor = new Blob([bruto]).stream().pipeThrough(new DecompressionStream("deflate-raw")).getReader();
      const decodificador = new TextDecoder();
      let texto = "";
      for (;;) {
        const { done, value } = await leitor.read();
        if (done) return texto + decodificador.decode();
        aberto += value.length;
        if (aberto > LIMITE_ABERTO) {
          await leitor.cancel();
          throw new Error("A planilha é grande demais para o navegador. Deixe só os últimos 90 dias.");
        }
        texto += decodificador.decode(value, { stream: true });
      }
    };
  }

  const ENTIDADES = { lt: "<", gt: ">", amp: "&", quot: '"', apos: "'" };
  const semEntidades = (t) => t.replace(/&(?:#x([0-9a-f]+)|#(\d+)|(\w+));/gi, (tudo, hex, dec, nome) =>
    hex ? String.fromCodePoint(parseInt(hex, 16)) : dec ? String.fromCodePoint(+dec) : ENTIDADES[nome] ?? tudo);
  const atributo = (t, nome) => (t.match(new RegExp(`(?:^|\\s)${nome}="([^"]*)"`)) || [])[1];
  const textosDe = (xml) => [...xml.replace(/<(?:\w+:)?rPh\b[\s\S]*?<\/(?:\w+:)?rPh>/g, "")
    .matchAll(/<(?:\w+:)?t(?:\s[^>]*)?>([\s\S]*?)<\/(?:\w+:)?t>/g)].map((m) => semEntidades(m[1])).join("");

  function linhasDaAba(xml, compartilhados, desvio1904) {
    const linhas = [];
    let anterior = 0;
    for (const [, atributos, dentro] of xml.matchAll(/<(?:\w+:)?row\b([^>]*?)(?:\/>|>([\s\S]*?)<\/(?:\w+:)?row>)/g)) {
      const numero = +(atributo(atributos, "r") || anterior + 1);
      anterior = numero;
      const celulas = [];
      for (const [, a, c = ""] of (dentro || "").matchAll(/<(?:\w+:)?c\b([^>]*?)(?:\/>|>([\s\S]*?)<\/(?:\w+:)?c>)/g)) {
        const letras = (atributo(a, "r") || "").replace(/\d/g, "");
        const coluna = letras ? [...letras].reduce((n, l) => n * 26 + l.charCodeAt(0) - 64, 0) - 1 : celulas.length;
        const tipo = atributo(a, "t");
        const v = (c.match(/<(?:\w+:)?v(?:\s[^>]*)?>([\s\S]*?)<\/(?:\w+:)?v>/) || [])[1];
        if (coluna > 500) continue;
        if (tipo === "s") celulas[coluna] = compartilhados[+v] ?? "";
        else if (tipo === "inlineStr") celulas[coluna] = textosDe(c);
        else if (tipo === "e" || v === undefined) celulas[coluna] = "";
        else if (tipo === "str" || tipo === "d" || tipo === "b") celulas[coluna] = semEntidades(v);
        else celulas[coluna] = Number(v) + (desvio1904 && Number(v) > 20000 ? 1462 : 0);
      }
      const cheias = Array.from(celulas, (x) => x ?? "");
      if (cheias.some((x) => String(x).trim() !== "")) linhas.push({ numero, celulas: cheias });
    }
    return linhas;
  }

  async function lerXlsx(bytes) {
    const ler = await abrirZip(bytes);
    const livro = await ler("xl/workbook.xml");
    if (!livro) throw new Error("Este arquivo não parece uma planilha do Excel.");
    const relacoes = new Map([...(await ler("xl/_rels/workbook.xml.rels")).matchAll(/<(?:\w+:)?Relationship\b([^>]*)>/g)]
      .map(([, a]) => [atributo(a, "Id"), atributo(a, "Target")]));
    const compartilhados = [...(await ler("xl/sharedStrings.xml"))
      .matchAll(/<(?:\w+:)?si\b[^>]*?(?:\/>|>([\s\S]*?)<\/(?:\w+:)?si>)/g)].map((m) => textosDe(m[1] || ""));
    const desvio = /date1904="(1|true)"/.test(livro);
    let melhor = [], nota = -1;
    // entre as abas, fica a que tem mais colunas conhecidas
    for (const [, a] of [...livro.matchAll(/<(?:\w+:)?sheet\b([^>]*)>/g)].slice(0, 10)) {
      const alvo = relacoes.get(atributo(a, "r:id")) || "";
      const linhas = linhasDaAba(await ler(alvo.startsWith("/") ? alvo.slice(1) : `xl/${alvo}`), compartilhados, desvio);
      const n = linhas.length ? acharCabecalho(linhas).nota : -1;
      if (n > nota) { melhor = linhas; nota = n; }
    }
    return melhor;
  }

  // ---------- colunas ----------
  function acharColunas(cabecalho) {
    const nomes = cabecalho.map(simples);
    const colunas = {};
    for (const campo of CAMPOS) {
      const i = campo.nomes.map((n) => nomes.indexOf(n)).find((x) => x >= 0);
      if (i !== undefined) colunas[campo.id] = i;
    }
    return colunas;
  }

  // a planilha pode ter título antes do cabeçalho: vale a linha com mais colunas conhecidas
  function acharCabecalho(linhas) {
    let melhor = { indice: 0, nota: -1 };
    linhas.slice(0, 15).forEach((l, indice) => {
      const nota = Object.keys(acharColunas(l.celulas)).length;
      if (nota > melhor.nota) melhor = { indice, nota };
    });
    return melhor;
  }

  // ---------- valores ----------
  const DATA_BARRA = /^(\d{1,2})[/.-](\d{1,2})[/.-](\d{4}|\d{2})[ ,T]+(\d{1,2}):(\d{2})(?::(\d{2})(?:[.,]\d+)?)?\s*([ap]m)?$/i;
  const DATA_ISO = /^(\d{4})[-/](\d{1,2})[-/](\d{1,2})[ T]+(\d{1,2}):(\d{2})(?::(\d{2})(?:[.,]\d+)?)?\s*(Z|[+-]\d{2}:?\d{2})?$/i;

  function montar(ano, mes, dia, h, min, s) {
    const t = Date.UTC(ano, mes - 1, dia, h, min, s);
    const d = new Date(t);
    return d.getUTCMonth() === mes - 1 && d.getUTCDate() === dia && h < 24 && min < 60 && s < 60 ? t : NaN;
  }

  // null = vazio, NaN = não é data com hora
  function lerData(valor, ordem) {
    const texto = String(valor ?? "").trim();
    if (texto === "" || texto === "-") return null;
    if (/^\d{5}([.,]\d+)?$/.test(texto)) { // número de série do Excel
      const n = Number(texto.replace(",", "."));
      return n > 20000 && n < 80000 ? Math.round((n - 25569) * 86400) * 1000 : NaN;
    }
    let m = texto.match(DATA_ISO);
    if (m) {
      const t = montar(+m[1], +m[2], +m[3], +m[4], +m[5], +(m[6] || 0));
      if (!m[7]) return t;
      const z = /^z$/i.test(m[7]) ? 0 : Number(m[7][0] + 1) * (+m[7].slice(1, 3) * 60 + +m[7].slice(-2));
      return t - (z + 180) * 60000; // com fuso escrito, passa para o horário de Brasília
    }
    m = texto.match(DATA_BARRA);
    if (!m) return NaN;
    const [dia, mes] = ordem === "mda" ? [+m[2], +m[1]] : [+m[1], +m[2]];
    let h = +m[4];
    if (m[7]) h = (h % 12) + (/^p/i.test(m[7]) ? 12 : 0);
    return montar(m[3].length === 2 ? 2000 + +m[3] : +m[3], mes, dia, h, +m[5], +(m[6] || 0));
  }

  // "dma" (dia/mês), "mda" (mês/dia), "duvida" se as duas servem, null se a planilha não usa barras
  function ordemDasDatas(linhas, colunas) {
    let barras = false, dma = true, mda = true;
    for (const l of linhas) {
      for (const c of CAMPOS) {
        const m = c.data && colunas[c.id] != null && String(l.celulas[colunas[c.id]] ?? "").trim().match(DATA_BARRA);
        if (!m) continue;
        barras = true;
        if (+m[1] > 12) mda = false;
        if (+m[2] > 12) dma = false;
      }
    }
    if (!barras) return null;
    return dma && mda ? "duvida" : mda ? "mda" : "dma";
  }

  function lerMinutos(valor) {
    const texto = String(valor ?? "").trim();
    if (texto === "" || texto === "-") return 0;
    const hora = texto.match(/^(\d{1,3}):(\d{2})(?::\d{2})?$/);
    if (hora) return +hora[1] * 60 + +hora[2];
    const n = Number(texto.replace(",", "."));
    return n >= 0 && n < 10080 ? n : NaN;
  }

  // Transforma as linhas em viagens. Só as colunas escolhidas são lidas; o resto da planilha é ignorado.
  function montarViagens(linhas, colunas, ordem) {
    const viagens = [], recusadas = [], vistas = new Set(), nomes = new Map();
    let repetidas = 0;
    for (const { numero, celulas } of linhas) {
      const v = {};
      let motivo = null;
      for (const campo of CAMPOS) {
        const bruto = colunas[campo.id] == null ? "" : celulas[colunas[campo.id]];
        if (campo.id === "rota") v.rota = String(bruto ?? "").trim().replace(/\s+/g, " ");
        else v[campo.id] = campo.data ? lerData(bruto, ordem) : lerMinutos(bruto);
        if (motivo) continue;
        // sem a chegada no destino a viagem ainda conta, mas a etapa do atraso fica sem resposta
        if (campo.obrigatorio && campo.id !== "chegadaHub" && (v[campo.id] === "" || v[campo.id] === null))
          motivo = `${campo.nome}: vazio`;
        else if (Number.isNaN(v[campo.id]))
          motivo = `${campo.nome}: "${String(bruto).slice(0, 30)}" não é ${campo.data ? "data com hora" : "um número de minutos"}`;
      }
      if (!motivo && v.chegadaPlanejada <= v.saidaPlanejada) motivo = "Chegada planejada antes da saída planejada";
      if (!motivo && v.inicioDescarga < v.saidaReal) motivo = "Descarga começou antes da saída real";
      if (!motivo && v.chegadaHub != null && v.chegadaHub < v.saidaReal) motivo = "Chegada no destino antes da saída real";
      if (!motivo && [v.saidaReal, v.chegadaPlanejada, v.inicioDescarga].some((t) => Math.abs(t - v.saidaPlanejada) > 10 * DIA))
        motivo = "Horários com mais de 10 dias de diferença";
      if (motivo) { recusadas.push({ numero, motivo }); continue; }
      const chave = simples(v.rota) || v.rota;
      if (!nomes.has(chave)) nomes.set(chave, v.rota); // "FRANCA" e "Franca" são a mesma rota
      v.rota = nomes.get(chave);
      const marca = JSON.stringify(celulas);
      if (vistas.has(marca)) { repetidas++; continue; }
      vistas.add(marca);
      viagens.push(v);
    }
    return { viagens, recusadas, repetidas };
  }

  async function lerArquivo(arquivo) {
    if (arquivo.size > LIMITE_ARQUIVO) throw new Error("O arquivo passa de 30 MB. Deixe só os últimos 90 dias.");
    const bytes = new Uint8Array(await arquivo.arrayBuffer());
    if (bytes[0] === 0xd0 && bytes[1] === 0xcf)
      throw new Error("Formato antigo do Excel (.xls) ou arquivo com senha. Salve como .xlsx ou CSV, sem senha.");
    const linhas = bytes[0] === 0x50 && bytes[1] === 0x4b ? await lerXlsx(bytes) : lerCsv(textoDe(bytes));
    return prepararTabela(linhas);
  }

  function prepararTabela(linhas) {
    if (linhas.length < 2) throw new Error("Não achei viagens: a planilha precisa de um cabeçalho e uma linha por viagem.");
    const { indice } = acharCabecalho(linhas);
    const cabecalho = linhas[indice].celulas.map((c) => String(c).trim());
    return { cabecalho, linhas: linhas.slice(indice + 1), colunas: acharColunas(cabecalho) };
  }

  globalThis.PrazoCerto = Object.assign(globalThis.PrazoCerto || {},
    { CAMPOS, lerArquivo, lerCsv, prepararTabela, ordemDasDatas, montarViagens, lerData });
})();
