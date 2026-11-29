function chips(el, opcoes, chave, aoMudar) {
  el.innerHTML = opcoes.map(([v, r]) =>
    `<button class="chip" data-v="${v}" aria-pressed="${est[chave] === v}">${ICONE[v] ?? ""}<span>${r}</span></button>`).join("");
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

// Grade de retratos (padrão) ou tabela. A escolha fica no navegador, se ele deixar guardar.
const VISOES = [["grade", "Grade"], ["tabela", "Tabela"]];
try { if (VISOES.some(([v]) => v === localStorage.getItem("visao"))) est.visao = localStorage.getItem("visao"); } catch { /* sem armazenamento: fica a grade */ }
function trocarVisao() {
  try { localStorage.setItem("visao", est.visao); } catch { /* sem armazenamento: vale só nesta visita */ }
  desenharTabela();
}

function desenharTabela() {
  history.replaceState(null, "", `#${est.elo}/${est.rota}`);
  const linhas = dia.ranking.filter((l) => l.elo === est.elo && l.rota === est.rota);
  const caixa = $("#tabela");
  caixa.className = est.visao === "grade" ? "grade-tier" : "tabela";
  if (!linhas.length) {
    caixa.innerHTML = `<div class="vazio">Nenhum campeão encontrado.</div>`;
    return;
  }
  if (est.visao === "grade") {
    caixa.innerHTML = htmlGrade(linhas);
    return;
  }
  const k = est.ordem, s = est.desc ? -1 : 1;
  const v = (x) => x ?? (s > 0 ? Infinity : -Infinity); // tier ou posição vazios vão para o fim
  linhas.sort((a, b) => (v(a[k]) - v(b[k])) * s || v(a.posicao) - v(b.posicao));

  const cab = COLUNAS.map(([c, r]) => {
    const ordem = est.ordem === c ? (est.desc ? " ↓" : " ↑") : "";
    return `<button data-c="${c}" class="${est.ordem === c ? "ativo" : ""}" style="${c === "tier" ? "text-align:center" : ""}">${r}${ordem}</button>`;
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
      <span class="pos">${l.posicao ?? "–"}${seta(l.var_posicao)}</span>
      <a class="camp" href="#campeao/${esc(slug(l.id))}"><img src="${esc(c.icone)}" alt="" loading="lazy"><span>${esc(pt(c))}</span>${selo}${marca}</a>
      ${seloTier(l.tier)}
      <span class="num">${fmt2(l.win)}</span><span class="num">${fmt2(l.pick)}</span><span class="num">${fmt2(l.ban)}</span>
    </div>`);
  }
  $("#tabela").innerHTML = html.join("");
}

// Um bloco por letra de tier (S+ a D), um por nível fora da escala ("Outros níveis") e "–" para tier vazio, retratos na ordem da posição.
function htmlGrade(linhas) {
  const outros = [...new Set(linhas.map((l) => l.tier).filter((t) => t != null && !TIERS[t]))].sort((a, b) => a - b);
  const grupos = new Map([...TIERS.keys(), ...outros, null].map((t) => [t, []]));
  for (const l of linhas) grupos.get(l.tier ?? null).push(l);
  return [...grupos].filter(([, ls]) => ls.length).map(([t, ls]) => {
    ls.sort((a, b) => (a.posicao ?? Infinity) - (b.posicao ?? Infinity));
    const retratos = ls.map((l) => {
      const c = dia.campeoes[l.id];
      const dica = `${pt(c)}: ${l.posicao ?? "–"}º na rota · ${fmt2(l.win)} vitória · ${fmt2(l.pick)} escolha · ${fmt2(l.ban)} ban`;
      // nome antes da imagem no HTML (o CSS põe a imagem em cima): o leitor de tela diz o nome e depois a seta
      return `<li><a class="retrato" href="#campeao/${esc(slug(l.id))}" title="${esc(dica)}">
        <span class="ret-nome">${esc(pt(c))}</span>
        <span class="ret-img"><img src="${esc(c.icone)}" alt="" loading="lazy">${seta(l.var_posicao)}</span></a></li>`;
    }).join("");
    const rotulo = t == null ? "Tier não informado" : TIERS[t] ? `Tier ${TIERS[t]}` : `Outros níveis: ${tituloTier(t)}`;
    return `<section class="faixa" style="--tc:${corTier(t)}" aria-label="${esc(rotulo)}">
      <div class="faixa-letra" aria-hidden="true" title="${esc(rotulo)}">${esc(letraTier(t))}</div>
      <ul class="faixa-retratos">${retratos}</ul></section>`;
  }).join("");
}

$("#tabela").addEventListener("click", (e) => {
  if (e.target.closest("a")) est.rolagem = scrollY; // ao voltar da página do campeão, volta para o mesmo ponto
  const b = e.target.closest("button[data-c]");
  if (!b) return;
  const c = b.dataset.c;
  // Tier e posição: menor é melhor, então crescente por padrão; taxas: maior primeiro.
  est.desc = est.ordem === c ? !est.desc : !["tier", "posicao"].includes(c);
  est.ordem = c;
  desenharTabela();
});
