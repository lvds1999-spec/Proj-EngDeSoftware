import re
from flask import Blueprint, request
from app.facades.poker_facade import PokerFacadeError, obter_fachada_poker
from app.utils.responses import success_response, error_response

poker_bp = Blueprint("poker", __name__, url_prefix="/poker")

EMAIL_REGEX = re.compile(r"^[\w\.-]+@[\w\.-]+\.\w+$")

@poker_bp.route("/status", methods=["GET"])
def status():
    """
    Endpoint de status/healthcheck da API do Poker.
    """
    return success_response(
        dados={"status": "online", "versao": "1.0.0"},
        mensagem="API do Poker operando normalmente."
    )

@poker_bp.route("/cadastro", methods=["POST"])
def cadastro():
    """
    US01 - Cadastro de jogadores (#2 e #3)
    Valida os dados de entrada, impede e-mails duplicados, protege a senha com hash seguro
    e cadastra o jogador, retornando o identificador (id) criado.
    """
    dados = request.get_json(silent=True)
    if not isinstance(dados, dict):
        return error_response("Corpo da requisição deve ser um JSON válido.", status_code=400)

    nome = dados.get("nome")
    email = dados.get("email")
    senha = dados.get("senha")

    # 1. Validação de campos obrigatórios
    if not nome or not isinstance(nome, str) or not nome.strip():
        return error_response("O campo 'nome' é obrigatório e não pode ser vazio.", status_code=400)

    if not email or not isinstance(email, str) or not email.strip():
        return error_response("O campo 'email' é obrigatório e não pode ser vazio.", status_code=400)

    if not senha or not isinstance(senha, str) or not senha.strip():
        return error_response("O campo 'senha' é obrigatório e não pode ser vazio.", status_code=400)

    nome = nome.strip()
    email = email.strip()

    # 2. Validação de formato de e-mail
    if not EMAIL_REGEX.match(email):
        return error_response("O e-mail informado possui formato inválido.", status_code=400)

    # 3. Validação do tamanho mínimo da senha
    if len(senha) < 6:
        return error_response("A senha deve conter no mínimo 6 caracteres.", status_code=400)

    try:
        novo_id = obter_fachada_poker().cadastrar_jogador(nome, email, senha)
    except PokerFacadeError as erro:
        return error_response(erro.mensagem, status_code=erro.status_code)

    return success_response(
        dados={"id": novo_id},
        id=novo_id,
        mensagem="Jogador cadastrado com sucesso.",
        status_code=201
    )

@poker_bp.route("/partidasAbertas", methods=["GET"])
def partidas_abertas():
    """
    US09 - Consulta de partidas disponíveis (#4)
    Retorna a lista de partidas/mesas de pôquer abertas para entrada,
    mostrando id, participantes e capacidade das mesas disponíveis.
    """
    resultado = obter_fachada_poker().listar_partidas_abertas()

    return success_response(
        dados=resultado,
        partidas=resultado,
        mensagem="Partidas abertas recuperadas com sucesso.",
        status_code=200
    )

@poker_bp.route("/<int:id_partida>/entrar", methods=["POST"])
def entrar_partida(id_partida):
    """
    Adiciona um jogador a uma partida aberta que ainda tenha vagas.
    """
    id_jogador_param = request.args.get("idJogador")
    if not id_jogador_param or not re.fullmatch(r"[0-9]+", id_jogador_param):
        return error_response(
            "O parâmetro de consulta 'idJogador' é obrigatório e deve ser um inteiro positivo.",
            status_code=400
        )

    id_jogador = int(id_jogador_param)
    if id_jogador <= 0:
        return error_response(
            "O parâmetro de consulta 'idJogador' deve ser um inteiro positivo.",
            status_code=400
        )

    try:
        dados = obter_fachada_poker().entrar_partida(id_partida, id_jogador)
    except PokerFacadeError as erro:
        return error_response(erro.mensagem, status_code=erro.status_code)

    return success_response(
        dados=dados,
        mensagem="Jogador entrou na partida com sucesso.",
        status_code=201
    )


