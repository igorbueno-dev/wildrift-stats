// Contagem de visitas sem cookies (GoatCounter, proposta P1). Vazio = nada é carregado e o rodapé não fala de contagem.
// O código da conta do dono (igordsb.goatcounter.com); "" desliga.
const GOATCOUNTER = "igordsb";
if (GOATCOUNTER) {
  const s = document.createElement("script");
  s.async = true;
  // versão fixa com verificação de integridade: um arquivo alterado no servidor deles não roda aqui
  // (o navegador recusa e só a contagem para). Hash calculado do count.v4.js servido em 28/11/2026.
  s.src = "https://gc.zgo.at/count.v4.js";
  s.integrity = "sha384-nRw6qfbWyJha9LhsOtSb2YJDyZdKvvCFh0fJYlkquSFjUxp9FVNugbfy8q1jdxI+";
  s.crossOrigin = "anonymous";
  s.dataset.goatcounter = `https://${GOATCOUNTER}.goatcounter.com/count`;
  document.head.append(s);
  document.getElementById("visitas").hidden = false;
}

const ELOS = [["diamante", "Diamante+"], ["mestre", "Mestre+"], ["desafiante", "Desafiante"], ["pico", "Pico do Rift"]];
const ROTAS = [["topo", "Topo"], ["selva", "Selva"], ["meio", "Meio"], ["atirador", "Atirador"], ["suporte", "Suporte"]];
const TIPOS = [["", "Todos"], ["Attack", "Ataque"], ["Spell", "Magia"], ["Defence", "Defesa"], ["Support", "Suporte"], ["Active", "Botas"], ["Recommend", "Especial"]];
const ATRIB = {
  ad: "Dano de ataque", magicAttack: "Poder de habilidade", hp: "Vida", mp: "Mana", armor: "Armadura",
  magicBlock: "Resistência mágica", haste: "Aceleração de habilidade", attackSpeed: "% Vel. de ataque",
  critRate: "% Chance de crítico", armorPene: "Pen. de armadura", armorPeneRate: "% Pen. de armadura",
  magicPene: "Pen. mágica", magicPeneRate: "% Pen. mágica", moveSpeed: "Vel. de movimento",
  moveRate: "% Vel. de movimento", hpRegen: "% Regen. de vida base", mpRegen: "% Regen. de mana base",
};
const COLUNAS = [["tier", "Tier"], ["win", "Vitória"], ["pick", "Escolha"], ["ban", "Ban"]];
// nível de força da Tencent (0 = melhor) em letras; o critério exato não é publicado (proposta, S6)
const TIERS = ["S+", "S", "A", "B", "C", "D"];

// Ícones próprios de rota e elo (desenhados aqui, nada copiado). Rotas: o mapa com o caminho da rota em destaque.
const svg = (corpo) => `<svg class="ico" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">${corpo}</svg>`;
const MAPA = `<rect x="3" y="3" width="18" height="18" rx="3" stroke-width="1.2" opacity=".45"/>`;
const ICONE = {
  topo: svg(`${MAPA}<path d="M6 18V6h12" stroke-width="3"/>`),
  selva: svg(`${MAPA}<path d="M12 18c-4-1.5-5.5-5-4.5-9.5C11 9 13 12 12 18zm0 0c1.5-3.5 3.5-5.5 5-6"/>`),
  meio: svg(`${MAPA}<path d="M6.5 17.5l11-11" stroke-width="3"/>`),
  atirador: svg(`${MAPA}<path d="M6 18h12V6" stroke-width="3"/>`),
  suporte: svg(`<path d="M12 3l7 3v5c0 4.5-3 8-7 10-4-2-7-5.5-7-10V6z"/><path d="M12 8v7M8.5 11.5h7"/>`),
  diamante: svg(`<path d="M12 3l7 9-7 9-7-9z"/><path d="M5 12h14" opacity=".55"/>`),
  mestre: svg(`<path d="M4 18l-1-10 5 4 4-7 4 7 5-4-1 10z"/>`),
  desafiante: svg(`<path d="M12 3l2.6 5.6 6.1.7-4.5 4.2 1.2 6L12 16.5 6.6 19.5l1.2-6-4.5-4.2 6.1-.7z"/>`),
  pico: svg(`<path d="M2.5 20l7-12 4 6.5 2.5-4 5.5 9.5z"/><path d="M9.5 8V3.5l4 1.5-4 1.5"/>`),
};

