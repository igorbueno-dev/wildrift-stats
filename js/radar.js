// Tela Radar e linhas da "Leitura rápida": tudo vem de dados/radar.json (insights.py); a página só desenha.
let radar = null; // só fica preenchido quando a data bate com a de ultimo.json (NOTAS.md)
const corte = (n) => String(n).replace(".", ",") + "%";
const pts = (n) => `${n > 0 ? "+" : ""}${n.toFixed(1).replace(".", ",")} pts`;

// Um bloco por lista: título, explicação com os cortes do próprio radar.json, números que justificam cada entrada.
const BLOCOS_RADAR = [
  { chave: "alto_elo", titulo: "Rende mais no alto elo",
    explica: (c) => `Vitória no Pico do Rift contra Diamante+, na mesma rota: ${String(c.alto_elo_dif).replace(".", ",")} pontos ou mais, com escolha de ${corte(c.alto_elo_pick)} ou mais nos dois. Não muda com o elo escolhido.`,
    sub: (x) => `${nomeElo("diamante")} ${fmt2(x.win_diamante)} → ${nomeElo("pico")} ${fmt2(x.win_pico)}`, valor: (x) => [pts(x.dif), "de vitória"] },
  { chave: "banido", titulo: "Banido sem precisar",
    explica: (c) => `Ban de ${corte(c.banido_ban)} ou mais e vitória abaixo de ${corte(c.banido_win)} na rota mais escolhida.`,
    sub: (x) => `vitória ${fmt2(x.win)} · escolha ${fmt2(x.pick)}`, valor: (x) => [fmt2(x.ban), "de ban"] },
  { chave: "joia", titulo: "Joia escondida",
    explica: (c) => `Vitória de ${corte(c.joia_win)} ou mais com escolha abaixo de ${corte(c.joia_pick)}.`,
    sub: (x) => `escolha ${fmt2(x.pick)}`, valor: (x) => [fmt2(x.win), "de vitória"] },
  { chave: "flexivel", titulo: "Flexível",
    explica: (c) => `Escolha de ${corte(c.flexivel_pick)} ou mais e vitória de ${corte(c.flexivel_win)} ou mais em ${c.flexivel_rotas} rotas ou mais, no mesmo elo.`,
    sub: (x) => x.rotas.map((r) => `${nomeRota(r.rota)}: vitória ${fmt2(r.win)}, escolha ${fmt2(r.pick)}`).join(" · "), valor: (x) => [`${x.rotas.length} rotas`, "fortes"] },
];
const CHIP_AMOSTRA = `<span class="selo amostra" title="Escolha baixa: o número oscila mais">amostra pequena</span>`;
const rotaRadar = (b, x) => b.chave === "flexivel" ? "" : `${ICONE[x.rota] ?? ""}${esc(nomeRota(x.rota))} · `;

// Entradas de um bloco no elo escolhido; "alto elo" é sempre Pico do Rift contra Diamante+.
const entradasRadar = (b, elo) => radar[b.chave].filter((x) => b.chave === "alto_elo" || x.elo === elo);

function desenharRadar() {
  const sec = $("#radar");
  if (!radar) {
    sec.innerHTML = `<div class="secao vazio">O radar ainda não está disponível para os dados de ${dataBR(dia.data)}.</div>`;
    return;
  }
  sec.innerHTML = `<div class="filtros"><div class="grupo seletor" id="radar-elos" role="group" aria-label="Elo"></div></div>
    ${BLOCOS_RADAR.map((b) => `<div class="secao"><h2>${b.titulo}</h2><p class="explica">${esc(b.explica(radar.cortes))}</p>
      <div data-bloco="${b.chave}"></div></div>`).join("")}
    <p class="resumo">"Amostra pequena" = escolha abaixo de ${corte(radar.cortes.amostra_pequena_pick)}: o número oscila mais.</p>`;
  chips($("#radar-elos"), ELOS, "radarElo", listasRadar);
  listasRadar();
}

