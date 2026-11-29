"""Transforma um snapshot bruto (raw/AAAA-MM-DD/) em JSON limpo para a página.

Gera:
    dados/AAAA-MM-DD.json  ranking do dia (data = dtstatdate da Tencent, não a data da coleta)
    dados/ultimo.json      cópia do dia mais recente
    dados/itens.json       catálogo de itens (muda só por patch, sem histórico)

Uso:
    python normalizar.py                  # snapshot mais recente em raw/
    python normalizar.py raw/2026-11-27   # snapshot específico
    python normalizar.py --teste          # autoverificação

Elo 0 fica de fora: a página oficial não usa e o significado é desconhecido (ver NOTAS.md).
"""
import datetime as dt
import json
import re
import sys
from collections import Counter
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
ELOS = {"1": "diamante", "2": "mestre", "3": "desafiante", "4": "pico"}
ROTAS = {"2": "topo", "5": "selva", "1": "meio", "3": "atirador", "4": "suporte"}
# Divisor de cada atributo, conferido contra a descrição de todos os itens (NOTAS.md).
# Divisor 10000 = valor fixo (+20 AD); divisor 100 = porcentagem (+20% vel. ataque) ou velocidade (+45).
ESCALA = {
    "ad": 10000, "hp": 10000, "armor": 10000, "magicBlock": 10000, "magicAttack": 10000, "mp": 10000,
    "armorPene": 10000, "magicPene": 10000,
    "attackSpeed": 100, "critRate": 100, "armorPeneRate": 100, "magicPeneRate": 100, "moveRate": 100,
    "moveSpeed": 100, "hpRegen": 100, "mpRegen": 100,
}
HASTE = re.compile(r"冷却 \+(\d+) 技能急速")  # o campo "cd" vem sempre 0; a aceleração só aparece na descrição


def pastas_brutas(raw=None):
    """Pastas raw/AAAA-MM-DD com os três arquivos, em ordem; ignora raw/_rejeitado e dias incompletos."""
    raw = raw or RAIZ / "raw"
    return sorted(p for p in raw.iterdir()
                  if data_valida(p.name) and all((p / f"{n}.json").exists() for n in ("ranking", "campeoes", "itens")))


def data_valida(nome):
    """Só AAAA-MM-DD de verdade: uma pasta como raw/2026-11-31 é ignorada em vez de derrubar o vigia."""
    try:
        return bool(re.fullmatch(r"\d{4}-\d{2}-\d{2}", nome)) and dt.date.fromisoformat(nome) is not None
    except ValueError:
        return False


def inteiro(v):
    """Tier e posição: a Tencent às vezes manda vazio; vira None e a página mostra um traço."""
    try:
        return int(v)
    except (TypeError, ValueError, OverflowError):  # OverflowError: 1e400 vira inf no json
        return None


def ultima_pasta(args):
    if args:
        return Path(args[0])
    pastas = pastas_brutas()
    if not pastas:
        sys.exit("Nenhum dia completo em raw/ (precisa de ranking, campeões e itens na mesma pasta AAAA-MM-DD).")
    return pastas[-1]


def ler(caminho):
    # bytes: json.loads detecta a codificação e aceita BOM, como a validação do coletar.py
    return json.loads(Path(caminho).read_bytes())


def ler_ranking(pasta):
    """Monta o ranking do dia lista a lista: cada (elo, rota) vem da versão guardada com mais linhas válidas do dia
    (no empate, a gravada por último), para nenhuma cópia parcial apagar o que outra trouxe (coletar.py)."""
    from coletar import linhas_do_dia, rankings_do_dia
    dia = pasta.name.replace("-", "")
    contar = lambda j: Counter((e, r) for e, r, _ in linhas_do_dia(j, dia))
    versoes = [ler(p) for p in rankings_do_dia(pasta)]
    montado, melhor = versoes[0], contar(versoes[0])
    for j in versoes[1:]:
        for (e, r), n in contar(j).items():
            if n >= melhor[(e, r)]:
                melhor[(e, r)] = n
                if not isinstance(montado["data"].get(e), dict):
                    montado["data"][e] = {}
                montado["data"][e][r] = j["data"][e][r]
    return montado


def gravar(caminho, dados):
    # allow_nan=False: um NaN viraria JSON inválido e a página inteira deixaria de carregar
    Path(caminho).write_text(json.dumps(dados, ensure_ascii=False, indent=1, allow_nan=False) + "\n", encoding="utf-8")


