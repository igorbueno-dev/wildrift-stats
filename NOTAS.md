# Notas: campos dos dados da Tencent

Snapshot de referência: `raw/2026-11-27/` (dados de `dtstatdate = 20261127`).

**Pastas de `raw/`:** o nome é a data dos dados que a Tencent informa (`dtstatdate`), não a data da coleta. Uma pasta com os três arquivos nunca é reescrita; a execução seguinte que recebe a mesma data não faz nada, a não ser que essa data tenha mais de 2 dias (Tencent congelada): aí a execução falha e manda e-mail. Ao normalizar, linha repetida (mesmo elo, rota e campeão) fica só a primeira, com aviso; o bruto não muda. Fora do Diamante+, linhas de outra data ou com valor inválido são descartadas pelo `normalizar.py` com aviso; item do catálogo com campo inválido também, menos tipo e ícone, que viram texto vazio (com aviso quando passam do limite abaixo). Se os elos altos vierem 1–2 dias atrás do Diamante+ (Tencent no meio da atualização), o dia é guardado assim mesmo, com aviso. Cada reserva que trouxer alguma linha válida do dia (elo, rota, campeão) que nenhuma versão guardada tem grava `ranking-completo-<AAAA-MM-DDTHHMMSSZ>.json` na mesma pasta (nada é reescrito); o `normalizar.py` monta cada lista (elo, rota) com a versão que tem mais linhas válidas dela. Se mais de 5% dos itens (mínimo 5) forem inválidos, é formato novo: `dados/itens.json` fica como estava e o vigia pula o dia, em vez de publicar um catálogo vazio. Resposta recusada pela validação (ou download cortado) vai para `raw/_rejeitado/<hora UTC>/`, com os catálogos do mesmo momento, e não entra nos dados publicados. O catálogo de itens de uma pasta foi baixado no dia seguinte à data dela; o vigia data as mudanças de item por esse dia.
Legenda: **confirmado** = lido no código da página oficial ou conferido nos dados; **provável** = inferido dos dados, falta prova.

## ranking.json (`hero_rank_list_v2`)

Formato: `data[elo][rota]` → lista de linhas, uma por campeão naquela rota.

| Campo | Significado | Status |
|---|---|---|
| elo `1` `2` `3` `4` | Diamante+, Mestre+, Desafiante (王者), Pico do Rift (峡谷之巅) | confirmado (HTML da página) |
| elo `0` | não é usado pela página oficial: ela abre no `1` (o comentário "padrão 0 = Diamante+" no JS está desatualizado). Números diferentes do `1`. | **desconhecido**, não exibir |
| rota `1` `2` `3` `4` `5` | meio, topo, atirador (bot), suporte, selva | confirmado (HTML da página) |
| `hero_id` | chave para `campeoes.json` → `heroList[hero_id]` | confirmado |
| `win_rate` / `win_rate_percent` | taxa de vitória (0.51 / "51.09") | confirmado (a página exibe o `_percent`) |
| `appear_rate` | taxa de escolha: fração das partidas em que o campeão aparece naquela rota. A soma por rota dá ~1,7 (2 jogadores por rota, campeões raros fora da lista). | confirmado (exibido); interpretação provável |
| `forbid_rate` | taxa de banimento | confirmado (exibido) |
| `strength` | posição de força dentro da rota, 1 = mais forte | provável (vai de 1 a N sem buracos na rota) |
| `strength_level` | faixa de tier: `0` (melhor, ~T0) a `5` (pior). Na rota topo Diamante+: 0 = posições 1-2, 1 = 3-6, 2 = 7-11, 3 = 12-18, 4 = 19-25, 5 = 26+ | provável |
| `win_bzc` / `appear_bzc` / `forbid_bzc` | posição no ranking daquela taxa. A ordem bate com a taxa dentro da rota, mas os números passam do tamanho da rota (ex.: até 115) e se repetem, então o escopo não é a rota. | provável, escopo **desconhecido**, não exibir |
| `*_rate_float` | variação, provavelmente em relação ao dia anterior (valores como -5, 0, 13) | **desconhecido**, não exibir; dá para calcular a variação real com o nosso histórico |
| `dtstatdate` | dia a que os dados se referem (AAAAMMDD) | confirmado |
| `weight` | sempre `"0"` no snapshot | ignorar |

