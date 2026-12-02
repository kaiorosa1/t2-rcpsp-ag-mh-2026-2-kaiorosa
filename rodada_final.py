# Rodada final: 55 instâncias x 5 execuções com os parâmetros calibrados.

# Entrada: referencias.csv ao lado do script.
# Saída:
#   rodada_final.csv   uma linha por execução 
#   historicos.jsonl   curva de cada execução 
# Cada execução para no que ocorrer primeiro: MAX_GERACOES, MAX_SEM_MELHORA ou TEMPO_TETO (só para proteção).
# Tempos guardados: tempo_total_s (execução inteira) e tempo_melhor_s (quando o melhor foi encontrado).
# Requer do main.py: le_instancia, ssgs, verifica, run (com historico = [(geracao, n_cronogramas, tempo_s, melhor)]).
# Teste rápido:
#   python rodada_final.py --so j301_1 j601_3 j1201_1 --execucoes 2 --max-geracoes 30 --max-sem-melhora 10
#          --processos 4 --saida teste_final.csv --hist teste_hist.jsonl

import argparse
import csv
import json
import random
import sys
import time
from multiprocessing import Pool
from pathlib import Path

from main import le_instancia, ssgs, verifica, run

PARAMS = dict(N_Individuos=400, pm=0.05, k=3) 
PC = 0.9
MAX_GERACOES = 500     
MAX_SEM_MELHORA = 300  
TEMPO_TETO = 600       # 600 segundos por proteção contra execução presa.
EXECUCOES = 5

CAMPOS = ["instancia", "execucao", "semente", "fMH", "tempo_total_s", "tempo_melhor_s", "geracao_melhor",
          "cronogramas_melhor", "geracoes", "n_cronogramas", "parada", "valida"]
ORDEM_CONJUNTO = {"j120": 0, "j60": 1, "j30": 2}  # instâncias maiores primeiro



