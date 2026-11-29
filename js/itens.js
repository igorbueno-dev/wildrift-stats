function desenharItens() {
  const aviso = $("#aviso-catalogo");
  const congelado = itensData && dia && itensData < dia.data;
  aviso.hidden = !congelado;
  if (congelado) aviso.textContent = `Catálogo de ${dataBR(itensData)}: o catálogo da Tencent veio num formato que ainda não lemos, então preços e atributos podem estar desatualizados.`;
  const termo = est.buscaItem.trim().toLowerCase();
  const lista = itens.filter((x) => (!est.tipo || x.tipo === est.tipo) && (!termo || buscavel(x).includes(termo)));
  $("#lista-itens").innerHTML = lista.map((x) => {
    const atr = Object.entries(x.atributos).map(([k, v]) => {
      const pct = ATRIB[k]?.startsWith("%");
      return `<li><span>${ATRIB[k]?.replace(/^% /, "") ?? k}</span><b>+${String(v).replace(".", ",")}${pct ? "%" : ""}</b></li>`;
    }).join("");
    const comp = (x.componentes ?? []).map((id) => itemPorId[id]).filter(Boolean)
      .map((c) => `<img src="${esc(c.icone)}" alt="${esc(pt(c))}" title="${esc(pt(c))}" loading="lazy">`).join("");
    const en = x.nome !== pt(x) && x.nome !== x.nome_cn ? `<span class="preco">${esc(x.nome)} · </span>` : "";
    return `<article class="item">
      <div class="item-topo"><img src="${esc(x.icone)}" alt="" loading="lazy"><div><h3>${esc(pt(x))}</h3>${en}<span class="preco">${x.preco} de ouro</span></div></div>
      ${atr ? `<ul>${atr}</ul>` : ""}
      ${comp ? `<div class="comp">Receita: ${comp}</div>` : ""}
    </article>`;
  }).join("") || `<div class="vazio">Nenhum item encontrado.</div>`;
}
