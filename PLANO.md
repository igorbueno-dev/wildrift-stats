# Plano: estatísticas do Wild Rift (campeões, itens) via API

Pesquisa feita em 28/11/2026. As URLs abaixo foram testadas e responderam com dados de 27/11/2026.

## O que existe de verdade

A Riot **não tem API pública do Wild Rift**. Sites como wildriftfire e wr-meta usam os dados do **servidor chinês (Tencent)**, o único com estatísticas oficiais de ranqueada. O wildriftfire diz isso na própria página. A Tencent publica esses dados em JSON aberto, sem chave, usados pela página oficial `lolm.qq.com/act/a20220818raider/`.

| Dado | URL | Conteúdo |
|---|---|---|
| Ranking de campeões | `https://mlol.qt.qq.com/go/lgame_battle_info/hero_rank_list_v2` | `data[elo][rota]` → lista com win rate, pick rate (`appear_rate`), ban rate (`forbid_rate`), `strength_level`, `dtstatdate` |
| Um campeão, todos os elos | `https://mlol.qt.qq.com/go/lgame_battle_info/hero_rank_data_v2?hero_id=10001` | mesmos campos, mais `updated_at` |
| Lista de campeões | `https://game.gtimg.cn/images/lgamem/act/lrlib/js/heroList/hero_list.js` | 143 campeões: id, nome (chinês), rotas, ícones, `poster` com o nome em inglês (`Garen_0.jpg`) |
| Lista de itens | `https://game.gtimg.cn/images/lgamem/act/lrlib/js/equip/equip.js` | 186 itens: id, nome (chinês), preço, receita (`from`/`into`), atributos, ícone |

Códigos lidos no HTML da página oficial:
- **Elo**: `1` Diamante+, `2` Mestre+, `3` Desafiante (王者), `4` Pico do Rift (峡谷之巅). O `0` é o padrão da página e traz números diferentes do `1`; falta confirmar o que é.
- **Rota**: `1` meio, `2` topo, `3` atirador (bot), `4` suporte, `5` selva.
- Atualização: diária, por volta das 10h de Pequim (`updated_at: 2026-11-28 10:01`).

**O que falta**: build mais usada e win rate por item, por campeão. Nenhuma fonte documentada publica isso. Os sites populares ou mostram builds escritas por pessoas ou não dizem de onde tiram. Itens hoje = só catálogo (preço, atributos, receita), sem estatística de uso.

## Objetivo e definição de pronto

Um coletor diário que guarda o ranking de campeões e os catálogos, com nomes em inglês, e publica um JSON limpo que qualquer página consegue ler. Pronto quando:
1. Roda sozinho todo dia por 7 dias seguidos sem intervenção.
2. Todos os 143 campeões e 186 itens têm nome em inglês (ou estão numa lista de pendências explícita).
3. Uma página simples mostra tier list por elo e rota a partir desse JSON.

## Fases

### Fase 0: snapshot e validação (1 dia)
- Script (Python, só biblioteca padrão) que baixa 3 URLs (ranking, campeões, itens; o endpoint por campeão repete o ranking) e salva os bytes originais em `raw/AAAA-MM-DD/` (data dos dados). **Feito**: `coletar.py`, campos em `NOTAS.md`.
- Valida: `result == 0`, elos `0..4` e rotas `1..5` existem, `dtstatdate` é recente.
- Descobrir o significado do elo `0` e de `strength_level` e `*_bzc` comparando com a página oficial aberta no navegador.
- **Saída**: 1 snapshot salvo + um `NOTAS.md` com o significado de cada campo.
- **Primeiro passo concreto**: escrever `coletar.py` que baixa as 4 URLs para `raw/`.

### Fase 1: nomes em inglês (1 a 2 dias)
- Campeões: tirar o nome do `poster` (`Garen_0.jpg` → Garen). Corrigir exceções à mão num `nomes_campeoes.json`.
- Itens: não há campo em inglês. Montar `nomes_itens.json` à mão a partir do site oficial do Wild Rift ou de um wiki, casando pelo ícone e pelo preço. 186 itens, trabalho de algumas horas, feito uma vez e atualizado por patch.
- **Saída**: os dois arquivos de nomes, e o script avisa qualquer id novo sem nome.
- **Feito**: `nomes.py` resolve a maioria sozinho pelo Data Dragon da Riot (nome chinês do item no PC → inglês; campeão pelo id do pôster). O que sobra fica em `nomes_manual.json`. Resultado: 143/143 campeões, 174/186 itens. Os 12 pendentes são 4 itens sem fonte em inglês e 8 poções de modo especial.

