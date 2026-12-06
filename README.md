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
| Finalizar rodada | Encerramento da rodada e gravação dos resultados | `POST /poker/{idPartida}/finalizar` | PR #23 |
| US27 | Identificação da melhor combinação de cada jogador: uma estratégia por combinação (padrão Strategy) | (dentro de `finalizar`) | — |
| US28 | Comparação das mãos por categoria, valor e kicker, com empate entre vários vencedores | (dentro de `finalizar`) | — |
| Fachada | Acesso das rotas ao modelo por uma interface única (padrão Facade) | — | PR #23 |
| US16 | Consulta das próprias cartas, protegida por um Proxy de proteção | `GET /poker/{idPartida}/cartas?idJogador={id}` | — |
| US23 e US24 | Revelação do flop (3 cartas) e do turn (1 carta), controlada por etapas (padrão State); a finalização passa a combinar as cartas privadas com as da mesa | `POST /poker/{idPartida}/revelar?idJogador={id}`, `GET /poker/{idPartida}/mesa` | — |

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
│   ├── strategies/              # Avaliação das mãos (padrão Strategy, US27 e US28)
│   │   ├── mao.py               #   Carta, Categoria (força 1 a 10) e ResultadoMao
│   │   ├── combinacoes.py       #   Interface EstrategiaCombinacao e as 10 estratégias
│   │   ├── avaliador.py         #   AvaliadorDeMao: contexto, melhor mão de 5 cartas
│   │   ├── comparador.py        #   ComparadorDeMaos: categoria, valor e kicker
│   │   └── apuracao.py          #   ApuracaoRodada e montagem das estratégias
│   ├── proxies/mao_jogador.py   # Acesso às cartas privadas (padrão Proxy de proteção)
│   ├── states/etapas_mao.py     # Etapas da mão e cartas da mesa (padrão State, US23 e US24)
│   └── utils/responses.py       # Formato padrão das respostas JSON
└── tests/
    ├── conftest.py              # Aplicação e banco temporário para cada teste
    ├── test_poker.py            # Cadastro, partidas abertas, entrada e padronização
    ├── test_iniciar.py          # Início de partida e distribuição de cartas
    ├── test_finalizar.py        # Finalização da rodada pela API e pela Fachada
    ├── test_avaliacao_maos.py   # US27 e US28: estratégias, avaliador, comparador e apuração
    ├── test_cartas.py           # US16: proxy, fachada, rota e privacidade das cartas
    ├── test_etapas_mao.py       # US23 e US24: estados e contexto do State, sem banco
    ├── test_revelar_mesa.py     # US23 e US24: fachada, finalização com a mesa e rotas
    └── test_fluxo_completo.py   # Fluxo de ponta a ponta
```

## Arquitetura

As requisições passam por camadas com responsabilidades separadas:

```mermaid
flowchart LR
    C[Cliente HTTP] --> R[routes/poker.py]
    R -->|única dependência| F[PokerFacade]
    F --> M[PokerModel]
    F --> A[ApuracaoRodada]
    A --> AV[AvaliadorDeMao]
    A --> CP[ComparadorDeMaos]
    AV --> E[10 estratégias de combinação]
    F --> P[MaoJogadorProxy]
    P --> M
    F --> S[MesaComunitaria]
    S --> ET[Etapas: PreFlop, Flop, Turn]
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
- **Estratégias** ([app/strategies/](app/strategies/)): reconhecem a
  combinação de cada mão, comparam as mãos e escolhem os vencedores.
- **Proxies** ([app/proxies/mao_jogador.py](app/proxies/mao_jogador.py)):
  controlam o acesso às cartas privadas de cada jogador.
- **Estados** ([app/states/etapas_mao.py](app/states/etapas_mao.py)):
  controlam a etapa da mão (pré-flop, flop, turn) e quantas cartas da mesa
  cada etapa revela.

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
4. **Distribuição:** cada jogador recebe **2 cartas privadas**. Depois, o
   responsável revela as cartas comunitárias por etapa: o **flop** (3 cartas,
   US23) e o **turn** (1 carta, US24). Nenhuma carta se repete na partida,
   nem entre as mãos e a mesa. O river ainda não foi implementado.
