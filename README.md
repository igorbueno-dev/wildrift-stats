# Wild Rift stats

Coleta diária das estatísticas oficiais de ranqueada do Wild Rift (servidor chinês, Tencent): win rate, pick rate e ban rate por elo e rota, além do catálogo de itens, com nomes em inglês.

- Dados prontos: [`dados/ultimo.json`](dados/ultimo.json) (ranking) e [`dados/itens.json`](dados/itens.json) (itens). Histórico: `dados/AAAA-MM-DD.json`.
- Dados brutos, guardados como vieram: `raw/AAAA-MM-DD/` (a data dos dados da Tencent, não a da coleta). Respostas recusadas pela validação: `raw/_rejeitado/`.
- Builds escritas à mão: [`builds.json`](builds.json). Edite pelos nomes em inglês dos itens; `normalizar.py` avisa sobre nomes errados. Ao revisar uma build, atualize o campo `revisado` (AAAA-MM-DD).
- Vigia de patch: [`dados/vigia.json`](dados/vigia.json), gerado por `vigia.py`. Traz as mudanças de itens no catálogo chinês (dia a dia), os itens citados em cada nota oficial da atualização (texto em pt-BR) e as builds com item alterado depois da data `revisado`.
- Radar do meta: [`dados/radar.json`](dados/radar.json), gerado por `insights.py` (rende mais no alto elo, banido sem precisar, joia escondida, flexível). Cortes no topo do script.
- Contagem de visitas: desligada até o dono criar a conta no GoatCounter e pôr o código em `GOATCOUNTER`, no topo de `js/comum.js`. Sem cookies.
- Formato e significado dos campos: [NOTAS.md](NOTAS.md). Plano: [PLANO.md](PLANO.md).

## Rodar na mão

```
python coletar.py      # baixa para raw/
python normalizar.py   # gera dados/
python vigia.py        # mudanças nos itens, notas da atualização e builds para revisar
python insights.py     # gera dados/radar.json a partir de dados/ultimo.json
python nomes.py        # a cada patch: atualiza os nomes em inglês
```

Python 3.9+, só biblioteca padrão. O GitHub Actions (`.github/workflows/coleta.yml`) roda a coleta às 03h17 UTC, com reservas às 09h17, 15h17 e 21h17 para quando a Tencent atualiza tarde ou uma execução falha. Um dia já guardado nunca é reescrito, e o bruto é salvo antes de qualquer outra etapa.

Os dados são do servidor CN e podem diferir do meta global. Projeto pessoal, sem vínculo com a Riot ou a Tencent.