def ler_builds(caminho=None):
    """builds.json é editado à mão: erro de sintaxe ou entrada incompleta vira aviso, nunca trava a coleta."""
    try:
        bruto = ler(caminho or RAIZ / "builds.json")["builds"]
    except (OSError, ValueError, KeyError, TypeError) as e:
        print(f"  [aviso] builds.json ilegível, builds ignoradas: {e}")
        return []
    if not isinstance(bruto, list):
        print("  [aviso] builds.json: 'builds' não é uma lista, builds ignoradas")
        return []

    def valida(b):
        return (isinstance(b, dict) and all(isinstance(b.get(k), str) and b.get(k) for k in ("campeao", "rota"))
                and isinstance(b.get("revisado", ""), str) and isinstance(b.get("nota", ""), str)
                and isinstance(b.get("itens"), list) and all(isinstance(i, str) for i in b["itens"]))
    ok = [b for b in bruto if valida(b)]
    if len(ok) < len(bruto):
        print(f"  [aviso] builds.json: {len(bruto) - len(ok)} entradas sem campeao, rota ou itens foram ignoradas")
    return ok


def pct(fracao):
    return round(float(fracao) * 100, 2)


def linhas_validas(bruto):
    """(elo, rota, linha) que podem ser publicadas: mesma data do Diamante+ e sem erro (coletar.problema_linha).

    Fora do Diamante+, a coleta aceita elos ausentes, linhas velhas ou ruins (reinício de temporada) só com aviso;
    aqui elas são descartadas para nunca publicar número errado nem derrubar a normalização.
    """
    from coletar import ELO_BASE, problema_linha
    blocos = {e: (bruto["data"].get(e) if isinstance(bruto["data"].get(e), dict) else {}) for e in ELOS}
    base = {str(x["dtstatdate"]) for r in ROTAS for x in (blocos[ELO_BASE].get(r) or []) if isinstance(x, dict) and "dtstatdate" in x}
    data = max(base)
    descartadas = 0
    for elo in ELOS:
        for rota in ROTAS:
            lista = blocos[elo].get(rota)
            for x in lista if isinstance(lista, list) else []:
                p = problema_linha(x)
                if (p and p[0] == "erro") or str(x.get("dtstatdate")) != data:
                    descartadas += 1
                    continue
                yield elo, rota, x
    if descartadas:
        print(f"::warning::{descartadas} linhas do ranking descartadas (data diferente do Diamante+ ou valor inválido)")


def ranking(bruto, herois, nomes, nomes_pt=None):
    """Devolve (data ISO, {id: campeão}, [linhas], [ids sem nome em inglês])."""
    linhas, datas, vistos, repetidas = [], set(), set(), 0
    for elo, rota, x in linhas_validas(bruto):
        rotulo_elo, rotulo_rota = ELOS[elo], ROTAS[rota]
        chave = (elo, rota, str(x["hero_id"]))
        if chave in vistos:  # linha repetida da Tencent: fica a primeira, para página, radar e variação lerem a mesma
            repetidas += 1
            continue
        vistos.add(chave)
        datas.add(str(x["dtstatdate"]))
        linhas.append({
            "elo": rotulo_elo,
            "rota": rotulo_rota,
            "id": str(x["hero_id"]),
            "win": pct(x["win_rate"]),
            "pick": pct(x["appear_rate"]),
            "ban": pct(x["forbid_rate"]),
            "tier": inteiro(x["strength_level"]),
            "posicao": inteiro(x["strength"]),
        })
    if repetidas:
        print(f"::warning::{repetidas} linhas repetidas do ranking ignoradas (ficou a primeira de cada)")
    d = max(datas)
    usados = sorted({l["id"] for l in linhas})
    campeoes = {}
    for i in usados:
        h = herois.get(i) if isinstance(herois.get(i), dict) else {}
        texto = lambda k, padrao: h.get(k) if isinstance(h.get(k), str) else padrao  # número ou nulo no catálogo vira o padrão
        nome = nomes.get(i) or texto("name", i)
        campeoes[i] = {"nome": nome, "nome_pt": (nomes_pt or {}).get(i, nome), "icone": texto("avatar", "")}
    sem_nome = [i for i in usados if i not in nomes]
    return f"{d[:4]}-{d[4:6]}-{d[6:]}", campeoes, linhas, sem_nome


