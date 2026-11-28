# Wild Rift stats

Coleta diária das estatísticas oficiais de ranqueada do Wild Rift (servidor chinês, Tencent): win rate, pick rate e ban rate por elo e rota, além do catálogo de itens, com nomes em inglês.

- Dados prontos: [`dados/ultimo.json`](dados/ultimo.json) (ranking) e [`dados/itens.json`](dados/itens.json) (itens). Histórico: `dados/AAAA-MM-DD.json`.
- Dados brutos, guardados como vieram: `raw/AAAA-MM-DD/`.
- Builds escritas à mão: [`builds.json`](builds.json). Edite pelos nomes em inglês dos itens; `normalizar.py` avisa sobre nomes errados.
- Formato e significado dos campos: [NOTAS.md](NOTAS.md). Plano: [PLANO.md](PLANO.md).

## Rodar na mão

```
python coletar.py      # baixa para raw/
python normalizar.py   # gera dados/
python nomes.py        # a cada patch: atualiza os nomes em inglês
```

Python 3.8+, só biblioteca padrão. O GitHub Actions (`.github/workflows/coleta.yml`) roda `coletar.py` e `normalizar.py` todo dia às 03h UTC.

Os dados são do servidor CN e podem diferir do meta global. Projeto pessoal, sem vínculo com a Riot ou a Tencent.
