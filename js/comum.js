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

const est = { elo: "diamante", rota: "topo", ordem: "posicao", desc: false, tipo: "", buscaItem: "", rolagem: 0 };
let dia, itens, itemPorId, itemPorNome, buildPor = {}, idPorSlug = {};
const ABAS = ["campeoes", "itens", "patch"];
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

function blocoCampeao(c, cabecalho) {
  const habs = c.mudancas.map((m) => `${m.titulo ? `<div class="hab">${esc(m.titulo)}</div>` : ""}<ul>${m.linhas.map((l) => `<li>${esc(l)}</li>`).join("")}</ul>`).join("");
  return `<div><div class="titulo">${cabecalho}<span class="selo ${c.tipo}" title="Classificação automática pelos números da nota">${TIPO[c.tipo]}</span></div>
    ${c.resumo.length ? `<div class="resumo">${esc(c.resumo.join(" "))}</div>` : ""}${habs}</div>`;
}

const $ = (s) => document.querySelector(s);
const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const fmt = (n) => n.toFixed(1).replace(".", ",") + "%";
const pt = (x) => x.nome_pt ?? x.nome;
// busca aceita o nome em português, em inglês ou em chinês
const buscavel = (x) => [x.nome_pt, x.nome, x.nome_cn].filter(Boolean).join(" ").toLowerCase();

function seloTier(t, estilo = "") {
  return t == null ? `<span class="tier" style="--tc:var(--t5);${estilo}" title="Tier não informado pela Tencent">–</span>`
    : `<span class="tier" style="--tc:var(--t${t});${estilo}">T${t}</span>`;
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
