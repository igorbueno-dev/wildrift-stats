# AGENTS.md

Instruções para todo agente que trabalha neste repositório. O Claude Code lê este arquivo porque não existe `CLAUDE.md` no projeto; se um dia criar um, a primeira linha dele precisa ser `@AGENTS.md`.

Duas seções. **A seção 1 é como construímos** (mecânica reaproveitável). **A seção 2 é este produto.** Em conflito, a seção 1 vence na mecânica e a 2 no produto. O que nenhuma diz segue o padrão das skills; onde elas também calam, decida e diga no resumo. **Antes de cada tarefa nova, ache seu momento no § 1.5 e abra o que a linha manda.**

---

# 1. Como construímos

## 1.1 Stack

Python 3.9+ só com biblioteca padrão (`coletar.py`, `normalizar.py`, `vigia.py`, `nomes.py`) · página estática sem dependências (`index.html`) · GitHub Actions (coleta 03h17 UTC, reservas 09h17/15h17/21h17) · GitHub Pages servindo o `main`. Sem banco, sem login, sem servidor.

## 1.2 Testes e entrega

- **Cada script tem `--teste` (autoverificação com `assert`).** Lógica nova ou bug corrigido ganha um caso ali, que falha antes da correção. O workflow roda os três `--teste` após salvar o bruto.
- **Leia o código de saída no log, não a notificação.**
- **Todo push no `main` publica no ar** (Pages). Por isso vale a linha "publicar" do § 1.5.
- O vigia nunca derruba a coleta: falha de rede vira aviso e mantém o que já tinha.

## 1.3 Escolhas do dono e pacotes instalados

Padrões das skills valem. Desvios, nas palavras do dono:
- `2026-11-28` Repositório público com Pages ("Sim, público + Pages").
- `2026-11-28` Nomes em português com a tradução oficial da Riot, não tradução própria ("não traduzido mas com a tradução nativa do lol"). Fonte: Data Dragon `pt_BR` e notas oficiais pt-BR (ver `NOTAS.md`).
- `2026-11-28` Menos poluição visual: detalhe do campeão em página própria, não dentro da tier list.
- Fontes de dados: só JSON públicos da Tencent e páginas oficiais da Riot; não raspar sites de terceiros (wildriftfire, wr-meta etc.).
- `2026-11-28` Proposta "Radar do Rift" aceita ("Aceito as recomendadas"): público brasileiro Diamante+, grátis e sem anúncio, medir uso sem cookies. Decisões: `docs/product/proposal.html` § 8.

Revisor: o padrão do `independent-review` (outra família de modelo; sem ela, uma sessão nova do mesmo modelo). **Precedência: instrução do dono na sessão > este arquivo > instruções do usuário > padrões das skills.**

Pacotes instalados (Claude Code, `.claude/settings.json`): product, ai-shipping, agent-teams, agent-harness, app-stack (product-engineering) e os pm-* (pm-skills). Atualizam sozinhos.

## 1.4 Regras de trabalho

- Leia este arquivo antes do primeiro plano. **Sem narração passo a passo:** planeje, construa, resuma uma vez.
- **Rode `git pull --rebase` antes de editar e antes de cada push.** O robô do workflow faz commit todo dia. (`2026-11-28`: um `git pull --rebase` falhou com arquivos modificados; o commit precisa vir antes do pull.)
- **Mensagens de commit via heredoc (`git commit -F -`), nunca `-m "…"`.** Sem linha de autoria.
- Testes e linhas de doc entram na mesma mudança. Doc que discorda de código que você não mexeu: diga no resumo; o dono escolhe o lado.
- Peça o "vai" do dono antes de algo público ou irreversível que ele não pediu: criar repositório, mudar visibilidade, apagar dados publicados.
- No Windows, `python -I` não importa os módulos locais; `vigia.py` e `normalizar.py` importam outros scripts: rode sem `-I`.

## 1.5 O que abrir quando

| Quando você está… | A regra fácil de esquecer | Abrir |
|---|---|---|
| começando uma sessão ou planejando | `git pull --rebase`; o status está no plano; o porquê do produto, na proposta | `PLANO.md` · `docs/product/proposal.html` |
| mexendo em `coletar.py`, `normalizar.py`, `vigia.py` ou `nomes.py` | Rode o `--teste` de cada um que tocou; caso novo no `teste()`; o formato dos dados não muda sem atualizar `NOTAS.md` | `NOTAS.md` (campos e escalas) |
| interpretando um campo da Tencent ou das notas da Riot | Campo marcado "desconhecido" não aparece na página | `NOTAS.md` |
| patch novo, campeão ou item novo, nome errado | Rode `python nomes.py`; correções vão em `nomes_manual.json` com a fonte na lista `_notas` | `NOTAS.md` § Nomes |
| editando `builds.json` | Nomes de item em inglês; atualize `revisado` (AAAA-MM-DD); `normalizar.py` avisa nome errado | `builds.json` (`_notas`) |
| mexendo nas telas (`index.html`) ou num mock delas | Aplique `ui-design`. Confira em 375px e na tela larga, tema claro e escuro: sem rolagem lateral, nenhum nome cortado nas 20 combinações elo × rota, console sem erro. Pré-visualização: `.claude/launch.json` ("site") | a skill `ui-design` |
| **publicando** (push no `main`) — "manda pro ar" é esta linha | Revisão independente limpa cobrindo tudo que o push adiciona; depois confira o build do Pages e abra o site publicado | a skill `independent-review` · a skill `release-gate` |
| mexendo no workflow (`.github/workflows/coleta.yml`) | Rode na mão (`gh workflow run coleta.yml`) e leia o log; o bruto é salvo antes de tudo e o vigia nunca derruba a coleta | `README.md` |
| corrigindo um bug | Teste que falha antes da correção, no `teste()` do script ou conferido no navegador | o script afetado |
| delegando trabalho ou rodando revisão | Quem escreveu não revisa o próprio trabalho | a skill `delegation` · a skill `independent-review` |
| adiando algo | Toda pendência tem motivo e gatilho de retomada | `PLANO.md` |
| editando este arquivo, ou depois de um erro que ele deveria ter evitado | Corrija na hora, com data e o que aconteceu; regra que depende de memória vira código | a skill `agent-instructions` |

Este arquivo tem orçamento de palavras em `budgets.json`, conferido por `scripts/check_budgets.py` no workflow. Uma entra, uma sai.

---

# 2. Este produto: Wild Rift Stats

## 2.1 O que é

Site pessoal com a tier list diária de ranqueada do Wild Rift (win/pick/ban por elo e rota, servidor chinês), catálogo de itens, mudanças de patch e página por campeão com estatísticas, build escrita à mão e histórico de buffs e nerfs.

## 2.2 Usuários

O dono, em português. Público e anônimo (Pages), sem conta.

## 2.3 Fora do escopo

Estatística de uso ou vitória por item (não há fonte pública), dados de outros servidores, partidas individuais, contas de jogador.

## 2.4 Restrições dos dados

`raw/` guarda os bytes como vieram e nunca é reescrito. `dados/AAAA-MM-DD.json` usa a data dos dados da Tencent (`dtstatdate`). O elo `0` e os campos `*_bzc`/`*_float` têm significado desconhecido e ficam fora da página.

## 2.5 Status

No ar desde 28/11/2026 com coleta diária, vigia de patch e páginas de campeão. Aguardando 7 coletas agendadas seguidas e uma semana de uso antes da próxima rodada. Detalhes: `PLANO.md`.
