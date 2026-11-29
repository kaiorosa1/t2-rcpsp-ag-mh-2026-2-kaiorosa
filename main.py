from dataclasses import dataclass
from pathlib import Path


@dataclass
class Instancia:
    nome: str            # nome da instancia
    n_atividades: int    # n de atividades, contando as 2 fictícias
    n_recursos: int      # n de recursos renováveis
    duracao: list        # duracao[a]         -> int
    uso: list            # uso[a][k]          -> quanto a atividade a precisa do recurso k, em cada instante
    capacidade: list     # capacidade[k]      -> quanto do recurso k existe em cada instante
    sucessores: list     # sucessores[a]      -> sucessores DIRETOS de a
    predecessores: list  # predecessores[a]   -> predecessores DIRETOS de a


def _acha_linha(linhas, texto):
    """Índice da primeira linha que contém `texto`."""
    for i, linha in enumerate(linhas):
        if texto in linha:
            return i
    raise ValueError(f"não achei '{texto}' no arquivo")


def le_instancia(caminho):
    with open(caminho, encoding="utf-8") as f:
        linhas = f.read().splitlines()

    nome = Path(caminho).stem

    # cabeçalho: "jobs (incl. supersource/sink ):  32" e "- renewable : 4   R"
    n_atividades = int(linhas[_acha_linha(linhas, "jobs (incl.")].split(":")[1])
    n_recursos = int(linhas[_acha_linha(linhas, "- renewable")].split(":")[1].split()[0])

    # precedências: 
    # formato da linha: job  #modos  #sucessores  s1 s2 ...  (a última atividade tem 0 sucessores)
    inicio = _acha_linha(linhas, "PRECEDENCE RELATIONS:") + 2
    sucessores = []
    for a in range(n_atividades):
        nums = [int(x) for x in linhas[inicio + a].split()]
        n_suc = nums[2]
        sucessores.append([s - 1 for s in nums[3:3 + n_suc]])  # arquivo é 1-based

    # duração e consumo: 
    # formato da linha: job  modo  duracao  uso_R1 ... uso_Rn
    inicio = _acha_linha(linhas, "REQUESTS/DURATIONS:") + 3
    duracao = []
    uso = []
    for a in range(n_atividades):
        nums = [int(x) for x in linhas[inicio + a].split()]
        duracao.append(nums[2])
        uso.append(nums[3:3 + n_recursos])

    # capacidades:
    inicio = _acha_linha(linhas, "RESOURCEAVAILABILITIES:") + 2
    capacidade = [int(x) for x in linhas[inicio].split()][:n_recursos]

    # predecessores:
    predecessores = [[] for _ in range(n_atividades)]
    for a in range(n_atividades):
        for s in sucessores[a]:
            predecessores[s].append(a)

    return Instancia(nome, n_atividades, n_recursos, duracao, uso, capacidade, sucessores, predecessores)


def imprime_instancia(inst):
    print("nome:", inst.nome)
    print("n_atividades:", inst.n_atividades)
    print("n_recursos:", inst.n_recursos)
    print("capacidade:", inst.capacidade)
    print("soma das durações:", sum(inst.duracao))
    print()

    # a atividade 0 (fictícia de início), a 1 (primeira real) e a última (fictícia de fim)
    for a in (0, 1, inst.n_atividades - 1):
        print(f"atividade {a}: duracao={inst.duracao[a]} uso={inst.uso[a]} "
            f"sucessores={inst.sucessores[a]} predecessores={inst.predecessores[a]}")

def monta_instancia(duracao, uso, capacidade, predecessores, nome="teste"):
    n_atividades = len(duracao)
    n_recursos = len(capacidade)

    sucessores = [[] for _ in range(n_atividades)]
    for a in range(n_atividades):
        for p in predecessores[a]:
            sucessores[p].append(a)

    return Instancia(nome, n_atividades, n_recursos, duracao, uso, capacidade, sucessores, predecessores)