### Fase 2: JSON normalizado + histórico (1 dia)
- Transformar o bruto em `dados/AAAA-MM-DD.json` e `dados/ultimo.json`: `{data, elo, rota, campeao, win, pick, ban, tier}`.
- Guardar todos os dias. O histórico é o que a fonte não dá: tendência de win rate entre patches.
- **Saída**: `ultimo.json` com 5 elos × 5 rotas preenchidos.
- **Feito**: `normalizar.py` gera `dados/AAAA-MM-DD.json` (pela data dos dados, não da coleta), `dados/ultimo.json` e `dados/itens.json` (catálogo com atributos já na escala certa). São 4 elos, não 5: o elo 0 ficou de fora porque o significado é desconhecido. Resultado: 730 linhas e 142 campeões em 27/11/2026.

### Fase 3: rodar sozinho, sem servidor (meio dia)
- GitHub Actions com cron diário (03h17 UTC, reservas 09h17, 15h17 e 21h17) roda o script e faz commit em `raw/` e `dados/`.
- GitHub Pages serve `dados/ultimo.json`. Custo zero, sem servidor.
- **Saída**: 7 execuções verdes seguidas.
- **No ar (28/11/2026)**: repositório https://github.com/igorbueno-dev/wildrift-stats. O workflow `.github/workflows/coleta.yml` roda às 03h17 UTC com reservas às 09h17, 15h17 e 21h17 (também dá para rodar na mão), salva o bruto antes de tudo, roda a autoverificação e só faz commit se algo mudou. A primeira execução manual passou. Pages: https://igorbueno-dev.github.io/wildrift-stats/dados/ultimo.json. Falta acumular 7 execuções verdes seguidas.

### Fase 4: página (1 a 2 dias)
- Uma página estática que lê `ultimo.json`: filtros de elo e rota, ordenação por win/pick/ban, ícones das URLs da Tencent (ou cópias locais, se o hotlink falhar).
- Página do item: atributos, preço, receita.
- **Feito**: `index.html` (sem dependências) com aba Tier list (elo, rota, busca, ordenação por tier/vitória/escolha/ban, link direto como `#pico/selva`) e aba Itens (tipo, busca, atributos, receita). Os ícones vêm direto da Tencent e carregaram todos (557/557). Testado em 375px e em tela larga, nos temas claro e escuro, sem rolagem horizontal e sem nome cortado nas 20 combinações de elo e rota.

### Fase 5 (decisão, não tarefa): builds por campeão
Só começa depois da Fase 4. Opções, da mais barata à mais cara:
1. Builds escritas à mão para os campeões que você joga.
2. Investigar se o app oficial chinês (掌上英雄联盟) expõe builds por campeão, olhando as requisições do próprio app no seu aparelho.
3. Desistir de estatística de build e mostrar só win/pick/ban, que é o que a fonte oficial oferece.

**Vigia de patch (feito em 28/11/2026)**: `vigia.py` roda todo dia depois da coleta. Ele compara o catálogo de itens com o do dia anterior, lê as notas oficiais (94 notas, 57 com itens, do 4.2b ao 7.3g) e marca para revisão as builds com item alterado depois da data `revisado`. Na página, a aba Patch mostra tudo isso e as builds afetadas aparecem com a marca "revisar". Não existe fonte pública de taxa de vitória ou de uso por item.
Também extrai as mudanças de campeão de cada nota (732 em 76 notas). O vigia classifica cada uma como buff, nerf ou ajuste comparando os números antes e depois; em recarga e custo, subir conta como nerf. Na tier list, quem mudou nos últimos 30 dias ganha um selo ▲/▼/◆.

**Página do campeão**: clicar no campeão (na tier list ou nas notas) abre `#campeao/<nome>`, com estatísticas de hoje por rota e elo, build(s) e o histórico completo nas notas (3 últimas mudanças abertas, o resto recolhido). O botão voltar do navegador devolve para a tier list na mesma posição.

**Escolhido: opção 1.** `builds.json` tem builds escritas à mão para os 3 campeões mais escolhidos de cada rota (Diamante+, 27/11/2026), 15 no total. É um rascunho: os itens saem do catálogo atual, mas não foram conferidos no patch 7.3. Na página, o campeão com build mostra uma marca e abre os 6 itens com um clique. `normalizar.py` avisa sobre nomes de campeão ou item que não existem, sem travar a coleta.

