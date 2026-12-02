from dataclasses import dataclass
from pathlib import Path
import random
import time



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

# Geração da lista aleatória de atividades 

def eh_lista_viavel(inst, lista):
    # verifica se a lista de atividades é viavel e respeita as precedencias
    reais = set(range(1, inst.n_atividades - 1))
    if len(lista) != len(reais):
        return False
    if set(lista) != reais:
        return False
    # Cria um dicionário com a posição de cada atividade na lista
    posicao = {lista[i]: i for i in range(len(lista))}
    for a in lista:
        for p in inst.predecessores[a]:
            if p == 0:
                continue
            if posicao[p] > posicao[a]:
                return False
    return True



def lista_aleatoria(inst, rng):
    pendentes = []
    elegiveis = []
    # inicializa o contador de predecessores pendentes
    for a in range(inst.n_atividades):
        contador = 0
        for p in inst.predecessores[a]:
            if p != 0:
                contador += 1
        pendentes.append(contador)
    # gerar os elegiveis
    for a in range(1, inst.n_atividades - 1):
        if pendentes[a] == 0:
            elegiveis.append(a)
    
    lista = []
    while elegiveis:
        a = rng.choice(elegiveis)
        elegiveis.remove(a)
        lista.append(a)
        for s in inst.sucessores[a]:
            if s == inst.n_atividades - 1:
                continue
            pendentes[s] -= 1
            if pendentes[s] == 0:
                elegiveis.append(s)
    return lista


# Troneio do AG
def torneio(makespans, rng, k = 2):
  # sortear k individuos diferentes da makespans (pelos indices)
  idx_makespans = range(len(makespans))
  competidores = rng.sample(idx_makespans, k)
  # devolve os valores f(x) dos competidores
  val_competidores = [makespans[x] for x in competidores]
  # devolver o vencedor (o que tem menor makespan)
  return competidores[val_competidores.index(min(val_competidores))]

# Função de Crossover do AG
# q é o ponto de corte do crossover
def crossover(mae, pai, q): 
    #comeco_mae: pega as q primeiras atividades da mae 
    comeco_mae = mae[:q]
    #resto_pai: filtra atividaes do pai que não estão no comeco_mae respeitando a ordem do pai
    resto_pai = [a for a in pai if a not in comeco_mae]
    filho1 = comeco_mae + resto_pai
    #comeco_pai: pega as q primeiras atividades do pai
    comeco_pai = pai[:q]
    #resto_mae: filtra atividaes da mae que não estão no comeco_pai respeitando a ordem da mae
    resto_mae = [a for a in mae if a not in comeco_pai]
    filho2 = comeco_pai + resto_mae

    return filho1, filho2

# Função de Mutação do AG
def mutacao(inst, lista, pm, rng):
    nova_copia = lista[:] # usa uma cópia da lista original
    for i in range(len(nova_copia) - 1):
        if rng.random() >= pm: 
            continue
        x = nova_copia[i]
        y = nova_copia[i + 1]
        if y in inst.sucessores[x]:
            continue
        nova_copia[i] = y
        nova_copia[i + 1] = x
    return nova_copia

# Função que representa uma geração do AG
def uma_geracao(inst, populacao, makespans, pc, pm, k, rng):
    N = len(populacao)
    n = inst.n_atividades - 2  # n de atividades reais
    posicao_elite = makespans.index(min(makespans))
    elite = populacao[posicao_elite]
    makespan_elite = makespans[posicao_elite]

    nova = []
    while len(nova) < N:
        i1 = torneio(makespans, rng, k)
        i2 = torneio(makespans, rng, k)

        if rng.random() < pc:
            q = rng.randint(1, n - 1)
            f1, f2 = crossover(populacao[i1], populacao[i2], q)
        else:
            f1 = populacao[i1][:]
            f2 = populacao[i2][:]

        f1 = mutacao(inst, f1, pm, rng)
        f2 = mutacao(inst, f2, pm, rng)
        nova.append(f1)
        nova.append(f2)

    # Se N for impar, sobra um elemento. Tiramos o ultimo elemento para manter o tamanho correto.
    if len(nova) > N:
        nova.pop()

    # a elite vai para a primeira posição.
    nova[0] = elite
    novos_makespans = [makespan_elite] + [0] * (N - 1)
    for i in range(1, N):
        (inicio, makespan) = ssgs(inst, nova[i])
        novos_makespans[i] = makespan

    return nova, novos_makespans



def run(inst, N_Individuos, pm, k, pc, rng, tempo_max=None, max_geracoes=None, max_sem_melhora=None, alvo=None):
    if tempo_max is None and max_geracoes is None and max_sem_melhora is None:
        raise ValueError("defina ao menos um criterio de parada")
    
    t0 = time.time()

    # Inicializa a população
    populacao = [lista_aleatoria(inst, rng) for _ in range(N_Individuos)]
    makespans = [ssgs(inst, lista)[1] for lista in populacao]
    n_cronogramas = N_Individuos
    melhor_makespan = min(makespans)
    melhor_lista = populacao[makespans.index(melhor_makespan)].copy()
    geracoes = 0 
    sem_melhora = 0
    parada = None
    historico = [(0, n_cronogramas, 0.0, melhor_makespan)]


    while True:
        if alvo is not None and melhor_makespan <= alvo:
            parada = "alvo"
            break
        if tempo_max is not None and time.time() - t0 > tempo_max:
            parada = "tempo_max"
            break
        if max_geracoes is not None and geracoes >= max_geracoes:
            parada = "max_geracoes"
            break
        if max_sem_melhora is not None and sem_melhora >= max_sem_melhora:
            parada = "max_sem_melhora"
            break

        geracoes += 1
        populacao, makespans = uma_geracao(inst, populacao, makespans, pc, pm, k, rng)
        n_cronogramas += N_Individuos - 1
        melhor_geracao = min(makespans)
        if melhor_geracao < melhor_makespan:
            melhor_makespan = melhor_geracao
            melhor_lista = populacao[makespans.index(melhor_makespan)].copy()
            sem_melhora = 0
        else:
            sem_melhora += 1

        historico.append((geracoes, n_cronogramas, time.time() - t0, melhor_makespan))

    return  {
        "melhor_makespan": melhor_makespan,
        "melhor_lista": melhor_lista,
        "n_cronogramas": n_cronogramas,
        "geracoes": geracoes,
        "sem_melhora": sem_melhora,
        "historico": historico,
        "parada": parada
    }

        

if __name__ == "__main__":
    caminho = Path(__file__).parent / "j30" / "j301_1.sm"
    inst = le_instancia(caminho)
    rng = random.Random(31)
    N, pc, pm, k = 20, 0.9, 0.05, 2
    # Teste do Run
    res = run(inst, N_Individuos=N, pm= pm, k=2, pc=pc, rng=rng,
              tempo_max=10, max_sem_melhora=300)

    print("parou por:", res["parada"])
    print("gerações:", res["geracoes"], "| cronogramas:", res["n_cronogramas"])
    print("melhor makespan:", res["melhor_makespan"])

    # em que momento o melhor foi encontrado por ultimo
    historico = res["historico"]
    ultima = historico[0]
    for i in range(1, len(historico)):
        if historico[i][3] < historico[i - 1][3]:
            ultima = historico[i]
    print(f"ultima melhora: geração {ultima[0]}, {ultima[1]} cronogramas, {ultima[2]:.2f} s")

    # confere o melhor cronograma com o verificador independente
    inicio, makespan = ssgs(inst, res["melhor_lista"])
    print("makespan do ssgs:", makespan, "| problemas no verifica:", verifica(inst, inicio, makespan))