def pode_alocar(inst, consumo_atual, a, t):
    # Verifica se a atividade `a` pode ser alocada no instante `t`.
    for x in range(t, t+ inst.duracao[a]):
        for k in range(inst.n_recursos):
            if consumo_atual[k][x] + inst.uso[a][k] > inst.capacidade[k]:
                return False

    return True

def aloca(inst, consumo_atual, a, t):
    # Aloca a atividade `a` no instante `t`, atualizando o consumo atual dos recursos.
    for x in range(t, t+ inst.duracao[a]):
        for k in range(inst.n_recursos):
            consumo_atual[k][x] += inst.uso[a][k]

# Algoritmo Serial Schedule Generation Scheme (SSGS)
def ssgs(inst, lista):
    consumo_atual = [[0] * (sum(inst.duracao)+1) for _ in range(inst.n_recursos)]
    tempo_atual = 0
    fim_atividade = [0] * inst.n_atividades
    inicio = [0] * inst.n_atividades

    for a in lista:
        if inst.predecessores[a]:
            tempo_atual = max(fim_atividade[p] for p in inst.predecessores[a])

        while not pode_alocar(inst, consumo_atual, a, tempo_atual):
            tempo_atual += 1

        aloca(inst, consumo_atual, a, tempo_atual)
        fim_atividade[a] = tempo_atual + inst.duracao[a]
        inicio[a] = tempo_atual

    makespan = max(fim_atividade)
    inicio[inst.n_atividades - 1] = makespan  # atividade fictícia de fim
    return inicio, makespan  

def verifica(inst, inicio, makespan):
    # verificador independente do SSGS, para checar se a solução é válida
    motivos = [] # razoes para a solução ser inválida
    if inicio[0] != 0:
        motivos.append("atividade 0 não começa no tempo 0")
    for a in range(inst.n_atividades):
        if inicio[a] < 0:
            motivos.append(f"atividade {a} tem início negativo")
        if inst.predecessores[a]:
            for p in inst.predecessores[a]:
                if inicio[a] < inicio[p] + inst.duracao[p]:
                    motivos.append(f"atividade {a} começa antes do fim do predecessor {p}")
        fim_a = inicio[a] + inst.duracao[a]
        # verifica que nenhuma atividade termina depois do makespan
        if fim_a > makespan:
            motivos.append(f"atividade {a} termina depois do makespan")
        
        # verifica se o makespan está correto
        max_fim = max(inicio[a] + inst.duracao[a] for a in range(inst.n_atividades))
    
    if max_fim != makespan:
       motivos.append(f"makespan calculado {max_fim} diferente do informado {makespan}")
    
    
    # Confere de recursos por instante
    for x in range(makespan):
        for k in range(inst.n_recursos):
            consumo = 0
            for a in range(inst.n_atividades):
                fim_a = inicio[a] + inst.duracao[a]
                esta_rodando = inicio[a] <= x < fim_a
                if esta_rodando:
                    consumo += inst.uso[a][k]

            if consumo > inst.capacidade[k]:
                motivos.append(f"recurso {k} passa da capacidade no instante {x}")
                
    return motivos

if __name__ == "__main__":
    caminho = Path(__file__).parent / "j30" / "j301_1.sm"
    # inst = le_instancia(caminho)
    inst = monta_instancia(
    duracao=[0, 2, 3, 2, 0],
    uso=[[0], [3], [2], [2], [0]],
    capacidade=[4],
    predecessores=[[], [0], [0], [1], [2, 3]],
    )
    imprime_instancia(inst)
    # cronogramas validos
    for lista, esperado in [([1, 2, 3], 5), ([2, 1, 3], 7), ([1, 3, 2], 5)]:
        inicio, makespan = ssgs(inst, lista)
        motivos = verifica(inst, inicio, makespan)
        print(lista, "inicio:", inicio, "makespan:", makespan, "esperado:", esperado, "| problemas:", motivos)

    # cronogramas inválidos 
    # print("C começa em 1  :", verifica(inst, [0, 0, 2, 1, 5], 5))
    # print("B começa em 0  :", verifica(inst, [0, 0, 0, 2, 5], 5))
    # print("makespan solto :", verifica(inst, [0, 0, 2, 2, 5], 9))

