# Proj-EngDeSoftware — API de Pôquer

API HTTP em Python/Flask para gerenciar partidas de pôquer: cadastro de
jogadores, consulta de mesas abertas, entrada em mesas, início da partida com
distribuição de cartas e finalização da rodada com cálculo do vencedor. Os dados
ficam em SQLite e todas as respostas são JSON.

Projeto da disciplina de Engenharia de Software. Repositório:
<https://github.com/lvds1999-spec/Proj-EngDeSoftware>

> Este repositório contém somente a API, sem interface web. Ao abrir `/` no
> navegador, a resposta esperada é um JSON informando que a API está em execução.

## Sumário

1. [O que foi desenvolvido](#o-que-foi-desenvolvido)
2. [Tecnologias](#tecnologias)
3. [Estrutura do projeto](#estrutura-do-projeto)
4. [Arquitetura](#arquitetura)
5. [Como executar](#como-executar)
6. [Modalidade e regras do jogo](#modalidade-e-regras-do-jogo)
7. [Endpoints](#endpoints)
8. [Padrões de projeto](#padrões-de-projeto)
9. [Banco de dados](#banco-de-dados)
10. [Testes](#testes)
11. [Organização do trabalho](#organização-do-trabalho)
12. [Limitações conhecidas](#limitações-conhecidas)
13. [Manutenção desta documentação](#manutenção-desta-documentação)

## O que foi desenvolvido

| História | Descrição | Endpoint | Issues |
| --- | --- | --- | --- |
| Infraestrutura | Estrutura da API e respostas JSON padronizadas | `GET /`, `GET /poker/status` | #1 |
| US01 | Cadastro de jogadores com validação, e-mail único e senha com hash | `POST /poker/cadastro` | #2, #3, #5 |
| US09 | Consulta das partidas disponíveis para entrada | `GET /poker/partidasAbertas` | #4, #5 |
| US10 | Entrada de um jogador em uma partida | `POST /poker/{idPartida}/entrar?idJogador={id}` | #6 a #10 |
| US12 | Início da partida pelo jogador responsável pela mesa | `POST /poker/{idPartida}/iniciar?idJogador={id}` | #11, #12 |
| US13 | Criação, embaralhamento e distribuição das cartas ao iniciar | (dentro de `iniciar`) | #13 a #15 |
| Finalizar rodada | Pontuação das mãos e definição dos vencedores (padrão Strategy) | `POST /poker/{idPartida}/finalizar` | PR #23 |
| Fachada | Acesso das rotas ao modelo por uma interface única (padrão Facade) | — | PR #23 |
| US16 | Consulta das próprias cartas, protegida por um Proxy de proteção | `GET /poker/{idPartida}/cartas?idJogador={id}` | — |

## Tecnologias

| Item | Uso |
| --- | --- |
| Python 3.11+ (testado com 3.12) | Linguagem |
| Flask ≥ 3.0 | Framework HTTP (rotas em Blueprint) |
| Werkzeug ≥ 3.0 | Hash de senha (`generate_password_hash`, algoritmo scrypt) |
| SQLite (`sqlite3`) | Banco de dados, criado automaticamente |
| pytest ≥ 8.0 | Testes automatizados |

## Estrutura do projeto

```text
.
├── run.py                       # Ponto de entrada: cria a aplicação e sobe o servidor
├── requirements.txt             # Dependências
├── app/
│   ├── __init__.py              # create_app(): configuração, Blueprint e tratadores de erro
│   ├── config.py                # Configurações development / testing / default
│   ├── database.py              # Esquema SQLite, migração e partidas de exemplo
│   ├── routes/poker.py          # Rotas HTTP: validação da requisição e tradução para JSON
│   ├── facades/poker_facade.py  # PokerFacade: casos de uso do jogo (padrão Facade)
│   ├── models/poker_model.py    # PokerModel: consultas e gravações no banco
│   ├── strategies/scoring.py    # Estratégias de pontuação (padrão Strategy)
│   ├── proxies/mao_jogador.py   # Acesso às cartas privadas (padrão Proxy de proteção)
│   └── utils/responses.py       # Formato padrão das respostas JSON
└── tests/
    ├── conftest.py              # Aplicação e banco temporário para cada teste
    ├── test_poker.py            # Cadastro, partidas abertas, entrada e padronização
    ├── test_iniciar.py          # Início de partida e distribuição de cartas
    ├── test_finalizar.py        # Finalização da rodada e estratégias
    ├── test_cartas.py           # US16: proxy, fachada, rota e privacidade das cartas
    └── test_fluxo_completo.py   # Fluxo de ponta a ponta
```

## Arquitetura

As requisições passam por camadas com responsabilidades separadas:

```mermaid
flowchart LR
    C[Cliente HTTP] --> R[routes/poker.py]
    R -->|única dependência| F[PokerFacade]
    F --> M[PokerModel]
    F --> S[ScoringStrategy]
    F --> P[MaoJogadorProxy]
    P --> M
    M --> D[(SQLite)]
```

- **Rotas** ([app/routes/poker.py](app/routes/poker.py)): leem parâmetros e
  corpo, validam o formato da entrada e convertem o resultado em JSON. Só
  importam a fachada e os utilitários de resposta.
- **Fachada** ([app/facades/poker_facade.py](app/facades/poker_facade.py)):
  aplica as regras do jogo, controla as transações e lança `PokerFacadeError`
  com o código HTTP adequado quando uma regra é violada.
- **Modelo** ([app/models/poker_model.py](app/models/poker_model.py)): executa
  as consultas SQL.
- **Estratégias** ([app/strategies/scoring.py](app/strategies/scoring.py)):
  calculam a pontuação e escolhem os vencedores.
- **Proxies** ([app/proxies/mao_jogador.py](app/proxies/mao_jogador.py)):
  controlam o acesso às cartas privadas de cada jogador.

## Como executar

Na raiz do projeto:

```powershell
python -m pip install -r requirements.txt
python run.py
```

O servidor fica disponível em `http://localhost:5000`.

A configuração é escolhida pela variável `FLASK_ENV` (padrão `development`):

| Configuração | Banco | Partidas de exemplo |
| --- | --- | --- |
| `development` / `default` | `poker.db` na raiz do projeto (ignorado pelo Git) | Sim |
| `testing` | Arquivo temporário | Não |

```powershell
$env:FLASK_ENV = "development"
python run.py
```

## Modalidade e regras do jogo

O grupo adotou uma modalidade simplificada de pôquer, com uma rodada por
partida:

1. **Mesa:** cada partida tem capacidade de 6 jogadores. O primeiro jogador que
   entra torna-se o **responsável** pela mesa.
2. **Início:** só o responsável pode iniciar, com no mínimo **2** participantes.
3. **Baralho:** 52 cartas (valores 2 a 10, J, Q, K, A em quatro naipes: copas,
   ouros, paus e espadas), embaralhadas com `secrets.SystemRandom`.
4. **Distribuição:** cada jogador recebe **2 cartas privadas**. Não há cartas
   comunitárias, e nenhuma carta se repete na partida.
5. **Pontuação:** cada mão vale a soma das duas cartas: 2 a 10 pelo número,
   J = 11, Q = 12, K = 13 e A = 14.
6. **Vencedor:** pela estratégia escolhida, a **maior soma** (padrão) ou a
   **menor soma**. Em caso de empate, todos os empatados vencem.

Ciclo de vida de uma partida:

```text
aberta ──(iniciar)──> em_andamento ──(finalizar)──> finalizada
```

## Endpoints

Todas as respostas seguem o mesmo formato
([app/utils/responses.py](app/utils/responses.py)):

```json
{ "sucesso": true, "mensagem": "...", "dados": { } }
```

Em caso de erro, `sucesso` é `false` e o motivo vem em `mensagem` e em `erro`:

```json
{ "sucesso": false, "mensagem": "Partida não encontrada.", "erro": "Partida não encontrada." }
```

Resumo:

| Método | Caminho | História |
| --- | --- | --- |
| `GET` | `/` | Verifica se a API está no ar |
| `GET` | `/poker/status` | Estado e versão da API |
| `POST` | `/poker/cadastro` | US01 |
| `GET` | `/poker/partidasAbertas` | US09 |
| `POST` | `/poker/{idPartida}/entrar?idJogador={id}` | US10 |
| `POST` | `/poker/{idPartida}/iniciar?idJogador={id}` | US12 e US13 |
| `POST` | `/poker/{idPartida}/finalizar?estrategia={nome}` | Finalizar rodada |
| `GET` | `/poker/{idPartida}/cartas?idJogador={id}` | US16 |

Erros gerais: rota inexistente retorna `404` e método não permitido retorna
`405`, ambos no formato JSON acima.

### `GET /` e `GET /poker/status`

```json
{ "sucesso": true, "mensagem": "API LoveLetter/Poker em execução." }
```

```json
{
  "sucesso": true,
  "mensagem": "API do Poker operando normalmente.",
  "dados": { "status": "online", "versao": "1.0.0" }
}
```

### US01 — `POST /poker/cadastro`

Cadastra um jogador.

Requisição:

```json
{ "nome": "Ana Lima", "email": "ana@example.com", "senha": "senha123" }
```

Resposta `201 Created`:

```json
{
  "sucesso": true,
  "mensagem": "Jogador cadastrado com sucesso.",
  "dados": { "id": 1 },
  "id": 1
}
```

Regras:

- `nome`, `email` e `senha` são obrigatórios e não podem ser vazios.
- O e-mail precisa ter formato válido e a senha, no mínimo 6 caracteres.
- Espaços no início e no fim do nome e do e-mail são removidos.
- E-mails são comparados sem diferenciar maiúsculas de minúsculas.
- A senha é gravada apenas como hash e nunca é devolvida.

| Situação | HTTP | Mensagem |
| --- | --- | --- |
| Corpo ausente ou que não é um objeto JSON | 400 | Corpo da requisição deve ser um JSON válido. |
| Campo ausente ou vazio | 400 | O campo '<campo>' é obrigatório e não pode ser vazio. |
| E-mail com formato inválido | 400 | O e-mail informado possui formato inválido. |
| Senha com menos de 6 caracteres | 400 | A senha deve conter no mínimo 6 caracteres. |
| E-mail já cadastrado | 409 | E-mail já cadastrado. |

### US09 — `GET /poker/partidasAbertas`

Lista as partidas em que ainda é possível entrar: estado `aberta` e
participantes abaixo da capacidade, ordenadas por `id`. Não recebe parâmetros.

Resposta `200 OK`:

```json
{
  "sucesso": true,
  "mensagem": "Partidas abertas recuperadas com sucesso.",
  "dados": [
    { "id": 1, "nome": "Mesa Iniciante", "participantes": 1, "capacidade": 6 },
    { "id": 2, "nome": "Mesa Intermediária", "participantes": 3, "capacidade": 6 }
  ],
  "partidas": [ "...mesma lista de dados..." ]
}
```

| Campo | Significado |
| --- | --- |
| `id` | Identificador da partida |
| `participantes` | Número de jogadores presentes |
| `capacidade` | Número máximo de participantes |

Sem partidas disponíveis, a resposta é `200` com `"dados": []`.

### US10 — `POST /poker/{idPartida}/entrar?idJogador={id}`

Coloca o jogador na partida. `idPartida` vem no caminho e `idJogador` na query
string.

```text
POST /poker/1/entrar?idJogador=2
```

Resposta `201 Created`:

```json
{
  "sucesso": true,
  "mensagem": "Jogador entrou na partida com sucesso.",
  "dados": { "idPartida": 1, "idJogador": 2, "participantes": 2 }
}
```

A entrada cria o vínculo na tabela `participantes` e incrementa o contador da
partida na mesma transação. O primeiro jogador a entrar torna-se o responsável
pela mesa.

| Situação | HTTP | Mensagem |
| --- | --- | --- |
| `idJogador` ausente, não numérico ou zero | 400 | O parâmetro de consulta 'idJogador' é obrigatório e deve ser um inteiro positivo. |
| Partida inexistente | 404 | Partida não encontrada. |
| Jogador inexistente | 404 | Jogador não encontrado. |
| Jogador já está na mesa | 409 | Jogador já participa desta partida. |
| Partida já iniciada ou finalizada | 409 | Não é possível entrar em uma partida que não está aberta. |
| Mesa cheia | 409 | A partida está lotada. |

### US12 — `POST /poker/{idPartida}/iniciar?idJogador={id}`

Inicia a partida. O solicitante se identifica pelo parâmetro de consulta
`idJogador` e precisa ser o responsável pela mesa (o primeiro jogador que
entrou).

```text
POST /poker/1/iniciar?idJogador=1
```

Resposta `200 OK`:

```json
{
  "sucesso": true,
  "mensagem": "Partida iniciada e cartas distribuídas com sucesso.",
  "dados": {
    "idPartida": 1,
    "status": "em_andamento",
    "participantes": 2,
    "cartasPorJogador": 2
  }
}
```

As verificações são feitas nesta ordem:

| Situação | HTTP | Mensagem |
| --- | --- | --- |
| `idJogador` ausente, não numérico ou zero | 400 | O parâmetro de consulta 'idJogador' é obrigatório e deve ser um inteiro positivo. |
| Partida inexistente | 404 | Partida não encontrada. |
| Jogador inexistente | 404 | Jogador não encontrado. |
| Mesa sem responsável (ninguém entrou) | 409 | A partida ainda não possui um responsável. |
| Solicitante não é o responsável | 403 | Somente o responsável pela partida pode iniciá-la. |
| Partida já iniciada ou finalizada | 409 | Não é possível iniciar uma partida que não está aberta. |
| Menos de 2 participantes | 409 | A partida precisa de pelo menos 2 jogadores para iniciar. |

### US13 — Distribuição de cartas

A distribuição acontece automaticamente quando a partida é iniciada
(`PokerFacade.iniciar_partida`, em
[app/facades/poker_facade.py](app/facades/poker_facade.py)):

1. Monta o baralho de 52 cartas (13 valores × 4 naipes).
2. Embaralha com `secrets.SystemRandom().shuffle`.
3. Retira 2 cartas do topo para cada participante e grava cada uma na tabela
   `cartas`, com posição 1 ou 2.
4. Muda o estado da partida para `em_andamento`.

Tudo ocorre numa única transação: se algo falhar, nenhuma carta é gravada. A
restrição `UNIQUE (partida_id, valor, naipe)` impede no banco que uma carta se
repita na partida. As cartas não aparecem na resposta, que informa apenas
quantas cada jogador recebeu.

### Finalizar rodada — `POST /poker/{idPartida}/finalizar?estrategia={nome}`

Calcula a pontuação de cada participante, grava os resultados e muda o estado
para `finalizada`. `estrategia` é opcional: `maior_soma` (padrão) ou
`menor_soma`.

```text
POST /poker/1/finalizar?estrategia=maior_soma
```

Resposta `200 OK`:

```json
{
  "sucesso": true,
  "mensagem": "Rodada finalizada e resultado calculado com sucesso.",
  "dados": {
    "idPartida": 1,
    "status": "finalizada",
    "estrategia": "maior_soma",
    "pontuacoes": [
      { "idJogador": 1, "nome": "Ana", "pontos": 12 },
      { "idJogador": 2, "nome": "Bia", "pontos": 16 }
    ],
    "vencedores": [
      { "idJogador": 2, "nome": "Bia", "pontos": 16 }
    ]
  }
}
```

| Situação | HTTP | Mensagem |
| --- | --- | --- |
| Estratégia desconhecida | 400 | Estratégia de pontuação inválida. |
| Partida inexistente | 404 | Partida não encontrada. |
| Partida que não está em andamento | 409 | Somente partidas em andamento podem ser finalizadas. |
| Algum participante sem exatamente 2 cartas | 409 | A rodada não possui duas cartas válidas por participante. |

### US16 — `GET /poker/{idPartida}/cartas?idJogador={id}`

> Como jogador, gostaria de visualizar minhas cartas para tomar decisões
> durante a partida.

Devolve as cartas privadas do jogador que faz a consulta. `idPartida` vem no
caminho e `idJogador` na query string, como na US10 e na US12.

```bash
curl "http://localhost:5000/poker/1/cartas?idJogador=7"
```

Resposta `200 OK`:

```json
{
  "sucesso": true,
  "mensagem": "Cartas do jogador recuperadas com sucesso.",
  "dados": {
    "idPartida": 1,
    "idJogador": 7,
    "rodada": 1,
    "cartas": [
      { "valor": "A", "naipe": "espadas" },
      { "valor": "10", "naipe": "copas" }
    ]
  }
}
```

| Campo | Significado |
| --- | --- |
| `cartas` | Somente as cartas do próprio jogador, na ordem em que foram distribuídas. Valor e naipe usam o mesmo formato gravado pela US13. |
| `rodada` | Sempre `1`, porque a modalidade tem uma única rodada por partida |

A resposta não tem `cartasComunitarias` porque a modalidade não usa cartas
comunitárias. As cartas do baralho que não foram distribuídas não são gravadas
na US13, então não podem ser expostas.

As verificações são feitas nesta ordem:

| Situação | HTTP | Mensagem |
| --- | --- | --- |
| `idJogador` ausente, não numérico ou zero | 400 | O parâmetro de consulta 'idJogador' é obrigatório e deve ser um inteiro positivo. |
| Partida inexistente | 404 | Partida não encontrada. |
| Jogador inexistente | 404 | Jogador não encontrado. |
| Jogador não participa da partida | 403 | Jogador não participa desta partida. |
| Partida ainda não iniciada (`aberta`) | 409 | A partida ainda não foi iniciada; as cartas não foram distribuídas. |
| Partida em andamento sem cartas para o jogador | 409 | Não há cartas distribuídas para este jogador nesta rodada. |

Outras regras:

- A participação é verificada antes do estado da partida, como na US12. Quem
  está fora da mesa recebe `403` mesmo que a partida não tenha começado.
- Depois da finalização, o jogador ainda pode consultar as próprias cartas
  para conferir o resultado. A finalização já divulga os pontos de todos.
- O jogo não tem desistência (*fold*), então não existe esse caso.
- Não há autenticação, como nos outros endpoints: o solicitante é identificado
  pelo `idJogador`. O Proxy garante que esse jogador só recebe a própria mão.

## Padrões de projeto

### Facade — acesso das rotas ao modelo

**Onde:** [app/facades/poker_facade.py](app/facades/poker_facade.py)

**Como funciona:**

- `PokerFacade` oferece um método por caso de uso: `cadastrar_jogador`,
  `listar_partidas_abertas`, `entrar_partida`, `iniciar_partida`,
  `finalizar_partida` e `consultar_cartas`.
- Cada método coordena o `PokerModel`, as estratégias, o hash de senha e as
  transações (`BEGIN IMMEDIATE` / `commit` / `rollback`).
- Quando uma regra é violada, a fachada lança `PokerFacadeError(mensagem,
  status_code)`, e a rota só converte esse erro em resposta JSON.
- `obter_fachada_poker()` cria uma instância por requisição e a guarda em
  `flask.g`.
- O construtor aceita um `model` alternativo: `PokerFacade(model=...)`.

**Por que:** sem a fachada, cada rota precisaria conhecer SQL, transações e a
ordem das validações. Com ela, as rotas dependem de uma única interface, e a
camada HTTP fica desacoplada do SQLite. Mudanças na persistência não afetam as
rotas.

### Strategy — pontuação e vencedor da rodada

**Onde:** [app/strategies/scoring.py](app/strategies/scoring.py)

**Participantes do padrão:**

| Papel | Classe |
| --- | --- |
| Estratégia (abstração) | `ScoringStrategy` (ABC): `calcular_pontuacoes` e o método abstrato `selecionar_vencedores` |
| Estratégias concretas | `MaiorSomaStrategy` (`maior_soma`) e `MenorSomaStrategy` (`menor_soma`) |
| Contexto | `PokerFacade.finalizar_partida`, que escolhe a estratégia pelo parâmetro `estrategia` no registro `ESTRATEGIAS_PONTUACAO` e a usa sem `if/else` |

**Por que:** as regras de vitória implementam a mesma interface. Assim, dá
para trocar a regra sem mudar a rota nem o fluxo de finalização, e testar cada
regra isoladamente. Uma nova regra exige só uma subclasse e uma entrada no
registro `ESTRATEGIAS_PONTUACAO`.

### Proxy de proteção — acesso às cartas privadas (US16)

**Onde:** [app/proxies/mao_jogador.py](app/proxies/mao_jogador.py)

**Participantes do padrão:**

| Papel | Classe |
| --- | --- |
| Interface (sujeito) | `MaoJogador` (ABC): `partida_id`, `dono_id` e o método abstrato `obter_cartas()` |
| Objeto real | `MaoJogadorReal`: lê do banco somente as cartas do dono, com `PokerModel.listar_cartas_do_jogador(partida_id, jogador_id)`, e devolve apenas `valor` e `naipe` |
| Proxy | `MaoJogadorProxy`: recebe o `solicitante_id`. Só cria e consulta o objeto real se o solicitante for o dono da mão **e** participar da partida. Caso contrário, lança `AcessoNegadoError` |
| Cliente | `PokerFacade.consultar_cartas`, que acessa a mão só pelo proxy e converte `AcessoNegadoError` em `PokerFacadeError` com status `403` |

Fluxo: rota → `PokerFacade.consultar_cartas` → `MaoJogadorProxy.obter_cartas()`
→ verificação de acesso → `MaoJogadorReal.obter_cartas()` → `PokerModel`.

**Por que:** as cartas de cada jogador são a única informação secreta do
jogo, então a regra "só o dono, participando da partida, vê a mão" precisa
valer em qualquer leitura da mão, não apenas numa rota. O Proxy de proteção
põe essa regra num único objeto com a mesma interface da mão real. A fachada
pede as cartas sem saber como o acesso é decidido, e o objeto real nem é criado
quando o acesso é negado. Os testes confirmam que, nesse caso, o banco não é
consultado. A segurança também está na camada mais baixa: a consulta do
modelo filtra por `partida_id` **e** `jogador_id`, então não existe caminho
que leia a mão de outro jogador.

A alternativa descartada foi colocar `if`s de autorização direto na fachada ou
na rota. Funcionaria para um endpoint, mas misturaria a orquestração do caso
de uso com o controle de acesso. Também espalharia a regra por cada nova
leitura de cartas, como uma futura revelação no *showdown*, e seria fácil
esquecê-la. Também foi considerado o Decorator, mas a intenção aqui é
restringir o acesso a um objeto, não acrescentar comportamento a ele. Com o
Proxy, a regra fica isolada e é testada sem banco (com um modelo falso). Uma
mudança na política de acesso só altera o proxy.

## Banco de dados

As tabelas são criadas automaticamente na primeira conexão
([app/database.py](app/database.py)):

| Tabela | Conteúdo | Restrições principais |
| --- | --- | --- |
| `jogadores` | nome, e-mail, hash da senha | `email` único |
| `partidas` | nome, participantes, capacidade (padrão 6), estado, `responsavel_id` | `responsavel_id` → `jogadores` |
| `participantes` | vínculo jogador ↔ partida | chave primária (`partida_id`, `jogador_id`) impede entrada duplicada; exclusão em cascata |
| `cartas` | valor, naipe e posição (1 ou 2) de cada carta privada | `UNIQUE (partida_id, valor, naipe)`: carta não se repete na partida |
| `resultados` | pontos e indicador de vencedor por participante | chave primária (`partida_id`, `jogador_id`) |

Bancos criados antes da coluna `responsavel_id` recebem essa coluna
automaticamente.

### Partidas de exemplo

No ambiente `development`, estas partidas são inseridas se ainda não existir
outra com o mesmo nome:

| Nome | Participantes | Capacidade | Estado | Aparece em `partidasAbertas`? |
| --- | ---: | ---: | --- | --- |
| Mesa Iniciante | 1 | 6 | aberta | Sim |
| Mesa Intermediária | 3 | 6 | aberta | Sim |
| Mesa Lotada | 6 | 6 | aberta | Não (lotada) |
| Mesa em Andamento | 4 | 6 | em_andamento | Não |
| Mesa Finalizada | 0 | 6 | finalizada | Não |

## Testes

Para executar todos os testes:

```powershell
python -m pip install -r requirements.txt
python -m pytest -q
```

Resultado atual: **82 testes, todos aprovados.** Cada teste usa uma aplicação
nova com banco SQLite temporário ([tests/conftest.py](tests/conftest.py)).

| Arquivo | O que cobre |
| --- | --- |
| [tests/test_poker.py](tests/test_poker.py) | US01 (sucesso, hash da senha, corpo inválido, campos obrigatórios, e-mail inválido, senha curta, e-mail duplicado); US09 (lista vazia, listagem, filtro de mesas cheias e fechadas, carga idempotente dos exemplos); US10 (vínculo e contador, entrada duplicada, `idJogador` inválido, partida inexistente, mesa lotada ou fechada); migração de `responsavel_id`; padronização das respostas (`/poker/status`, 404, 405) |
| [tests/test_iniciar.py](tests/test_iniciar.py) | US12 e US13: duas cartas por jogador sem repetição e sem exposição na resposta; partida inexistente (404); jogador inexistente (404); solicitante não responsável (403); menos de 2 participantes (409); partida já iniciada (409) |
| [tests/test_finalizar.py](tests/test_finalizar.py) | Finalização com cada estratégia e gravação dos resultados; empate com vários vencedores; estratégia inválida (400); rodada sem duas cartas por jogador (409); teste unitário das classes `MaiorSomaStrategy` e `MenorSomaStrategy` |
| [tests/test_cartas.py](tests/test_cartas.py) | US16: Proxy (libera ao dono; bloqueia outro jogador, jogador fora da partida e participante de outra partida, sem consultar o banco); consulta do modelo filtrada pelo dono; Fachada (cartas corretas, consulta após a finalização, 404 de partida e de jogador, 403, 409 de partida não iniciada e de rodada sem cartas); rota com a Fachada mockada (200 com o JSON esperado, cada erro, `idJogador` inválido, 405); privacidade com 3 jogadores e integração com a distribuição da US13 |
| [tests/test_fluxo_completo.py](tests/test_fluxo_completo.py) | Ponta a ponta: cadastro de 3 jogadores, consulta de mesas, entrada dos 3 com conferência do contador, início pelo responsável, verificação das cartas gravadas, saída da mesa da lista de abertas e finalização |

Para rodar só o teste de ponta a ponta:

```powershell
python -m pytest tests/test_fluxo_completo.py -q
```

### Cobertura

A ferramenta de cobertura não faz parte do `requirements.txt`. Para medir:

```powershell
python -m pip install coverage
python -m coverage run --branch --source=app -m pytest -q
python -m coverage report -m
```

Medição de 05/12/2026, antes da US16: **95%** no total. Por módulo: fachada 94%, estratégias
95%, modelo 100% e rotas 98%.

## Organização do trabalho

O desenvolvimento foi dividido em issues e integrado por pull requests:

- Issues: <https://github.com/lvds1999-spec/Proj-EngDeSoftware/issues?q=is%3Aissue>
- Pull requests: <https://github.com/lvds1999-spec/Proj-EngDeSoftware/pulls?q=is%3Apr>
- Quadro (aba Projects do repositório): <https://github.com/lvds1999-spec/Proj-EngDeSoftware/projects>

| Etapa | Issues | Entrega |
| --- | --- | --- |
| 1. Estrutura, cadastro e consulta | #1 a #5 | Respostas padronizadas, US01, US09 e seus testes |
| 2. Entrada em partidas | #6 a #10 (PRs #16 a #20) | Tabelas e relacionamentos, partidas de exemplo, US10, validações, contagem e testes |
| 3. Início e distribuição | #11 a #15 e #21 (PR #22) | US12, baralho, embaralhamento, distribuição sem repetição (US13) e testes |
| 4. Padrões de projeto | PR #23 | Fachada, Strategy, finalização da rodada, testes de início, de finalização e de ponta a ponta |
| 5. Consulta das cartas | — | US16 com Proxy de proteção e testes |

Contribuições de cada membro (registradas no Git ou informadas pela equipe):

| Membro (GitHub) | Contribuição |
| --- | --- |
| lvds1999-spec (Lucas Vinícius) | Estrutura inicial, US01, US09 e US10 (issues #1 a #10), tabelas e partidas de exemplo, README, testes de início de partida e de ponta a ponta; US16 (consulta das próprias cartas) com o padrão Proxy de proteção e seus testes |
| ravigalindo (Ravi Ferreira Galindo) | US12 e US13 (issue #21, PR #22); Fachada, Strategy, modelo e finalização da rodada com testes (PR #23) |
| FellypeMeneses | Apoio e supervisão de parte do desenvolvimento, sem commits em seu nome; revisão e merge do PR #22 |

Histórias com padrão de projeto e o membro responsável:

| Membro | História | Padrão de projeto |
| --- | --- | --- |
| ravigalindo (Ravi Ferreira Galindo) | Acesso das rotas ao modelo (todas as histórias) | Facade |
| ravigalindo (Ravi Ferreira Galindo) | Finalizar rodada | Strategy |
| lvds1999-spec (Lucas Vinícius) | US16 — Visualizar as próprias cartas | Proxy de proteção |

## Limitações conhecidas

- **Pontuação:** a pontuação usa a soma das cartas. Ainda não há avaliação das
  combinações do pôquer (par, trinca, sequência, flush etc.) nem critério de
  desempate por kicker.
- **Mesa:** não há endpoint para criar mesas. O responsável é o primeiro jogador
  que entra, e as mesas vêm das partidas de exemplo ou são inseridas direto no
  banco.
- **Partidas de exemplo:** os contadores de participantes das partidas de exemplo
  não têm vínculos reais em `participantes`. Assim, essas mesas mostram jogadores
  que não existem. Ao iniciar, o contador é recalculado pelos vínculos reais.
- **Testes:** o embaralhamento usa `SystemRandom` criado dentro da fachada e não
  pode ser substituído nos testes. Por isso, não há teste com resultado de
  distribuição fixo.
- **Autenticação:** não há. O solicitante é identificado apenas pelo
  `idJogador` informado.

## Manutenção desta documentação

Ao implementar uma funcionalidade ou alterar um comportamento da API, atualize
este README na mesma mudança: a tabela [O que foi desenvolvido](#o-que-foi-desenvolvido),
a documentação e os exemplos dos endpoints, as regras de validação e, quando
aplicável, o banco de dados, a execução e os testes. Documente somente o
comportamento que já estiver implementado.