const est = { elo: "diamante", rota: "topo", ordem: "posicao", desc: false, tipo: "", buscaItem: "", rolagem: 0, visao: "grade", radarElo: "diamante" };
let dia, itens, itensData, itemPorId, itemPorNome, buildPor = {}, idPorSlug = {};
const ABAS = ["campeoes", "radar", "itens", "patch"];
// "Kai'Sa" -> "kaisa"; campeão ainda sem nome em inglês (nome em chinês) usa o id, senão dois deles dividiriam o mesmo endereço
const slug = (id) => (dia.campeoes[id]?.nome ?? "").toLowerCase().replace(/[^a-z]/g, "") || id;
const linkCamp = (id, conteudo) => dia.campeoes[id] ? `<a href="#campeao/${esc(slug(id))}">${conteudo}</a>` : conteudo;
let vigia = { mudancas: [], notas: [], alertas: {} };
const ROTULO = { ...ATRIB, preco: "Preço", componentes: "Receita", nome_cn: "Nome (CN)" };
const dataBR = (d) => d ? d.split("-").reverse().join("/") : "?";
const nomeItem = (id) => (itemPorId[id] ? pt(itemPorId[id]) : `item ${id}`);
const iconeItem = (id) => (itemPorId[id] ? `<img src="${esc(itemPorId[id].icone)}" alt="" loading="lazy">` : "");
const TIPO = { buff: "▲ Buff", nerf: "▼ Nerf", ajuste: "◆ Ajuste" };
const nomeCamp = (id) => (dia.campeoes[id] ? pt(dia.campeoes[id]) : `campeão ${id}`);
const iconeCamp = (id) => (dia.campeoes[id] ? `<img src="${esc(dia.campeoes[id].icone)}" alt="" loading="lazy">` : "");
let mudCamp = {}; // id do campeão -> mudanças nas notas, da mais nova para a mais antiga
const DIAS_RECENTE = 30;

// texto de uma mudança de campeão nas notas: resumo da Riot e linhas por habilidade
function corpoMudanca(c) {
  const habs = c.mudancas.map((m) => `${m.titulo ? `<div class="hab">${esc(m.titulo)}</div>` : ""}<ul>${m.linhas.map((l) => `<li>${esc(l)}</li>`).join("")}</ul>`).join("");
  return `${c.resumo.length ? `<div class="resumo">${esc(c.resumo.join(" "))}</div>` : ""}${habs}`;
}

function blocoCampeao(c, cabecalho) {
  return `<div><div class="titulo">${cabecalho}<span class="selo ${c.tipo}" title="Classificação automática pelos números da nota">${TIPO[c.tipo]}</span></div>
    ${corpoMudanca(c)}</div>`;
}

const $ = (s) => document.querySelector(s);
const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
// duas casas em todo o site: com uma, 2,48% viraria "2,5%" ao lado de um corte "abaixo de 2,5%"
const fmt2 = (n) => n.toFixed(2).replace(".", ",") + "%";
const pt = (x) => x.nome_pt ?? x.nome;
// busca aceita o nome em português, em inglês ou em chinês
const buscavel = (x) => [x.nome_pt, x.nome, x.nome_cn].filter(Boolean).join(" ").toLowerCase();

// 0..5 = S+..D; vazio = "–"; outro nível (escala nova da Tencent?) aparece como N<valor>, nunca escondido
const letraTier = (t) => t == null ? "–" : TIERS[t] ?? `N${t}`;
const corTier = (t) => `var(--t${TIERS[t] ? t : 5})`;
const tituloTier = (t) => t == null ? "Tier não informado pela Tencent" : TIERS[t] ? `Tier ${TIERS[t]} (nível ${t} da Tencent)` : `nível ${t} da Tencent`;

function seloTier(t, estilo = "") {
  return `<span class="tier" style="--tc:${corTier(t)};${estilo}" title="${esc(tituloTier(t))}">${esc(letraTier(t))}</span>`;
}

function seloRecente(id) {
  return (mudCamp[id] || []).find((m) => (new Date(dia.data) - new Date(m.data)) / 864e5 <= DIAS_RECENTE);
}

// ▲/▼ e quanto mudou desde o dia anterior (positivo = melhorou). Nada sem dia anterior ou sem mudança.
function seta(v, unidade = ["posição", "posições"]) {
  if (!v) return "";
  const n = Math.abs(v), sobe = v > 0;
  return `<span class="var ${sobe ? "sobe" : "cai"}"><span aria-hidden="true">${sobe ? "▲" : "▼"}${n}</span>` +
    `<span class="sr-only">, ${sobe ? "subiu" : "caiu"} ${n} ${unidade[n > 1 ? 1 : 0]} desde o dia anterior</span></span>`;
}