def dia_anterior(saida, data):
    """O dados/AAAA-MM-DD.json de exatamente um dia antes de `data`, ou None se faltar
    (comparar com um dia mais velho mostraria a mudança de dois dias como se fosse desde ontem)."""
    p = saida / f"{dt.date.fromisoformat(data) - dt.timedelta(days=1)}.json"
    return p if p.exists() else None


def variacao(linhas, anteriores):
    """Acrescenta var_posicao e var_tier a cada linha: positivo = melhorou desde o dia anterior.
    None quando não há dia anterior, o campeão não estava naquele elo e rota, ou um dos valores não é inteiro
    (vazio, NaN, True etc.)."""
    antes = {}
    for l in anteriores or []:  # linha repetida no arquivo de ontem: fica a primeira, como em ranking()
        antes.setdefault((l["elo"], l["rota"], l["id"]), l)
    for l in linhas:
        a = antes.get((l["elo"], l["rota"], l["id"]), {})
        for campo in ("posicao", "tier"):  # os dois: menor é melhor
            ok = type(a.get(campo)) is int and type(l.get(campo)) is int  # type, não isinstance: bool é int
            l[f"var_{campo}"] = a[campo] - l[campo] if ok else None
    return linhas


def variacao_desde_ontem(linhas, saida, data):
    """variacao() contra o arquivo de ontem; sem ele, ou ilegível, a variação fica vazia e nunca derruba a coleta."""
    anterior = dia_anterior(saida, data)
    if not anterior:
        print(f"  [aviso] sem dados do dia anterior ({dt.date.fromisoformat(data) - dt.timedelta(days=1)}); variação vazia")
        return variacao(linhas, [])
    try:
        return variacao(linhas, ler(anterior)["ranking"])
    except Exception as e:  # qualquer coisa estranha no arquivo de ontem: sem seta hoje, nunca sem dados
        print(f"  [aviso] {anterior.name} ilegível, variação desde ontem ficou vazia: {e}")
        return variacao(linhas, [])


def tiers_fora(linhas):
    """Tiers fora de 0..5 (a escala conhecida): ficam no arquivo como vieram, só geram aviso."""
    return sorted({l["tier"] for l in linhas if l["tier"] is not None and not 0 <= l["tier"] <= 5})


def atributos(item):
    a = {k: int(item[k]) / div for k, div in ESCALA.items() if item.get(k, "0") not in ("0", "")}
    m = HASTE.search(" ".join(item.get("description", [])))
    if m:
        a["haste"] = int(m.group(1))
    return {k: int(v) if float(v).is_integer() else v for k, v in a.items()}


