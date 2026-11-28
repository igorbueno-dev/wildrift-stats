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
- GitHub Actions com cron diário (03h17 UTC, reserva 09h17) roda o script e faz commit em `raw/` e `dados/`.
- GitHub Pages serve `dados/ultimo.json`. Custo zero, sem servidor.
- **Saída**: 7 execuções verdes seguidas.
- **No ar (28/11/2026)**: repositório https://github.com/igorbueno-dev/wildrift-stats. O workflow `.github/workflows/coleta.yml` roda às 03h17 UTC com reserva às 09h17 (também dá para rodar na mão), salva o bruto antes de tudo, roda a autoverificação e só faz commit se algo mudou. A primeira execução manual passou. Pages: https://igorbueno-dev.github.io/wildrift-stats/dados/ultimo.json. Falta acumular 7 execuções verdes seguidas.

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
- **Status:** falta o plano de construção, que começa pelas suposições que o dono precisa revisar.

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