A página oficial não usa `strength`, `strength_level`, `*_bzc` nem `*_float`. Ela só mostra win/pick/ban e ordena por win rate.

## campeoes.json (`hero_list.js`)

`heroList[heroId]`: `name` (chinês), `title`, `roles`, `lane`, `avatar`, `card`, `poster` (o arquivo traz o nome em inglês: `Posters/Garen_0.jpg`), `alias` (pinyin), `difficultyL`, `damage`, `surviveL`, `assistL`. Também tem `version` e `fileTime` no topo.
143 campeões no ranking. Cerca de 137 a 141 aparecem em cada elo (ranking só lista os que têm amostra).

## itens.json (`equip.js`)

`equipList[]`: `equipId`, `name` (chinês), `iconPath`, `from` (componentes), `into`, `type`, `level`, `price`, `description`, atributos numéricos (`ad`, `magicAttack`, `armor`, ...). 186 itens.
Os atributos vêm em escala interna. Conferido contra a descrição de todos os 186 itens (363 valores, 0 divergências):
- **÷10000** (valor fixo): `ad`, `hp`, `armor`, `magicBlock`, `magicAttack`, `mp`, `armorPene`, `magicPene`. Ex.: `ad: 750000` = +75 AD.
- **÷100** (porcentagem): `attackSpeed`, `critRate`, `armorPeneRate`, `magicPeneRate`, `moveRate`, `hpRegen`/`mpRegen` (% da regeneração base).
- **÷100** (velocidade fixa): `moveSpeed` (`4500` = +45).
- O campo `cd` vem sempre 0. A aceleração de habilidade só aparece no texto (`冷却 +N 技能急速`) e o `normalizar.py` tira ela de lá como `haste`.
- `ductRate` (4 itens): significado desconhecido, ignorado.

## Formato limpo (`dados/`, Fase 2)

`ultimo.json` / `AAAA-MM-DD.json`:
```json
{"data": "2026-11-27", "fonte": "...",
 "campeoes": {"10001": {"nome": "Garen", "icone": "https://..."}},
 "ranking": [{"elo": "diamante", "rota": "topo", "id": "10001",
              "win": 51.48, "pick": 12.84, "ban": 2.47, "tier": 1, "posicao": 5,
              "var_posicao": 2, "var_tier": 0}]}
```
- `elo`: `diamante`, `mestre`, `desafiante`, `pico`. `rota`: `topo`, `selva`, `meio`, `atirador`, `suporte`.
- `win`/`pick`/`ban` em %. `tier` = `strength_level` (0 = melhor), `posicao` = `strength`. Os dois podem ser `null` quando a Tencent manda vazio; a página mostra "–". Tier fora de 0 a 5 fica como veio, gera aviso no `normalizar.py` e aparece na página como `N<valor>` (faixa "Outros níveis" na grade). No bruto, `hero_id` e `dtstatdate` podem vir como número; `normalizar.py` grava como texto.
- Elos ausentes ou rotas vazias fora do Diamante+ (reinício de temporada) só geram aviso; rota vazia no Diamante+ recusa o dia como resposta incompleta.
- `var_posicao`/`var_tier`: quanto a posição e o tier melhoraram desde o dia anterior (positivo = subiu; posição 7 → 5 dá `2`). Calculados por nós contra o `dados/AAAA-MM-DD.json` de exatamente o dia anterior, mesmo elo e rota. `null` quando esse arquivo falta (primeiro dia ou buraco na coleta) ou está ilegível, quando o campeão não estava naquele elo e rota, ou quando um dos valores não é inteiro (vazio, NaN, booleano). Não usam os `*_rate_float` da Tencent.
- O nome do arquivo usa a data dos dados (`dtstatdate`). Coletar duas vezes no mesmo dia sobrescreve o mesmo arquivo.
- Conferido: Garen Diamante+ topo bate com o endpoint por campeão (`hero_rank_data_v2`).

`itens.json`: `{"data": "AAAA-MM-DD", "itens": [{"id", "nome", "nome_cn", "tipo", "preco", "componentes": [ids], "icone", "atributos": {...}}]}`. `data` é o dia do catálogo; se ele ficou congelado (formato novo), é anterior à data do ranking. `tipo` e `icone` ficam `""` quando a Tencent manda algo que não é texto. Só a normalização do dia mais novo grava `itens.json`: reprocessar um dia antigo não troca o catálogo publicado.

