function chips(el, opcoes, chave, aoMudar) {
  el.innerHTML = opcoes.map(([v, r]) => `<button class="chip" data-v="${v}" aria-pressed="${est[chave] === v}">${r}</button>`).join("");
  el.onclick = (e) => {
    const b = e.target.closest("button");
    if (!b) return;
    est[chave] = b.dataset.v;
    el.querySelectorAll("button").forEach((x) => x.setAttribute("aria-pressed", x === b));
    aoMudar();
  };
}

function lerHash() {
  const [elo, rota] = location.hash.slice(1).split("/");
  if (ELOS.some(([v]) => v === elo)) est.elo = elo;
  if (ROTAS.some(([v]) => v === rota)) est.rota = rota;
}

function desenharTabela() {
  history.replaceState(null, "", `#${est.elo}/${est.rota}`);
  const termo = est.busca.trim().toLowerCase();
  let linhas = dia.ranking.filter((l) => l.elo === est.elo && l.rota === est.rota);
  if (termo) linhas = linhas.filter((l) => buscavel(dia.campeoes[l.id]).includes(termo));
  const k = est.ordem, s = est.desc ? -1 : 1;
  const v = (x) => x ?? (s > 0 ? Infinity : -Infinity); // tier ou posição vazios vão para o fim
  linhas.sort((a, b) => (v(a[k]) - v(b[k])) * s || v(a.posicao) - v(b.posicao));

  const cab = COLUNAS.map(([c, r]) => {
    const seta = est.ordem === c ? (est.desc ? " ↓" : " ↑") : "";
    return `<button data-c="${c}" class="${est.ordem === c ? "ativo" : ""}" style="${c === "tier" ? "text-align:center" : ""}">${r}${seta}</button>`;
  }).join("");
  const posAtiva = est.ordem === "posicao" ? "ativo" : "";
  const html = [`<div class="linha cab"><button data-c="posicao" class="${posAtiva}">#</button><span>Campeão</span>${cab}</div>`];
  for (const l of linhas) {
    const c = dia.campeoes[l.id];
    const chave = `${c.nome}|${est.rota}`, b = buildPor[chave];
    const recente = seloRecente(l.id);
    const selo = recente ? `<span class="selo ${recente.tipo}" title="${esc(TIPO[recente.tipo])} na atualização ${esc(recente.patch)}">${TIPO[recente.tipo][0]}<span class="patch-rot"> ${esc(recente.patch)}</span></span>` : "";
    const marca = !b ? "" : vigia.alertas[chave] ? `<em class="marca revisar">revisar</em>` : `<em class="marca">build</em>`;
    html.push(`<div class="linha">
      <span class="pos">${l.posicao}</span>
      <a class="camp" href="#campeao/${esc(slug(l.id))}"><img src="${esc(c.icone)}" alt="" loading="lazy"><span>${esc(pt(c))}</span>${selo}${marca}</a>
      ${seloTier(l.tier)}
      <span class="num">${fmt(l.win)}</span><span class="num">${fmt(l.pick)}</span><span class="num">${fmt(l.ban)}</span>
    </div>`);
  }
  if (!linhas.length) html.push(`<div class="vazio">Nenhum campeão encontrado.</div>`);
  $("#tabela").innerHTML = html.join("");
}

$("#tabela").addEventListener("click", (e) => {
  if (e.target.closest("a.camp")) est.rolagem = scrollY; // ao voltar da página do campeão, volta para o mesmo ponto
  const b = e.target.closest("button[data-c]");
  if (!b) return;
  const c = b.dataset.c;
  // Tier e posição: menor é melhor, então crescente por padrão; taxas: maior primeiro.
  est.desc = est.ordem === c ? !est.desc : !["tier", "posicao"].includes(c);
  est.ordem = c;
  desenharTabela();
});
