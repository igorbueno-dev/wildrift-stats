const ouro = (n) => n.toLocaleString("pt-BR");

// Build em ordem de compra (a ordem do builds.json), com preço de cada item e o total.
function htmlBuild(b) {
  const alertas = vigia.alertas[`${b.campeao}|${b.rota}`] || [];
  const achados = b.itens.map((n) => [n, itemPorNome[n]]);
  const lista = achados.map(([n, it], k) => `<li>
      <div class="build-item">${it ? `<img src="${esc(it.icone)}" alt="" loading="lazy">` : `<span class="sem-icone" aria-hidden="true">?</span>`}
        <span class="build-nome"><span class="sr-only">${k + 1}º: </span>${esc(it ? pt(it) : n)}</span>
        <span class="build-preco">${it ? `${ouro(it.preco)} de ouro` : "preço desconhecido"}</span></div>
    </li>`).join("");
  const conhecidos = achados.filter(([, it]) => it);
  const total = conhecidos.reduce((s, [, it]) => s + it.preco, 0);
  const faltam = achados.length - conhecidos.length;
  const aviso = alertas.length ? `<div class="aviso"><b>Revisar:</b> itens mudaram depois da revisão de ${dataBR(b.revisado)}.<br>` +
    alertas.map((a) => `${esc(nomeItem(a.id))}: ${a.url ? `<a href="${esc(a.url)}" target="_blank" rel="noopener">${esc(a.fonte)}</a>` : esc(a.fonte)} (${dataBR(a.data)})`).join("<br>") +
    `</div>` : "";
  return `<div class="cartao-build"><h3>${ICONE[b.rota] ?? ""}${esc(nomeRota(b.rota))} · revisada em ${dataBR(b.revisado)}</h3>${aviso}
    <ol class="build-ordem" aria-label="Itens em ordem de compra">${lista}</ol>
    <p class="build-total">Total: <b>${ouro(total)} de ouro</b>${faltam ? ` <span>(sem ${faltam} ${faltam > 1 ? "itens" : "item"} fora do catálogo)</span>` : ""}</p>
    ${b.nota ? `<p class="resumo">${esc(b.nota)}</p>` : ""}</div>`;
}

const nomeRota = (r) => ROTAS.find(([v]) => v === r)?.[1] ?? r;
const nomeElo = (e) => ELOS.find(([v]) => v === e)?.[1] ?? e;

// Posição do campeão numa taxa, entre todos da mesma rota e elo (1º = maior taxa).
function lugar(l, campo) {
  const rota = dia.ranking.filter((x) => x.elo === l.elo && x.rota === l.rota);
  return [1 + rota.filter((x) => x[campo] > l[campo]).length, rota.length];
}

