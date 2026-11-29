"""Baixa os JSON públicos do Wild Rift (servidor CN, Tencent) e guarda os bytes originais.

Uso:
    python coletar.py          # baixa para raw/<data dos dados>/ e valida
    python coletar.py --teste  # roda só a autoverificação do validador

Sai com código 1 se algum arquivo falhar na validação (os bytes ficam em raw/_rejeitado/ para análise).
"""
import datetime as dt
import http.client
import json
import sys
import time
import urllib.request
from pathlib import Path

URLS = {
    "ranking": "https://mlol.qt.qq.com/go/lgame_battle_info/hero_rank_list_v2",
    "campeoes": "https://game.gtimg.cn/images/lgamem/act/lrlib/js/heroList/hero_list.js",
    "itens": "https://game.gtimg.cn/images/lgamem/act/lrlib/js/equip/equip.js",
}
ELOS = ["1", "2", "3", "4"]  # o elo 0 não é usado (NOTAS.md); se a Tencent tirá-lo, a coleta não para
ROTAS = ["1", "2", "3", "4", "5"]
MAX_ATRASO_DIAS = 2
RAIZ = Path(__file__).resolve().parent / "raw"
ELO_BASE = "1"  # Diamante+ sempre tem partidas; rota vazia nele = resposta incompleta. Nos outros elos, vazio é normal (início de temporada)
# IncompleteRead e BadStatusLine (download cortado) não são OSError
ERROS_REDE = (OSError, http.client.HTTPException)


def baixar(url, tentativas=3):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    for i in range(tentativas):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.read()
        except ERROS_REDE:
            if i == tentativas - 1:
                raise
            time.sleep(5 * (i + 1))


def problema_linha(x):
    """Devolve (gravidade, mensagem) do pior problema de uma linha do ranking, ou None.

    "erro" bloqueia a publicação (o número sairia errado); "aviso" só é registrado.
    """
    if not isinstance(x, dict):
        return "erro", "linha não é um objeto"
    for campo in ("hero_id", "win_rate", "appear_rate", "forbid_rate", "strength", "strength_level", "dtstatdate"):
        if campo not in x:
            return "erro", f"campo {campo} ausente"
    # aceita texto ou número inteiro (normalizar.py converte para texto); qualquer outra coisa vira endereço e HTML na página
    if isinstance(x["hero_id"], bool) or not str(x["hero_id"]).isdigit():
        return "erro", f"hero_id fora do padrão: {x['hero_id']!r}"
    if isinstance(x["dtstatdate"], bool) or not (len(str(x["dtstatdate"])) == 8 and str(x["dtstatdate"]).isdigit()):
        return "erro", f"dtstatdate em formato inesperado: {x['dtstatdate']!r}"
    try:
        taxas = [float(x[c]) for c in ("win_rate", "appear_rate", "forbid_rate")]
    except (TypeError, ValueError, OverflowError):
        return "erro", "taxa não numérica"
    if not all(0 <= t <= 1 for t in taxas):  # também barra NaN e infinito
        return "erro", f"taxa fora de 0..1: {taxas}"
    try:
        nivel, forca = int(x["strength_level"]), int(x["strength"])
    except (TypeError, ValueError, OverflowError):
        return "aviso", "tier/posição vazio ou não numérico (aparece como \u2013)"
    if not 0 <= nivel <= 5 or forca < 1:
        return "aviso", f"tier/posição fora do esperado: {nivel}/{forca}"
    return None




def datas_altas(j):
    """Datas (date) das linhas dos elos fora do Diamante+ que têm formato válido."""
    datas = set()
    for elo in ELOS:
        bloco = j["data"].get(elo)
        if elo == ELO_BASE or not isinstance(bloco, dict):
            continue
        for r in ROTAS:
            for x in bloco.get(r) if isinstance(bloco.get(r), list) else []:
                try:
                    datas.add(dt.datetime.strptime(str(x["dtstatdate"]), "%Y%m%d").date())
                except (TypeError, ValueError, KeyError):
                    pass
    return datas


def rankings_do_dia(pasta):
    """ranking.json e as cópias mais completas guardadas depois (ranking-completo-*.json), em ordem de gravação."""
    return [pasta / "ranking.json"] + sorted(pasta.glob("ranking-completo*.json"))


