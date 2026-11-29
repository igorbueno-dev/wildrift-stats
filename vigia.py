"""Vigia de patch: o que mudou nos itens e quais builds precisam de revisão.

Junta duas fontes:
  1. Catálogo da Tencent (raw/*/itens.json): compara um dia com o anterior e acha preço,
     atributos e receita que mudaram, além de itens novos e removidos. Números exatos do servidor CN.
  2. Notas oficiais da atualização (wildrift.leagueoflegends.com): itens citados em cada nota,
     com o texto da mudança em pt-BR (e em inglês, se não houver em português).

Gera dados/vigia.json: {"mudancas": [...], "notas": [...], "alertas": {"Campeão|rota": [...]}}.
Uma build gera alerta quando um item dela mudou depois da data "revisado" em builds.json.

Uso:
    python vigia.py           # atualiza dados/vigia.json
    python vigia.py --teste   # autoverificação
"""
import datetime as dt
import contextlib
import html
import io
import json
import re
import sys
import urllib.request
from pathlib import Path

from normalizar import atributos, gravar, ler, ler_builds, limite_ruins, pastas_brutas

LEITOR = 1  # versão do leitor de notas: suba ao mudar itens_da_nota/campeoes_da_nota para reler as notas guardadas

RAIZ = Path(__file__).resolve().parent
SITE = "https://wildrift.leagueoflegends.com"
LISTA = f"{SITE}/en-us/news/game-updates/"
SLUG = re.compile(r"/en-us/news/game-updates/(wild-rift-patch-notes-[a-z0-9-]+)")
# "Items", "Item Adjustments", "Itens", "Ajustes em itens", "Boots Adjustments", "Ajustes nas botas"
SECAO_ITENS = re.compile(r"\b(ite(ms?|ns)|boots|botas)\b", re.I)


# ---------- catálogo ----------

def resumo_item(x):
    if not isinstance(x.get("name"), str):
        raise ValueError("nome do item em formato inesperado")
    componentes = x.get("from") or []
    return {"preco": int(x["price"]), "atributos": atributos(x),
            "componentes": sorted(str(c) for c in componentes) if isinstance(componentes, list) else [], "nome_cn": x["name"]}


def diferencas(antes, depois, data):
    """Compara dois catálogos ({id: resumo}) e devolve a lista de mudanças daquele dia."""
    eventos = []
    # ordem numérica quando o id é número; um id estranho vai para o fim em vez de derrubar o vigia
    # isdigit() aceitaria "²", que int() recusa; e int() recusa textos com mais de 4300 dígitos
    numero = lambda i: re.fullmatch(r"[0-9]{1,18}", str(i)) is not None
    for i in sorted(set(antes) | set(depois), key=lambda i: (not numero(i), int(i) if numero(i) else 0, str(i))):
        if i not in antes:
            eventos.append({"data": data, "id": i, "tipo": "novo"})
        elif i not in depois:
            eventos.append({"data": data, "id": i, "tipo": "removido"})
        else:
            a, d = antes[i], depois[i]
            campos = {}
            for k in ("preco", "componentes", "nome_cn"):
                if a[k] != d[k]:
                    campos[k] = [a[k], d[k]]
            for k in sorted(set(a["atributos"]) | set(d["atributos"])):
                va, vd = a["atributos"].get(k, 0), d["atributos"].get(k, 0)
                if va != vd:
                    campos[k] = [va, vd]
            if campos:
                eventos.append({"data": data, "id": i, "tipo": "alterado", "campos": campos})
    return eventos


def mudancas_catalogo(raw=None):
    # shortcut: relê todos os dias a cada execução (~200 KB por dia); se ficar lento, guardar o último catálogo visto.
    eventos, anterior = [], None
    for pasta in pastas_brutas(raw):
        try:
            atual, ruins = {}, 0
            lista = ler(pasta / "itens.json")["equipList"]
            for x in lista:
                try:  # item com campo estranho fica de fora da comparação, como no normalizar.py
                    atual[str(x["equipId"])] = resumo_item(x)
                except (KeyError, TypeError, ValueError, AttributeError, OverflowError):
                    ruins += 1
            if ruins > limite_ruins(len(lista)) or not atual:
                # formato novo: comparar daria "item removido" para o catálogo inteiro
                raise ValueError(f"{ruins} de {len(lista)} itens inválidos")
        except (ValueError, KeyError, TypeError) as e:
            # um dia com formato novo fica guardado em raw/; pular aqui evita que ele derrube o vigia para sempre
            print(f"::warning::catálogo de {pasta.name} ilegível, dia pulado: {e}")
            continue
        if anterior is not None:
            # a pasta tem a data dos dados do ranking; o catálogo foi baixado no dia seguinte, e é essa a data
            # que se compara com o "revisado" das builds (senão a mudança passaria por antiga e não alertaria)
            baixado = (dt.date.fromisoformat(pasta.name) + dt.timedelta(days=1)).isoformat()
            eventos += diferencas(anterior, atual, baixado)
        anterior = atual
    return eventos


