# Calibração do AG: grade de parâmetros x instâncias de T, uma execução de 180 s por combinação.

# Saída: calibracao.csv (uma linha por execução; retomável) e o resumo das melhores combinações por gap.
# Requer do main.py: le_instancia, ssgs, verifica, run.
# Uso: python calibracao.py [--tempo 180] [--processos 6] [--saida calibracao.csv]

import argparse
import csv
import itertools
import random
import time
from multiprocessing import Pool
from pathlib import Path

from main import le_instancia, ssgs, verifica, run

INSTANCIAS = [("j30", "j301_1"), ("j60", "j603_6"), ("j120", "j1201_1")] 
PARAMETROS = {
    "N_Individuos": [30, 100, 400],
    "pm": [0.005, 0.02, 0.05],
    "k": [2, 3, 5],
}
PC = 0.9 

# Ótimo (j30) ou melhor conhecido (j60, j120) 
REFERENCIA = {"j301_1": 43, "j603_6": 57, "j1201_1": 105}

CAMPOS = ["instancia", *PARAMETROS, "pc", "semente", "n_cronogramas", "geracoes", "tempo_s", "parada", "valida", "fMH"]


def chave(instancia, valores):
    return (instancia, *[str(v) for v in valores])


def gap_percentual(fmh, referencia):
    return (fmh - referencia) / referencia * 100



def le_linhas(saida):
    with open(saida, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def le_feitas(saida):
    if not saida.exists():
        return set()

    registros = le_linhas(saida)
    feitas = set()

    for registro in registros:
        parametros = [ registro[parametro] for parametro in PARAMETROS]

        identificador = chave(
            registro["instancia"],
            parametros,)

        feitas.add(identificador)

    return feitas


def gaps_por_combinacao(linhas):
    """{combinação: {instância: gap %}}"""
    gaps = {}
    for r in linhas:
        combinacao = tuple(r[p] for p in PARAMETROS)
        gaps.setdefault(combinacao, {})[r["instancia"]] = gap_percentual(int(r["fMH"]), REFERENCIA[r["instancia"]])
    return gaps

def executar_tarefa(tarefa):
    pasta, conjunto, nome, params, tempo_max = tarefa
    inst = le_instancia(Path(pasta) / conjunto / f"{nome}.sm")
    semente = f"{nome}|" + "|".join(str(params[p]) for p in PARAMETROS) + f"|{PC}"

    t0 = time.perf_counter()
    res = run(inst, **params, pc=PC, rng=random.Random(semente), tempo_max=tempo_max)
    tempo = time.perf_counter() - t0

    inicio, makespan = ssgs(inst, res["melhor_lista"])
    valida = not verifica(inst, inicio, makespan) and makespan == res["melhor_makespan"]

    return {
        "instancia": nome, **params, 
        "pc": PC, "semente": semente,
        "n_cronogramas": res["n_cronogramas"], 
        "geracoes": res["geracoes"],
        "tempo_s": round(tempo, 1), 
        "parada": res["parada"],
        "valida": valida, "fMH": res["melhor_makespan"]
    }

def printar_saida(saida):
    linhas = le_linhas(saida)
    invalidas = [linha for linha in linhas if linha["valida"] != "True"]

    print(f"\n{len(linhas)} execuções no arquivo; {len(invalidas)} com cronograma INVÁLIDO")
    for linha in invalidas[:5]:
        params = {p: linha[p] for p in PARAMETROS}
        print(f"  inválida: {linha['instancia']} {params} fMH={linha['fMH']}")

    gaps = gaps_por_combinacao(linhas)
    completas = [
        (sum(gaps_inst.values()) / len(gaps_inst), combinacao, gaps_inst)
        for combinacao, gaps_inst in gaps.items()
        if len(gaps_inst) == len(INSTANCIAS)
    ]

    print(f"\nMelhores combinações pelo gap médio nas {len(INSTANCIAS)} instâncias (menor é melhor):")
    for gap_medio, combinacao, gaps_inst in sorted(completas)[:5]:
        params = dict(zip(PARAMETROS, combinacao))
        detalhe = ", ".join(f"{inst}: {valor:.2f}%" for inst, valor in gaps_inst.items())
        print(f"  {params}  gap médio {gap_medio:.2f}%  ({detalhe})")

    print("\nMelhor combinação em cada instância:")
    for _, nome in INSTANCIAS:
        ranking = sorted(
            (gaps_inst[nome], combinacao)
            for combinacao, gaps_inst in gaps.items()
            if nome in gaps_inst
        )
        for gap, combinacao in ranking[:3]:
            params = dict(zip(PARAMETROS, combinacao))
            print(f"  {nome}: {params}  gap {gap:.2f}%")


if __name__ == "__main__": 
    ap = argparse.ArgumentParser()
    ap.add_argument("--tempo", type=float, default=180, help="segundos por execução")
    ap.add_argument("--processos", type=int, default=6)
    ap.add_argument("--saida", default="calibracao.csv")
    args = ap.parse_args()

    pasta = Path(__file__).parent
    saida = Path(args.saida)
    feitas = le_feitas(saida)

    combinacoes = list(itertools.product(*PARAMETROS.values()))
    tarefas = [(str(pasta), conjunto, nome, dict(zip(PARAMETROS, valores)), args.tempo)
                for (conjunto, nome), valores in itertools.product(INSTANCIAS, combinacoes)
                if chave(nome, valores) not in feitas]

    print(f"{len(INSTANCIAS) * len(combinacoes)} execuções no total, {len(feitas)} já feitas, "
            f"{len(tarefas)} a rodar com {args.processos} processos, {args.tempo:.0f} s cada")
    rodadas = -(-len(tarefas) // args.processos)
    print(f"tempo estimado: ~{rodadas * args.tempo / 60:.0f} min")

    novo = not saida.exists()
    inicio = time.perf_counter()
    with open(saida, "a", newline="", encoding="utf-8") as f, Pool(args.processos) as pool:
        escritor = csv.DictWriter(f, fieldnames=CAMPOS)
        if novo:
            escritor.writeheader()
        for i, linha in enumerate(pool.imap_unordered(executar_tarefa, tarefas), 1):
            escritor.writerow(linha)
            f.flush()
            decorrido = (time.perf_counter() - inicio) / 60
            print(f"[{i}/{len(tarefas)}] {linha['instancia']} {({p: linha[p] for p in PARAMETROS})} "
                    f"fMH={linha['fMH']} valida={linha['valida']} ({decorrido:.1f} min)")

    printar_saida(saida)