`radar.json` (gerado por `insights.py` a partir de `ultimo.json`, logo depois do `normalizar.py`):
```json
{"data": "2026-11-27", "cortes": {"amostra_pequena_pick": 2.0, "alto_elo_dif": 3.0, ...},
 "alto_elo": [{"id", "elo": "pico", "rota", "dif", "win_diamante", "win_pico", "pick_diamante", "pick_pico", "amostra_pequena"}],
 "banido":   [{"id", "elo", "rota", "ban", "win", "pick", "amostra_pequena"}],
 "joia":     [{"id", "elo", "rota", "win", "pick", "amostra_pequena"}],
 "flexivel": [{"id", "elo", "rota", "rotas": [{"rota", "win", "pick"}], "amostra_pequena": false}]}
```
- Cortes (constantes no topo de `insights.py`, proposta § 10 S2–S5): **amostra pequena** = escolha < 2%. **Rende mais no alto elo** = vitória no Pico do Rift − Diamante+ ≥ 3 pontos, mesma rota, escolha ≥ 1% nos dois (amostra pequena se um dos dois < 2%). **Banido sem precisar** = ban ≥ 20% e vitória < 50% na rota mais escolhida (o ban da Tencent é do campeão, igual em todas as rotas). **Joia escondida** = vitória ≥ 52,5% e escolha < 2,5%. **Flexível** (suposição nossa, sem fonte) = escolha ≥ 3% e vitória ≥ 50% em pelo menos duas rotas do mesmo elo.
- `alto_elo` só compara Pico do Rift com Diamante+; as outras três listas são calculadas em cada elo. `rota` do flexível = a mais escolhida das rotas da lista.
- A página só usa o radar quando `data` é igual à de `ultimo.json`: se o `insights.py` falhar (o passo tem `continue-on-error`), fica o radar do dia anterior e a página diz que o de hoje não está disponível.

## Nomes em inglês (Fase 1)

`python nomes.py` gera `nomes_campeoes.json` e `nomes_itens.json` (`{id: nome}`). Rodar a cada patch. Se um campeão novo ganhou nome depois que o vigia já guardou a nota do patch, suba `LEITOR` no `vigia.py` para a nota ser relida.
- **Campeões**: o pôster traz o id do Data Dragon (`MonkeyKing`, `Chogath`), que vira o nome oficial (`Wukong`, `Cho'Gath`). Só a Norra (exclusiva do Wild Rift) precisa de entrada manual.
- **Itens**: 151 casam automaticamente porque o nome chinês do Wild Rift é igual ao do PC. Os outros vêm de `nomes_manual.json`, que sempre tem prioridade.
- Conferido contra o tier list de itens do wildriftfire (patch 7.3g): todos os itens finais batem, menos os transformados (Seraph's Embrace, Muramana, Fimbulwinter), que não entram em tier list.
- **Português**: `nomes_itens_pt.json` e `nomes_campeoes_pt.json` usam a tradução oficial da Riot. A maioria vem do Data Dragon `pt_BR` (mesmo item do PC). Os itens exclusivos do Wild Rift vêm das notas oficiais da atualização em pt-BR, comparadas com as mesmas notas em inglês (ex.: Manto da Meia-noite, Duplaguarda de Amaranto, Eco Harmônico). Resultado: 177/186. 163 dos nomes aparecem nas notas do Wild Rift. Só um diferia do PC (Maldição Sanguinária) e foi corrigido.
- Itens do tier list do wildriftfire que não achei no catálogo chinês: **Magnetic Blaster** e **Soul Transfer**. Pode ser que o servidor CN não tenha esses itens ou que estejam com nome diferente.
- Sem nome em inglês: `2113` 天启戒指 (300 ouro, +5 aceleração), `2221` 掠魂节杖 (1200, +20 AD), `2416` 不朽战靴 e `2418` 碎甲者之靴 (botas de segundo nível), e as poções `2906`-`2913` (100 ouro, efeitos de modo especial).

## Endpoint não usado pelo coletor

`hero_rank_data_v2?hero_id=X` traz os mesmos números de um campeão só, mais `updated_at`. Repete o que já está no ranking e precisaria de 143 requisições por dia, por isso ficou de fora. Pelo `updated_at` (`2026-11-28 10:01`), a atualização é diária, por volta das 10h de Pequim (02h UTC).