# ---------- notas da atualização ----------

def baixar(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read().decode("utf-8")


def normalizar_nome(s):
    s = html.unescape(re.sub(r"<[^>]+>", "", s)).replace("\xa0", " ").replace("’", "'")
    s = re.sub(r"\s*[\[(].*$", "", s)  # "Armorcrusher Boots (Boots of Dynamism upgrade) [New]" -> "Armorcrusher Boots"
    return s.strip().lower()


def texto(fragmento):
    """Linhas de <p> e <li> de um trecho de HTML."""
    linhas = []
    for tag, conteudo in re.findall(r"<(p|li)\b[^>]*>(.*?)</\1>", fragmento, re.S):
        t = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", conteudo)).replace("\xa0", " ")).strip()
        t = re.sub(r"\s*;\s*→\s*", " → ", t)  # as notas em pt-BR trazem "3.000 de ouro ;→ 2.900"
        if t:
            linhas.append(("• " if tag == "li" else "") + t)
    return linhas


def itens_da_nota(pagina, nome_para_id):
    """{id do item: [linhas]} com os itens citados nas seções de itens de uma nota."""
    corpo = pagina.split("__NEXT_DATA__")[0]
    inicio = corpo.find('data-testid="rich-text-html"')
    corpo = corpo[inicio:] if inicio >= 0 else corpo
    titulos = list(re.finditer(r"<(h2|h3|h4)\b[^>]*>(.*?)</\1>", corpo, re.S))
    # A seção de itens pode ser um h2 ("Item Adjustments") ou um h3 dentro de outro h2 ("GAMEPLAY CHANGES" > "ITEMS").
    achados, itens_h2, itens_h3 = {}, False, False
    for n, m in enumerate(titulos):
        nivel, nome = m.group(1), normalizar_nome(m.group(2))
        if nome not in nome_para_id and nome[:-1] in nome_para_id and nome.endswith("s"):
            nome = nome[:-1]  # grafia do PC: "Lord Dominik's Regards"
        if nivel == "h2":
            itens_h2, itens_h3 = bool(SECAO_ITENS.search(nome)), False
            continue
        if nivel == "h3" and nome not in nome_para_id:
            itens_h3 = bool(SECAO_ITENS.search(nome))
            continue
        if (itens_h2 or itens_h3) and nome in nome_para_id:
            fim = titulos[n + 1].start() if n + 1 < len(titulos) else len(corpo)
            achados[nome_para_id[nome]] = texto(corpo[m.end():fim])
    return achados


def chave_campeao(nome):
    """'KAI'SA', 'Kai'Sa', 'NUNU & WILLUMP' -> 'kaisa', 'nunuwillump'."""
    return re.sub(r"[^a-z]", "", nome.lower())


def campeoes_da_nota(pagina):
    """{chave do campeão: {"resumo": [linhas], "mudancas": [{"titulo", "linhas"}]}} dos blocos de campeão."""
    corpo = pagina.split("__NEXT_DATA__")[0]
    achados = {}
    partes = re.split(r'(?=<div data-testid="character-changes-(?!summary)[^"]+")', corpo)
    for parte in partes[1:]:
        nome = re.match(r'<div data-testid="character-changes-([^"]+)"', parte).group(1)
        # termina no próximo bloco que não é de campeão (rodapé, outra seção)
        parte = re.split(r'data-testid="(?:bladeheader|blade-content)"', parte)[0]
        parte = re.sub(r'<p[^>]*data-testid="character-name"[^>]*>.*?</p>', "", parte, flags=re.S)
        trechos = re.split(r'data-testid="character-change-\d+"', parte)
        mudancas = []
        for t in trechos[1:]:
            m = re.search(r'<(\w+)[^>]*data-testid="character-ability-title"[^>]*>(.*?)</\1>', t, re.S)
            titulo = html.unescape(re.sub(r"<[^>]+>", "", m.group(2))).strip() if m else ""
            mudancas.append({"titulo": titulo, "linhas": texto(t.replace(m.group(0), "") if m else t)})
        achados[chave_campeao(html.unescape(nome))] = {"resumo": texto(trechos[0]), "mudancas": mudancas}
    return achados


MENOR_MELHOR = re.compile(r"cooldown|cost|mana|energy|cast time|windup|delay", re.I)


def classificar(campeao_en):
    """'buff', 'nerf' ou 'ajuste' pelos números das linhas 'A → B' (texto em inglês).

    Compara a média dos números antes e depois; em recarga, custo e afins, subir é nerf.
    Sem números, tenta palavras do resumo. Na dúvida, 'ajuste'.
    """
    sinais = []
    for m in campeao_en["mudancas"]:
        for linha in m["linhas"]:
            if "→" not in linha:
                continue
            rotulo, _, valores = linha.lstrip("• ").partition(":")
            antes, _, depois = (valores or rotulo).partition("→")
            na = [float(x) for x in re.findall(r"\d+(?:\.\d+)?", antes)]
            nd = [float(x) for x in re.findall(r"\d+(?:\.\d+)?", depois)]
            if not na or not nd:
                continue
            delta = sum(nd) / len(nd) - sum(na) / len(na)
            if delta:
                sinais.append((delta > 0) != bool(MENOR_MELHOR.search(rotulo)))
    if sinais:
        return "buff" if all(sinais) else "nerf" if not any(sinais) else "ajuste"
    resumo = " ".join(campeao_en["resumo"]).lower()
    buff = re.search(r"\b(buff|boost|increas|stronger|improv)", resumo)
    nerf = re.search(r"\b(nerf|tone|toning|reduc|too strong|overperform|weaken|pull(ing)? back)", resumo)
    return "buff" if buff and not nerf else "nerf" if nerf and not buff else "ajuste"


def patch_do_slug(slug):
    """'wild-rift-patch-notes-5-2a' -> '5.2a'; 'wild-rift-patch-notes-52' -> '5.2'."""
    resto = slug.removeprefix("wild-rift-patch-notes-").strip("-")
    m = re.fullmatch(r"(\d)-?(\d)([a-z]?)", resto)
    return f"{m.group(1)}.{m.group(2)}{m.group(3)}" if m else resto


def ler_nota(slug, en_por_nome, pt_por_nome, campeao_por_chave):
    url_en = f"{SITE}/en-us/news/game-updates/{slug}/"
    pagina_en = baixar(url_en)
    titulo = re.search(r'"name":"Wild Rift Patch Notes ([0-9][0-9.]*[a-zA-Z]?)', pagina_en)
    data = re.search(r'"datePublished":"(\d{4}-\d{2}-\d{2})', pagina_en)
    try:
        pagina_pt = baixar(f"{SITE}/pt-br/news/game-updates/{slug}/")
    except OSError:
        pagina_pt = ""
    en = itens_da_nota(pagina_en, en_por_nome)
    pt = itens_da_nota(pagina_pt, pt_por_nome) if pagina_pt else {}
    camp_en = campeoes_da_nota(pagina_en)
    camp_pt = campeoes_da_nota(pagina_pt) if pagina_pt else {}
    campeoes = {}
    for chave, c in camp_en.items():
        if chave not in campeao_por_chave:
            print(f"  [aviso] {slug}: campeão não reconhecido '{chave}'")
            continue
        texto_pt = camp_pt.get(chave)
        campeoes[campeao_por_chave[chave]] = {
            "tipo": classificar(c),
            **(texto_pt or c),
            "idioma": "pt" if texto_pt else "en",
        }
    return {
        "slug": slug,
        "patch": titulo.group(1).lower() if titulo else patch_do_slug(slug),
        "data": data.group(1) if data else None,
        "url": f"{SITE}/pt-br/news/game-updates/{slug}/" if pagina_pt else url_en,
        "itens": {i: {"linhas": pt.get(i) or linhas, "idioma": "pt" if pt.get(i) else "en"} for i, linhas in en.items()},
        "campeoes": campeoes,
        "leitor": LEITOR,
    }


def versao_leitor(nota):
    # notas guardadas antes do campo "leitor" e já com campeões foram lidas pelo leitor 1
    return nota.get("leitor", 1 if "campeoes" in nota else 0)


def notas_atualizadas(cache, en_por_nome, pt_por_nome, campeao_por_chave):
    """Baixa só as notas novas. Falha de rede vira aviso: o vigia nunca derruba a coleta."""
    notas = {n["slug"]: n for n in cache}
    try:
        slugs = sorted(set(SLUG.findall(baixar(LISTA))))
    except Exception as e:  # qualquer falha (rede, resposta cortada, página de bot) só gera aviso
        print(f"::warning::lista de notas indisponível: {e}")
        return cache
    if not slugs:
        print("::warning::a lista de notas da Riot veio sem nenhuma nota; o formato do site pode ter mudado")
    for slug in slugs:
        if versao_leitor(notas.get(slug, {})) == LEITOR:
            continue
        try:
            notas[slug] = ler_nota(slug, en_por_nome, pt_por_nome, campeao_por_chave)
            n = notas[slug]
            print(f"  nota {n['patch']}: {len(n['itens'])} itens, {len(n['campeoes'])} campeões")
            if not n["itens"] and not n["campeoes"]:
                print(f"::warning::nota {n['patch']} sem itens nem campeões; confira se o formato mudou ({n['url']})")
            elif not n["campeoes"]:
                print(f"::warning::nota {n['patch']} com itens mas sem campeões; confira se o formato mudou ({n['url']})")
        except Exception as e:
            print(f"::warning::nota {slug} indisponível: {e}")
    return sorted(notas.values(), key=lambda n: n["data"] or "", reverse=True)


# ---------- alertas ----------

def alertas(builds, mudancas, notas, id_por_nome):
    saida = {}
    for b in builds:
        revisado = b.get("revisado", "")
        ids = {id_por_nome[n] for n in b["itens"] if n in id_por_nome}
        lista = [{"data": m["data"], "id": m["id"], "fonte": "catálogo", "tipo": m["tipo"]}
                 for m in mudancas if m["id"] in ids and m["data"] > revisado]
        lista += [{"data": n["data"], "id": i, "fonte": f"nota {n['patch']}", "url": n["url"]}
                  for n in notas if n["data"] and n["data"] > revisado for i in n["itens"] if i in ids]
        if lista:
            saida[f"{b['campeao']}|{b['rota']}"] = sorted(lista, key=lambda a: a["data"], reverse=True)
    return saida


def main():
    nomes_en = ler(RAIZ / "nomes_itens.json")
    nomes_pt = ler(RAIZ / "nomes_itens_pt.json")
    en_por_nome = {normalizar_nome(n): i for i, n in nomes_en.items()}
    pt_por_nome = {normalizar_nome(n): i for i, n in nomes_pt.items()}
    arquivo = RAIZ / "dados" / "vigia.json"
    cache = ler(arquivo)["notas"] if arquivo.exists() else []

    campeao_por_chave = {chave_campeao(n): i for i, n in ler(RAIZ / "nomes_campeoes.json").items()}

    mudancas = mudancas_catalogo()
    notas = notas_atualizadas(cache, en_por_nome, pt_por_nome, campeao_por_chave)
    builds = ler_builds()
    sem_data = [f"{b['campeao']} ({b['rota']})" for b in builds if not b.get("revisado")]
    if sem_data:
        print(f"  [aviso] builds sem data de revisão (todo patch vai gerar alerta): {sem_data}")
    al = alertas(builds, mudancas, notas, {n: i for i, n in nomes_en.items()})

    gravar(arquivo, {"gerado": dt.date.today().isoformat(), "mudancas": mudancas, "notas": notas, "alertas": al})
    print(f"vigia: {len(mudancas)} mudanças no catálogo, {len(notas)} notas, {len(al)} builds para revisar")
    return 0


def teste():
    item = {"price": "3000", "from": ["2", "1"], "name": "无尽", "ad": "650000", "description": []}
    a = {"10": resumo_item(item), "11": resumo_item(dict(item, name="x"))}
    d = {"10": resumo_item(dict(item, price="3100", ad="700000", critRate="2500")), "12": resumo_item(item)}
    ev = diferencas(a, d, "2026-12-01")
    assert ev == [
        {"data": "2026-12-01", "id": "10", "tipo": "alterado",
         "campos": {"preco": [3000, 3100], "ad": [65, 70], "critRate": [0, 25]}},
        {"data": "2026-12-01", "id": "11", "tipo": "removido"},
        {"data": "2026-12-01", "id": "12", "tipo": "novo"},
    ], ev
    assert diferencas(a, a, "x") == []
    assert [e["id"] for e in diferencas({"10": a["10"]}, {"10": a["10"], "": a["10"], "2104a": a["10"], "²": a["10"]}, "x")] == ["", "2104a", "²"]
    assert resumo_item(dict(item, **{"from": None}))["componentes"] == []
    assert [e["id"] for e in diferencas({}, {"1" * 19: a["10"]}, "x")] == ["1" * 19]  # 19 dígitos: não vira int
    try:
        resumo_item(dict(item, name=float("inf")))
        raise AssertionError("nome não textual deveria ser recusado")
    except ValueError:
        pass

    assert normalizar_nome("Luden&#x27;s Echo") == "luden's echo"
    assert normalizar_nome("Luden’s Echo") == "luden's echo"
    assert normalizar_nome("Armorcrusher Boots (Boots of Dynamism upgrade) [New]") == "armorcrusher boots"

    pagina = """<div data-testid="rich-text-html"><h2>Champions</h2><h4>Garen</h4><p>Q forte</p>
      <h2>Items</h2><h4>Thornmail</h4><p>Base Stats</p><ul><li>Armor: 60 &rarr; 70</li></ul>
      <h3>Marksman Item Adjustments</h3><h4>Infinity&nbsp;Edge</h4><ul><li>AD: 70 → 75</li></ul>
      <h2>Runes</h2><h4>Heartsteel</h4><p>skin, não item</p></div>__NEXT_DATA__<h4>Thornmail</h4>"""
    nomes = {"thornmail": "1", "infinity edge": "2", "heartsteel": "3", "garen": "4"}
    assert itens_da_nota(pagina, nomes) == {"1": ["Base Stats", "• Armor: 60 → 70"], "2": ["• AD: 70 → 75"]}
    # seção de itens como h3 dentro de um h2 genérico; outro h3 fecha a seção
    pagina = """<div data-testid="rich-text-html"><h2>GAMEPLAY CHANGES</h2><h3>ITEMS</h3><h4>Thornmail</h4><p>a</p>
      <h3>Runes</h3><h4>Heartsteel</h4><p>b</p><h2>Items Removed</h2><h3>Infinity Edge</h3><p>c</p></div>"""
    assert itens_da_nota(pagina, nomes) == {"1": ["a"], "2": ["c"]}
    pagina = """<div data-testid="rich-text-html"><h2>BOOTS ADJUSTMENTS</h2><h4>Thornmails</h4>
      <ul><li>Preço: 3.000 de ouro ;→ 2.900 de ouro</li></ul></div>"""
    assert itens_da_nota(pagina, nomes) == {"1": ["• Preço: 3.000 de ouro → 2.900 de ouro"]}
    bloco = """<div data-testid="blade-content"><div data-testid="character-changes-KAI'SA" class="x">
      <p data-testid="character-name">KAI'SA</p><div data-testid="character-changes-summary"><p>Giving her a boost.</p></div>
      <div data-testid="character-change-0"><h4 data-testid="character-ability-title">Icathian Rain</h4>
        <ul><li>Damage: 6%/7%/8%/9% → 5.5%/7%/8.5%/10%</li></ul></div>
      <div data-testid="character-change-1"><p data-testid="character-ability-title">Killer Instinct</p>
        <ul><li>Cooldown: 80/70/60 → 70/60/50</li></ul></div></div>
      <div data-testid="bladeheader">RUNES</div><p>rodapé</p>"""
    c = campeoes_da_nota(bloco)
    assert list(c) == ["kaisa"], c
    assert c["kaisa"]["resumo"] == ["Giving her a boost."]
    assert c["kaisa"]["mudancas"] == [{"titulo": "Icathian Rain", "linhas": ["• Damage: 6%/7%/8%/9% → 5.5%/7%/8.5%/10%"]},
                                      {"titulo": "Killer Instinct", "linhas": ["• Cooldown: 80/70/60 → 70/60/50"]}], c
    assert classificar(c["kaisa"]) == "buff"  # dano médio sobe, recarga cai
    nerf = {"resumo": [], "mudancas": [{"titulo": "Q", "linhas": ["• Mana Cost: 40 → 50", "• Damage: 100 → 90"]}]}
    assert classificar(nerf) == "nerf"
    misto = {"resumo": [], "mudancas": [{"titulo": "Q", "linhas": ["• Damage: 100 → 110", "• Cooldown: 8 → 9"]}]}
    assert classificar(misto) == "ajuste"
    assert classificar({"resumo": ["We're toning down her laning."], "mudancas": [{"titulo": "W", "linhas": ["Removed bonus"]}]}) == "nerf"
    assert chave_campeao("Nunu & Willump") == chave_campeao("NUNU & WILLUMP") == "nunuwillump"
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        raw = Path(tmp)
        for dia, preco in [("2026-11-27", "3000"), ("2026-11-28", "3100")]:
            (raw / dia).mkdir()
            for n in ("ranking", "campeoes"):
                (raw / dia / f"{n}.json").write_text("{}", encoding="utf-8")
            (raw / dia / "itens.json").write_text(json.dumps({"equipList": [dict(item, equipId="10", price=preco)]}), encoding="utf-8")
        ev = mudancas_catalogo(raw)
        # pasta 2026-11-28 = dados de 28/11, baixados em 29/11: a mudança conta a partir de 29/11
        assert [(e["data"], e["campos"]["preco"]) for e in ev] == [("2026-11-29", [3000, 3100])], ev
        assert alertas([{"campeao": "Caitlyn", "rota": "atirador", "itens": ["Infinity Edge"], "revisado": "2026-11-28"}], ev, [], {"Infinity Edge": "10"})
        # dia com catálogo em formato novo (sem iconPath não importa aqui; preço some em todos): pulado, sem "removido" em massa
        (raw / "2026-11-29").mkdir()
        for n in ("ranking", "campeoes"):
            (raw / "2026-11-29" / f"{n}.json").write_text("{}", encoding="utf-8")
        (raw / "2026-11-29" / "itens.json").write_text(json.dumps({"equipList": [{"equipId": str(k)} for k in range(30)]}), encoding="utf-8")
        assert [e["tipo"] for e in mudancas_catalogo(raw)] == ["alterado"]
    assert versao_leitor({"campeoes": {}}) == 1 and versao_leitor({"itens": {}}) == 0
    assert versao_leitor({"campeoes": {}, "leitor": LEITOR}) == LEITOR
    # notas_atualizadas: falha de qualquer tipo na lista ou numa nota vira aviso e mantém o cache
    global baixar, ler_nota
    original, ler_original = baixar, ler_nota
    try:
        def explode(url):
            raise ValueError("resposta cortada")
        baixar = explode
        cache = [{"slug": "wild-rift-patch-notes-7-3g", "data": "2026-11-25"}]
        assert notas_atualizadas(cache, {}, {}, {}) == cache
        baixar = lambda url: 'href="/en-us/news/game-updates/wild-rift-patch-notes-7-4/"' if url == LISTA else explode(url)
        assert [n["slug"] for n in notas_atualizadas(cache, {}, {}, {})] == ["wild-rift-patch-notes-7-3g"]
        # nota nova com itens e sem campeões: aviso (a página não diria "não mudou" com base nela)
        ler_nota = lambda slug, *a: {"slug": slug, "patch": "7.4", "data": "2026-12-02", "url": "u",
                                     "itens": {"1": {}}, "campeoes": {}, "leitor": LEITOR}
        saida = io.StringIO()
        with contextlib.redirect_stdout(saida):
            notas_atualizadas(cache, {}, {}, {})
        assert "::warning::nota 7.4 com itens mas sem campeões" in saida.getvalue(), saida.getvalue()
    finally:
        baixar = original
        ler_nota = ler_original
    assert patch_do_slug("wild-rift-patch-notes-5-2a") == "5.2a"
    assert patch_do_slug("wild-rift-patch-notes-52") == "5.2"
    assert patch_do_slug("wild-rift-patch-notes-71d-") == "7.1d"

    builds = [{"campeao": "Caitlyn", "rota": "atirador", "itens": ["Infinity Edge", "Thornmail"], "revisado": "2026-11-28"},
              {"campeao": "Garen", "rota": "topo", "itens": ["Sterak's Gage"], "revisado": "2026-11-28"}]
    mud = [{"data": "2026-11-20", "id": "2", "tipo": "alterado"}, {"data": "2026-12-01", "id": "2", "tipo": "alterado"}]
    notas = [{"patch": "7.4", "data": "2026-12-02", "url": "u", "itens": {"1": {}}},
             {"patch": "7.3b", "data": "2026-10-14", "url": "v", "itens": {"1": {}}}]
    al = alertas(builds, mud, notas, {"Infinity Edge": "2", "Thornmail": "1", "Sterak's Gage": "9"})
    assert list(al) == ["Caitlyn|atirador"], al  # Garen não usa item alterado
    assert [(a["data"], a["fonte"]) for a in al["Caitlyn|atirador"]] == [("2026-12-02", "nota 7.4"), ("2026-12-01", "catálogo")]
    print("autoverificação ok")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(teste() if "--teste" in sys.argv else main())
