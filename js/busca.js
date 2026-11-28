// Busca do cabeçalho: sugere campeões com retrato enquanto digita (combobox com listbox, padrão ARIA).
const MAX_SUGESTOES = 8;

function iniciarBusca() {
  const campo = $("#busca"), lista = $("#sugestoes"), status = $("#busca-status");
  let achados = [], ativo = -1;

  const fechar = () => {
    lista.hidden = true;
    status.textContent = "";
    campo.setAttribute("aria-expanded", "false");
    campo.removeAttribute("aria-activedescendant");
    ativo = -1;
  };
  const marcar = (i) => {
    ativo = i;
    lista.querySelectorAll("li").forEach((li, k) => li.setAttribute("aria-selected", k === i));
    if (i >= 0) campo.setAttribute("aria-activedescendant", `sug-${i}`);
    else campo.removeAttribute("aria-activedescendant");
  };
  const abrir = (id) => {
    campo.value = "";
    fechar();
    // o foco vai para o nome do campeão, para o teclado continuar de onde a página nova começa
    const focar = () => $("#campeao h1")?.focus({ preventScroll: true });
    const destino = `#campeao/${slug(id)}`;
    if (location.hash === destino) return focar();
    window.addEventListener("hashchange", focar, { once: true });
    location.hash = destino;
  };

  campo.oninput = () => {
    const termo = campo.value.trim().toLowerCase();
    if (!termo) return fechar();
    // quem começa com o termo vem antes de quem só contém o termo
    achados = Object.keys(dia.campeoes)
      .map((id) => [id, buscavel(dia.campeoes[id]), pt(dia.campeoes[id]).toLowerCase()])
      .filter(([, b]) => b.includes(termo))
      .sort((a, b) => (b[2].startsWith(termo) - a[2].startsWith(termo)) || a[2].localeCompare(b[2], "pt"))
      .slice(0, MAX_SUGESTOES).map(([id]) => id);
    lista.innerHTML = achados.length
      ? achados.map((id, k) => `<li role="option" id="sug-${k}" data-id="${esc(id)}" aria-selected="false">${iconeCamp(id)}<span>${esc(nomeCamp(id))}</span></li>`).join("")
      : `<li class="sem-sugestao" role="option" aria-disabled="true" aria-selected="false">Nenhum campeão encontrado.</li>`;
    status.textContent = achados.length ? `${achados.length} ${achados.length > 1 ? "campeões" : "campeão"}` : "Nenhum campeão encontrado";
    lista.hidden = false;
    campo.setAttribute("aria-expanded", "true");
    marcar(achados.length ? 0 : -1);
  };

  campo.onkeydown = (e) => {
    if (e.key === "Escape") { if (!lista.hidden) { e.preventDefault(); fechar(); } return; }
    if (lista.hidden || !achados.length) return;
    if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      e.preventDefault();
      const n = achados.length;
      marcar((ativo + (e.key === "ArrowDown" ? 1 : -1) + n) % n);
    } else if (e.key === "Enter" && ativo >= 0) {
      e.preventDefault();
      abrir(achados[ativo]);
    }
  };

  // mousedown em vez de click: o clique chegaria depois do blur que fecha a lista
  lista.onmousedown = (e) => {
    const li = e.target.closest("li[data-id]");
    if (!li) return;
    e.preventDefault();
    abrir(li.dataset.id);
  };
  campo.onblur = fechar;
  campo.onfocus = () => { if (campo.value.trim()) campo.oninput(); };
}