## Próxima etapa: Radar do Rift

Proposta aceita em 28/11/2026, com as cinco escolhas recomendadas. Pesquisa, telas e decisões em `docs/product/proposal.html`. O site passa a explicar o meta com números, em português, grátis e sem anúncio.
- **Fase 1:** fundamentos que os concorrentes já resolvem (destaque no topo do campeão, abas de rota e elo, setas de mudança desde ontem, patch e data em todas as telas, tier list em grade de retratos, busca no cabeçalho, build em ordem com preço), tela Radar (quatro listas), "Leitura rápida" na página do campeão, clareza dos dados e contagem de visitas sem cookies.
- **Fase 2:** tela Efeito do patch, gráfico diário na página do campeão e tela de quem mais sobe e cai, quando houver dias de coleta suficientes.
- **Status:** plano aceito pelo dono em 28/11/2026 ("Aceito, pode construir"): suposições S1–S8 como estão, P1 GoatCounter, P2 cortes sugeridos, P3 letras S+ a D (`docs/product/proposal.html` § 10). Fases 1a e 1b publicadas em 28/11/2026, depois das revisões 007–017; aguardando a prévia do dono. Próxima: fase 1c.

### Plano de construção (para quem constrói)

Origem de cada requisito: **[visto]** em uso pelos concorrentes, **[pedido]** pelo dono, **[suposto]** por mim. Horas são estimativas de construção.

**Arquitetura (decisão do agente, [suposto]):** os insights são calculados em Python, no workflow (`normalizar.py` ou um `insights.py` novo), e gravados em `dados/*.json`; a página só desenha. Assim cada regra tem teste no `--teste` e a página continua sem dependências. `index.html` passa a carregar `css/site.css` e `js/*.js` (sem etapa de build), porque vai crescer bem além das 457 linhas de hoje.

**Fase 1a: fundamentos (16–20 h).** Começa logo, com os dados que já existem.
| Etapa | O que | Arquivos | Horas | Origem |
|---|---|---|---|---|
| 1 | Separar CSS e JS do `index.html`, sem mudar o visual | `index.html`, `css/site.css`, `js/` | 2 | [suposto] |
| 2 | Cabeçalho com marca, patch (última nota da Riot, lida de `dados/vigia.json`; o catálogo CN só diz "7.3") e data dos dados em todas as telas; busca com retrato | `js/` | 3–4 | [visto] |
| 3 | Variação desde o dia anterior (posição e tier) calculada em Python e mostrada como seta na tier list | `normalizar.py` (`variacao` por linha, comparando com o arquivo do dia anterior), `js/` | 3 | [visto] |
| 4 | Tier list em grade de retratos por tier (S+ a D), alternável com a tabela; ícones próprios de rota e elo em SVG | `js/`, `css/` | 4–5 | [visto] |
| 5 | Página do campeão: destaque (retrato grande, tier, selo do último patch, blocos de vitória/escolha/ban com posição e seta), abas de rota e seletor de elo, build em ordem com preço por item e total, notas de patch recolhidas | `js/`, `css/` | 4–5 | [visto] + [pedido] |

**Fase 1b: insights e medição (10–14 h).**
| Etapa | O que | Arquivos | Horas | Origem |
|---|---|---|---|---|
| 6 | Radar calculado em Python: rende mais no alto elo, banido sem precisar, joia escondida, flexível; marca de amostra pequena | `insights.py` → `dados/radar.json`, workflow | 4 | [suposto], lacuna E5/E16 |
| 7 | Tela Radar | `js/` | 3–4 | [suposto] |
| 8 | "Leitura rápida" na página do campeão (insights dele + último patch) | `js/` | 2–3 | [suposto] |
| 9 | Contagem de visitas sem cookies + linha de privacidade no rodapé | `index.html` | 1–2 | [pedido] (D3) |

**Fase 2: tempo (16–24 h).** Começa quando houver pelo menos 10 dias de coleta e um patch depois deles.
| Etapa | O que | Horas | Origem |
|---|---|---|---|
| 10 | Efeito do patch calculado em Python (média 5 dias antes e depois, "sem efeito claro" abaixo da oscilação normal) → `dados/efeito_patch.json` | 5–7 | [suposto], lacuna E5 |
| 11 | Tela Efeito do patch | 3–4 | [suposto] |
| 12 | Gráfico diário na página do campeão, com patches marcados | 4–6 | [visto] |
| 13 | Tela de quem mais sobe e cai | 4–6 | [visto] |