5. **Combinação:** cada mão é avaliada pelas combinações do pôquer (royal
   flush, straight flush, quadra, full house, flush, sequência, trinca, dois
   pares, par e carta alta). Veja [Avaliação de mãos (Strategy)](#avaliação-de-mãos-strategy).
   Cada jogador é avaliado com as 2 cartas privadas mais as cartas da mesa
   já reveladas (até 6 cartas). Sem cartas na mesa, só saem **par** e
   **carta alta**.
6. **Vencedor:** vence a combinação mais forte. Em combinações iguais, decidem
   o valor e os kickers (2 a 10 pelo número, J = 11, Q = 12, K = 13 e A = 14).
   Em caso de empate exato, todos os empatados vencem.

Ciclo de vida de uma partida:

```text
aberta ──(iniciar)──> em_andamento ──(finalizar)──> finalizada
```

Etapas da mão, enquanto a partida está `em_andamento` (US23 e US24):

```text
pre_flop ──(revelar: 3 cartas)──> flop ──(revelar: 1 carta)──> turn
```

A finalização pode acontecer em qualquer etapa e usa as cartas da mesa
reveladas até ali.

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
| `POST` | `/poker/{idPartida}/revelar?idJogador={id}` | US23 e US24 |
| `GET` | `/poker/{idPartida}/mesa` | US23 e US24 |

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

### Finalizar rodada (US27 e US28) — `POST /poker/{idPartida}/finalizar`

Avalia a combinação de cada participante, compara as mãos, grava os
resultados e muda o estado para `finalizada`. A apuração está descrita em
[Avaliação de mãos (Strategy)](#avaliação-de-mãos-strategy).

O parâmetro `estrategia` é opcional e o único valor aceito é `poker`, que é o
padrão. Os valores antigos `maior_soma` e `menor_soma` foram removidos junto
com a pontuação por soma e agora retornam `400`. Assim, um cliente antigo não
recebe um vencedor calculado por outra regra sem perceber.

```bash
curl -X POST "http://localhost:5000/poker/1/finalizar"
```

Resposta `200 OK` (Ana: K e Q; Bia: par de 5; Caio: par de 9):

```json
{
  "sucesso": true,
  "mensagem": "Rodada finalizada e resultado calculado com sucesso.",
  "dados": {
    "idPartida": 1,
    "status": "finalizada",
    "estrategia": "poker",
    "pontuacoes": [
      {
        "idJogador": 1, "nome": "Ana", "pontos": 1, "combinacao": "Carta alta",
        "cartas": [ { "valor": "K", "naipe": "copas" }, { "valor": "Q", "naipe": "ouros" } ],
        "desempate": [13, 12]
      },
      {
        "idJogador": 2, "nome": "Bia", "pontos": 2, "combinacao": "Par",
        "cartas": [ { "valor": "5", "naipe": "paus" }, { "valor": "5", "naipe": "espadas" } ],
        "desempate": [5]
      },
      {
        "idJogador": 3, "nome": "Caio", "pontos": 2, "combinacao": "Par",
        "cartas": [ { "valor": "9", "naipe": "copas" }, { "valor": "9", "naipe": "ouros" } ],
        "desempate": [9]
      }
    ],
    "vencedores": [
      {
        "idJogador": 3, "nome": "Caio", "pontos": 2, "combinacao": "Par",
        "cartas": [ { "valor": "9", "naipe": "copas" }, { "valor": "9", "naipe": "ouros" } ],
        "desempate": [9]
      }
    ]
  }
}
```

| Campo de cada jogador | Significado |
| --- | --- |
| `pontos` | Força da combinação, de 1 (carta alta) a 10 (royal flush). Antes era a soma das cartas. Foi mantido por compatibilidade e é o valor gravado em `resultados.pontos`. Sozinho, não decide o vencedor: em forças iguais, o `desempate` decide. |
| `combinacao` | Nome da combinação |
| `cartas` | Cartas que formam a mão (até 5), na ordem de importância |
| `desempate` | Valores comparados em ordem quando as combinações são iguais |

`vencedores` traz todos os empatados, com os mesmos campos. A divisão do pote
não faz parte desta história.

| Situação | HTTP | Mensagem |
| --- | --- | --- |
| `estrategia` diferente de `poker` | 400 | Estratégia de pontuação inválida. |
| Partida inexistente | 404 | Partida não encontrada. |
| Partida que não está em andamento | 409 | Somente partidas em andamento podem ser finalizadas. |
| Carta gravada com valor ou naipe inválido | 409 | A rodada contém uma carta inválida. |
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

A resposta traz só a mão privada. As cartas comunitárias, que são públicas,
ficam em [`GET /poker/{idPartida}/mesa`](#us23-e-us24--get-pokeridpartidamesa).
As cartas do baralho que não foram distribuídas não são gravadas, então não
podem ser expostas.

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
  para conferir o resultado. A finalização já divulga as cartas e as
  combinações de todos.
- O jogo não tem desistência (*fold*), então não existe esse caso.
- Não há autenticação, como nos outros endpoints: o solicitante é identificado
  pelo `idJogador`. O Proxy garante que esse jogador só recebe a própria mão.

### US23 e US24 — `POST /poker/{idPartida}/revelar?idJogador={id}`

> US23: Como sistema, gostaria de revelar as cartas do flop após o
> encerramento da primeira rodada de apostas, para permitir a continuação da mão.
>
> US24: Como sistema, gostaria de revelar a carta do turn após a rodada
> correspondente de apostas, para continuar a partida.

Cada chamada avança uma etapa: a primeira revela o flop (3 cartas) e a segunda
revela o turn (1 carta). Só o responsável pela mesa (que faz o papel de dealer)
pode revelar. As cartas saem do baralho restante: as 52 cartas menos as que
estão nas mãos dos jogadores e na mesa.

```bash
curl -X POST "http://localhost:5000/poker/1/revelar?idJogador=1"
```

Resposta `200 OK` (flop):

```json
{
  "sucesso": true,
  "mensagem": "Cartas da mesa reveladas com sucesso.",
  "dados": {
    "idPartida": 1,
    "etapa": "flop",
    "cartasReveladas": [
      { "valor": "10", "naipe": "espadas" },
      { "valor": "9", "naipe": "espadas" },
      { "valor": "8", "naipe": "espadas" }
    ],
    "cartasComunitarias": [ "...as mesmas 3 cartas..." ]
  }
}
```

| Campo | Significado |
| --- | --- |
| `etapa` | Etapa depois da revelação: `flop` ou `turn` |
| `cartasReveladas` | Cartas viradas nesta chamada |
| `cartasComunitarias` | Todas as cartas da mesa até agora, na ordem em que foram viradas |

As verificações são feitas nesta ordem:

| Situação | HTTP | Mensagem |
| --- | --- | --- |
| `idJogador` ausente, não numérico ou zero | 400 | O parâmetro de consulta 'idJogador' é obrigatório e deve ser um inteiro positivo. |
| Partida inexistente | 404 | Partida não encontrada. |
| Jogador inexistente | 404 | Jogador não encontrado. |
| Solicitante não é o responsável | 403 | Somente o responsável pela partida (dealer) pode revelar as cartas da mesa. |
| Partida aberta ou finalizada | 409 | Somente partidas em andamento podem revelar cartas da mesa. |
| Turn já revelado | 409 | O turn já foi revelado; não há mais cartas comunitárias a revelar. |

### US23 e US24 — `GET /poker/{idPartida}/mesa`

Mostra a etapa atual e as cartas da mesa, que são públicas para todos.

```json
{
  "sucesso": true,
  "mensagem": "Cartas da mesa recuperadas com sucesso.",
  "dados": { "idPartida": 1, "etapa": "pre_flop", "cartasComunitarias": [] }
}
```

| Situação | HTTP | Mensagem |
| --- | --- | --- |
| Partida inexistente | 404 | Partida não encontrada. |
| Partida ainda aberta | 409 | A partida ainda não foi iniciada; as cartas não foram distribuídas. |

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
- O construtor aceita um `model` e uma apuração alternativos:
  `PokerFacade(model=..., apuracao=...)`.

**Por que:** sem a fachada, cada rota precisaria conhecer SQL, transações e a
ordem das validações. Com ela, as rotas dependem de uma única interface, e a
camada HTTP fica desacoplada do SQLite. Mudanças na persistência não afetam as
rotas.

### Avaliação de mãos (Strategy)

Implementa a US27 (identificar a melhor combinação) e a US28 (comparar as
mãos e definir o vencedor). Substitui a pontuação por soma das cartas, que foi
removida.

**Onde:** [app/strategies/](app/strategies/)

**Combinações, da mais forte para a mais fraca, e desempate:**

| Força | Combinação | Regra | Ordem de desempate |
| ---: | --- | --- | --- |
| 10 | Royal flush | A-K-Q-J-10 do mesmo naipe | (sempre empata) |
| 9 | Straight flush | 5 cartas em sequência do mesmo naipe | Carta mais alta da sequência |
| 8 | Quadra | 4 cartas do mesmo valor | Valor da quadra, kicker |
| 7 | Full house | Trinca + par | Valor da trinca, valor do par |
| 6 | Flush | 5 cartas do mesmo naipe | As 5 cartas, da maior para a menor |
| 5 | Sequência | 5 cartas em sequência, naipes variados | Carta mais alta da sequência |
| 4 | Trinca | 3 cartas do mesmo valor | Valor da trinca, 2 kickers |
| 3 | Dois pares | 2 pares diferentes | Par maior, par menor, kicker |
| 2 | Par | 2 cartas do mesmo valor | Valor do par, 3 kickers |
| 1 | Carta alta | Nenhuma das anteriores | As cartas, da maior para a menor |

Regras especiais:

- O Ás vale alto (10-J-Q-K-A) e baixo (A-2-3-4-5). Na sequência A-2-3-4-5, a
  carta mais alta é o 5, então ela perde para 2-3-4-5-6.
- Não existe sequência "dando a volta" (Q-K-A-2-3).
- Com mais de 5 cartas, o avaliador testa todas as combinações de 5 e fica
  com a mais forte. Por exemplo, em 7 cartas, duas trincas viram full house,
  três pares viram dois pares (os 2 maiores e o melhor kicker), e um flush com
  uma sequência separada vira flush. Com 5 cartas ou menos, avalia as cartas
  disponíveis.
- Se a categoria e todos os valores de desempate forem iguais, há empate, e
  todos os empatados são vencedores.

**Participantes do padrão:**

| Papel | Classe | Arquivo |
| --- | --- | --- |
| Estratégia (interface) | `EstrategiaCombinacao` (ABC): `categoria` e `avaliar(cartas)`, que retorna `ResultadoMao` ou `None` | [combinacoes.py](app/strategies/combinacoes.py) |
| Estratégias concretas (10) | `RoyalFlush`, `StraightFlush`, `Quadra`, `FullHouse`, `Flush`, `Sequencia`, `Trinca`, `DoisPares`, `Par`, `CartaAlta` | [combinacoes.py](app/strategies/combinacoes.py) |
| Contexto | `AvaliadorDeMao`: recebe a lista de estratégias, ordena da mais forte para a mais fraca e devolve a primeira que reconhecer a mão (melhor mão de 5 cartas) | [avaliador.py](app/strategies/avaliador.py) |
| Resultado | `ResultadoMao`: `categoria` (enum `Categoria`, com a força), `cartas` e `desempate`; `Carta`: valor, naipe e peso | [mao.py](app/strategies/mao.py) |
| Comparador | `ComparadorDeMaos`: `comparar(a, b)` no contrato de um `Comparator` (negativo, zero ou positivo) e compatível com `functools.cmp_to_key` | [comparador.py](app/strategies/comparador.py) |
| Apuração | `ApuracaoRodada`: avalia cada jogador e devolve as mãos e todos os vencedores. `criar_apuracao_padrao()` é o único lugar que instancia as 10 estratégias | [apuracao.py](app/strategies/apuracao.py) |
| Cliente | `PokerFacade.finalizar_partida`, que recebe a apuração injetada | [poker_facade.py](app/facades/poker_facade.py) |

```mermaid
classDiagram
    class EstrategiaCombinacao {
        <<interface>>
        categoria
        avaliar(cartas) ResultadoMao?
    }
    EstrategiaCombinacao <|.. RoyalFlush
    EstrategiaCombinacao <|.. StraightFlush
    EstrategiaCombinacao <|.. Quadra
    EstrategiaCombinacao <|.. FullHouse
    EstrategiaCombinacao <|.. Flush
    EstrategiaCombinacao <|.. Sequencia
    EstrategiaCombinacao <|.. Trinca
    EstrategiaCombinacao <|.. DoisPares
    EstrategiaCombinacao <|.. Par
    EstrategiaCombinacao <|.. CartaAlta
    AvaliadorDeMao o-- EstrategiaCombinacao : estratégias injetadas
    ApuracaoRodada --> AvaliadorDeMao
    ApuracaoRodada --> ComparadorDeMaos
    PokerFacade --> ApuracaoRodada
```

**Por que:** cada combinação do pôquer é uma regra própria. Em vez de uma
única função com uma cadeia de `if/else`, cada regra vira uma estratégia
isolada, com uma classe de teste só para ela. Uma regra pode ser corrigida ou
substituída sem mexer nas outras, e uma nova combinação só exige uma classe
nova na lista de `criar_apuracao_padrao()`. O contexto (`AvaliadorDeMao`) não
conhece nenhuma combinação. Ele percorre as estratégias da mais forte para a
mais fraca e usa a primeira que responder, sem `if/else` nem `switch` por
categoria. O desempate também não depende de condicionais por categoria: cada
estratégia devolve seus valores já na ordem da regra, e o comparador só
compara a força e depois esses valores, posição a posição.

**Exemplo de apuração** (as mesmas mãos da [resposta de finalizar](#finalizar-rodada-us27-e-us28--post-pokeridpartidafinalizar)):

| Jogador | Cartas | Combinação | Desempate | Resultado |
| --- | --- | --- | --- | --- |
| Ana | K♥ Q♦ | Carta alta | 13, 12 | |
| Bia | 5♣ 5♠ | Par | 5 | |
| Caio | 9♥ 9♦ | Par | 9 | **Vencedor**: par, como Bia, mas o 9 vence o 5 |

Pela soma antiga, Ana venceria (25 pontos contra 10 e 18).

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

### State — etapas da mão e cartas da mesa (US23 e US24)

**Onde:** [app/states/etapas_mao.py](app/states/etapas_mao.py)

**Participantes do padrão:**

| Papel | Classe |
| --- | --- |
| Estado (interface) | `EtapaMao` (ABC): `nome`, `cartas_reveladas_ao_entrar`, `avancar(mesa)` e o método abstrato `proxima_etapa()` |
| Estados concretos | `PreFlop` (nenhuma carta na mesa), `Flop` (entra virando 3 cartas, US23) e `Turn` (entra virando 1 carta, US24; não tem próxima etapa e lança `EtapaEncerradaError`) |
| Contexto | `MesaComunitaria`: guarda a etapa atual, as cartas reveladas e o baralho restante (embaralhado pela função injetada) e delega `avancar()` à etapa atual |
| Cliente | `PokerFacade.revelar_proxima_etapa`, que monta o contexto a partir do banco (`obter_etapa(nome)`), grava as cartas novas e a nova etapa, e converte `EtapaEncerradaError` em `PokerFacadeError` com status `409` |

```mermaid
stateDiagram-v2
    [*] --> PreFlop: iniciar
    PreFlop --> Flop: revelar (3 cartas) — US23
    Flop --> Turn: revelar (1 carta) — US24
    Turn --> Turn: revelar → 409
```

**Por que:** o que "revelar" faz depende da etapa em que a mão está: no
pré-flop vira 3 cartas, no flop vira 1, e no turn não pode virar mais nada. Sem
o State, isso viraria um `if/elif` por etapa dentro da fachada, que cresceria a
cada etapa nova e misturaria a regra de transição com banco e transação. Com o
State, cada etapa é uma classe pequena que só sabe qual é a próxima e quantas
cartas vira. O contexto e a fachada não têm nenhum condicional por etapa. Uma
transição inválida (revelar depois do turn) é recusada pelo próprio estado, e
não por uma checagem espalhada. Para incluir o river (US25), basta criar uma
classe `River` e fazer `Turn.proxima_etapa()` devolvê-la, sem mexer no contexto,
na fachada nem nas rotas. Como os estados não acessam o banco, eles são testados
isoladamente ([tests/test_etapas_mao.py](tests/test_etapas_mao.py)).

A etapa é gravada pelo nome (coluna `partidas.etapa`) e recriada a cada
requisição com `obter_etapa`, porque a API não mantém objetos entre requisições.

Junto com essa história, o embaralhamento passou a ser injetável:
`PokerFacade(embaralhar=...)` recebe a função usada na distribuição das cartas
privadas e na revelação da mesa (padrão: `SystemRandom().shuffle`). Os testes
usam uma função que não embaralha e conferem cartas exatas.

## Banco de dados

As tabelas são criadas automaticamente na primeira conexão
([app/database.py](app/database.py)):

| Tabela | Conteúdo | Restrições principais |
| --- | --- | --- |
| `jogadores` | nome, e-mail, hash da senha | `email` único |
| `partidas` | nome, participantes, capacidade (padrão 6), estado, `responsavel_id`, `etapa` (`pre_flop`, `flop` ou `turn`) | `responsavel_id` → `jogadores` |
| `participantes` | vínculo jogador ↔ partida | chave primária (`partida_id`, `jogador_id`) impede entrada duplicada; exclusão em cascata |
| `cartas` | valor, naipe e posição (1 ou 2) de cada carta privada | `UNIQUE (partida_id, valor, naipe)`: carta não se repete na partida |
| `cartas_mesa` | valor, naipe e posição (1 a 5) de cada carta comunitária revelada | chave primária (`partida_id`, `posicao`); `UNIQUE (partida_id, valor, naipe)` |
| `resultados` | pontos (força da combinação, 1 a 10) e indicador de vencedor por participante | chave primária (`partida_id`, `jogador_id`) |

Bancos criados antes das colunas `responsavel_id` e `etapa` recebem essas
colunas automaticamente.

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

Resultado atual: **236 testes, todos aprovados.** Cada teste usa uma aplicação
nova com banco SQLite temporário ([tests/conftest.py](tests/conftest.py)).

| Arquivo | O que cobre |
| --- | --- |
| [tests/test_poker.py](tests/test_poker.py) | US01 (sucesso, hash da senha, corpo inválido, campos obrigatórios, e-mail inválido, senha curta, e-mail duplicado); US09 (lista vazia, listagem, filtro de mesas cheias e fechadas, carga idempotente dos exemplos); US10 (vínculo e contador, entrada duplicada, `idJogador` inválido, partida inexistente, mesa lotada ou fechada); migração de `responsavel_id`; padronização das respostas (`/poker/status`, 404, 405) |
| [tests/test_iniciar.py](tests/test_iniciar.py) | US12 e US13: duas cartas por jogador sem repetição e sem exposição na resposta; partida inexistente (404); jogador inexistente (404); solicitante não responsável (403); menos de 2 participantes (409); partida já iniciada (409) |
| [tests/test_finalizar.py](tests/test_finalizar.py) | Finalização pela API: combinação, cartas e desempate de cada jogador, gravação dos resultados; 3 jogadores; empate com vários vencedores; regressões em que a soma apontaria outro vencedor; `estrategia` inválida, inclusive `maior_soma` e `menor_soma` (400); carta inválida e rodada sem duas cartas (409); Fachada delegando à apuração injetada |
| [tests/test_avaliacao_maos.py](tests/test_avaliacao_maos.py) | US27 e US28, sem banco: uma classe de teste por estratégia (reconhece, rejeita mãos parecidas, desempate); `AvaliadorDeMao` (ordem das estratégias, estratégias injetadas, melhor mão de 5 entre 7 cartas, Ás alto e baixo, sem volta, duas trincas, três pares, flush com sequência separada, royal antes de straight flush); `ComparadorDeMaos` (categoria, valor, kickers, dois pares, full house, A-2-3-4-5 contra 2-3-4-5-6, empate exato); `ApuracaoRodada` (3 jogadores, empate, regressão da soma) |
| [tests/test_cartas.py](tests/test_cartas.py) | US16: Proxy (libera ao dono; bloqueia outro jogador, jogador fora da partida e participante de outra partida, sem consultar o banco); consulta do modelo filtrada pelo dono; Fachada (cartas corretas, consulta após a finalização, 404 de partida e de jogador, 403, 409 de partida não iniciada e de rodada sem cartas); rota com a Fachada mockada (200 com o JSON esperado, cada erro, `idJogador` inválido, 405); privacidade com 3 jogadores e integração com a distribuição da US13 |
| [tests/test_etapas_mao.py](tests/test_etapas_mao.py) | US23 e US24, sem banco: criação dos estados pelo nome, transições (pré-flop → flop → turn), recusa depois do turn sem alterar a mesa, retomada a partir de uma etapa gravada, baralho embaralhado pela função injetada, cartas sem repetição, limite de 5 cartas e baralho restante |
| [tests/test_revelar_mesa.py](tests/test_revelar_mesa.py) | US23 e US24 pela Fachada: distribuição previsível com embaralhamento injetado, flop e turn gravados com posição e etapa, 409 depois do turn, mesa sem repetir cartas das mãos (6 jogadores, embaralhamento real), 403, 404 de partida e de jogador, 409 de partida aberta e finalizada; finalização com as cartas da mesa (flush contra straight flush); consulta da mesa; rotas `revelar` e `mesa` (200, 400, 403, 404, 405, 409); migração da coluna `etapa` |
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

Medição de 05/12/2026, antes da US16, da US27 e da US28: **95%** no total. Por módulo: fachada 94%, estratégias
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
| 6. Avaliação da mão (Épico 7) | — | US27 e US28 com Strategy (uma estratégia por combinação), comparador, apuração e testes; remoção da pontuação por soma |
| 7. Controle das rodadas (Épico 6) | — | US23 e US24 com State (etapas da mão), cartas da mesa na finalização, embaralhamento injetável e testes |

Contribuições de cada membro (registradas no Git ou informadas pela equipe):

| Membro (GitHub) | Contribuição |
| --- | --- |
| lvds1999-spec (Lucas Vinícius) | Estrutura inicial, US01, US09 e US10 (issues #1 a #10), tabelas e partidas de exemplo, README, testes de início de partida e de ponta a ponta; US16 (consulta das próprias cartas) com o padrão Proxy de proteção e seus testes; US27 e US28 (avaliação e comparação de mãos) com o padrão Strategy e seus testes |
| ravigalindo (Ravi Ferreira Galindo) | US12 e US13 (issue #21, PR #22); Fachada, Strategy, modelo e finalização da rodada com testes (PR #23) |
| FellypeMeneses | Apoio e supervisão de parte do desenvolvimento; revisão e merge do PR #22; US23 e US24 (revelação do flop e do turn) com o padrão State e seus testes |

Histórias com padrão de projeto e o membro responsável:

| Membro | História | Padrão de projeto |
| --- | --- | --- |
| ravigalindo (Ravi Ferreira Galindo) | Acesso das rotas ao modelo (todas as histórias) | Facade |
| ravigalindo (Ravi Ferreira Galindo) | Finalizar rodada (primeira versão, por soma; substituída pela US27 e US28) | Strategy |
| lvds1999-spec (Lucas Vinícius) | US27 e US28 — Avaliação e comparação de mãos | Strategy |
| lvds1999-spec (Lucas Vinícius) | US16 — Visualizar as próprias cartas | Proxy de proteção |
| FellypeMeneses | US23 e US24 — Revelar o flop e o turn | State |

## Limitações conhecidas

- **Cartas da mesa:** o flop e o turn já são revelados (US23 e US24), mas o
  river (US25) ainda não. Por isso, cada jogador é avaliado com no máximo 6
  cartas. O avaliador já aceita 7 cartas, e o river só exige um novo estado.
- **Rodadas de apostas:** ainda não existem. A revelação não espera o fim de
  uma rodada de apostas, como dizem a US23 e a US24: o responsável pela mesa
  revela cada etapa pela rota `revelar`.
- **Mesa:** não há endpoint para criar mesas. O responsável é o primeiro jogador
  que entra, e as mesas vêm das partidas de exemplo ou são inseridas direto no
  banco.
- **Partidas de exemplo:** os contadores de participantes das partidas de exemplo
  não têm vínculos reais em `participantes`. Assim, essas mesas mostram jogadores
  que não existem. Ao iniciar, o contador é recalculado pelos vínculos reais.
- **Autenticação:** não há. O solicitante é identificado apenas pelo
  `idJogador` informado.

## Manutenção desta documentação

Ao implementar uma funcionalidade ou alterar um comportamento da API, atualize
este README na mesma mudança: a tabela [O que foi desenvolvido](#o-que-foi-desenvolvido),
a documentação e os exemplos dos endpoints, as regras de validação e, quando
aplicável, o banco de dados, a execução e os testes. Documente somente o
comportamento que já estiver implementado.