def linhas_do_dia(j, data):
    """(elo, rota, hero_id) das linhas que a normalização vai publicar: data AAAAMMDD informada e sem erro."""
    linhas = set()
    for elo in ELOS:
        bloco = j["data"].get(elo)
        for r in ROTAS:
            lista = bloco.get(r) if isinstance(bloco, dict) else None
            for x in lista if isinstance(lista, list) else []:
                if str(x.get("dtstatdate") if isinstance(x, dict) else "") == data and (problema_linha(x) or ("", ""))[0] != "erro":
                    linhas.add((elo, r, str(x["hero_id"])))
    return linhas


def data_dos_dados(j):
    """Data mais recente (AAAA-MM-DD) das linhas do ranking já decodificado."""
    # a data do dia é a do Diamante+; elos altos podem trazer linhas velhas no reinício de temporada (descartadas)
    datas = {str(x["dtstatdate"]) for r in ROTAS for x in (j["data"][ELO_BASE].get(r) or [])}
    return dt.datetime.strptime(max(datas), "%Y%m%d").date().isoformat()


def _validar(nome, dados, hoje):
    j = json.loads(dados)
    erros, avisos = [], []
    if nome == "ranking":
        if not isinstance(j, dict) or j.get("result") != 0 or not isinstance(j.get("data"), dict):
            return [f"resposta inesperada (result = {j.get('result') if isinstance(j, dict) else type(j).__name__!r})"], []
        d = j["data"]
        linhas, datas = 0, set()
        for elo in ELOS:
            # Diamante+ incompleto recusa o dia; Mestre+, Desafiante e Pico podem estar vazios ou ausentes
            # (reinício de temporada) e só geram aviso
            falta = erros if elo == ELO_BASE else avisos
            if not isinstance(d.get(elo), dict):
                falta.append(f"elo {elo} ausente ou em formato inesperado")
                continue
            for rota in ROTAS:
                lista = d[elo].get(rota)
                if lista is None:
                    lista = []
                if not isinstance(lista, list):
                    falta.append(f"elo {elo} rota {rota} em formato inesperado")
                    continue
                if not lista:
                    falta.append(f"elo {elo} rota {rota} vazio" + (": resposta incompleta" if elo == ELO_BASE else ""))
                for x in lista:
                    problema = problema_linha(x)
                    if problema:
                        # fora do Diamante+ uma linha ruim é descartada pelo normalizar.py, não recusa o dia
                        grave = problema[0] == "erro" and elo == ELO_BASE
                        (erros if grave else avisos).append(f"elo {elo} rota {rota}: {problema[1]}"
                                                            + ("" if grave or problema[0] == "aviso" else " (linha descartada)"))
                    if elo == ELO_BASE and isinstance(x, dict) and "dtstatdate" in x:
                        datas.add(str(x["dtstatdate"]))
                    linhas += 1
        if len(datas) > 1:
            erros.append(f"linhas com datas diferentes: {sorted(datas)}")
        if not erros:
            if not linhas:
                return ["nenhuma linha no ranking"], avisos
            ultima = dt.date.fromisoformat(data_dos_dados(j))  # formato de data estranho cai no except de validar()
            atraso = (hoje - ultima).days
            if atraso > MAX_ATRASO_DIAS:
                erros.append(f"dados velhos: dtstatdate {ultima}, {atraso} dias de atraso")
            elif atraso < 0:
                erros.append(f"dtstatdate no futuro: {ultima}")
    elif nome == "campeoes":
        n = len(j.get("heroList") or {}) if isinstance(j, dict) else 0
        if n < 100:
            erros.append(f"só {n} campeões, esperado 100+")
    elif nome == "itens":
        n = len(j.get("equipList") or []) if isinstance(j, dict) else 0
        if n < 100:
            erros.append(f"só {n} itens, esperado 100+")
    return erros, avisos


def validar(nome, dados, hoje):
    """Devolve (erros, avisos). Nunca levanta exceção: formato inesperado vira erro."""
    try:
        return _validar(nome, dados, hoje)
    except Exception as e:  # um formato novo da Tencent não pode interromper o laço de coleta
        return [f"formato inesperado: {type(e).__name__}: {e}"], []


def relatar(nome, erros, avisos, tamanho):
    for a in avisos[:5]:
        print(f"::warning::{nome}: {a}")
    if erros:
        print(f"[ERRO] {nome}: " + "; ".join(erros[:10]))
    else:
        print(f"[ok] {nome}: {tamanho:,} bytes")


