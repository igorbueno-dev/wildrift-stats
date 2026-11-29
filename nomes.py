"""Gera os nomes em inglês de campeões e itens do Wild Rift.

Fontes, em ordem de prioridade:
  1. nomes_manual.json (correções feitas à mão; sempre vence)
  2. Data Dragon da Riot (dados oficiais do LoL de PC): casa o nome chinês do item
     com o nome chinês do PC e pega o inglês; campeões pelo id do arquivo de pôster.

Uso:
    python nomes.py                    # usa o snapshot mais recente em raw/
    python nomes.py raw/2026-11-27     # usa um snapshot específico
    python nomes.py --teste            # autoverificação

Rodar a cada patch. Gera nomes_campeoes.json e nomes_itens.json e lista os pendentes.
"""
import json
import re
import sys
import urllib.request
from pathlib import Path

from normalizar import ultima_pasta

RAIZ = Path(__file__).resolve().parent
DDRAGON = "https://ddragon.leagueoflegends.com"


def baixar_json(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read())


def ler(caminho):
    return json.loads(Path(caminho).read_bytes())  # bytes: aceita BOM, como coletar.py e normalizar.py


def gravar(caminho, dados):
    Path(caminho).write_text(json.dumps(dados, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def mapa_cn_para_en(zh, en):
    """{nome chinês: {nomes em inglês}} a partir dos item.json zh_CN e en_US do Data Dragon."""
    mapa = {}
    for item_id, v in zh.items():
        if item_id in en:
            mapa.setdefault(v["name"], set()).add(en[item_id]["name"])
    return mapa


def nomes_itens(equips, cn2en, manual):
    """Devolve ({equipId: nome}, [equips pendentes])."""
    nomes, pendentes = {}, []
    for x in equips:
        i = x["equipId"]
        candidatos = cn2en.get(x["name"], set())
        if i in manual:
            nomes[i] = manual[i]
        elif len(candidatos) == 1:
            nomes[i] = next(iter(candidatos))
        else:
            pendentes.append(x)
    return nomes, pendentes


def nomes_itens_pt(equips, en_por_id, zh, en, pt, manual):
    """Nome oficial em português (tradução da Riot). Devolve ({equipId: nome}, [equips pendentes]).

    Acha o item no Data Dragon pelo nome chinês e, se não der, pelo nome em inglês já resolvido.
    Com vários ids candidatos (ex.: versão do modo Arena), fica com o menor, que é o de Summoner's Rift.
    """
    ids_cn, ids_en = {}, {}
    for i, v in zh.items():
        ids_cn.setdefault(v["name"], []).append(i)
    for i, v in en.items():
        ids_en.setdefault(v["name"], []).append(i)
    nomes, pendentes = {}, []
    for x in equips:
        i = x["equipId"]
        candidatos = [k for k in ids_cn.get(x["name"], []) + ids_en.get(en_por_id.get(i), []) if k in pt]
        if i in manual:
            nomes[i] = manual[i]
        elif candidatos:
            nomes[i] = pt[min(candidatos, key=int)]["name"]
        else:
            pendentes.append(x)
    return nomes, pendentes


def chave_poster(poster):
    m = re.search(r"/Posters/([^/]+?)_\d+\.jpg", poster)
    return m.group(1) if m else None


def nome_campeao(heroi, id_para_nome, manual):
    """Nome em inglês; None se não der para descobrir."""
    if heroi["heroId"] in manual:
        return manual[heroi["heroId"]]
    chave = chave_poster(heroi["poster"])
    if chave is None:
        return None
    # Data Dragon usa ids como "MonkeyKing" e "Chogath"; o nome bonito vem de lá.
    return id_para_nome.get(chave.lower())


def main(pasta):
    manual = ler(RAIZ / "nomes_manual.json")
    herois = ler(pasta / "campeoes.json")["heroList"]
    equips = ler(pasta / "itens.json")["equipList"]

    versao = baixar_json(f"{DDRAGON}/api/versions.json")[0]
    base = f"{DDRAGON}/cdn/{versao}/data"
    champ_en = baixar_json(f"{base}/en_US/champion.json")["data"]
    champ_pt = baixar_json(f"{base}/pt_BR/champion.json")["data"]
    item_zh = baixar_json(f"{base}/zh_CN/item.json")["data"]
    item_en = baixar_json(f"{base}/en_US/item.json")["data"]
    item_pt = baixar_json(f"{base}/pt_BR/item.json")["data"]
    print(f"Data Dragon {versao}, snapshot {pasta.name}")

    id_en = {v["id"].lower(): v["name"] for v in champ_en.values()}
    id_pt = {v["id"].lower(): v["name"] for v in champ_pt.values()}
    campeoes, campeoes_pt, pend_c = {}, {}, []
    for h in herois.values():
        nome = nome_campeao(h, id_en, manual["campeoes"])
        if nome:
            campeoes[h["heroId"]] = nome
            campeoes_pt[h["heroId"]] = nome_campeao(h, id_pt, manual["campeoes"]) or nome
        else:
            pend_c.append(h)

    itens, pend_i = nomes_itens(equips, mapa_cn_para_en(item_zh, item_en), manual["itens"])
    itens_pt, pend_pt = nomes_itens_pt(equips, itens, item_zh, item_en, item_pt, manual["itens_pt"])

    gravar(RAIZ / "nomes_campeoes.json", campeoes)
    gravar(RAIZ / "nomes_campeoes_pt.json", campeoes_pt)
    gravar(RAIZ / "nomes_itens.json", itens)
    gravar(RAIZ / "nomes_itens_pt.json", itens_pt)
    print(f"campeões: {len(campeoes)}/{len(herois)}   itens: {len(itens)}/{len(equips)}   itens em português: {len(itens_pt)}/{len(equips)}")
    for x in pend_pt:
        print(f"  [pendente pt] item {x['equipId']} {itens.get(x['equipId'], x['name'])}")
    for h in pend_c:
        print(f"  [pendente] campeão {h['heroId']} {h['name']} pôster={chave_poster(h['poster'])}")
    for x in pend_i:
        print(f"  [pendente] item {x['equipId']} {x['name']} ({x['type']}, {x['price']} ouro)")
    if pend_c or pend_i:
        print("Adicione os pendentes em nomes_manual.json e rode de novo.")
    return 0


def teste():
    cn2en = mapa_cn_para_en(
        {"1": {"name": "饮血剑"}, "2": {"name": "饮血剑"}, "3": {"name": "无尽之刃"}, "9": {"name": "só zh"}},
        {"1": {"name": "Bloodthirster"}, "2": {"name": "The Bloodthirster"}, "3": {"name": "Infinity Edge"}},
    )
    equips = [
        {"equipId": "10", "name": "无尽之刃"},  # casa sozinho
        {"equipId": "11", "name": "饮血剑"},  # ambíguo, sem manual
        {"equipId": "12", "name": "饮血剑"},  # ambíguo, com manual
        {"equipId": "13", "name": "desconhecido"},
        {"equipId": "14", "name": "无尽之刃"},  # manual vence o automático
    ]
    nomes, pend = nomes_itens(equips, cn2en, {"12": "Bloodthirster", "14": "Corrigido"})
    assert nomes == {"10": "Infinity Edge", "12": "Bloodthirster", "14": "Corrigido"}, nomes
    assert [x["equipId"] for x in pend] == ["11", "13"]

    zh = {"1": {"name": "饮血剑"}, "3": {"name": "无尽之刃"}}
    en = {"1": {"name": "Bloodthirster"}, "3": {"name": "Infinity Edge"}, "223031": {"name": "Infinity Edge"},
          "5": {"name": "Riftmaker"}}
    pt = {"1": {"name": "Sedenta por Sangue"}, "3": {"name": "Gume do Infinito"}, "223031": {"name": "Gume Arena"},
          "5": {"name": "Criafendas"}}
    equips = [
        {"equipId": "10", "name": "无尽之刃"},  # pelo chinês; o id menor vence o da Arena
        {"equipId": "11", "name": "nome cn diferente"},  # pelo inglês resolvido
        {"equipId": "12", "name": "só no wild rift"},  # manual
        {"equipId": "13", "name": "nada"},
    ]
    nomes, pend = nomes_itens_pt(equips, {"11": "Riftmaker"}, zh, en, pt, {"12": "Eco Harmônico"})
    assert nomes == {"10": "Gume do Infinito", "11": "Criafendas", "12": "Eco Harmônico"}, nomes
    assert [x["equipId"] for x in pend] == ["13"]

    ids = {"monkeyking": "Wukong", "chogath": "Cho'Gath"}
    poster = "https://game.gtimg.cn/images/lgamem/act/lrlib/img/Posters/{}_0.jpg"
    assert nome_campeao({"heroId": "1", "poster": poster.format("MonkeyKing")}, ids, {}) == "Wukong"
    assert nome_campeao({"heroId": "2", "poster": poster.format("Norra")}, ids, {}) is None
    assert nome_campeao({"heroId": "2", "poster": poster.format("Norra")}, ids, {"2": "Norra"}) == "Norra"
    assert nome_campeao({"heroId": "3", "poster": "sem-poster"}, ids, {}) is None
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:  # arquivo salvo com BOM (Bloco de Notas) ainda é lido
        (Path(tmp) / "bom.json").write_bytes(b"\xef\xbb\xbf" + b'{"1": "Norra"}')
        assert ler(Path(tmp) / "bom.json") == {"1": "Norra"}
    print("autoverificação ok")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if "--teste" in sys.argv:
        sys.exit(teste())
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    pasta = ultima_pasta(args)
    sys.exit(main(pasta.resolve()))