def limite_ruins(total):
    """Quantos itens com campo inválido ainda contam como "um item estranho" e não como formato novo."""
    return max(5, total // 20)


def catalogo(equips, nomes, nomes_pt=None):
    """Devolve (itens, ids sem nome em inglês, quantos itens foram descartados)."""
    itens, ruins, vazios = [], 0, 0
    for x in equips:
        try:  # um item com campo estranho é descartado com aviso, em vez de travar a publicação do dia
            i = str(x["equipId"])
            if not isinstance(x.get("name"), str):
                raise ValueError("nome em formato inesperado")
            nome = nomes.get(i, x["name"])
            componentes = x.get("from") or []
            itens.append({
                "id": i,
                "nome": nome,
                "nome_pt": (nomes_pt or {}).get(i, nome),
                "nome_cn": x["name"],
                "tipo": x["type"] if isinstance(x.get("type"), str) else "",  # não textual vira vazio, não descarta o item
                "preco": int(x["price"]),
                "componentes": [str(c) for c in componentes] if isinstance(componentes, list) else [],
                "icone": x["iconPath"] if isinstance(x.get("iconPath"), str) else "",
                "atributos": atributos(x),
            })
            vazios += not (isinstance(x.get("type"), str) and isinstance(x.get("iconPath"), str))
        except (KeyError, TypeError, ValueError, AttributeError, OverflowError):
            ruins += 1
    if ruins:
        print(f"::warning::{ruins} itens do catálogo com campo inválido foram descartados")
    if vazios > limite_ruins(len(equips)):  # poucos são item estranho; muitos é formato novo (filtro e ícones somem)
        print(f"::warning::{vazios} itens do catálogo sem tipo ou ícone em texto (formato novo?); publicados com esses campos vazios")
    return itens, [x["id"] for x in itens if x["id"] not in nomes], ruins


def validar_builds(builds, nomes_campeoes, itens):
    """Avisos para builds.json: campeão, rota ou item inexistente, ou item com nome repetido no catálogo."""
    contagem = {}
    for x in itens:
        contagem[x["nome"]] = contagem.get(x["nome"], 0) + 1
    avisos = []
    for b in builds:
        rotulo = f"{b.get('campeao')} ({b.get('rota')})"
        if b.get("campeao") not in nomes_campeoes:
            avisos.append(f"{rotulo}: campeão desconhecido")
        if b.get("rota") not in ROTAS.values():
            avisos.append(f"{rotulo}: rota desconhecida")
        for nome in b.get("itens", []):
            if nome not in contagem:
                avisos.append(f"{rotulo}: item desconhecido '{nome}'")
            elif contagem[nome] > 1:
                avisos.append(f"{rotulo}: '{nome}' existe {contagem[nome]} vezes no catálogo, a página vai usar o primeiro")
    return avisos


def main(pasta):
    bruto = ler_ranking(pasta)
    herois = ler(pasta / "campeoes.json")["heroList"]
    if not isinstance(herois, dict):  # formato novo: os nomes vêm de nomes_campeoes.json e os retratos somem
        print(f"::warning::heroList em formato inesperado ({type(herois).__name__}); campeões sem retrato e com nome do arquivo de nomes")
        herois = {}
    equips = ler(pasta / "itens.json")["equipList"]
    nomes_c = ler(RAIZ / "nomes_campeoes.json")
    nomes_i = ler(RAIZ / "nomes_itens.json")

    data, campeoes, linhas, sem_nome_c = ranking(bruto, herois, nomes_c, ler(RAIZ / "nomes_campeoes_pt.json"))
    itens, sem_nome_i, ruins = catalogo(equips, nomes_i, ler(RAIZ / "nomes_itens_pt.json"))
    # muitos itens inválidos = formato novo do catálogo: publicar um catálogo vazio seria número errado em silêncio
    catalogo_ok = ruins <= limite_ruins(len(equips)) and bool(itens)
    dia = {"data": data, "fonte": "Tencent, servidor CN (lolm.qq.com)", "campeoes": campeoes, "ranking": linhas}

    saida = RAIZ / "dados"
    saida.mkdir(exist_ok=True)
    variacao_desde_ontem(linhas, saida, data)
    gravar(saida / f"{data}.json", dia)
    historico = sorted(p.name for p in saida.glob("????-??-??.json"))
    if historico[-1] == f"{data}.json":
        gravar(saida / "ultimo.json", dia)
    mais_novo = historico[-1] == f"{data}.json"
    if catalogo_ok and mais_novo:  # reprocessar um dia antigo não troca o catálogo publicado
        # "data": de quando é o catálogo; se ele ficar congelado, a página compara com a data do ranking e avisa
        gravar(saida / "itens.json", {"data": data, "itens": itens})
    elif not catalogo_ok:
        print(f"::warning::catálogo com {ruins} de {len(equips)} itens inválidos (formato novo?); dados/itens.json mantido como estava")

    print(f"{data}: {len(linhas)} linhas, {len(campeoes)} campeões, {len(itens)} itens -> {saida}")
    if tiers_fora(linhas):
        print(f"  [aviso] tier fora de 0 a 5: {tiers_fora(linhas)} (mantido; a página mostra N<valor>)")
    if sem_nome_c:
        print(f"  [aviso] campeões sem nome em inglês: {sem_nome_c} (rode nomes.py)")
    if sem_nome_i:
        print(f"  [aviso] {len(sem_nome_i)} itens sem nome em inglês (aparecem em chinês)")
    builds = ler_builds()
    for a in validar_builds(builds, set(nomes_c.values()), itens):
        print(f"  [aviso] builds.json: {a}")
    print(f"builds: {len(builds)}")
    return 0


def teste():
    linha = {"hero_id": "1", "win_rate": "0.510887", "appear_rate": "0.102671", "forbid_rate": "0.035",
             "strength_level": "3", "strength": "12", "dtstatdate": "20261127"}
    bruto = {"data": {e: {r: [linha] for r in ROTAS} for e in ["0", *ELOS]}}
    bruto["data"]["0"]["1"] = [dict(linha, hero_id="99")]  # elo 0 deve ser ignorado
    data, campeoes, linhas, sem_nome = ranking(bruto, {"1": {"name": "盖伦", "avatar": "a.png"}}, {})
    assert data == "2026-11-27"
    assert len(linhas) == 20 and {l["id"] for l in linhas} == {"1"}
    assert linhas[0] == {"elo": "diamante", "rota": "topo", "id": "1", "win": 51.09, "pick": 10.27,
                         "ban": 3.5, "tier": 3, "posicao": 12}, linhas[0]
    assert campeoes == {"1": {"nome": "盖伦", "nome_pt": "盖伦", "icone": "a.png"}} and sem_nome == ["1"]
    _, campeoes, _, sem_nome = ranking(bruto, {}, {"1": "Garen"})
    assert campeoes["1"]["nome"] == "Garen" and campeoes["1"]["nome_pt"] == "Garen" and sem_nome == []
    _, campeoes, _, _ = ranking(bruto, {}, {"1": "Bard"}, {"1": "Bardo"})
    assert campeoes["1"]["nome"] == "Bard" and campeoes["1"]["nome_pt"] == "Bardo"
    eq = [{"equipId": "1", "name": "cn", "type": "Attack", "price": "100", "from": [], "iconPath": "i.png"},
          {"equipId": "2", "name": "só cn", "type": "Attack", "price": "100", "from": [], "iconPath": "j.png"}]
    cat, _, _ = catalogo(eq, {"1": "Infinity Edge"}, {"1": "Gume do Infinito"})
    assert [(x["nome"], x["nome_pt"]) for x in cat] == [("Infinity Edge", "Gume do Infinito"), ("só cn", "só cn")]

    item = {"ad": "750000", "critRate": "2500", "moveSpeed": "4500", "hp": "0", "cd": "0",
            "description": ["攻击力 +75 攻击力 冷却 +15 技能急速"]}
    assert atributos(item) == {"ad": 75, "critRate": 25, "moveSpeed": 45, "haste": 15}, atributos(item)
    assert atributos({"hpRegen": "7500"}) == {"hpRegen": 75}
    assert atributos({"armorPeneRate": "1250"}) == {"armorPeneRate": 12.5}

    itens = [{"nome": "Infinity Edge"}, {"nome": "Redemption"}, {"nome": "Redemption"}]
    ok = {"campeao": "Garen", "rota": "topo", "itens": ["Infinity Edge"]}
    assert validar_builds([ok], {"Garen"}, itens) == []
    ruim = {"campeao": "Garem", "rota": "top", "itens": ["Infinty Edge", "Redemption"]}
    avisos = validar_builds([ruim], {"Garen"}, itens)
    assert len(avisos) == 4 and "campeão desconhecido" in avisos[0] and "2 vezes" in avisos[3], avisos
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        quebrado = Path(tmp) / "builds.json"
        quebrado.write_text('{"builds": [{"campeao": "Garen",}]}', encoding="utf-8")  # vírgula sobrando
        assert ler_builds(quebrado) == []
        quebrado.write_text('{"builds": [{"campeao": "Garen", "rota": "topo", "itens": []}, {"campeao": "X"}]}', encoding="utf-8")
        assert [b["campeao"] for b in ler_builds(quebrado)] == ["Garen"]
        quebrado.write_text('{"builds": [{"campeao": ["Garen"], "rota": "topo", "itens": []},'
                            ' {"campeao": "Garen", "rota": "topo", "itens": [["x"]]},'
                            ' {"campeao": "Garen", "rota": "topo", "itens": [], "revisado": 20261128}]}', encoding="utf-8")
        assert ler_builds(quebrado) == []
        quebrado.write_text('{"builds": null}', encoding="utf-8")
        assert ler_builds(quebrado) == []
        try:
            gravar(Path(tmp) / "x.json", {"win": float("nan")})
            raise AssertionError("NaN deveria ser recusado")
        except ValueError:
            pass
    assert inteiro("3") == 3 and inteiro("") is None and inteiro(None) is None and inteiro(float("inf")) is None
    # elos altos com linha velha, linha inválida e bloco em formato estranho: descartados, Diamante+ intacto
    base = {"hero_id": "1", "win_rate": "0.5", "appear_rate": "0.1", "forbid_rate": "0", "strength_level": "1",
            "strength": "2", "dtstatdate": "20261127"}
    bruto2 = {"data": {"1": {r: [base] for r in ROTAS}, "2": [], "3": {"1": None},
                       "4": {"1": [dict(base, dtstatdate="20261001"), dict(base, win_rate=""), dict(base, hero_id="2")]}}}
    bruto2["data"]["1"]["2"] = [dict(base, strength=float("inf"))]  # posição infinita: vira vazio, não derruba
    data2, _, linhas2, _ = ranking(bruto2, {}, {})
    assert [l["posicao"] for l in linhas2 if l["elo"] == "diamante" and l["rota"] == "topo"] == [None]
    assert data2 == "2026-11-27" and len(linhas2) == 6, linhas2
    assert [l["id"] for l in linhas2 if l["elo"] == "pico"] == ["2"]
    # catálogo: item com preço vazio é descartado; "from" nulo vira lista vazia
    cat, _, _ = catalogo([{"equipId": "1", "name": "a", "type": "Attack", "price": "", "from": [], "iconPath": "i"},
                       {"equipId": "2", "name": "b", "type": "Attack", "price": "300", "from": None, "iconPath": "j"}], {})
    assert [(x["id"], x["componentes"]) for x in cat] == [("2", [])], cat
    # id numérico acha o nome; preço infinito (1e400) é descartado sem derrubar
    cat, sem, ruins = catalogo([{"equipId": 2, "name": "b", "type": "Attack", "price": "300", "iconPath": "j"},
                                {"equipId": "3", "name": "c", "type": "Attack", "price": float("inf"), "iconPath": "k"}], {"2": "Sword"})
    assert [(x["id"], x["nome"]) for x in cat] == [("2", "Sword")] and sem == [] and ruins == 1, (cat, sem, ruins)
    assert limite_ruins(186) == 9 and limite_ruins(40) == 5
    # tipo/ícone não textual: item mantido com campo vazio; aviso só quando são muitos (formato novo)
    import contextlib, io
    estranho = lambda n: {"equipId": str(n), "name": "x", "type": 7, "price": "1", "iconPath": None}
    with contextlib.redirect_stdout(io.StringIO()) as saida_cat:
        cat, _, ruins = catalogo([estranho(1)], {})
    assert [(x["tipo"], x["icone"]) for x in cat] == [("", "")] and ruins == 0 and "sem tipo" not in saida_cat.getvalue()
    with contextlib.redirect_stdout(io.StringIO()) as saida_cat:
        catalogo([estranho(n) for n in range(6)], {})
    assert "::warning::6 itens do catálogo sem tipo ou ícone" in saida_cat.getvalue(), saida_cat.getvalue()

    # variação desde o dia anterior: positivo = melhorou (posição e tier, menor é melhor)
    hoje = lambda: [{"elo": "diamante", "rota": "topo", "id": i, "posicao": p, "tier": t}
                    for i, p, t in [("1", 3, 1), ("2", 8, 3), ("3", 5, 2), ("4", None, 2), ("5", 4, 2)]]
    primeiro = variacao(hoje(), [])
    assert all(l["var_posicao"] is None and l["var_tier"] is None for l in primeiro), primeiro  # primeiro dia
    ontem = [{"elo": "diamante", "rota": "topo", "id": "1", "posicao": 6, "tier": 2},   # subiu
             {"elo": "diamante", "rota": "topo", "id": "2", "posicao": 4, "tier": 1},   # caiu
             {"elo": "diamante", "rota": "selva", "id": "3", "posicao": 1, "tier": 0},  # 3 não estava no topo ontem
             {"elo": "mestre", "rota": "topo", "id": "3", "posicao": 1, "tier": 0},
             {"elo": "diamante", "rota": "topo", "id": "4", "posicao": 7, "tier": 2},   # posição vazia hoje
             {"elo": "diamante", "rota": "topo", "id": "5", "posicao": None, "tier": None}]  # vazios ontem
    v = {l["id"]: (l["var_posicao"], l["var_tier"]) for l in variacao(hoje(), ontem)}
    assert v == {"1": (3, 1), "2": (-4, -2), "3": (None, None), "4": (None, 0), "5": (None, None)}, v
    repetida = ontem + [dict(ontem[0], posicao=1, tier=0)]  # cópia repetida no fim do arquivo de ontem: vale a primeira
    assert variacao(hoje(), repetida)[0]["var_posicao"] == 3
    # valores que não são inteiros de verdade (NaN, True, 2.0) não viram seta
    estranho = [{"elo": "diamante", "rota": "topo", "id": i, "posicao": p, "tier": t}
                for i, p, t in [("1", float("nan"), True), ("2", 2.0, float("inf"))]]
    v = {l["id"]: (l["var_posicao"], l["var_tier"]) for l in variacao(hoje(), estranho)}
    assert v["1"] == (None, None) and v["2"] == (None, None), v
    with tempfile.TemporaryDirectory() as tmp:
        saida = Path(tmp)
        assert dia_anterior(saida, "2026-11-28") is None
        for n in ("2026-11-25.json", "2026-11-27.json", "2026-11-28.json", "2026-11-29.json", "ultimo.json", "itens.json"):
            (saida / n).write_text("{}", encoding="utf-8")
        assert dia_anterior(saida, "2026-11-28").name == "2026-11-27.json"  # ontem, nunca o próprio dia
        assert dia_anterior(saida, "2026-11-25") is None
        assert dia_anterior(saida, "2026-11-27") is None  # buraco: 11-25 existe, 11-26 não; dois dias não é "desde ontem"
        (saida / "2026-12-01.json").write_text('{"ranking": [{"elo": "diamante", "rota": "topo", "id": "1", "posicao": 6, "tier": 2}]}',
                                               encoding="utf-8")
        (saida / "2026-12-03.json").write_text("{}", encoding="utf-8")
        v = variacao_desde_ontem(hoje(), saida, "2026-12-03")  # 12-02 falta: nada de comparar com 12-01
        assert all(l["var_posicao"] is None and l["var_tier"] is None for l in v), v
        v = variacao_desde_ontem(hoje(), saida, "2026-12-02")  # consecutivo
        assert (v[0]["var_posicao"], v[0]["var_tier"]) == (3, 1), v[0]
        for conteudo in ('{"ranking": [{"elo": "diamante", "rota": "topo", "id": "1", "posicao": NaN, "tier": true}]}',
                         '{"ranking": [1, 2]}', '{"ranking": {"a": 1}}', "[]", "{quebrado", ""):
            (saida / "2026-12-01.json").write_text(conteudo, encoding="utf-8")
            v = variacao_desde_ontem(hoje(), saida, "2026-12-02")  # ilegível ou estranho: vazio, sem exceção
            assert all(l["var_posicao"] is None and l["var_tier"] is None for l in v), (conteudo, v)
    assert tiers_fora([{"tier": t} for t in (0, 5, None, 6, -1, 6)]) == [-1, 6]
    with tempfile.TemporaryDirectory() as tmp:
        raw = Path(tmp)
        for nome, arquivos in [("2026-11-27", 3), ("2026-11-28", 3), ("2026-11-29", 2), ("_rejeitado", 3), ("notas", 3)]:
            (raw / nome).mkdir()
            for n in ("ranking", "campeoes", "itens")[:arquivos]:
                (raw / nome / f"{n}.json").write_text("{}", encoding="utf-8")
        (raw / "2026-11-31").mkdir()
        for n in ("ranking", "campeoes", "itens"):
            (raw / "2026-11-31" / f"{n}.json").write_text("{}", encoding="utf-8")
        assert [p.name for p in pastas_brutas(raw)] == ["2026-11-27", "2026-11-28"]  # sem incompletas, _rejeitado nem data inválida
    # main(): a cópia mais completa (ranking-completo-<hora>.json) vence; itens.json ganha "data"; catálogo em formato novo mantém o anterior
    global RAIZ
    raiz_original = RAIZ
    try:
        with tempfile.TemporaryDirectory() as tmp:
            RAIZ = Path(tmp)
            for n in ("nomes_campeoes", "nomes_campeoes_pt", "nomes_itens", "nomes_itens_pt"):
                (RAIZ / f"{n}.json").write_text("{}", encoding="utf-8")
            (RAIZ / "builds.json").write_text('{"builds": []}', encoding="utf-8")
            linha = {"hero_id": "1", "win_rate": "0.5", "appear_rate": "0.1", "forbid_rate": "0",
                     "strength_level": "1", "strength": "2", "dtstatdate": "20261127"}
            item = {"equipId": "10", "name": "x", "type": "Attack", "price": "300", "from": [], "iconPath": "i"}
            def dia(nome, ranking, completo=None, itens=None):
                pasta = RAIZ / "raw" / nome
                pasta.mkdir(parents=True)
                (pasta / "ranking.json").write_text(json.dumps(ranking), encoding="utf-8")
                if completo:
                    (pasta / "ranking-completo-2026-11-28T091700Z.json").write_text(json.dumps(completo), encoding="utf-8")
                (pasta / "campeoes.json").write_text('{"heroList": {}}', encoding="utf-8")
                (pasta / "itens.json").write_text(json.dumps({"equipList": itens or [item]}), encoding="utf-8")
                return pasta
            so_base = {"data": {"1": {r: [linha] for r in ROTAS}}}
            cheio = {"data": {e: {r: [dict(linha, win_rate="0.6")] for r in ROTAS} for e in ELOS}}
            main(dia("2026-11-27", so_base, completo=cheio))
            ultimo = ler(RAIZ / "dados" / "ultimo.json")
            assert {l["elo"] for l in ultimo["ranking"]} == set(ELOS.values()) and ultimo["ranking"][0]["win"] == 60.0
            assert ler(RAIZ / "dados" / "itens.json")["data"] == "2026-11-27"
            sem_icone = [{k: v for k, v in dict(item, equipId=str(n)).items() if k != "name"} for n in range(10)]
            main(dia("2026-11-28", json.loads(json.dumps(so_base).replace("20261127", "20261128")), itens=sem_icone))
            assert ler(RAIZ / "dados" / "itens.json")["data"] == "2026-11-27"  # catálogo anterior mantido
            assert ler(RAIZ / "dados" / "ultimo.json")["data"] == "2026-11-28"
            # reprocessar o dia 27 (mais antigo) não troca ultimo.json nem itens.json
            (RAIZ / "dados" / "itens.json").write_text('{"data": "2026-11-28", "itens": []}', encoding="utf-8")
            main(RAIZ / "raw" / "2026-11-27")
            assert ler(RAIZ / "dados" / "itens.json")["data"] == "2026-11-28"
            assert ler(RAIZ / "dados" / "ultimo.json")["data"] == "2026-11-28"
            # linha repetida: fica a primeira
            rep = {"data": {"1": {r: [linha, dict(linha, win_rate="0.9")] for r in ROTAS}}}
            _, _, linhas_rep, _ = ranking(rep, {}, {})
            assert len(linhas_rep) == 5 and {l["win"] for l in linhas_rep} == {50.0}
            # cada lista vem da versão com mais linhas válidas dela: uma cópia que perde Mestre+ não apaga o Mestre+,
            # e linhas com erro (taxa fora de 0..1) não contam
            d29 = lambda e, n, **k: [dict(linha, hero_id=str(i), dtstatdate="20261129", **k) for i in range(1, n + 1)]
            primeira = {"data": {"1": {r: d29("1", 1) for r in ROTAS}, "2": {r: d29("2", 2) for r in ROTAS}}}
            depois = {"data": {"1": {r: d29("1", 2) for r in ROTAS}, "2": {r: [] for r in ROTAS},
                               "3": {r: d29("3", 1) for r in ROTAS}, "4": {r: d29("4", 3, win_rate="7") for r in ROTAS}}}
            pasta = dia("2026-11-29", primeira, completo=depois)
            montado = ler_ranking(pasta)
            assert {e: len(montado["data"][e]["1"]) for e in ("1", "2", "3")} == {"1": 2, "2": 2, "3": 1}, montado
            assert "4" not in montado["data"]  # o Pico da cópia só tem linhas com erro: não entra
            with contextlib.redirect_stdout(io.StringIO()) as saida_main:
                (pasta / "campeoes.json").write_text('{"heroList": []}', encoding="utf-8")
                main(pasta)
            assert "heroList em formato inesperado" in saida_main.getvalue(), saida_main.getvalue()
            assert {l["elo"] for l in ler(RAIZ / "dados" / "2026-11-29.json")["ranking"]} == {"diamante", "mestre", "desafiante"}
    finally:
        RAIZ = raiz_original
    print("autoverificação ok")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if "--teste" in sys.argv:
        sys.exit(teste())
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    pasta = ultima_pasta(args)
    sys.exit(main(pasta.resolve()))
