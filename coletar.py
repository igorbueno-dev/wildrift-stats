"""Baixa os JSON públicos do Wild Rift (servidor CN, Tencent) e guarda os bytes originais.

Uso:
    python coletar.py          # baixa para raw/<data dos dados>/ e valida
    python coletar.py --teste  # roda só a autoverificação do validador

Sai com código 1 se algum arquivo falhar na validação (os bytes ficam em raw/_rejeitado/ para análise).
"""
import datetime as dt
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


def baixar(url, tentativas=3):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    for i in range(tentativas):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.read()
        except OSError:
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
    if not (isinstance(x["hero_id"], str) and x["hero_id"].isdigit()):
        return "erro", f"hero_id fora do padrão: {x['hero_id']!r}"  # vira endereço e HTML na página
    if not (isinstance(x["dtstatdate"], str) and len(x["dtstatdate"]) == 8 and x["dtstatdate"].isdigit()):
        return "erro", f"dtstatdate em formato inesperado: {x['dtstatdate']!r}"
    try:
        taxas = [float(x[c]) for c in ("win_rate", "appear_rate", "forbid_rate")]
        nivel, forca = int(x["strength_level"]), int(x["strength"])
    except (TypeError, ValueError):
        return "erro", "valor não numérico"
    if not all(0 <= t <= 1 for t in taxas):  # também barra NaN e infinito
        return "erro", f"taxa fora de 0..1: {taxas}"
    if not 0 <= nivel <= 5 or forca < 1:
        return "aviso", f"tier/posição fora do esperado: {nivel}/{forca}"
    return None


def data_dos_dados(j):
    """Data mais recente (AAAA-MM-DD) das linhas do ranking já decodificado."""
    datas = [x["dtstatdate"] for elo in ELOS for r in ROTAS for x in (j["data"][elo].get(r) or [])]
    return dt.datetime.strptime(max(datas), "%Y%m%d").date().isoformat()


def _validar(nome, dados, hoje):
    j = json.loads(dados)
    erros, avisos = [], []
    if nome == "ranking":
        if not isinstance(j, dict) or j.get("result") != 0 or not isinstance(j.get("data"), dict):
            return [f"resposta inesperada (result = {j.get('result') if isinstance(j, dict) else type(j).__name__!r})"], []
        d = j["data"]
        linhas = 0
        for elo in ELOS:
            if not isinstance(d.get(elo), dict):
                erros.append(f"elo {elo} ausente")
                continue
            for rota in ROTAS:
                lista = d[elo].get(rota)
                if not isinstance(lista, list):
                    erros.append(f"elo {elo} rota {rota} ausente")
                    continue
                if not lista:
                    avisos.append(f"elo {elo} rota {rota} vazio")
                for x in lista:
                    problema = problema_linha(x)
                    if problema:
                        (erros if problema[0] == "erro" else avisos).append(f"elo {elo} rota {rota}: {problema[1]}")
                    linhas += 1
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
    except OSError as e:
        print(f"[ERRO] ranking: falha ao baixar: {e}")
        return 1
    erros, avisos = validar("ranking", ranking, hoje)
    relatar("ranking", erros, avisos, len(ranking))
    if erros:
        rejeitados.mkdir(parents=True, exist_ok=True)
        (rejeitados / "ranking.json").write_bytes(ranking)
        print(f"ranking guardado em {rejeitados} para análise")
        return 1
    pasta = RAIZ / data_dos_dados(json.loads(ranking))
    if all((pasta / f"{n}.json").exists() for n in URLS):
        print(f"dados de {pasta.name} já guardados; nada a fazer")
        return 0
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
        except OSError as e:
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

    def com(alteracao, elo="2", rota="3"):
        j = json.loads(json.dumps(bom))
        j["data"][elo][rota] = [dict(linha, **alteracao)] if isinstance(alteracao, dict) else alteracao
        return validar("ranking", json.dumps(j), hoje)

    for ruim, trecho in [({"win_rate": "51.09"}, "fora de 0..1"), ({"win_rate": "NaN"}, "fora de 0..1"),
                         ({"forbid_rate": "inf"}, "fora de 0..1"), ({"appear_rate": "x"}, "não numérico"),
                         ({"hero_id": '1"><!--'}, "hero_id"), ({"hero_id": 10001}, "hero_id")]:
        assert any(trecho in e for e in com(ruim)[0]), ruim
    erros, avisos = com({"strength_level": "9"})  # tier estranho numa linha: aviso, não bloqueia
    assert not erros and any("tier/posição" in a for a in avisos)
    erros, avisos = com([])  # rota vazia: aviso
    assert not erros and any("vazio" in a for a in avisos)
    for resposta in ["não é json", "null", "[]", json.dumps({"result": -1})]:
        assert validar("ranking", resposta, hoje)[0], resposta  # nunca levanta exceção
    assert any("formato inesperado" in e for e in com({"dtstatdate": "2026-11-27"})[0])
    assert any("no futuro" in e for e in com({"dtstatdate": "20991231"})[0])
    velho = json.loads(json.dumps(bom))
    for e in ELOS:
        for r in ROTAS:
            velho["data"][e][r] = [dict(linha, dtstatdate="20261101")]
    assert any("dados velhos" in e for e in validar("ranking", json.dumps(velho), hoje)[0])
    sem_rota = json.loads(json.dumps(bom))
    del sem_rota["data"]["4"]["5"]
    assert any("elo 4 rota 5" in e for e in validar("ranking", json.dumps(sem_rota), hoje)[0])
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
            # resposta ruim: vai para _rejeitado e não toca na pasta do dia
            respostas["ranking"] = b'{"result": -1}'
            assert coletar(dt.datetime(2026, 11, 29, 3, 17, tzinfo=dt.timezone.utc)) == 1
            assert (RAIZ / "_rejeitado" / "2026-11-29T031700Z" / "ranking.json").exists()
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
