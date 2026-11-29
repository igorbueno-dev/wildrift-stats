"""Radar do meta: quatro listas calculadas dos dados do dia, para a tela Radar e a "Leitura rápida".

Lê dados/ultimo.json e grava dados/radar.json (formato em NOTAS.md). Só biblioteca padrão.

Uso:
    python insights.py           # dados/ultimo.json -> dados/radar.json
    python insights.py --teste   # autoverificação
"""
import sys

from normalizar import RAIZ, gravar, ler

# Cortes (proposta § 10, S2 a S5, aceitos pelo dono em P2; mudam só aqui). Taxas em %, diferença em pontos.
AMOSTRA_PEQUENA = 2.0       # escolha abaixo disso: o número oscila mais
ALTO_ELO_DIF = 3.0          # vitória no Pico do Rift menos Diamante+, mesma rota
ALTO_ELO_PICK = 1.0         # escolha mínima nos dois elos
BANIDO_BAN = 20.0           # ban mínimo (o ban é do campeão: igual em todas as rotas)
BANIDO_WIN = 50.0           # vitória abaixo disso na rota mais escolhida
JOIA_WIN = 52.5             # vitória mínima
JOIA_PICK = 2.5             # escolha abaixo disso
FLEX_PICK = 3.0             # suposição nossa (rodapé e NOTAS.md): escolha e vitória mínimas
FLEX_WIN = 50.0             # em pelo menos FLEX_ROTAS rotas do mesmo elo
FLEX_ROTAS = 2
ELOS = ("diamante", "mestre", "desafiante", "pico")


def pequena(*picks):
    return min(picks) < AMOSTRA_PEQUENA


def radar(dia):
    linhas = dia["ranking"]
    por_elo = {e: [l for l in linhas if l["elo"] == e] for e in ELOS}

    alto = []
    diamante = {(l["id"], l["rota"]): l for l in por_elo["diamante"]}
    for p in por_elo["pico"]:
        d = diamante.get((p["id"], p["rota"]))
        if not d or min(d["pick"], p["pick"]) < ALTO_ELO_PICK:
            continue
        dif = round(p["win"] - d["win"], 2)
        if dif >= ALTO_ELO_DIF:
            alto.append({"id": p["id"], "elo": "pico", "rota": p["rota"], "dif": dif,
                         "win_diamante": d["win"], "win_pico": p["win"], "pick_diamante": d["pick"],
                         "pick_pico": p["pick"], "amostra_pequena": pequena(d["pick"], p["pick"])})
    alto.sort(key=lambda x: -x["dif"])

    banido, joia, flex = [], [], []
    for elo, ls in por_elo.items():
        campeoes = {}
        for l in ls:  # {id: {rota: linha}}: linha repetida (mesmo elo, rota e id) vale uma vez, a última
            campeoes.setdefault(l["id"], {})[l["rota"]] = l
        for i, por_rota in campeoes.items():
            rotas = list(por_rota.values())
            for l in rotas:
                if l["win"] >= JOIA_WIN and l["pick"] < JOIA_PICK:
                    joia.append({"id": i, "elo": elo, "rota": l["rota"], "win": l["win"], "pick": l["pick"],
                                 "amostra_pequena": pequena(l["pick"])})
            principal = max(rotas, key=lambda l: l["pick"])
            if principal["ban"] >= BANIDO_BAN and principal["win"] < BANIDO_WIN:
                banido.append({"id": i, "elo": elo, "rota": principal["rota"], "ban": principal["ban"],
                               "win": principal["win"], "pick": principal["pick"],
                               "amostra_pequena": pequena(principal["pick"])})
            fortes = sorted((l for l in rotas if l["pick"] >= FLEX_PICK and l["win"] >= FLEX_WIN), key=lambda l: -l["pick"])
            if len(fortes) >= FLEX_ROTAS:
                flex.append({"id": i, "elo": elo, "rota": fortes[0]["rota"],
                             "rotas": [{"rota": l["rota"], "win": l["win"], "pick": l["pick"]} for l in fortes],
                             "amostra_pequena": False})  # escolha >= 3% em toda rota da lista
    banido.sort(key=lambda x: -x["ban"])
    joia.sort(key=lambda x: -x["win"])
    flex.sort(key=lambda x: (-len(x["rotas"]), -sum(r["pick"] for r in x["rotas"])))
    cortes = {"amostra_pequena_pick": AMOSTRA_PEQUENA, "alto_elo_dif": ALTO_ELO_DIF, "alto_elo_pick": ALTO_ELO_PICK,
              "banido_ban": BANIDO_BAN, "banido_win": BANIDO_WIN, "joia_win": JOIA_WIN, "joia_pick": JOIA_PICK,
              "flexivel_pick": FLEX_PICK, "flexivel_win": FLEX_WIN, "flexivel_rotas": FLEX_ROTAS}
    return {"data": dia["data"], "cortes": cortes, "alto_elo": alto, "banido": banido, "joia": joia, "flexivel": flex}