function mostrarCampeao(s) {
  document.querySelector("nav.abas").hidden = true;
  for (const id of ABAS) $("#" + id).hidden = true;
  const sec = $("#campeao");
  sec.hidden = false;
  window.scrollTo(0, 0);
  const voltar = `<a class="voltar" href="#${est.elo}/${est.rota}">← Voltar</a>`;
  const id = Object.prototype.hasOwnProperty.call(idPorSlug, s) ? idPorSlug[s] : null; // "constructor" e "__proto__" não são campeões; Object.hasOwn falta no Safari antigo do iOS
  if (!id) {
    sec.innerHTML = `${voltar}<div class="secao vazio">Campeão não encontrado.</div>`;
    return;
  }
  const c = dia.campeoes[id];
  document.title = `${pt(c)} · Radar do Rift`;
  const linhas = dia.ranking.filter((l) => l.id === id);
  // rota principal = a mais escolhida em Diamante+ (ou em qualquer elo, se não houver Diamante+)
  const pick = (r) => Math.max(...linhas.filter((l) => l.rota === r).map((l) => l.pick + (l.elo === "diamante" ? 1000 : 0)));
  const rotas = [...new Set(linhas.map((l) => l.rota))].sort((a, b) => pick(b) - pick(a));
  est.cpRota = rotas[0];
  est.cpElo = linhas.some((l) => l.rota === rotas[0] && l.elo === "diamante") ? "diamante" : linhas.find((l) => l.rota === rotas[0])?.elo;

  const builds = Object.values(buildPor).filter((b) => b.campeao === c.nome)
    .sort((a, b) => (rotas.indexOf(a.rota) + 1 || 99) - (rotas.indexOf(b.rota) + 1 || 99));
  const hist = mudCamp[id] || [];
  // selo só para mudança dos últimos 30 dias (o que o rodapé promete); mais velha vira uma linha discreta
  const recente = seloRecente(id);
  const mudanca = recente
    ? `<p class="destaque-sub"><span class="selo ${recente.tipo}" title="Classificação automática pelos números da nota">${TIPO[recente.tipo]} na ${esc(recente.patch)}</span><span class="data">${dataBR(recente.data)}</span></p>`
    : hist.length ? `<p class="destaque-sub">Última mudança nas notas: ${esc(hist[0].patch)} · ${dataBR(hist[0].data)}</p>` : "";
  const itemHist = (m, k) => `<details class="nota-camp"${k === 0 ? " open" : ""}>
      <summary><span>Atualização ${esc(m.patch)} <span class="data">· ${dataBR(m.data)}</span></span><span class="selo ${m.tipo}">${TIPO[m.tipo]}</span></summary>
      <div class="nota-corpo">${corpoMudanca(m)}<a class="fonte" href="${esc(m.url)}" target="_blank" rel="noopener">Nota oficial</a></div>
    </details>`;

  sec.innerHTML = `${voltar}
    <div class="destaque">
      <img class="destaque-img" src="${esc(c.icone)}" alt="">
      <div class="destaque-txt">
        <h1 tabindex="-1">${esc(pt(c))}</h1>
        <p class="destaque-sub" id="cp-resumo"></p>
        ${mudanca}
      </div>
    </div>
    <div id="cp-leitura"></div>
    ${rotas.length ? `<div class="filtros cp-filtros">
      <div class="grupo seletor" id="cp-rotas" role="group" aria-label="Rota"></div>
      <div class="grupo seletor" id="cp-elos" role="group" aria-label="Elo"></div>
    </div>
    <div id="cp-numeros"></div>` : `<div class="secao vazio">Sem dados de ranqueada hoje.</div>`}
    <div class="secao"><h2>Build</h2>${builds.map(htmlBuild).join("") || `<div class="vazio">Ainda não há build escrita para este campeão.</div>`}</div>
    <div class="secao"><h2>Mudanças nas notas da atualização</h2>
      ${hist.map(itemHist).join("") || `<div class="vazio">Nenhuma mudança encontrada nas notas desde a 4.2b.</div>`}
      ${hist.length ? `<p class="resumo">▲ buff, ▼ nerf e ◆ ajuste são classificados automaticamente pelos números da nota.</p>` : ""}
    </div>`;
  if (!rotas.length) return;
  const desenhar = () => desenharNumeros(linhas);
  chips($("#cp-rotas"), ROTAS.filter(([v]) => rotas.includes(v)), "cpRota", desenhar);
  chips($("#cp-elos"), ELOS, "cpElo", desenhar);
  desenhar();
}

// Destaque e blocos de uma rota e um elo por vez.
function desenharNumeros(linhas) {
  const l = linhas.find((x) => x.rota === est.cpRota && x.elo === est.cpElo);
  const onde = `${esc(nomeRota(est.cpRota))} · ${esc(nomeElo(est.cpElo))}`;
  $("#cp-leitura").innerHTML = htmlLeitura(linhas[0].id, est.cpElo, est.cpRota, l);
  if (!l) {
    $("#cp-resumo").innerHTML = onde;
    $("#cp-numeros").innerHTML = `<div class="secao vazio">Sem dados nesta rota em ${esc(nomeElo(est.cpElo))}.</div>`;
    return;
  }
  $("#cp-resumo").innerHTML = `${seloTier(l.tier)}${seta(l.var_tier, ["nível de tier", "níveis de tier"])}<span>${onde}</span>`;
  const bloco = (rotulo, valor, sub) => `<div class="bloco-num"><span class="rotulo">${rotulo}</span><b class="valor">${valor}</b><span class="sub">${sub}</span></div>`;
  const [pv, n] = lugar(l, "win"), [pp] = lugar(l, "pick"), [pb] = lugar(l, "ban");
  $("#cp-numeros").innerHTML = `<div class="blocos">
      ${bloco("Posição", `${l.posicao ?? "–"}${l.posicao != null ? "º" : ""}`, `de ${n} na rota ${seta(l.var_posicao)}`)}
      ${bloco("Vitória", fmt2(l.win), `${pv}º de ${n}`)}
      ${bloco("Escolha", fmt2(l.pick), `${pp}º de ${n}`)}
      ${bloco("Ban", fmt2(l.ban), `${pb}º de ${n}`)}
    </div>`;
}
