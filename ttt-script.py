# TTT-plot: tempo até atingir o valor-alvo em execuções independentes da mesma instância.

# Cada execução para ao atingir o alvo (fMH <= alvo) ou ao bater o teto de tempo.
# Saída: ttt_<instância>.csv (uma linha por execução), resumo no terminal e ttt_<instância>.png.
# Requisitos do main.py: le_instancia, ssgs, verifica e run(..., alvo=None), que para com parada == "alvo"
# quando melhor_makespan <= alvo (checado antes de cada geração, inclusive antes da primeira).
# Uso: python ttt-script.py [--conjunto j60 --instancia j601_2 --alvo 68] [--execucoes 100] [--teto 120] [--processos 6]

import argparse
import csv
import random
import statistics
import time
from multiprocessing import Pool
from pathlib import Path

from main import le_instancia, ssgs, verifica, run

CONJUNTO, INSTANCIA = "j60", "j601_2"
ALVO = 68
PARAMS = dict(N_Individuos=400, pm=0.05, k=3)
PC = 0.9
TETO = 120
EXECUCOES = 100

CAMPOS = ["execucao", "semente", "atingiu", "tempo_s", "fMH", "geracoes", "n_cronogramas", "parada", "valida"]


def executa(tarefa):
    # Uma execução independente do AG até o alvo ou até o teto de tempo.
    pasta, conjunto, nome, i, alvo, teto = tarefa
    inst = le_instancia(Path(pasta) / conjunto / f"{nome}.sm")
    semente = f"ttt|{nome}|{i}"

    # O tempo é medido fora do run para incluir a população inicial, que o historico registra com 0 s.
    t0 = time.perf_counter()
    res = run(inst, **PARAMS, pc=PC, rng=random.Random(semente), tempo_max=teto, alvo=alvo)
    tempo = time.perf_counter() - t0

    inicio, makespan = ssgs(inst, res["melhor_lista"])
    valida = not verifica(inst, inicio, makespan) and makespan == res["melhor_makespan"]

    return {
        "execucao": i, "semente": semente,
        "atingiu": res["melhor_makespan"] <= alvo,
        "tempo_s": round(tempo, 3),
        "fMH": res["melhor_makespan"],
        "geracoes": res["geracoes"],
        "n_cronogramas": res["n_cronogramas"],
        "parada": res["parada"],
        "valida": valida,
    }


def le_linhas(saida):
    with open(saida, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def le_feitas(saida):
    if not saida.exists():
        return set()
    return {int(r["execucao"]) for r in le_linhas(saida)}


def tempos_ate_o_alvo(linhas):
    # Tempos, em ordem crescente, das execuções que atingiram o alvo.
    return sorted(float(r["tempo_s"]) for r in linhas if r["atingiu"] == "True")


def printa_resumo(linhas, tempos, alvo, nome):
    # Resumo das execuções: quantas atingiram o alvo e a distribuição dos tempos.
    n = len(linhas)
    invalidas = [r for r in linhas if r["valida"] != "True"]
    abaixo = [r for r in linhas if int(r["fMH"]) < alvo]

    print(f"\n{nome}, alvo {alvo}: {n} execuções; {len(invalidas)} inválidas; {len(abaixo)} abaixo do alvo (se > 0, conferir a referência)")
    print(f"atingiram o alvo: {len(tempos)} de {n} ({100 * len(tempos) / n:.0f}%); não atingiram até o teto: {n - len(tempos)}")

    if tempos:
        quartil = lambda p: tempos[min(len(tempos) - 1, int(p * len(tempos)))]
        print(f"tempo até o alvo (s), entre as que atingiram: mín {tempos[0]:.2f}, 25% {quartil(0.25):.2f}, "
              f"mediana {statistics.median(tempos):.2f}, 75% {quartil(0.75):.2f}, máx {tempos[-1]:.2f}")


def salva_grafico(tempos, n, alvo, nome, png):
    # TTT-plot: probabilidade acumulada de atingir o alvo em função do tempo.
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        print("matplotlib não instalado: sem gráfico (pip install matplotlib)")
        return

    # p_i = (i - 0,5) / n, com n = todas as execuções: a curva termina abaixo de 1 se alguma não atingiu o alvo.
    # Fórmula de memória Aiex, Resende e Ribeiro (2007).
    probabilidades = [(i - 0.5) / n for i in range(1, len(tempos) + 1)]

    fig, ax = plt.subplots(figsize=(6, 4))
    ax.plot(tempos, probabilidades, "o", ms=3)
    ax.set(xlabel="tempo até o alvo (s)", ylabel="probabilidade acumulada", ylim=(0, 1.02),
           title=f"TTT-plot, {nome}, alvo {alvo} ({n} execuções)")
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(png, dpi=150)
    print(f"gráfico salvo em {png}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--conjunto", default=CONJUNTO)
    ap.add_argument("--instancia", default=INSTANCIA)
    ap.add_argument("--alvo", type=int, default=ALVO)
    ap.add_argument("--execucoes", type=int, default=EXECUCOES)
    ap.add_argument("--teto", type=float, default=TETO, help="segundos por execução")
    ap.add_argument("--processos", type=int, default=6, help="mesmo número da rodada final")
    ap.add_argument("--saida", default=None, help="padrão: ttt_<instância>.csv")
    args = ap.parse_args()

    saida = Path(args.saida or f"ttt_{args.instancia}.csv")
    pasta = Path(__file__).parent
    feitas = le_feitas(saida)

    tarefas = [
        (str(pasta), args.conjunto, args.instancia, execucao, args.alvo, args.teto)
        for execucao in range(args.execucoes)
        if execucao not in feitas
    ]

    print(f"{args.instancia}, alvo {args.alvo}: {args.execucoes} execuções, {len(feitas)} já feitas, "
          f"{len(tarefas)} a rodar com {args.processos} processos (teto {args.teto:.0f} s por execução)")

    arquivo_novo = not saida.exists()
    inicio = time.perf_counter()

    with (
        open(saida, "a", newline="", encoding="utf-8") as arquivo_csv,
        Pool(args.processos) as pool,
    ):
        escritor = csv.DictWriter(arquivo_csv, fieldnames=CAMPOS)

        if arquivo_novo:
            escritor.writeheader()

        resultados = pool.imap_unordered(executa, tarefas, chunksize=1)

        for concluidas, linha in enumerate(resultados, start=1):
            escritor.writerow(linha)
            arquivo_csv.flush()

            if concluidas % 10 == 0 or concluidas == len(tarefas):
                print(f"[{concluidas}/{len(tarefas)}] {(time.perf_counter() - inicio) / 60:.1f} min decorridos")

    linhas = le_linhas(saida)
    tempos = tempos_ate_o_alvo(linhas)
    printa_resumo(linhas, tempos, args.alvo, args.instancia)

    if tempos:
        salva_grafico(tempos, len(linhas), args.alvo, args.instancia, saida.with_suffix(".png"))