def le_linhas(saida):
    with open(saida, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def le_feitas(saida):
    if not saida.exists():
        return set()
    return {(r["instancia"], int(r["execucao"])) for r in le_linhas(saida)}


def imprime_resumo(saida):
    linhas = le_linhas(saida)
    invalidas = [r for r in linhas if r["valida"] != "True"]
    paradas = {}
    for r in linhas:
        paradas[r["parada"]] = paradas.get(r["parada"], 0) + 1
    print(f"\n{len(linhas)} execuções no arquivo; {len(invalidas)} com cronograma INVÁLIDO; paradas: {paradas}")
    for r in invalidas[:5]:
        print("  inválida:", r["instancia"], "execução", r["execucao"], "fMH", r["fMH"])

def curva_de_melhoras(historico):
    # pontos em que o melhor melhora + último ponto, ponto da última melhora
    ultima = historico[0]
    pontos = [historico[0]]
    for anterior, atual in zip(historico, historico[1:]):
        if atual[3] < anterior[3]:
            ultima = atual
            pontos.append(atual)
    if pontos[-1] != historico[-1]:
        pontos.append(historico[-1])
    return pontos, ultima


def executa(tarefa):
    pasta, conjunto, nome, i, max_geracoes, max_sem_melhora, teto = tarefa
    inst = le_instancia(Path(pasta) / conjunto / f"{nome}.sm")
    semente = f"final|{nome}|{i}"

    t0 = time.perf_counter()
    res = run(inst, **PARAMS, pc=PC, rng=random.Random(semente), tempo_max=teto,
              max_geracoes=max_geracoes, max_sem_melhora=max_sem_melhora)
    tempo_total = time.perf_counter() - t0

    inicio, makespan = ssgs(inst, res["melhor_lista"])
    valida = not verifica(inst, inicio, makespan) and makespan == res["melhor_makespan"]

    pontos, ultima = curva_de_melhoras(res["historico"])
    linha = {"instancia": nome, "execucao": i, "semente": semente, "fMH": res["melhor_makespan"],
             "tempo_total_s": round(tempo_total, 2), "tempo_melhor_s": round(ultima[2], 2),
             "geracao_melhor": ultima[0], "cronogramas_melhor": ultima[1],
             "geracoes": res["geracoes"], "n_cronogramas": res["n_cronogramas"],
             "parada": res["parada"], "valida": valida}
    return linha, {
        "instancia": nome, 
        "execucao": i, 
        "pontos": pontos
    }



if __name__ == "__main__":  
    ap = argparse.ArgumentParser()
    ap.add_argument("--processos", type=int, default=6, help="mesmo número da calibração")
    ap.add_argument("--saida", default="rodada_final.csv")
    ap.add_argument("--hist", default="historicos.jsonl")
    ap.add_argument("--referencias", default="referencias.csv")
    ap.add_argument("--execucoes", type=int, default=EXECUCOES)
    ap.add_argument("--max-geracoes", type=int, default=MAX_GERACOES)
    ap.add_argument("--max-sem-melhora", type=int, default=MAX_SEM_MELHORA)
    ap.add_argument("--teto", type=float, default=TEMPO_TETO)
    ap.add_argument("--so", nargs="*", help="só estas instâncias (para testar)")
    args = ap.parse_args()

    if args.max_geracoes is None or args.max_sem_melhora is None:
        sys.exit("Defina MAX_GERACOES e MAX_SEM_MELHORA (no topo do arquivo ou por --max-geracoes e --max-sem-melhora).")

    pasta = Path(__file__).parent
    arquivo_referencias = pasta / args.referencias

    with open(arquivo_referencias, newline="", encoding="utf-8") as arquivo:
        instancias = [
            (registro["conjunto"], registro["instancia"])
            for registro in csv.DictReader(arquivo)
        ]

    if args.so:
        instancias = [ (conjunto, instancia) for conjunto, instancia in instancias if instancia in args.so]

    instancias.sort(key=lambda item: ORDEM_CONJUNTO[item[0]])

    saida = Path(args.saida)
    hist = Path(args.hist)
    feitas = le_feitas(saida)

    tarefas = []
    for execucao in range(args.execucoes):
        for conjunto, instancia in instancias:
            if (instancia, execucao) in feitas:
                continue

            tarefas.append((
                str(pasta),
                conjunto,
                instancia,
                execucao,
                args.max_geracoes,
                args.max_sem_melhora,
                args.teto,
            ))

    tarefas.sort(key=lambda tarefa: ORDEM_CONJUNTO[tarefa[1]])

    total_execucoes = len(instancias) * args.execucoes
    total_tarefas = len(tarefas)

    print(f"{total_execucoes} execuções no total, ")
    print(f"{len(feitas)} já feitas, ")
    print(f"{total_tarefas} a rodar com {args.processos} processos")

    print(f"Parada: máx. {args.max_geracoes} gerações, ")
    print(f"ou {args.max_sem_melhora} sem melhora ")
    print(f"(teto de segurança {args.teto:.0f} s)")

    arquivo_novo = not saida.exists()
    inicio = time.perf_counter()

    with (
        open(saida, "a", newline="", encoding="utf-8") as arquivo_csv,
        open(hist, "a", encoding="utf-8") as arquivo_hist,
        Pool(args.processos) as pool,
    ):
        escritor = csv.DictWriter(arquivo_csv, fieldnames=CAMPOS)

        if arquivo_novo:
            escritor.writeheader()

        resultados = pool.imap_unordered(executa, tarefas, chunksize=1)

        for concluidas, (linha, curva) in enumerate(resultados, start=1):
            escritor.writerow(linha)
            arquivo_csv.flush()

            arquivo_hist.write(json.dumps(curva) + "\n")
            arquivo_hist.flush()

            if concluidas % 10 == 0 or concluidas == total_tarefas:
                decorrido = time.perf_counter() - inicio
                restantes = total_tarefas - concluidas
                estimativa_restante = (decorrido / concluidas) * restantes

                print(f"[{concluidas}/{total_tarefas}] ")
                print(f"{decorrido / 60:.1f} min decorridos, ")
                print(f"faltam ~{estimativa_restante / 60:.1f} min ")
                print(f"(última: {linha['instancia']} ")
                print(f"fMH={linha['fMH']} ")
                print(f"parada={linha['parada']})")

    imprime_resumo(saida)