def main():
    r = radar(ler(RAIZ / "dados" / "ultimo.json"))
    gravar(RAIZ / "dados" / "radar.json", r)
    print(f"{r['data']}: radar com {len(r['alto_elo'])} alto elo, {len(r['banido'])} banidos, "
          f"{len(r['joia'])} joias, {len(r['flexivel'])} flexíveis")
    return 0


def teste():
    def l(i, elo, rota, win, pick, ban=1.0):
        return {"id": i, "elo": elo, "rota": rota, "win": win, "pick": pick, "ban": ban}
    dia = {"data": "2026-11-27", "ranking": [
        # alto elo: 1 passa (+3,0 com escolha 1,0 e 1,5: amostra pequena); 2 fica fora (+2,9); 3 fora (escolha 0,9)
        l("1", "diamante", "selva", 47.0, 1.0), l("1", "pico", "selva", 50.0, 1.5),
        l("2", "diamante", "meio", 47.0, 5.0), l("2", "pico", "meio", 49.9, 5.0),
        l("3", "diamante", "topo", 45.0, 0.9), l("3", "pico", "topo", 55.0, 4.0),
        # banido: 4 passa (rota mais escolhida com 49,9%); 5 fora (rota mais escolhida com 50%, mesmo com outra < 50%)
        l("4", "mestre", "topo", 49.9, 6.0, 20.0), l("4", "mestre", "selva", 55.0, 1.0, 20.0),
        l("5", "mestre", "meio", 50.0, 6.0, 30.0), l("5", "mestre", "topo", 45.0, 1.0, 30.0),
        l("6", "mestre", "suporte", 40.0, 1.5, 19.9),  # ban 19,9: fora
        # joia: 7 passa (52,5% e 2,4%, sem amostra pequena); 8 passa com amostra pequena; 9 fora (escolha 2,5)
        l("7", "desafiante", "atirador", 52.5, 2.4), l("8", "desafiante", "atirador", 60.0, 1.9),
        l("9", "desafiante", "suporte", 58.0, 2.5),
        # flexível: 10 passa (2 rotas); 11 fora (segunda rota com escolha 2,9); 12 fora (segunda rota com 49,9%)
        l("10", "diamante", "topo", 50.0, 3.0), l("10", "diamante", "meio", 51.0, 8.0),
        l("11", "diamante", "topo", 55.0, 9.0), l("11", "diamante", "meio", 55.0, 2.9),
        l("12", "diamante", "topo", 55.0, 9.0), l("12", "diamante", "meio", 49.9, 9.0),
        # linha repetida conta uma vez: 7 e 10 não aparecem duas vezes; 13 (uma rota só, repetida) não é flexível
        l("7", "desafiante", "atirador", 52.5, 2.4), l("10", "diamante", "meio", 51.0, 8.0),
        l("13", "diamante", "selva", 55.0, 9.0), l("13", "diamante", "selva", 55.0, 9.0),
    ]}
    r = radar(dia)
    assert [(x["id"], x["rota"], x["dif"], x["amostra_pequena"]) for x in r["alto_elo"]] == [("1", "selva", 3.0, True)], r["alto_elo"]
    assert [(x["id"], x["elo"], x["rota"], x["amostra_pequena"]) for x in r["banido"]] == [("4", "mestre", "topo", False)], r["banido"]
    assert [(x["id"], x["amostra_pequena"]) for x in r["joia"] if x["elo"] == "desafiante"] == [("8", True), ("7", False)], r["joia"]
    assert [(x["id"], x["elo"], x["rota"], [y["rota"] for y in x["rotas"]]) for x in r["flexivel"]] == \
        [("10", "diamante", "meio", ["meio", "topo"])], r["flexivel"]
    assert r["data"] == "2026-11-27" and r["cortes"]["joia_win"] == JOIA_WIN
    assert all(set(x) >= {"id", "elo", "rota", "amostra_pequena"} for k in ("alto_elo", "banido", "joia", "flexivel") for x in r[k])
    vazio = radar({"data": "2026-11-28", "ranking": []})  # reinício de temporada: listas vazias, sem erro
    assert all(vazio[k] == [] for k in ("alto_elo", "banido", "joia", "flexivel"))
    print("autoverificação ok")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(teste() if "--teste" in sys.argv else main())