**Fase 1c: alcance orgânico (13–19 h, custo zero).** Pedida pelo dono em 28/11/2026; vem antes da fase 2. Detalhe, política da Riot e escada de renda: `docs/product/proposal.html` § 11. Decisões aceitas ("Aceito as três"): publicar pelo GitHub Actions (trocar a fonte do Pages com o "vai" do dono na publicação da 1c), renda só com anúncio passivo a partir do degrau 2, domínio sem marca da Riot só no degrau 2.
| Etapa | O que | Horas |
|---|---|---|
| 14 | `paginas.py`: HTML de verdade por campeão, Radar, itens e patches recentes, com o conteúdo principal no HTML e o JS por cima; endereços com caminho, links "#" antigos continuam valendo | 5–7 |
| 15 | Título, descrição e prévia de compartilhamento por página, com os números do dia (sem palavras-chave de marca, política da Riot) | 2–3 |
| 16 | `sitemap.xml` e `robots.txt` diários | 1 |
| 17 | Compartilhar / copiar link em cada insight | 2 |
| 18 | Publicação pelo GitHub Actions, sem commit diário das páginas | 2–3 |
| 19 | Ícones no próprio site e aviso de fã exigido pela Riot | 1–2 |
| 20 | Marcação de verificação do Google Search Console (cadastro do dono) | 0,5 |

**Total:** 55–77 h (fase 1a 16–20, fase 1b 10–14, fase 1c 13–19, fase 2 16–24).

**Verificação e revisões**
- Cada etapa: `--teste` dos scripts tocados (regra nova = caso novo) e conferência no navegador. As medidas são: largura 375 px e de computador, temas claro e escuro, nenhum nome cortado nas 20 combinações de elo e rota, nenhuma rolagem lateral, console sem erro.
- Etapas ficam em commit local. **Cada fase fecha com uma rodada de revisão independente sobre todos os commits da fase**, rodadas até ficar limpa, e só então o push (que publica o site).
- Depois do push de cada fase: o dono confere o site publicado (roteiro de 15 minutos com o que olhar).

**Primeiro uso real:** fim da fase 1a, para o dono. Fim da fase 1b, para chamar jogadores e criadores e começar o teste de H1 (`docs/product/proposal.html` § 9).

**Testes que tocam o mundo real (só com o "vai" do dono):** criar a conta do serviço de contagem de visitas (P1); divulgar o link para criadores e comunidades. Nenhum teste escreve em produção além do próprio push.

**Critérios de aceite**
- Fase 1a: todas as telas mostram patch e data. A tier list mostra a seta desde ontem a partir do segundo dia de dados e tem a visão em grade. A página do campeão abre com o destaque e as abas de rota/elo, e mostra a build em ordem com preço. Tudo isso passando nas medidas de navegador acima, com revisão limpa.
- Fase 1b: `dados/radar.json` gerado no workflow, com um teste para cada regra. A tela Radar e a "Leitura rápida" leem esse arquivo. Visitas contadas sem cookies, e o rodapé diz isso.
- Fase 2: o efeito do patch aparece para o primeiro patch com 5 dias de dados antes e depois. Campeão com mudança menor que a oscilação normal aparece como "sem efeito claro". O gráfico diário marca os patches.

## Pendências aceitas da revisão independente