def coletar(agora=None):
    """Guarda os bytes em raw/<data dos dados>/ e nunca reescreve um arquivo já guardado.

    A pasta tem o nome da data que a Tencent informa (dtstatdate), não da data da coleta: uma execução
    tardia ou repetida que recebe os mesmos dados cai na mesma pasta e não faz nada. Resposta que não
    passa na validação vai para raw/_rejeitado/<hora>/, e a próxima execução tenta de novo.
    """
    agora = agora or dt.datetime.now(dt.timezone.utc)
    hoje = agora.date()
    rejeitados = RAIZ / "_rejeitado" / agora.strftime("%Y-%m-%dT%H%M%SZ")
    try:
        ranking = baixar(URLS["ranking"])
        erros, avisos = validar("ranking", ranking, hoje)
    except ERROS_REDE as e:
        ranking, erros, avisos = None, [f"falha ao baixar: {e}"], []
    relatar("ranking", erros, avisos, len(ranking or b""))
    if erros and ranking is not None:
        # se o dia mais recente dessa resposta já está guardado completo, uma resposta estranha na reserva não é falha
        try:
            ja = RAIZ / data_dos_dados(json.loads(ranking))
            recente = (hoje - dt.date.fromisoformat(ja.name)).days <= MAX_ATRASO_DIAS
            # só se o dia guardado é recente: senão "dados velhos" (Tencent congelada) ficaria verde e sem e-mail
            if recente and all((ja / f"{n}.json").exists() for n in URLS):
                print(f"::warning::resposta estranha, mas os dados de {ja.name} já estão guardados; nada a fazer")
                return 0
        except Exception:
            pass
    if erros:
        # guarda o que veio, com os catálogos do mesmo momento, para dar para reprocessar o dia depois
        rejeitados.mkdir(parents=True, exist_ok=True)
        if ranking is not None:
            (rejeitados / "ranking.json").write_bytes(ranking)
        for nome in ("campeoes", "itens"):
            try:
                (rejeitados / f"{nome}.json").write_bytes(baixar(URLS[nome]))
            except ERROS_REDE as e:
                print(f"[ERRO] {nome}: falha ao baixar: {e}")
        print(f"resposta guardada em {rejeitados} para análise; a próxima execução tenta de novo")
        return 1
    pasta = RAIZ / data_dos_dados(json.loads(ranking))
    base = dt.date.fromisoformat(pasta.name)
    # Tencent no meio da atualização: elos altos ainda em 1–2 dias antes do Diamante+ (data bem mais antiga é reinício)
    atrasado = lambda j: any(0 < (base - d).days <= MAX_ATRASO_DIAS for d in datas_altas(j))
    # O dia é guardado na primeira resposta válida (nunca espera: uma reserva pulada perderia o dia). Cada
    # resposta posterior com alguma linha válida do dia (elo, rota, campeão) que nenhuma versão guardada tem vira
    # um arquivo novo ranking-completo-<data e hora UTC>.json; o normalizar.py monta cada lista com a versão que
    # tem mais linhas dela. Nada é reescrito.
    if (pasta / "ranking.json").exists():
        dia = base.strftime("%Y%m%d")
        guardadas = set().union(*(linhas_do_dia(json.loads(p.read_bytes()), dia) for p in rankings_do_dia(pasta)))
        novas = linhas_do_dia(json.loads(ranking), dia) - guardadas
        if novas:
            completo = pasta / f"ranking-completo-{agora.strftime('%Y-%m-%dT%H%M%SZ')}.json"
            if completo.exists():
                print(f"::warning::{completo.name} já existe; resposta com {len(novas)} linhas novas não guardada")
            else:
                completo.write_bytes(ranking)
                print(f"resposta com {len(novas)} linhas de {pasta.name} que nenhuma versão guardada tinha: guardado {completo.name}")
    if all((pasta / f"{n}.json").exists() for n in URLS):
        atraso = (hoje - dt.date.fromisoformat(pasta.name)).days
        if atraso >= 2:
            print(f"::warning::a Tencent ainda serve dados de {pasta.name} ({atraso} dias atrás)")
        print(f"dados de {pasta.name} já guardados; nada a fazer")
        return 0
    if atrasado(json.loads(ranking)):
        print(f"::warning::elos altos ainda em data anterior ao Diamante+ ({base}); guardando assim mesmo. "
              f"Uma reserva com linhas novas grava ranking-completo-<data e hora>.json")
    pasta.mkdir(parents=True, exist_ok=True)
    if not (pasta / "ranking.json").exists():
        (pasta / "ranking.json").write_bytes(ranking)
    falhou = False
    for nome, url in URLS.items():
        arquivo = pasta / f"{nome}.json"
        if arquivo.exists():
            continue
        try:
            dados = baixar(url)
        except ERROS_REDE as e:
            print(f"[ERRO] {nome}: falha ao baixar: {e}")
            falhou = True
            continue
        erros, avisos = validar(nome, dados, hoje)
        relatar(nome, erros, avisos, len(dados))
        if erros:
            rejeitados.mkdir(parents=True, exist_ok=True)
            (rejeitados / arquivo.name).write_bytes(dados)  # fora da pasta do dia: a próxima execução baixa de novo
            falhou = True
        else:
            arquivo.write_bytes(dados)
    print(f"salvo em {pasta}")
    return 1 if falhou else 0


