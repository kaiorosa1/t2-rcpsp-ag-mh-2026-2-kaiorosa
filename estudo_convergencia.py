# Estudo de convergência: em que geração o AG deixa de melhorar (base dos critérios de parada).

# Roda o AG com os parâmetros escolhidos, 5 vezes por instância, limitado só por tempo.
# Saída: convergencia.json 
# Requisitos do main.py: le_instancia, run (com historico = [(geracao, n_cronogramas, tempo_s, melhor)]).
# Uso: python estudo_convergencia.py [--tempo 180] [--processos 6] [--saida convergencia.json]

import argparse
import json
import random
from multiprocessing import Pool
from pathlib import Path

from main import le_instancia, run


INSTANCIAS = [("j60", "j601_3"), ("j60", "j601_2"), ("j120", "j1201_1")]
REFERENCIA = {"j601_3": 68, "j601_2": 68, "j1201_1": 105}  
PARAMS = dict(N_Individuos=400, pm=0.05, k=3, pc=0.9)  
EXECUCOES = 5


def pontos_de_melhora(historico):
    # Guarda o ponto de partida, os pontos de melhora e o ponto final
    pontos = [historico[0]] + [h for anterior, h in zip(historico, historico[1:]) if h[3] < anterior[3]]
    if pontos[-1] != historico[-1]:
        pontos.append(historico[-1])
    return pontos


def ultima_melhora_e_maior_intervalo(pontos):
    # Último ponto de melhora e o maior intervalo, em gerações, entre duas melhoras seguidas.
    repete_ultimo = len(pontos) > 1 and pontos[-1][3] == pontos[-2][3]
    melhoras = pontos[:-1] if repete_ultimo else pontos
    maior = max((b[0] - a[0] for a, b in zip(melhoras, melhoras[1:])), default=0)
    return melhoras[-1], maior


def printa_resumo(resultados):
    # Resumo das execuçoes obtidas.
    for _, nome in INSTANCIAS:
        print(f"\n{nome} (referência {REFERENCIA[nome]}); parâmetros {PARAMS}")
        print("  exec  melhor  gerações  última melhora (geração / cronogramas / s)  maior intervalo sem melhora")
        maiores = []
        for r in (x for x in resultados if x["instancia"] == nome):
            ultima, maior = ultima_melhora_e_maior_intervalo(r["pontos"])
            maiores.append(maior)
            print(f"  {r['execucao']:>4}  {r['melhor']:>6}  {r['geracoes']:>8}  "
                  f"{ultima[0]:>8} / {ultima[1]:>9} / {ultima[2]:>6.1f}  {maior:>28}")
        print(f"  maior intervalo entre as {len(maiores)}: {max(maiores)} gerações")


def executa(tarefa):
    # Uma execução completa.
    pasta, conjunto, nome, i, tempo_max = tarefa
    inst = le_instancia(Path(pasta) / conjunto / f"{nome}.sm")
    res = run(inst, **PARAMS, rng=random.Random(f"convergencia|{nome}|{i}"), tempo_max=tempo_max)
    return {"instancia": nome, "execucao": i, "melhor": res["melhor_makespan"],
            "geracoes": res["geracoes"], "n_cronogramas": res["n_cronogramas"],
            "pontos": pontos_de_melhora(res["historico"])}


if __name__ == "__main__": 
    ap = argparse.ArgumentParser()
    ap.add_argument("--tempo", type=float, default=180)
    ap.add_argument("--processos", type=int, default=6)
    ap.add_argument("--saida", default="convergencia.json")
    args = ap.parse_args()

    pasta = Path(__file__).parent
    tarefas = [(str(pasta), c, n, i, args.tempo) for c, n in INSTANCIAS for i in range(EXECUCOES)]
    rodadas = -(-len(tarefas) // args.processos)
    print(f"{len(tarefas)} execuções de {args.tempo:.0f} s com {args.processos} processos: ~{rodadas * args.tempo / 60:.0f} min")

    with Pool(args.processos) as pool:
        resultados = pool.map(executa, tarefas, chunksize=1)

    with open(args.saida, "w", encoding="utf-8") as f:
        json.dump(resultados, f)

    printa_resumo(resultados)
    print(f"\nhistóricos guardados em {args.saida}")
