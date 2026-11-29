function mostrarLista() {
  document.title = "Radar do Rift";
  $("#campeao").hidden = true;
  document.querySelector("nav.abas").hidden = false;
  const aba = document.querySelector('nav.abas [aria-selected="true"]').dataset.aba;
  for (const id of ABAS) $("#" + id).hidden = id !== aba;
  lerHash();
  chips($("#elos"), ELOS, "elo", desenharTabela);
  chips($("#rotas"), ROTAS, "rota", desenharTabela);
  chips($("#visao"), VISOES, "visao", trocarVisao);
  desenharTabela();
  window.scrollTo(0, est.rolagem);
  est.rolagem = 0;
}

function rotear() {
  let h = "";
  try { h = decodeURIComponent(location.hash.slice(1)); } catch { /* "%" solto ou UTF-8 quebrado: mostra a lista */ }
  if (h.startsWith("campeao/")) mostrarCampeao(h.slice("campeao/".length));
  else mostrarLista();
}

document.querySelector("nav.abas").onclick = (e) => {
  const b = e.target.closest("button");
  if (!b) return;
  document.querySelectorAll("nav.abas button").forEach((x) => x.setAttribute("aria-selected", x === b));
  for (const id of ABAS) $("#" + id).hidden = b.dataset.aba !== id;
};

async function iniciar() {
  try {
    const [r1, r2] = await Promise.all([fetch("dados/ultimo.json"), fetch("dados/itens.json")]);
    if (!r1.ok || !r2.ok) throw new Error(`HTTP ${r1.status}/${r2.status}`);
    dia = await r1.json();
    const cat = await r2.json();
    itens = cat.itens;
    itensData = cat.data; // dia do catálogo; anterior ao ranking quando o catálogo ficou congelado (formato novo)
  } catch (e) {
    $("#info").textContent = `Não consegui carregar os dados (${e.message}).`;
    return;
  }
  itemPorId = Object.fromEntries(itens.map((x) => [x.id, x]));
  itemPorNome = {};
  for (const x of itens) itemPorNome[x.nome] ??= x;
  try {
    // builds são opcionais: se o arquivo faltar ou estiver quebrado, a tier list funciona igual
    const r = await fetch("builds.json");
    // mesma checagem do normalizar.py: builds.json é editado à mão, e uma entrada torta não pode quebrar a página
    const ok = (b) => b && typeof b.campeao === "string" && typeof b.rota === "string" && Array.isArray(b.itens)
      && b.itens.every((i) => typeof i === "string") && ["revisado", "nota"].every((k) => b[k] === undefined || typeof b[k] === "string");
    const lista = r.ok ? (await r.json()).builds : [];
    if (Array.isArray(lista)) for (const b of lista.filter(ok)) buildPor[`${b.campeao}|${b.rota}`] = b;
  } catch (e) { console.warn("builds.json:", e); }
  try {
    // vigia também é opcional: sem ele, só faltam a aba Patch e os alertas
    const r = await fetch("dados/vigia.json");
    if (r.ok) vigia = await r.json();
  } catch (e) { console.warn("vigia.json:", e); }
  try {
    // radar também é opcional; de outro dia (insights.py falhou hoje) não vale, os números contradiriam a página
    const r = await fetch("dados/radar.json");
    const x = r.ok ? await r.json() : null;
    if (x?.data === dia.data) radar = x;
  } catch (e) { console.warn("radar.json:", e); }
  for (const n of vigia.notas) // notas já vêm da mais nova para a mais antiga
    for (const [id, c] of Object.entries(n.campeoes || {})) (mudCamp[id] ??= []).push({ ...c, patch: n.patch, data: n.data, url: n.url });
  idPorSlug = Object.fromEntries(Object.entries(dia.campeoes).map(([id]) => [slug(id), id]));
  // patch atual = a nota oficial mais nova da Riot; o catálogo chinês só diz "7.3" (proposta, S7)
  const patch = vigia.notas[0]?.patch;
  if (patch) Object.assign($("#patch-atual"), { textContent: `Patch ${patch}`, hidden: false });
  $("#info").textContent = `dados de ${dataBR(dia.data)} · servidor chinês`;
  iniciarBusca();
  chips($("#tipos"), TIPOS, "tipo", desenharItens);
  $("#busca-i").oninput = (e) => { est.buscaItem = e.target.value; desenharItens(); };
  desenharItens();
  desenharPatch();
  desenharRadar();
  window.addEventListener("hashchange", rotear);
  rotear();
}
iniciar();