Achados de gravidade baixa, registrados com o motivo de esperar e o que os traz de volta.
| Rodada | Achado | Por que espera | Retomar quando |
|---|---|---|---|
| 004 | Mudança de catálogo datada pelo dia seguinte à pasta; erra se a Tencent atrasar ~20 h | Só troca a data de um alerta, não bloqueia nada | um alerta de "revisar" aparecer ou faltar no dia errado |
| 004 | Dia cujo catálogo falhou nas 4 execuções fica incompleto e fora de `dados/`, sem aviso | Exige 4 falhas da CDN no mesmo dia; os bytes do ranking ficam guardados | aparecer uma pasta `raw/` incompleta |
| 004 | Endereço ou formato novo do catálogo deixa a coleta vermelha todo dia até mudar o código | É barulhento (e-mail todo dia); a correção natural é ajustar o código | a primeira vez que acontecer |
| 004 | Posição vazia aparece como "null" na tabela | Entra na fase 1a, que reescreve a página | merge da fase 1a |
| 005 | Resposta parcial dos elos 2–4 **vazios** (Diamante+ completo) às 03h17 vira o registro permanente do dia | Exige uma falha parcial da Tencent justo no horário da coleta. (Elos altos atrasados já são tratados desde a rodada 012: cada reserva que traz linhas válidas novas do dia grava `ranking-completo-<data e hora>.json`, e a normalização monta cada lista com a versão que tem mais linhas dela. Uma resposta com elos **vazios** não traz linha nova, então o dia só se completa se uma reserva posterior trouxer esses elos.) | a primeira vez que um dia guardado tiver elos altos vazios e o dia seguinte não |
| 005 | (revisor discorda da gravidade da linha de catálogo acima: para ele é sério, porque congela a tier list) | Mantido baixo: a falha é visível todo dia e exige mudar o endereço no código de qualquer jeito | a primeira vez que o catálogo mudar de endereço ou formato |
| 015 | Resposta com linha nova é pulada (só aviso) se `ranking-completo-<data e hora>.json` já existir | Exige duas coletas no mesmo segundo na mesma pasta; as execuções do workflow são em fila | aparecer o aviso "já existe" num log |
| 015 | Elos altos ainda atrasados depois da reserva das 21h17 ficam fora de `dados/` daquele dia (os bytes ficam em `raw/` do dia seguinte) | Exige a Tencent atrasar os elos altos mais de ~19 h; nada se perde, dá para reprocessar | o aviso "elos altos ainda em data anterior" aparecer às 03h17 de dois dias seguidos |
| 015 | No empate de linhas entre versões do dia, a lista da versão mais nova vence, mesmo com tier vazio | Para um mesmo dia a Tencent repete os números; precisa uma versão pior do mesmo tamanho | um dia com "–" no tier onde a versão anterior tinha tier |
| 016, 017 | Radar casado com o dia só pela data: se o `insights.py` falhar depois de uma reserva completar o dia, qualquer lista do Radar fica com o cálculo antigo ("nenhum campeão passa" onde alguém passa, ou "banido" que já não cumpre o corte) até a próxima execução verde | Exige o radar falhar justo na reserva que completa o dia; a execução fica vermelha e avisa | uma execução com o passo do radar vermelho |
| 016 | "Sem dados" do Radar olha o elo inteiro, não cada rota: Pico com algumas rotas vazias diz "nenhum campeão passa" | Só no reinício de temporada ou no meio da atualização da Tencent | o primeiro reinício de temporada |
| 016, 017 | Campeão sem nome em inglês quando a nota do patch sai perde essa mudança de vez (selo, histórico e aba Patch), porque o vigia não relê nota guardada; só volta subindo `LEITOR` no `vigia.py` | Exige campeão novo ou exclusivo do Wild Rift sem nome no dia da nota; aparece como aviso no log | o próximo campeão novo, ou um patch com campeão fora do `nomes_campeoes.json` |

## Riscos

| Risco | Mitigação |
|---|---|
| Tencent muda ou fecha a URL (não é documentada) | Validação da Fase 0 roda todo dia e falha o Action com erro claro. Bytes brutos guardados permitem reprocessar. |
| Servidor chinês ≠ meta do Brasil/global | Mostrar na página "dados do servidor CN, Diamante+". É a mesma limitação de todos os sites. |
| Bloqueio por excesso de requisições | 4 requisições por dia, com User-Agent comum. Nunca em loop. |
| Termos de uso | Usar só os JSON públicos da Tencent, não raspar wildriftfire/wr-meta. Uso pessoal e não comercial até ler os termos da Tencent. |
| Campeão ou item novo sem nome em inglês | Script lista pendências e não quebra; aparece com o nome chinês até ser mapeado. |
| Campos de significado incerto (`bzc`, elo `0`) | Não exibir até a Fase 0 confirmar. |

## Métricas de sucesso
- 7 dias seguidos de coleta sem falha.
- `dtstatdate` em `ultimo.json` nunca com mais de 2 dias de atraso.
- 0 ids sem nome em inglês depois de cada patch (ou pendências listadas em menos de 24h).
- Os win rates da sua página batem com a página oficial da Tencent no mesmo dia (conferir 5 campeões ao acaso).

## Referências
- Página oficial CN: https://lolm.qq.com/act/a20220818raider/index.html
- wildriftfire, explica a origem dos dados: https://www.wildriftfire.com/stats
- Projeto que retransmite o mesmo JSON: https://github.com/gun2ya/wild-friends-statistics
- Projeto com dados de campeões que cita o endpoint: https://github.com/ry2x/WildRift-Champs
