function valor(campo, v) {
  if (campo === "componentes") return (v ?? []).map(nomeItem).join(" + ") || "nenhum";
  return String(v).replace(".", ",") + (ATRIB[campo]?.startsWith("%") ? "%" : "");
}

function desenharPatch() {
  const mud = [...vigia.mudancas].reverse().map((m) => {
    const linhas = m.tipo === "novo" ? ["Item novo"] : m.tipo === "removido" ? ["Item removido"]
      : Object.entries(m.campos).map(([k, [a, d]]) => `${(ROTULO[k] ?? k).replace(/^% /, "")}: ${esc(valor(k, a))} → ${esc(valor(k, d))}`);
    return `<div class="mud">${iconeItem(m.id)}<div><b>${esc(nomeItem(m.id))} · ${dataBR(m.data)}</b><ul>${linhas.map((l) => `<li>${l}</li>`).join("")}</ul></div></div>`;
  }).join("");
  const notas = vigia.notas.filter((n) => Object.keys(n.itens).length || Object.keys(n.campeoes || {}).length).map((n, k) => {
    const camps = Object.entries(n.campeoes || {}), its = Object.entries(n.itens);
    const contagem = [camps.length && `${camps.length} campeões`, its.length && `${its.length} itens`].filter(Boolean).join(" · ");
    const emIngles = [...camps, ...its].some(([, x]) => x.idioma === "en");
    return `<details class="nota"${k === 0 ? " open" : ""}>
      <summary>Atualização ${esc(n.patch)} <span>${dataBR(n.data)} · ${contagem}</span></summary>
      ${camps.map(([id, c]) => `<div class="mud">${linkCamp(id, iconeCamp(id))}${blocoCampeao(c, `<b>${linkCamp(id, esc(nomeCamp(id)))}</b>`)}</div>`).join("")}
      ${its.map(([id, x]) => `<div class="mud">${iconeItem(id)}<div><b>${esc(nomeItem(id))}</b>
        <ul>${x.linhas.map((l) => `<li>${esc(l)}</li>`).join("")}</ul></div></div>`).join("")}
      <div class="fonte"><a href="${esc(n.url)}" target="_blank" rel="noopener">Nota oficial completa</a>${emIngles ? " · parte do texto só existe em inglês" : ""}
        ${camps.length ? " · buff/nerf classificado automaticamente pelos números" : ""}</div>
    </details>`;
  }).join("");
  $("#patch").innerHTML = `
    <h2>Mudanças no catálogo (servidor CN)</h2>
    <div class="nota">${mud || `<div class="vazio">Nenhuma mudança detectada ainda. A comparação diária começou em 28/11/2026.</div>`}</div>
    <h2>Notas da atualização</h2>
    ${notas || `<div class="vazio">Notas indisponíveis.</div>`}`;
}