// lista vazia por falta de dados (elo ainda não atualizado pela Tencent, reinício de temporada) não é "ninguém passa"
function semDadosRadar(b) {
  const tem = (elo) => dia.ranking.some((l) => l.elo === elo);
  const faltando = b.chave === "alto_elo" ? ["diamante", "pico"].filter((e) => !tem(e)) : (tem(est.radarElo) ? [] : [est.radarElo]);
  return faltando.length ? `Sem dados de ${faltando.map((e) => esc(nomeElo(e))).join(" e ")} hoje.` : "";
}

function listasRadar() {
  for (const b of BLOCOS_RADAR) {
    const ls = entradasRadar(b, est.radarElo);
    $(`#radar [data-bloco="${b.chave}"]`).innerHTML = ls.length ? `<ul class="radar-lista">${ls.map((x) => {
      const [v, rot] = b.valor(x);
      return `<li>${linkCamp(x.id, `<span class="radar-item">${iconeCamp(x.id)}
        <span class="radar-txt"><span class="radar-nome">${esc(nomeCamp(x.id))}</span>${x.amostra_pequena ? CHIP_AMOSTRA : ""}
          <span class="radar-sub">${rotaRadar(b, x)}${esc(b.sub(x))}</span></span>
        <span class="radar-valor"><b>${v}</b><span>${rot}</span></span></span>`)}</li>`;
    }).join("")}</ul>` : `<div class="vazio">${semDadosRadar(b) || `Nenhum campeão passa neste corte${b.chave === "alto_elo" ? "" : ` em ${esc(nomeElo(est.radarElo))}`} hoje.`}</div>`;
  }
}

// "Leitura rápida" do campeão no elo e rota escolhidos. Ban e flexível são do campeão no elo, valem em qualquer rota;
// "alto elo" vale em qualquer elo. Devolve "" quando não há nada a dizer.
function htmlLeitura(id, elo, rota, linha) {
  const itens = [], pequenaAqui = radar && linha && linha.pick < radar.cortes.amostra_pequena_pick;
  for (const b of radar ? BLOCOS_RADAR : []) {
    const x = entradasRadar(b, elo).find((x) => x.id === id && (!["alto_elo", "joia"].includes(b.chave) || x.rota === rota));
    if (!x) continue;
    const [v, rot] = b.valor(x);
    itens.push(`<li><b>${b.titulo}</b>${x.amostra_pequena && !(pequenaAqui && x.rota === rota && x.elo === elo) ? CHIP_AMOSTRA : ""}
      <span class="leitura-sub"><b class="leitura-num">${v}</b> ${rot} · ${rotaRadar(b, x)}${esc(b.sub(x))}</span></li>`);
  }
  if (pequenaAqui) // um aviso só; entrada desta mesma rota e elo não repete o selo
    itens.push(`<li><span class="selo amostra">amostra pequena</span><span class="leitura-sub">Só ${fmt2(linha.pick)} de escolha nesta rota em ${esc(nomeElo(elo))}: os números oscilam mais.</span></li>`);
  const recente = seloRecente(id), nota = vigia.notas[0];
  if (recente) {
    const m = recente.mudancas[0];
    const linha1 = m ? `${m.titulo ? `${m.titulo}: ` : ""}${(m.linhas[0] ?? "").replace(/^•\s*/, "")}` : recente.resumo[0] ?? "";
    itens.push(`<li><span class="selo ${recente.tipo}">${TIPO[recente.tipo]} na ${esc(recente.patch)}</span><span class="leitura-sub">${esc(linha1)}</span></li>`);
  }
  // sem "a atualização X não mudou Y": o vigia descarta campeão ainda sem nome em inglês e não relê notas guardadas,
  // então a ausência na nota não prova que não houve mudança
  return itens.length ? `<div class="secao leitura"><h2>Leitura rápida <span class="data">${esc(nomeRota(rota))} · ${esc(nomeElo(elo))}</span></h2>
    <ul>${itens.join("")}</ul></div>` : "";
}

$("#radar").addEventListener("click", (e) => { if (e.target.closest("a")) est.rolagem = scrollY; });
