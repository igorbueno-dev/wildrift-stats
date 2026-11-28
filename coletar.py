"""Baixa os JSON públicos do Wild Rift (servidor CN, Tencent) e guarda os bytes originais.

Uso:
    python coletar.py          # baixa para raw/AAAA-MM-DD/ e valida
    python coletar.py --teste  # roda só a autoverificação do validador

Sai com código 1 se algum arquivo falhar na validação (os bytes são salvos mesmo assim, para depuração).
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
    """O que normalizar.py usa de uma linha do ranking, com faixa válida; None se estiver ok."""
    for campo in ("hero_id", "win_rate", "appear_rate", "forbid_rate", "strength", "strength_level", "dtstatdate"):
        if campo not in x:
            return f"campo {campo} ausente"
    try:
        taxas = [float(x[c]) for c in ("win_rate", "appear_rate", "forbid_rate")]
        nivel, forca = int(x["strength_level"]), int(x["strength"])
    except (TypeError, ValueError):
        return "valor não numérico"
    if not all(0 <= t <= 1 for t in taxas):  # também barra NaN e infinito
        return f"taxa fora de 0..1: {taxas}"
    if not 0 <= nivel <= 5 or forca < 1:
        return f"tier/posição fora da faixa: {nivel}/{forca}"
    return None


def validar(nome, dados, hoje):
    """Devolve a lista de problemas encontrados (vazia = ok)."""
    try:
        j = json.loads(dados)
    except ValueError as e:
        return [f"JSON inválido: {e}"]
    erros = []
    if nome == "ranking":
        if j.get("result") != 0:
            return [f"result = {j.get('result')!r}, esperado 0"]
        d = j.get("data") or {}
        datas = []
        for elo in ELOS:
            for rota in ROTAS:
                lista = (d.get(elo) or {}).get(rota)
                if not lista:
                    erros.append(f"elo {elo} rota {rota} vazio ou ausente")
                    continue
                for x in lista:
                    problema = problema_linha(x)
                    if problema:
                        erros.append(f"elo {elo} rota {rota}: {problema}")
                    else:
                        datas.append(x["dtstatdate"])
        if datas:
            ultima = dt.datetime.strptime(max(datas), "%Y%m%d").date()
            atraso = (hoje - ultima).days
            if atraso > MAX_ATRASO_DIAS:
                erros.append(f"dados velhos: dtstatdate {ultima}, {atraso} dias de atraso")
    elif nome == "campeoes":
        n = len(j.get("heroList") or {})
        if n < 100:
            erros.append(f"só {n} campeões, esperado 100+")
    elif nome == "itens":
        n = len(j.get("equipList") or [])
        if n < 100:
            erros.append(f"só {n} itens, esperado 100+")
    return erros


def coletar():
    hoje = dt.datetime.now(dt.timezone.utc).date()
    pasta = RAIZ / hoje.isoformat()
    pasta.mkdir(parents=True, exist_ok=True)
    falhou = False
    for nome, url in URLS.items():
        arquivo = pasta / f"{nome}.json"
        if arquivo.exists():
            # raw/ nunca é reescrito: a segunda execução do dia (cron reserva ou manual) só valida o que já tem
            dados, origem = arquivo.read_bytes(), "já coletado hoje"
        else:
            try:
                dados, origem = baixar(url), "baixado"
            except OSError as e:
                print(f"[ERRO] {nome}: falha ao baixar {url}: {e}")
                falhou = True
                continue
            arquivo.write_bytes(dados)  # salvo antes de validar: o bruto de um dia com formato novo é o que mais importa guardar
        erros = validar(nome, dados, hoje)
        if erros:
            falhou = True
            print(f"[ERRO] {nome} ({origem}): " + "; ".join(erros[:10]))
        else:
            print(f"[ok] {nome}: {len(dados):,} bytes ({origem})")
    print(f"salvo em {pasta}")
    return 1 if falhou else 0


def teste():
    hoje = dt.date(2026, 11, 28)
    linha = {"hero_id": "1", "win_rate": "0.5", "appear_rate": "0.1", "forbid_rate": "0.0",
             "strength": "3", "strength_level": "1", "dtstatdate": "20261127"}
    bom = {"result": 0, "data": {e: {r: [linha] for r in ROTAS} for e in ELOS}}
    assert validar("ranking", json.dumps(bom), hoje) == []  # sem elo 0: não é exigido
    for ruim, trecho in [({"win_rate": "51.09"}, "fora de 0..1"), ({"win_rate": "NaN"}, "fora de 0..1"),
                         ({"forbid_rate": "inf"}, "fora de 0..1"), ({"strength_level": "9"}, "tier/posição"),
                         ({"appear_rate": "x"}, "não numérico")]:
        quebrado = json.loads(json.dumps(bom))
        quebrado["data"]["2"]["3"] = [dict(linha, **ruim)]
        assert any(trecho in e for e in validar("ranking", json.dumps(quebrado), hoje)), ruim
    assert validar("ranking", "não é json", hoje)
    assert validar("ranking", json.dumps({"result": -1}), hoje)
    sem_rota = json.loads(json.dumps(bom))
    del sem_rota["data"]["4"]["5"]
    assert any("elo 4 rota 5" in e for e in validar("ranking", json.dumps(sem_rota), hoje))
    velho = json.loads(json.dumps(bom))
    for e in ELOS:
        for r in ROTAS:
            velho["data"][e][r] = [dict(linha, dtstatdate="20261101")]
    assert any("dados velhos" in e for e in validar("ranking", json.dumps(velho), hoje))
    sem_campo = json.loads(json.dumps(bom))
    del sem_campo["data"]["1"]["1"][0]["strength_level"]
    assert any("strength_level ausente" in e for e in validar("ranking", json.dumps(sem_campo), hoje))
    assert validar("campeoes", json.dumps({"heroList": {str(i): {} for i in range(143)}}), hoje) == []
    assert validar("itens", json.dumps({"equipList": []}), hoje)
    print("autoverificação ok")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(teste() if "--teste" in sys.argv else coletar())