@poker_bp.route("/<int:id_partida>/iniciar", methods=["POST"])
def iniciar_partida(id_partida):
    """
    Inicia uma mesa autorizada e distribui duas cartas privadas para cada jogador.
    """
    id_jogador_param = request.args.get("idJogador")
    if not id_jogador_param or not re.fullmatch(r"[0-9]+", id_jogador_param):
        return error_response(
            "O parâmetro de consulta 'idJogador' é obrigatório e deve ser um inteiro positivo.",
            status_code=400
        )

    id_jogador = int(id_jogador_param)
    if id_jogador <= 0:
        return error_response(
            "O parâmetro de consulta 'idJogador' deve ser um inteiro positivo.",
            status_code=400
        )

    try:
        dados = obter_fachada_poker().iniciar_partida(id_partida, id_jogador)
    except PokerFacadeError as erro:
        return error_response(erro.mensagem, status_code=erro.status_code)

    return success_response(
        dados=dados,
        mensagem="Partida iniciada e cartas distribuídas com sucesso.",
        status_code=200
    )


@poker_bp.route("/<int:id_partida>/finalizar", methods=["POST"])
def finalizar_partida(id_partida):
    """
    US27 e US28 - Avalia a combinação de cada jogador e retorna todos os vencedores.
    """
    estrategia = request.args.get("estrategia")
    try:
        dados = obter_fachada_poker().finalizar_partida(id_partida, estrategia)
    except PokerFacadeError as erro:
        return error_response(erro.mensagem, status_code=erro.status_code)

    return success_response(
        dados=dados,
        mensagem="Rodada finalizada e resultado calculado com sucesso.",
        status_code=200
    )


@poker_bp.route("/<int:id_partida>/revelar", methods=["POST"])
def revelar_cartas_mesa(id_partida):
    """
    US23 e US24 - Revela o flop e depois o turn, uma etapa por chamada.
    """
    id_jogador_param = request.args.get("idJogador")
    if not id_jogador_param or not re.fullmatch(r"[0-9]+", id_jogador_param) \
            or int(id_jogador_param) <= 0:
        return error_response(
            "O parâmetro de consulta 'idJogador' é obrigatório e deve ser um inteiro positivo.",
            status_code=400
        )

    try:
        dados = obter_fachada_poker().revelar_proxima_etapa(
            id_partida, int(id_jogador_param)
        )
    except PokerFacadeError as erro:
        return error_response(erro.mensagem, status_code=erro.status_code)

    return success_response(
        dados=dados,
        mensagem="Cartas da mesa reveladas com sucesso.",
        status_code=200
    )


@poker_bp.route("/<int:id_partida>/mesa", methods=["GET"])
def consultar_mesa(id_partida):
    """
    US23 e US24 - Etapa atual da mão e cartas comunitárias reveladas.
    """
    try:
        dados = obter_fachada_poker().consultar_mesa(id_partida)
    except PokerFacadeError as erro:
        return error_response(erro.mensagem, status_code=erro.status_code)

    return success_response(
        dados=dados,
        mensagem="Cartas da mesa recuperadas com sucesso.",
        status_code=200
    )


@poker_bp.route("/<int:id_partida>/cartas", methods=["GET"])
def consultar_cartas(id_partida):
    """
    US16 - Visualizar as próprias cartas.
    Devolve somente as cartas privadas do jogador informado em 'idJogador'.
    """
    id_jogador_param = request.args.get("idJogador")
    if not id_jogador_param or not re.fullmatch(r"[0-9]+", id_jogador_param):
        return error_response(
            "O parâmetro de consulta 'idJogador' é obrigatório e deve ser um inteiro positivo.",
            status_code=400
        )

    id_jogador = int(id_jogador_param)
    if id_jogador <= 0:
        return error_response(
            "O parâmetro de consulta 'idJogador' deve ser um inteiro positivo.",
            status_code=400
        )

    try:
        dados = obter_fachada_poker().consultar_cartas(id_partida, id_jogador)
    except PokerFacadeError as erro:
        return error_response(erro.mensagem, status_code=erro.status_code)

    return success_response(
        dados=dados,
        mensagem="Cartas do jogador recuperadas com sucesso.",
        status_code=200
    )
