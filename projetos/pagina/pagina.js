// A tela: recebe o arquivo, mostra as respostas. Texto da planilha entra só por textContent.
(function () {
  "use strict";

  const P = globalThis.PrazoCerto;
  const $ = (id) => document.getElementById(id);
  const NOME = { prazo: "Prazo", saida: "Saída", estrada: "Estrada", doca: "Doca" };
  const NA_VIAGEM = ["saida", "estrada", "doca", "prazo"];
  const COM_ARTIGO = { prazo: "o prazo", saida: "a saída", estrada: "a estrada", doca: "a doca" };
  const FRASE = {
    prazo: "A viagem comum já não cabe no tempo planejado.",
    saida: "Os caminhões saem depois da hora.",
    estrada: "Paradas no caminho consomem o prazo.",
    doca: "O caminhão chega e espera para descarregar.",
    sem_gps: "Falta a chegada no destino para separar as etapas.",
  };
  let tabela = null, ultima = null, pedido = 0;

  const numero = (n) => n.toLocaleString("pt-BR");
  const quantos = (n, um, varios) => `${numero(n)} ${n === 1 ? um : varios}`;
  const pct = (x) => `${(Math.round(x * 1000 + 1e-9) / 10).toLocaleString("pt-BR", { minimumFractionDigits: 1 })}%`;
  const dia = (ms) => new Date(ms).toLocaleDateString("pt-BR", { timeZone: "UTC" });

  function el(tag, classe, texto) {
    const e = document.createElement(tag);
    if (classe) e.className = classe;
    if (texto != null) e.textContent = texto;
    return e;
  }

  function avisar(texto) {
    $("aviso").textContent = texto || "";
    $("aviso").hidden = !texto;
  }

  function limpar() {
    avisar("");
    $("resultado").hidden = $("colunas").hidden = true;
    document.body.classList.remove("com-resposta");
    tabela = ultima = null;
  }

  // ---------- entrada ----------
  async function abrir(carregar) {
    const meu = ++pedido;
    limpar();
    $("situacao").textContent = "Lendo a planilha";
    try {
      const nova = await carregar();
      if (meu !== pedido) return; // outro arquivo foi solto enquanto este era lido
      const ordem = P.ordemDasDatas(nova.linhas, nova.colunas);
      tabela = { ...nova, ordem: ordem === "mda" ? "mda" : "dma" };
      montarSeletores();
      calcular(true);
    } catch (erro) {
      if (meu !== pedido) return;
      $("situacao").textContent = "";
      avisar(erro instanceof Error && !(erro instanceof TypeError || erro instanceof RangeError)
        ? erro.message : "Não consegui ler este arquivo. Salve como .xlsx ou CSV e tente de novo.");
    }
  }

  function carregarExemplo() {
    if (window.EXEMPLO_CSV) return Promise.resolve(window.EXEMPLO_CSV);
    return new Promise((ok, falha) => {
      const s = el("script");
      s.src = "exemplo.js";
      s.onload = () => ok(window.EXEMPLO_CSV);
      s.onerror = () => falha(new Error("Não consegui abrir o exemplo. Recarregue a página."));
      document.head.append(s);
    });
  }

  function seletor(rotulo, opcoes, valor, aoMudar) {
    const l = el("label", "", rotulo);
    const s = el("select");
    for (const [v, t] of opcoes) s.append(new Option(t, v, false, String(v) === String(valor)));
    s.addEventListener("change", () => aoMudar(s.value));
    l.append(s);
    return l;
  }

  function montarSeletores() {
    const grade = $("colunas-grade");
    grade.replaceChildren();
    const opcoes = tabela.cabecalho.map((c, i) => [i, c || `Coluna ${i + 1}`]);
    for (const campo of P.CAMPOS) {
      const vazio = campo.obrigatorio ? "Escolha a coluna" : "Não tenho";
      const l = seletor(campo.nome, [["", vazio], ...opcoes], tabela.colunas[campo.id] ?? "", (v) => {
        if (v === "") delete tabela.colunas[campo.id]; else tabela.colunas[campo.id] = Number(v);
        calcular(false);
      });
      l.dataset.campo = campo.id;
      grade.append(l);
    }
    grade.append(seletor("Datas com barra", [["dma", "dia/mês/ano"], ["mda", "mês/dia/ano"]], tabela.ordem, (v) => {
      tabela.ordem = v;
      calcular(false);
    }));
    $("colunas").hidden = false;
  }

  function calcular(primeira) {
    avisar("");
    const faltam = P.CAMPOS.filter((c) => c.obrigatorio && tabela.colunas[c.id] == null);
    for (const l of $("colunas-grade").querySelectorAll("[data-campo]"))
      l.classList.toggle("falta", faltam.some((c) => c.id === l.dataset.campo));
    $("colunas-titulo").textContent = faltam.length ? "Escolha as colunas que faltam" : "Conferir as colunas";
    if (primeira) $("colunas").open = faltam.length > 0;
    if (faltam.length) return parar(`Não achei ${faltam.length === 1 ? "esta coluna" : "estas colunas"}: `
      + `${faltam.map((c) => c.nome).join(", ")}. Escolha abaixo o nome usado na sua planilha.`);

    const usadas = Object.values(tabela.colunas);
    if (new Set(usadas).size < usadas.length) return parar("A mesma coluna foi escolhida duas vezes. Confira abaixo.");

    const leitura = P.montarViagens(tabela.linhas, tabela.colunas, tabela.ordem);
    if (!leitura.viagens.length) return parar("Nenhuma linha pôde ser usada. "
      + `Primeiro problema, na linha ${leitura.recusadas[0].numero}: ${leitura.recusadas[0].motivo}.`);
    const r = P.responder(leitura.viagens);
    if (!r.rotas.length) return parar("Nenhuma rota tem 20 viagens nos 90 dias até a última. "
      + `A maior tem ${Math.max(...r.poucas.map((p) => p.viagens))}. Inclua um período maior.`);
    ultima = { r, semParada: tabela.colunas.paradaMin == null };
    mostrar(leitura);
    if (primeira) $("manchete").focus({ preventScroll: false });
  }

  function parar(texto) {
    $("resultado").hidden = true;
    $("situacao").textContent = "";
    document.body.classList.remove("com-resposta");
    ultima = null;
    avisar(texto);
  }

  // ---------- resposta ----------
  const nomeDa = (etapa) => (etapa === "prazo" && ultima.semParada ? "Prazo ou estrada" : NOME[etapa]);

  function textoResposta(q) {
    if (q.resposta === "dentro_do_esperado") return "Dentro do esperado";
    if (q.resposta === "sem_gps") return "Falta a chegada";
    const nomes = [q.resposta, q.segundaResposta].filter(Boolean).map(nomeDa);
    return nomes.map((n, i) => (i ? n.toLowerCase() : n)).join(" e ");
  }

  // sem a coluna de paradas, sugerir prazo maior poderia esconder a estrada
  const sugestao = (q) => (ultima.semParada || q.prazoSugerido == null || q.prazoSugerido <= q.ttMin ? null : q.prazoSugerido);

  // e a projeção "resolvendo só o prazo" também não vale, porque parte dela seria da estrada
  const projecao = (q) => (!q.maiorEtapa || (ultima.semParada && q.maiorEtapa === "prazo") ? null : q.grossSeResolver);

  function linhaDaViagem(q) {
    const caixa = el("div", "linha");
    caixa.setAttribute("role", "cell");
    for (const etapa of NA_VIAGEM) {
      const semDado = etapa === "estrada" && ultima.semParada;
      const n = q.porEtapa[etapa];
      const parte = q.atrasos ? n / q.atrasos : 0;
      const tamanho = n === 0 ? 0 : parte < 0.2 ? 1 : parte < 0.4 ? 2 : parte < 0.6 ? 3 : 4;
      const ponto = el("span", `ponto${etapa === q.maiorEtapa ? " maior" : ""}`);
      ponto.append(el("i", `t${tamanho}`, semDado ? "?" : numero(n)), el("span", "", semDado ? "Estrada" : nomeDa(etapa)));
      caixa.append(ponto);
    }
    return caixa;
  }

  function linhaDaRota(q) {
    const dentro = q.resposta === "dentro_do_esperado";
    const linha = el("div", `rota ${dentro ? "dentro" : q.gross < 0.88 ? "critica" : "ofensora"}`);
    linha.setAttribute("role", "row");
    const nome = el("div", "nome");
    nome.append(el("b", "", q.rota), el("small", "", quantos(q.viagens, "viagem", "viagens")));
    const taxa = el("div", "pct");
    taxa.append(el("b", "", pct(q.gross)), el("small", "", quantos(q.atrasos, "atraso", "atrasos")));
    const resposta = el("div", "resposta");
    resposta.append(el("b", "", textoResposta(q)), el("span", "firmeza", q.firmeza));
    if (!dentro) {
      const partes = [ultima.semParada && q.resposta === "prazo"
        ? "O tempo foi gasto no caminho; sem a coluna de paradas não dá para separar os dois." : FRASE[q.resposta]];
      if (sugestao(q)) partes.push(`Prazo que cobre a operação de hoje: ${sugestao(q)} min, contra ${numero(q.ttMin)}.`);
      if (projecao(q) != null) partes.push(`Resolvendo só ${COM_ARTIGO[q.maiorEtapa]}: ${pct(q.grossSeResolver)} no prazo.`);
      resposta.append(el("p", "", partes.join(" ")));
    }
    for (const c of [nome, taxa, resposta]) c.setAttribute("role", "cell");
    linha.append(nome, taxa, resposta, linhaDaViagem(q));
    return linha;
  }

  function mostrar(leitura) {
    const { r, semParada } = ultima;
    const abaixo = r.rotas.filter((q) => q.resposta !== "dentro_do_esperado");
    $("manchete").textContent = abaixo.length
      ? `${numero(abaixo.length)} de ${quantos(r.rotas.length, "rota está", "rotas estão")} abaixo da meta. Comece por ${abaixo[0].rota}.`
      : r.rotas.length === 1 ? "A rota está dentro da meta." : `As ${numero(r.rotas.length)} rotas estão dentro da meta.`;
    $("periodo").textContent = `${quantos(r.viagens, "viagem", "viagens")}, de ${dia(r.inicio)} a ${dia(r.fim)}. Meta: 90% no prazo.`;

    const recados = [];
    if (tabela.exemplo) recados.push("Este é um exemplo com viagens simuladas, não de uma empresa real.");
    if (semParada) recados.push("Sem a coluna de minutos parados, o tempo perdido na estrada entra junto com o prazo.");
    if (P.ordemDasDatas(tabela.linhas, tabela.colunas) === "duvida")
      recados.push(`As datas servem como dia/mês ou mês/dia. Li como ${tabela.ordem === "dma" ? "dia/mês" : "mês/dia"}; mude em "Conferir as colunas" se for o contrário.`);
    if (r.foraDaJanela) recados.push(`${quantos(r.foraDaJanela, "viagem mais antiga ficou", "viagens mais antigas ficaram")} fora: a conta usa só os últimos 90 dias.`);
    const semChegada = r.rotas.reduce((s, q) => s + q.semGps, 0);
    if (semChegada) recados.push(`${quantos(semChegada, "atraso ficou", "atrasos ficaram")} sem etapa, por falta da chegada no destino.`);
    if (leitura.repetidas) recados.push(`${quantos(leitura.repetidas, "linha repetida foi contada", "linhas repetidas foram contadas")} uma vez só.`);
    if (r.poucas.length) recados.push(`Com menos de 20 viagens, ainda sem resposta: ${r.poucas.slice(0, 8).map((p) => `${p.rota} (${p.viagens})`).join(", ")}`
      + `${r.poucas.length > 8 ? ` e mais ${r.poucas.length - 8}` : ""}.`);
    $("recados").replaceChildren(...recados.map((t) => el("li", "", t)));

    $("rotas").replaceChildren($("rotas").firstElementChild, ...r.rotas.map(linhaDaRota));

    const ruins = leitura.recusadas;
    $("recusadas").hidden = !ruins.length;
    $("recusadas-titulo").textContent = quantos(ruins.length, "linha não entrou na conta", "linhas não entraram na conta");
    $("recusadas-lista").replaceChildren(...ruins.slice(0, 50).map((x) => el("li", "", `Linha ${x.numero}: ${x.motivo}`)),
      ...(ruins.length > 50 ? [el("li", "", `e mais ${numero(ruins.length - 50)}`)] : []));
    if (ruins.length) $("recados").append(el("li", "", `${$("recusadas-titulo").textContent}. Os motivos estão no fim da lista.`));

    $("resultado").hidden = false;
    document.body.classList.add("com-resposta");
    $("situacao").textContent = "Respostas prontas";
  }

  // ---------- arquivos para baixar ----------
  function baixar(nome, linhas) {
    // texto que começa com = + - @ viraria fórmula no Excel
    const celula = (c) => {
      const t = typeof c === "number" ? String(c).replace(".", ",") : String(c ?? "").replace(/^(?=[=+\-@\t\r])/, "'");
      return /[;"\n]/.test(t) ? `"${t.replace(/"/g, '""')}"` : t;
    };
    const texto = "\ufeff" + linhas.map((l) => l.map(celula).join(";")).join("\r\n") + "\r\n";
    const a = el("a");
    a.href = URL.createObjectURL(new Blob([texto], { type: "text/csv;charset=utf-8" }));
    a.download = nome;
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 10000);
  }

  $("baixar").addEventListener("click", () => {
    const uma = (x) => Math.round(x * 1000 + 1e-9) / 10;
    baixar("prazo-certo-respostas.csv", [
      ["rota", "resposta", "firmeza", "viagens", "atrasos", "no_prazo_pct", "se_so_isso_for_resolvido_pct", "prazo_hoje_min",
        "prazo_sugerido_min", "atrasos_saida", "atrasos_estrada", "atrasos_doca", "atrasos_prazo", "atrasos_sem_chegada"],
      ...ultima.r.rotas.map((q) => [q.rota, textoResposta(q), q.firmeza, q.viagens, q.atrasos, uma(q.gross),
        projecao(q) == null ? null : uma(q.grossSeResolver),
        q.ttMin, sugestao(q), q.porEtapa.saida, ultima.semParada ? null : q.porEtapa.estrada, q.porEtapa.doca, q.porEtapa.prazo, q.semGps])]);
  });

  $("modelo").addEventListener("click", () => baixar("prazo-certo-modelo.csv", [
    ["Rota", "Saída planejada", "Saída real", "Chegada planejada", "Chegada real", "Início da descarga", "Minutos parados"],
    ["Franca", "03/07/2025 01:30", "03/07/2025 01:37", "03/07/2025 03:40", "03/07/2025 03:28", "03/07/2025 03:35", 0],
    ["Franca", "14/07/2025 03:00", "14/07/2025 03:02", "14/07/2025 05:10", "14/07/2025 05:31", "14/07/2025 05:40", 25]]));

  $("exemplo").addEventListener("click", () => abrir(async () => ({
    ...P.prepararTabela(P.lerCsv(await carregarExemplo())), exemplo: true })));

  $("arquivo").addEventListener("change", (ev) => {
    const arquivo = ev.target.files[0];
    if (arquivo) abrir(() => P.lerArquivo(arquivo));
    ev.target.value = ""; // permite escolher o mesmo arquivo depois de corrigir
  });

  let dentro = 0;
  const arrasta = (liga) => document.body.classList.toggle("arrastando", liga);
  addEventListener("dragenter", (ev) => { ev.preventDefault(); dentro++; arrasta(true); });
  addEventListener("dragover", (ev) => ev.preventDefault());
  addEventListener("dragleave", () => { if (--dentro <= 0) { dentro = 0; arrasta(false); } });
  addEventListener("drop", (ev) => {
    ev.preventDefault();
    dentro = 0;
    arrasta(false);
    const arquivos = ev.dataTransfer.files;
    if (arquivos.length > 1) { pedido++; limpar(); avisar("Solte um arquivo por vez."); }
    else if (arquivos[0]) abrir(() => P.lerArquivo(arquivos[0]));
  });
})();