def teste():
    global RAIZ, baixar
    hoje = dt.date(2026, 11, 28)
    linha = {"hero_id": "1", "win_rate": "0.5", "appear_rate": "0.1", "forbid_rate": "0.0",
             "strength": "3", "strength_level": "1", "dtstatdate": "20261127"}
    bom = {"result": 0, "data": {e: {r: [linha] for r in ROTAS} for e in ELOS}}
    assert validar("ranking", json.dumps(bom), hoje) == ([], [])  # sem elo 0: não é exigido

    def com(alteracao, elo="1", rota="3"):
        j = json.loads(json.dumps(bom))
        j["data"][elo][rota] = [dict(linha, **alteracao)] if isinstance(alteracao, dict) else alteracao
        return validar("ranking", json.dumps(j), hoje)

    for ruim, trecho in [({"win_rate": "51.09"}, "fora de 0..1"), ({"win_rate": "NaN"}, "fora de 0..1"),
                         ({"forbid_rate": "inf"}, "fora de 0..1"), ({"appear_rate": "x"}, "não numérica"),
                         ({"hero_id": '1"><!--'}, "hero_id"), ({"hero_id": True}, "hero_id")]:
        assert any(trecho in e for e in com(ruim)[0]), ruim
    assert com({"hero_id": 10001, "dtstatdate": 20261127}) == ([], [])  # número em vez de texto: aceito
    assert any("fora de 0..1" in e or "não numérica" in e for e in com({"win_rate": 1e400})[0])  # infinito não derruba
    erros, avisos = com({"strength": 1e400}, elo="2")  # posição infinita fora do Diamante+: aviso
    assert not erros, erros
    erros, avisos = com({"strength_level": ""})  # tier vazio numa linha: aviso, não bloqueia
    assert not erros and any("tier/posição vazio" in a for a in avisos)
    assert any("datas diferentes" in e for e in com({"dtstatdate": "20261126"})[0])
    reinicio = json.loads(json.dumps(bom))  # reinício de temporada: Desafiante e Pico vazios, Mestre+ ausente
    for r in ROTAS:
        reinicio["data"]["3"][r] = []
    reinicio["data"]["4"] = {r: None for r in ROTAS}
    del reinicio["data"]["2"]
    erros, avisos = validar("ranking", json.dumps(reinicio), hoje)
    assert not erros and len(avisos) == 11, (erros, avisos)
    alto = json.loads(json.dumps(bom))  # reinício: linha velha e linha ruim no Pico, elo Desafiante em formato estranho
    alto["data"]["4"]["1"] = [dict(linha, dtstatdate="20261001"), dict(linha, win_rate="")]
    alto["data"]["3"] = []
    erros, avisos = validar("ranking", json.dumps(alto), hoje)
    assert not erros and any("descartada" in a for a in avisos), (erros, avisos)
    incompleto = json.loads(json.dumps(bom))
    incompleto["data"]["1"]["5"] = []  # rota do Diamante+ vazia: recusa
    assert any("resposta incompleta" in e for e in validar("ranking", json.dumps(incompleto), hoje)[0])
    erros, avisos = com({"strength_level": "9"})  # tier estranho numa linha: aviso, não bloqueia
    assert not erros and any("tier/posição" in a for a in avisos)
    erros, avisos = com([], elo="2")  # rota vazia fora do Diamante+: aviso
    assert not erros and any("vazio" in a for a in avisos)
    for resposta in ["não é json", "null", "[]", json.dumps({"result": -1})]:
        assert validar("ranking", resposta, hoje)[0], resposta  # nunca levanta exceção
    assert any("formato inesperado" in e for e in com({"dtstatdate": "2026-11-27"})[0])
    futuro = json.loads(json.dumps(bom))
    for e in ELOS:
        for r in ROTAS:
            futuro["data"][e][r] = [dict(linha, dtstatdate="20991231")]
    assert any("no futuro" in e for e in validar("ranking", json.dumps(futuro), hoje)[0])
    velho = json.loads(json.dumps(bom))
    for e in ELOS:
        for r in ROTAS:
            velho["data"][e][r] = [dict(linha, dtstatdate="20261101")]
    assert any("dados velhos" in e for e in validar("ranking", json.dumps(velho), hoje)[0])
    sem_rota = json.loads(json.dumps(bom))
    del sem_rota["data"]["1"]["5"]
    assert any("elo 1 rota 5" in e for e in validar("ranking", json.dumps(sem_rota), hoje)[0])
    assert validar("campeoes", json.dumps({"heroList": {str(i): {} for i in range(143)}}), hoje) == ([], [])
    assert validar("itens", json.dumps({"equipList": []}), hoje)[0]
    assert validar("itens", "null", hoje)[0]

    # fluxo da coleta com downloads simulados
    import tempfile
    catalogo = {"campeoes": json.dumps({"heroList": {str(i): {} for i in range(143)}}).encode(),
                "itens": json.dumps({"equipList": [{}] * 150}).encode()}
    respostas = {}
    baixar_original, raiz_original = baixar, RAIZ
    try:
        baixar = lambda url: respostas[[n for n, u in URLS.items() if u == url][0]]
        with tempfile.TemporaryDirectory() as tmp:
            RAIZ = Path(tmp)
            noite = dt.datetime(2026, 11, 28, 1, 0, tzinfo=dt.timezone.utc)
            respostas.update(catalogo, ranking=json.dumps(bom).encode())
            assert coletar(noite) == 0
            assert sorted(p.name for p in RAIZ.iterdir()) == ["2026-11-27"]  # pasta = data dos dados
            assert coletar(noite) == 0  # mesmos dados: nada a fazer, nada reescrito
            # resposta estranha numa reserva, com o dia já guardado: não é falha
            estranha = json.loads(json.dumps(bom)); estranha["data"]["1"]["1"][0]["dtstatdate"] = "20261126"
            respostas["ranking"] = json.dumps(estranha).encode()
            assert coletar(dt.datetime(2026, 11, 28, 9, 17, tzinfo=dt.timezone.utc)) == 0
            assert not (RAIZ / "_rejeitado").exists()
            # Tencent congelada: mesmo dia guardado, mas 4 dias depois tem que falhar (e mandar e-mail)
            respostas["ranking"] = json.dumps(bom).encode()
            assert coletar(dt.datetime(2026, 12, 1, 3, 17, tzinfo=dt.timezone.utc)) == 1
            # meio de atualização: elos altos um dia atrás às 03h17 → guarda já (nunca espera);
            # as reservas seguintes gravam cópias mais completas, sem reescrever o ranking.json
            meio = json.loads(json.dumps(bom))  # Diamante+ e Mestre+ já no dia 28; Desafiante e Pico ainda no 27
            for r in ROTAS:
                meio["data"]["1"][r] = [dict(linha, dtstatdate="20261128")]
                meio["data"]["2"][r] = [dict(linha, dtstatdate="20261128")]
            respostas["ranking"] = json.dumps(meio).encode()
            assert coletar(dt.datetime(2026, 11, 29, 3, 17, tzinfo=dt.timezone.utc)) == 0
            primeiro = (RAIZ / "2026-11-28" / "ranking.json").read_bytes()
            inteiro_dia = json.dumps(bom).replace("20261127", "20261128").encode()
            respostas["ranking"] = inteiro_dia
            # 09h17: Desafiante alcançou, Pico ainda não (15 de 20) → cópia nova; 15h17: tudo (20) → outra cópia
            parcial = json.loads(inteiro_dia)
            parcial["data"]["4"] = {r: [dict(linha)] for r in ROTAS}  # Pico ainda no dia 27
            respostas["ranking"] = json.dumps(parcial).encode()
            assert coletar(dt.datetime(2026, 11, 29, 9, 17, tzinfo=dt.timezone.utc)) == 0
            respostas["ranking"] = inteiro_dia
            assert coletar(dt.datetime(2026, 11, 29, 15, 17, tzinfo=dt.timezone.utc)) == 0
            copias = sorted(p.name for p in (RAIZ / "2026-11-28").glob("ranking-completo*.json"))
            assert copias == ["ranking-completo-2026-11-29T091700Z.json", "ranking-completo-2026-11-29T151700Z.json"], copias
            assert (RAIZ / "2026-11-28" / copias[-1]).read_bytes() == inteiro_dia
            # uma resposta que perde Mestre+ não é "melhor" e não vira cópia
            pior = json.loads(inteiro_dia); pior["data"]["2"] = {r: [] for r in ROTAS}
            respostas["ranking"] = json.dumps(pior).encode()
            assert coletar(dt.datetime(2026, 11, 29, 21, 17, tzinfo=dt.timezone.utc)) == 0
            assert len(list((RAIZ / "2026-11-28").glob("ranking-completo*.json"))) == 2
            # linha nova só com erro (taxa fora de 0..1) não conta: nada a guardar
            ruim = json.loads(inteiro_dia); ruim["data"]["2"]["1"].append(dict(linha, hero_id="3", win_rate="7", dtstatdate="20261128"))
            respostas["ranking"] = json.dumps(ruim).encode()
            assert coletar(dt.datetime(2026, 11, 29, 21, 20, tzinfo=dt.timezone.utc)) == 0
            assert not (RAIZ / "_rejeitado" / "2026-11-29T212000Z").exists()  # fora do Diamante+ é só aviso: aceita
            assert len(list((RAIZ / "2026-11-28").glob("ranking-completo*.json"))) == 2
            # perde Mestre+ mas traz um campeão que nenhuma versão tinha: guarda, para não perder essa linha
            troca = json.loads(json.dumps(pior)); troca["data"]["1"]["1"].append(dict(linha, hero_id="2", dtstatdate="20261128"))
            respostas["ranking"] = json.dumps(troca).encode()
            assert coletar(dt.datetime(2026, 11, 29, 21, 30, tzinfo=dt.timezone.utc)) == 0
            assert len(list((RAIZ / "2026-11-28").glob("ranking-completo*.json"))) == 3
            assert coletar(dt.datetime(2026, 11, 29, 21, 30, tzinfo=dt.timezone.utc)) == 0  # mesma resposta: nada novo
            assert len(list((RAIZ / "2026-11-28").glob("ranking-completo*.json"))) == 3
            assert (RAIZ / "2026-11-28" / "ranking.json").read_bytes() == primeiro
            import shutil
            shutil.rmtree(RAIZ / "2026-11-28")  # o resto do teste espera o dia 28 ainda não guardado
            # resposta ruim: vai para _rejeitado com os catálogos do momento e não toca na pasta do dia
            respostas["ranking"] = b'{"result": -1}'
            assert coletar(dt.datetime(2026, 11, 29, 3, 17, tzinfo=dt.timezone.utc)) == 1
            assert sorted(p.name for p in (RAIZ / "_rejeitado" / "2026-11-29T031700Z").iterdir()) == ["campeoes.json", "itens.json", "ranking.json"]
            # download cortado (não é OSError) vira falha tratada, sem exceção
            respostas["ranking"] = http.client.IncompleteRead(b"{")
            baixar = lambda url: (_ for _ in ()).throw(respostas["ranking"]) if url == URLS["ranking"] else respostas[[n for n, u in URLS.items() if u == url][0]]
            assert coletar(dt.datetime(2026, 11, 29, 4, 0, tzinfo=dt.timezone.utc)) == 1
            baixar = lambda url: respostas[[n for n, u in URLS.items() if u == url][0]]
            # dados novos no dia seguinte: pasta nova; catálogo inválido não entra na pasta do dia
            respostas["ranking"] = json.dumps(bom).replace("20261127", "20261128").encode()
            respostas["itens"] = b"null"
            assert coletar(dt.datetime(2026, 11, 29, 9, 17, tzinfo=dt.timezone.utc)) == 1
            assert not (RAIZ / "2026-11-28" / "itens.json").exists()
            respostas["itens"] = catalogo["itens"]  # a reserva completa só o que faltava
            assert coletar(dt.datetime(2026, 11, 29, 10, 0, tzinfo=dt.timezone.utc)) == 0
            assert (RAIZ / "2026-11-28" / "itens.json").exists()
    finally:
        baixar, RAIZ = baixar_original, raiz_original
    print("autoverificação ok")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(teste() if "--teste" in sys.argv else coletar())
