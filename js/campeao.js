function htmlBuild(b) {
  const alertas = vigia.alertas[`${b.campeao}|${b.rota}`] || [];
  const lista = b.itens.map((n) => {
    const it = itemPorNome[n];
    return `<span>${it ? `<img src="${esc(it.icone)}" alt="" loading="lazy">` : ""}${esc(it ? pt(it) : n)}</span>`;
  }).join("");
  const aviso = alertas.length ? `<div class="aviso"><b>Revisar:</b> itens mudaram depois da revisão de ${dataBR(b.revisado)}.<br>` +
    alertas.map((a) => `${esc(nomeItem(a.id))}: ${a.url ? `<a href="${esc(a.url)}" target="_blank" rel="noopener">${esc(a.fonte)}</a>` : esc(a.fonte)} (${dataBR(a.data)})`).join("<br>") +
    `</div>` : "";
  const rota = ROTAS.find(([v]) => v === b.rota)?.[1] ?? b.rota;
  return `<div class="cartao-build"><h3>${esc(rota)} · revisada em ${dataBR(b.revisado)}</h3>${aviso}
    <div class="build-itens">${lista}</div>${b.nota ? `<p class="resumo">${esc(b.nota)}</p>` : ""}</div>`;
}

function mostrarCampeao(s) {
  document.querySelector("nav.abas").hidden = true;
  for (const id of ABAS) $("#" + id).hidden = true;
  const sec = $("#campeao");
  sec.hidden = false;
  window.scrollTo(0, 0);
  const voltar = `<a class="voltar" href="#${est.elo}/${est.rota}">← Voltar</a>`;
  const id = idPorSlug[s];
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
  const nomeRota = (r) => ROTAS.find(([v]) => v === r)?.[1] ?? r;
  const ref = linhas.find((l) => l.rota === rotas[0] && l.elo === "diamante") || linhas.find((l) => l.rota === rotas[0]);
  const recente = seloRecente(id);

  const resumo = [
    ref && `${nomeRota(ref.rota)} · ${seloTier(ref.tier, "padding:0 6px")} · ${fmt(ref.win)} de vitória (${ELOS.find(([v]) => v === ref.elo)[1]})`,
    recente && `<span class="selo ${recente.tipo}">${TIPO[recente.tipo]} na ${esc(recente.patch)}</span>`,
  ].filter(Boolean).join(" ");

  const estat = !rotas.length ? "" :
    `<div class="est cab"><span>Elo</span><span style="text-align:center">Tier</span><span class="num">Vitória</span><span class="num">Escolha</span><span class="num">Ban</span></div>` +
    rotas.map((r) => `<h3>${esc(nomeRota(r))}</h3>
    ${ELOS.map(([e, rot]) => {
      const l = linhas.find((x) => x.elo === e && x.rota === r);
      return l ? `<div class="est"><span>${rot}</span>${seloTier(l.tier)}
        <span class="num">${fmt(l.win)}</span><span class="num">${fmt(l.pick)}</span><span class="num">${fmt(l.ban)}</span></div>` : "";
    }).join("")}`).join("");

  const builds = Object.values(buildPor).filter((b) => b.campeao === c.nome)
    .sort((a, b) => rotas.indexOf(a.rota) - rotas.indexOf(b.rota));
  const hist = mudCamp[id] || [];
  const itemHist = (m) => `<div class="mud">${blocoCampeao(m,
    `<b><a href="${esc(m.url)}" target="_blank" rel="noopener">Atualização ${esc(m.patch)}</a> · ${dataBR(m.data)}</b>`)}</div>`;
  const VISIVEIS = 3;

  sec.innerHTML = `${voltar}
    <div class="cp-topo"><img src="${esc(c.icone)}" alt=""><div><h1 tabindex="-1">${esc(pt(c))}</h1><p>${resumo || "Sem dados de ranqueada hoje."}</p></div></div>
    <div class="secao"><h2>Estatísticas de hoje</h2>${estat || `<div class="vazio">Sem dados de ranqueada hoje.</div>`}</div>
    <div class="secao"><h2>Build</h2>${builds.map(htmlBuild).join("") || `<div class="vazio">Ainda não há build escrita para este campeão.</div>`}</div>
    <div class="secao"><h2>Mudanças nas notas da atualização</h2>
      ${hist.slice(0, VISIVEIS).map(itemHist).join("") || `<div class="vazio">Nenhuma mudança encontrada nas notas desde a 4.2b.</div>`}
      ${hist.length > VISIVEIS ? `<details><summary>Ver mais ${hist.length - VISIVEIS} mudanças</summary>${hist.slice(VISIVEIS).map(itemHist).join("")}</details>` : ""}
      ${hist.length ? `<p class="resumo">▲ buff, ▼ nerf e ◆ ajuste são classificados automaticamente pelos números da nota.</p>` : ""}
    </div>`;
}
