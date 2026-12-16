# ==========================================
# REGRAS DO MÓDULO DE ANIMAIS - ADOTAPET
# ==========================================
#
# Este arquivo não depende de Flask nem do Supabase: só recebe dados
# e devolve dados limpos (ou os erros encontrados). Por isso ele é
# fácil de testar (veja tests/test_regras.py).
#
# Formato usado em todo o módulo para campos "sim / não / não sei":
#
#       True  = sim
#       False = não
#       None  = não informado


import re
import unicodedata


# ==========================================
# OPÇÕES FIXAS
# ==========================================
# Cada opção é (valor_guardado_no_banco, texto_mostrado_na_tela).
# O front-end pode ler tudo isso em  GET /api/animais/opcoes.

ESPECIES = (
    ("cachorro", "Cachorro"),
    ("gato", "Gato"),
    ("coelho", "Coelho"),
    ("ave", "Ave"),
    ("peixe", "Peixe"),
    ("tartaruga", "Tartaruga"),
    ("reptil", "Réptil"),
    ("roedor", "Roedor"),
    ("outro", "Outro"),
)

# Espécies em que "raça" não se aplica (o campo fica vazio)
ESPECIES_SEM_RACA = ("peixe", "tartaruga", "reptil")

SEXOS = (
    ("macho", "Macho"),
    ("femea", "Fêmea"),
    ("nao_informado", "Não informado"),
)

PORTES = (
    ("pequeno", "Pequeno"),
    ("medio", "Médio"),
    ("grande", "Grande"),
)

TEMPERAMENTOS = (
    ("calmo", "Calmo"),
    ("agitado", "Agitado"),
    ("brincalhao", "Brincalhão"),
    ("carinhoso", "Carinhoso"),
    ("independente", "Independente"),
    ("timido", "Tímido"),
    ("sociavel", "Sociável"),
    ("amigavel", "Amigável"),
)

# Campo da API -> texto mostrado na tela
CONVIVENCIA = (
    ("convive_criancas", "Crianças"),
    ("convive_caes", "Outros cães"),
    ("convive_gatos", "Outros gatos"),
    ("convive_outros_animais", "Outros animais"),
    ("convive_desconhecidos", "Pessoas desconhecidas"),
)

STATUS_DISPONIVEL = "DISPONIVEL"
STATUS_ADOTADO = "ADOTADO"
STATUS = (STATUS_DISPONIVEL, STATUS_ADOTADO)

ESTADOS = (
    "AC", "AL", "AP", "AM", "BA", "CE", "DF", "ES", "GO", "MA", "MT", "MS",
    "MG", "PA", "PB", "PR", "PE", "PI", "RJ", "RN", "RS", "RO", "RR", "SC",
    "SP", "SE", "TO",
)

# Sugestões de raça por espécie (o usuário também pode digitar outra)
RACAS_SUGERIDAS = {
    "cachorro": [
        "SRD (sem raça definida)", "Labrador", "Golden Retriever", "Pitbull",
        "Poodle", "Shih Tzu", "Pinscher", "Rottweiler", "Pastor Alemão",
        "Bulldog Francês", "Bulldog Inglês", "Yorkshire", "Border Collie",
        "Husky Siberiano", "Beagle", "Dachshund (Salsicha)", "Lhasa Apso",
        "Maltês", "Spitz Alemão", "Boxer", "Chihuahua", "Dálmata",
        "Cocker Spaniel", "Pug", "Schnauzer", "Akita", "Doberman",
        "Fila Brasileiro",
    ],
    "gato": [
        "SRD (sem raça definida)", "Siamês", "Persa", "Maine Coon", "Angorá",
        "Bengal", "Ragdoll", "Sphynx", "British Shorthair", "Himalaio",
        "Birmanês", "Abissínio", "Scottish Fold", "Siberiano",
    ],
    "coelho": [
        "SRD (sem raça definida)", "Mini Lop", "Holandês", "Anão",
        "Angorá", "Rex", "Fuzzy Lop", "Cabeça de Leão",
        "Gigante de Flandres", "Nova Zelândia",
    ],
    "ave": [
        "Calopsita", "Periquito-australiano", "Agapornis", "Canário",
        "Diamante-mandarim", "Papagaio", "Cacatua",
    ],
    "roedor": [
        "Hamster sírio", "Hamster anão russo", "Hamster chinês",
        "Porquinho-da-índia", "Chinchila", "Gerbil", "Twister", "Camundongo",
    ],
    "outro": [],
}

# Limites
LIMITE_FOTOS = 5
TAMANHO_MAXIMO_FOTO = 5 * 1024 * 1024        # 5 MB
IDADE_MAXIMA_MESES = 1200                    # 100 anos

# Faixas de idade (em meses) usadas no filtro. (mínimo, máximo)
FAIXAS_IDADE = {
    "filhote": (None, 11),     # menos de 1 ano
    "jovem": (12, 35),         # de 1 a menos de 3 anos
    "adulto": (36, 96),        # de 3 até 8 anos (inclusive)
    "idoso": (96, None),       # 8 anos ou mais
}

POR_PAGINA_PADRAO = 12
POR_PAGINA_MAXIMO = 50


ESPECIES_VALORES = tuple(v for v, _ in ESPECIES)
SEXOS_VALORES = tuple(v for v, _ in SEXOS)
PORTES_VALORES = tuple(v for v, _ in PORTES)
TEMPERAMENTOS_VALORES = tuple(v for v, _ in TEMPERAMENTOS)
CAMPOS_CONVIVENCIA = tuple(c for c, _ in CONVIVENCIA)


def rotulo(opcoes, valor):
    """Devolve o texto de tela de um valor (ex.: 'reptil' -> 'Réptil')."""

    for chave_opcao, texto in opcoes:
        if chave_opcao == valor:
            return texto

    return None


# ==========================================
# FUNÇÕES AUXILIARES
# ==========================================

def sem_acento(texto):

    decomposto = unicodedata.normalize("NFD", texto)

    return "".join(
        c for c in decomposto if unicodedata.category(c) != "Mn"
    )


def chave(valor):
    """'Fêmea ' -> 'femea' | 'Não sei informar' -> 'nao_sei_informar'"""

    texto = sem_acento(str(valor)).strip().lower()

    return re.sub(r"[\s\-]+", "_", texto)


# Caracteres de controle (o banco recusa o caractere nulo)
CONTROLE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def _texto(valor, campo, erros, maximo, rotulo_campo,
           obrigatorio=False, multilinha=False):
    """
    Limpa um texto. Retorna o texto ou None (campo vazio).
    Registra o problema em `erros` quando houver.
    """

    if valor is None:

        if obrigatorio:
            erros[campo] = f"Informe {rotulo_campo}."

        return None

    if not isinstance(valor, str):
        erros[campo] = f"{rotulo_campo.capitalize()} deve ser um texto."
        return None

    valor = CONTROLE.sub("", valor).strip()

    if not multilinha:
        valor = " ".join(valor.split())

    if valor == "":

        if obrigatorio:
            erros[campo] = f"Informe {rotulo_campo}."

        return None

    if len(valor) > maximo:
        erros[campo] = (
            f"{rotulo_campo.capitalize()} pode ter no máximo "
            f"{maximo} caracteres."
        )
        return None

    return valor


SIM = {"sim", "s", "true", "1", "yes"}
NAO = {"nao", "n", "false", "0", "no"}
NAO_SEI = {
    "", "nao_sei", "nao_informado", "nao_sei_informar", "null", "none",
}


def _sim_nao(valor, campo, erros):
    """True / False / None ('não sei'). Registra erro se for inválido."""

    if valor is None:
        return None

    if isinstance(valor, bool):
        return valor

    if isinstance(valor, str):

        opcao = chave(valor)

        if opcao in SIM:
            return True

        if opcao in NAO:
            return False

        if opcao in NAO_SEI:
            return None

    erros[campo] = "Use sim, não ou não sei informar."

    return None


def _opcao(valor, validos, campo, erros, rotulo_campo,
           obrigatorio=False, vazios=("",)):
    """
    Confere um valor contra a lista de opções fixas.
    Retorna o valor normalizado ou None.
    """

    if valor is None or (isinstance(valor, str) and chave(valor) in vazios):

        if obrigatorio:
            erros[campo] = f"Selecione {rotulo_campo}."

        return None

    if not isinstance(valor, str) or chave(valor) not in validos:
        erros[campo] = f"{rotulo_campo.capitalize()} inválido(a)."
        return None

    return chave(valor)


def idade_em_meses(valor, erros, campo="idade"):
    """Aceita 18, '18' ou 18.0. A idade é sempre em MESES."""

    numero = None

    if isinstance(valor, bool):
        numero = None

    elif isinstance(valor, int):
        numero = valor

    elif isinstance(valor, float) and valor.is_integer():
        numero = int(valor)

    elif isinstance(valor, str) and re.fullmatch(r"\s*\d{1,5}\s*", valor):
        numero = int(valor)

    if numero is None:
        erros[campo] = "Informe a idade do animal."
        return None

    if not 1 <= numero <= IDADE_MAXIMA_MESES:
        erros[campo] = (
            "A idade deve ser de pelo menos 1 mês e no máximo "
            f"{IDADE_MAXIMA_MESES // 12} anos."
        )
        return None

    return numero


def idade_texto(meses):
    """18 -> '1 ano e 6 meses' | 5 -> '5 meses' | 24 -> '2 anos'"""

    if not isinstance(meses, int) or meses < 0:
        return None

    anos, resto = divmod(meses, 12)

    partes = []

    if anos:
        partes.append(f"{anos} {'ano' if anos == 1 else 'anos'}")

    if resto or not anos:
        partes.append(f"{resto} {'mês' if resto == 1 else 'meses'}")

    return " e ".join(partes)


# DDD válido + celular (9 dígitos, começa com 9) ou fixo (8, começa de 2 a 5)
TELEFONE = re.compile(
    r"(?:1[1-9]|2[12478]|3[1-578]|4[1-9]|5[1345]|6[1-9]|7[134579]|8[1-9]|9[1-9])"
    r"(?:9[0-9]{8}|[2-5][0-9]{7})"
)


def _telefone(valor, erros, campo="telefone_contato"):
    """'(81) 99999-8888' ou '81999998888' -> '81999998888'."""

    if valor is None or (isinstance(valor, str) and not valor.strip()):
        erros[campo] = "Informe um telefone para contato."
        return None

    if isinstance(valor, str) and re.fullmatch(r"[0-9 ()\-]+", valor):
        numeros = re.sub(r"[^0-9]", "", valor)

        if TELEFONE.fullmatch(numeros):
            return numeros

    erros[campo] = "Informe um telefone válido com DDD."
    return None


# ==========================================
# VALIDAÇÃO DO CADASTRO / ATUALIZAÇÃO
# ==========================================

def validar_animal(dados, parcial=False, especie_atual=None):
    """
    Valida os dados de um animal.

    parcial=False -> cadastro (POST): exige os campos obrigatórios.
    parcial=True  -> atualização (PATCH): valida só o que foi enviado.
                     `especie_atual` é a espécie já salva no banco.

    Retorna (campos_limpos, erros). Se `erros` não estiver vazio,
    nada deve ser gravado.

    Só os campos listados aqui são aceitos. Qualquer outro (id,
    usuario_id, status, criado_em...) é ignorado, então o navegador
    nunca consegue escolher o dono do anúncio.
    """

    if not isinstance(dados, dict):
        return {}, {"geral": "Dados inválidos."}

    erros = {}
    limpo = {}

    def quer(campo):
        return (not parcial) or (campo in dados)

    # ---------- dados principais ----------

    if quer("nome"):
        valor = _texto(
            dados.get("nome"), "nome", erros, 80,
            "o nome do animal", obrigatorio=True
        )
        if valor is not None:
            limpo["nome"] = valor

    if quer("especie"):
        valor = _opcao(
            dados.get("especie"), ESPECIES_VALORES, "especie", erros,
            "a espécie", obrigatorio=True
        )
        if valor is not None:
            limpo["especie"] = valor

    if quer("idade"):
        valor = idade_em_meses(dados.get("idade"), erros)
        if valor is not None:
            limpo["idade"] = valor

    if quer("sexo"):
        valor = _opcao(
            dados.get("sexo"), SEXOS_VALORES + ("nao_sei", "nao_sei_informar"),
            "sexo", erros, "o sexo"
        )
        if valor in (None, "nao_sei", "nao_sei_informar"):
            valor = "nao_informado"
        limpo["sexo"] = valor

    if quer("porte"):
        limpo["porte"] = _opcao(
            dados.get("porte"), PORTES_VALORES, "porte", erros, "o porte",
            vazios=(
                "", "nao_sei", "nao_sei_informar", "nao_informado",
                "nao_se_aplica",
            )
        )

    if quer("cidade"):
        valor = _texto(
            dados.get("cidade"), "cidade", erros, 80,
            "a cidade", obrigatorio=True
        )
        if valor is not None:
            limpo["cidade"] = valor

    if quer("estado"):
        valor = dados.get("estado")

        if isinstance(valor, str) and valor.strip().upper() in ESTADOS:
            limpo["estado"] = valor.strip().upper()
        else:
            erros["estado"] = "Selecione o estado."

    if quer("descricao"):
        valor = _texto(
            dados.get("descricao"), "descricao", erros, 3000,
            "a descrição do animal", obrigatorio=True, multilinha=True
        )
        if valor is not None:
            limpo["descricao"] = valor

    if quer("telefone_contato"):
        valor = _telefone(dados.get("telefone_contato"), erros)
        if valor is not None:
            limpo["telefone_contato"] = valor

    # ---------- raça ----------
    # Vazia para peixe, tartaruga e réptil.

    if quer("raca") or "especie" in limpo:

        especie = limpo.get("especie", especie_atual)

        if especie in ESPECIES_SEM_RACA:
            limpo["raca"] = None

        elif "raca" in dados or not parcial:
            limpo["raca"] = _texto(
                dados.get("raca"), "raca", erros, 80, "a raça"
            )

    # ---------- saúde ----------

    for campo in ("vacinado", "castrado", "possui_alergia"):
        if quer(campo):
            limpo[campo] = _sim_nao(dados.get(campo), campo, erros)

    # Texto livre: necessidade especial, tratamento, medicamento...
    # Vazio = nada informado.
    if quer("necessidades_especiais"):
        limpo["necessidades_especiais"] = _texto(
            dados.get("necessidades_especiais"), "necessidades_especiais",
            erros, 500, "as necessidades especiais", multilinha=True
        )

    # ---------- temperamento ----------

    if quer("temperamento"):

        bruto = dados.get("temperamento")

        if bruto is None:
            bruto = []

        if not isinstance(bruto, list):
            erros["temperamento"] = "Envie o temperamento como uma lista."

        else:
            escolhidos = []

            for item in bruto:

                if (
                    not isinstance(item, str)
                    or chave(item) not in TEMPERAMENTOS_VALORES
                ):
                    erros["temperamento"] = "Temperamento inválido."
                    break

                if chave(item) not in escolhidos:
                    escolhidos.append(chave(item))

            else:
                limpo["temperamento"] = escolhidos

    # ---------- convivência ----------

    for campo in CAMPOS_CONVIVENCIA:
        if quer(campo):
            limpo[campo] = _sim_nao(dados.get(campo), campo, erros)

    return limpo, erros


# ==========================================
# TRADUÇÃO PARA AS COLUNAS DO BANCO
# ==========================================
#
# A API fala "cidade", "estado", "possui_alergia", "temperamento" (lista)...
# O banco (tabelas animal e especificacoes_animal) guarda assim:
#
#   cidade + estado       -> animal.localizacao = "Recife - PE"
#   raca / porte vazios   -> "" (texto vazio; essas colunas não aceitam NULL)
#   possui_alergia        -> especificacoes_animal.alergia
#   necessidades_especiais-> especificacoes_animal.necessidade_especial
#                            (texto; preenchido = tem necessidade especial)
#   temperamento + convivência
#                         -> especificacoes_animal.temperamento, tudo em um
#                            texto separado por vírgula, por exemplo:
#                            "calmo,carinhoso,criancas_sim,gatos_nao"
#
# As tabelas não têm colunas próprias para a convivência (crianças, cães,
# gatos...), então ela viaja junto do temperamento, como "<quem>_sim" ou
# "<quem>_nao". Quem não foi informado simplesmente não aparece no texto.
# Só este arquivo conhece esse formato (codificar_/decodificar_temperamento):
# se um dia o banco ganhar colunas próprias, é aqui que se muda.

SEPARADOR_LOCALIZACAO = " - "


def montar_localizacao(cidade, estado):
    """('Recife', 'PE') -> 'Recife - PE'"""

    return f"{cidade}{SEPARADOR_LOCALIZACAO}{estado}"


def dividir_localizacao(localizacao):
    """
    'Recife - PE' -> ('Recife', 'PE').
    Texto livre antigo, sem sigla ('Recife'), -> ('Recife', None).
    """

    if not isinstance(localizacao, str) or not localizacao.strip():
        return None, None

    cidade, separador, estado = localizacao.rpartition(SEPARADOR_LOCALIZACAO)

    if separador and cidade.strip() and estado.strip().upper() in ESTADOS:
        return cidade.strip(), estado.strip().upper()

    return localizacao.strip(), None


# campo da API -> pedaço do texto guardado em temperamento
TOKENS_CONVIVENCIA = (
    ("convive_criancas", "criancas"),
    ("convive_caes", "caes"),
    ("convive_gatos", "gatos"),
    ("convive_outros_animais", "outros_animais"),
    ("convive_desconhecidos", "desconhecidos"),
)


def token_convivencia(campo, valor):
    """('convive_criancas', True) -> 'criancas_sim'"""

    for nome_campo, token in TOKENS_CONVIVENCIA:
        if nome_campo == campo:
            return f"{token}_{'sim' if valor else 'nao'}"

    return None


def codificar_temperamento(temperamentos, convivencia):
    """
    (['calmo'], {'convive_criancas': True, 'convive_gatos': False})
        -> 'calmo,criancas_sim,gatos_nao'
    Retorna None se não houver nada para guardar.
    """

    itens = list(temperamentos or [])

    for campo, _ in TOKENS_CONVIVENCIA:

        valor = (convivencia or {}).get(campo)

        if valor is not None:
            itens.append(token_convivencia(campo, valor))

    return ",".join(itens) or None


def decodificar_temperamento(texto):
    """
    'calmo,criancas_sim,gatos_nao'
        -> (['calmo'], {'convive_criancas': True, 'convive_gatos': False, ...})

    Ignora o que não reconhece (ex.: um valor antigo digitado à mão).
    """

    temperamentos = []
    convivencia = {campo: None for campo, _ in TOKENS_CONVIVENCIA}

    if not isinstance(texto, str):
        return temperamentos, convivencia

    for parte in re.split(r"[,;/]", texto):

        opcao = chave(parte)

        if opcao in TEMPERAMENTOS_VALORES:

            if opcao not in temperamentos:
                temperamentos.append(opcao)

            continue

        for campo, token in TOKENS_CONVIVENCIA:

            if opcao == f"{token}_sim":
                convivencia[campo] = True

            elif opcao == f"{token}_nao":
                convivencia[campo] = False

    return temperamentos, convivencia


# campo da API -> coluna de especificacoes_animal
COLUNAS_ESPECIFICACOES = {
    "vacinado": "vacinado",
    "castrado": "castrado",
    "possui_alergia": "alergia",
    "necessidades_especiais": "necessidade_especial",
}

# campo da API -> coluna de animal (iguais)
COLUNAS_ANIMAL = (
    "nome", "especie", "idade", "sexo", "descricao", "telefone_contato",
)


def para_banco(limpo, localizacao_atual=None, temperamento_atual=None):
    """
    Converte os campos já validados (saída de validar_animal) nos dois
    dicionários que vão para o banco: (dados_animal, dados_especificacoes).

    Só entram os campos presentes em `limpo`, então serve para cadastro
    e para atualização parcial.

    `localizacao_atual`: localização já salva. Se só a cidade (ou só o
    estado) mudar, a outra parte é mantida.

    `temperamento_atual`: texto já salvo em temperamento. Como temperamento
    e convivência dividem a mesma coluna, mudar um mantém o outro.
    """

    animal = {}
    especificacoes = {}

    for campo in COLUNAS_ANIMAL:
        if campo in limpo:
            animal[campo] = limpo[campo]

    # raça e porte não aceitam NULL no banco: sem valor = texto vazio
    for campo in ("raca", "porte"):
        if campo in limpo:
            animal[campo] = limpo[campo] or ""

    if "cidade" in limpo or "estado" in limpo:

        cidade_atual, estado_atual = dividir_localizacao(localizacao_atual)

        cidade = limpo.get("cidade", cidade_atual)
        estado = limpo.get("estado", estado_atual)

        if cidade and estado:
            animal["localizacao"] = montar_localizacao(cidade, estado)

        elif cidade:
            animal["localizacao"] = cidade

    for campo_api, coluna in COLUNAS_ESPECIFICACOES.items():
        if campo_api in limpo:
            especificacoes[coluna] = limpo[campo_api]

    if "temperamento" in limpo or any(c in limpo for c in CAMPOS_CONVIVENCIA):

        lista_atual, convivencia_atual = decodificar_temperamento(
            temperamento_atual
        )

        lista = limpo.get("temperamento", lista_atual)

        convivencia = {
            campo: limpo.get(campo, convivencia_atual[campo])
            for campo in CAMPOS_CONVIVENCIA
        }

        especificacoes["temperamento"] = codificar_temperamento(
            lista, convivencia
        )

    return animal, especificacoes


# ==========================================
# FILTROS DA LISTAGEM
# ==========================================

def sanitizar_busca(texto, maximo=60):
    """
    Deixa só letras, números, espaço, hífen e apóstrofo.

    Isso impede que o texto digitado vire parte da consulta ao banco
    (vírgulas, parênteses e curingas mudariam o filtro).
    """

    if not isinstance(texto, str):
        return None

    limpo = re.sub(r"[^\w\s'\-]|_", "", texto)
    limpo = " ".join(limpo.split())[:maximo]

    return limpo or None


def _filtro_sim_nao(valor, campo, erros):
    """'sim' -> True | 'nao' -> False | vazio/'todos' -> sem filtro."""

    if valor is None or chave(valor) in ("", "todos", "qualquer"):
        return None

    opcao = chave(valor)

    if opcao in SIM:
        return True

    if opcao in NAO:
        return False

    erros[campo] = "Use sim ou nao."

    return None


def _inteiro(valor, campo, erros, minimo, maximo):

    if valor is None or str(valor).strip() == "":
        return None

    if not re.fullmatch(r"\d{1,6}", str(valor).strip()):
        erros[campo] = "Informe um número inteiro."
        return None

    numero = int(str(valor).strip())

    if not minimo <= numero <= maximo:
        erros[campo] = f"Use um valor entre {minimo} e {maximo}."
        return None

    return numero


def ler_filtros(args):
    """
    Converte os parâmetros da URL (?especie=gato&cidade=Recife...)
    em filtros prontos para usar. Retorna (filtros, erros).

    Parâmetros aceitos:
      q                texto livre (nome, raça ou localização)
      especie          cachorro, gato, coelho...
      raca             parte do nome da raça
      sexo             macho | femea | nao_informado
      porte            pequeno | medio | grande
      cidade           parte do nome da cidade
      estado           sigla (PE, SP...)
      faixa_idade      filhote | jovem | adulto | idoso
      idade_min        idade mínima, em MESES
      idade_max        idade máxima, em MESES
      castrado         sim | nao
      vacinado         sim | nao
      convive_criancas sim | nao
      convive_caes     sim | nao
      convive_gatos    sim | nao
      necessidades_especiais   sim | nao
      temperamento     calmo,carinhoso (precisa ter todos)
      pagina           1, 2, 3...
      por_pagina       1 a 50 (padrão 12)

    Valor vazio ou "todos" significa "sem filtro".
    """

    erros = {}
    filtros = {}

    def pegar(nome):

        valor = args.get(nome)

        if not isinstance(valor, str):
            return None

        valor = valor.strip()

        if valor == "" or chave(valor) in ("todos", "qualquer"):
            return None

        return valor

    # ---------- opções fixas ----------

    for nome, validos, rotulo_campo in (
        ("especie", ESPECIES_VALORES, "espécie"),
        ("sexo", SEXOS_VALORES, "sexo"),
        ("porte", PORTES_VALORES, "porte"),
    ):
        valor = pegar(nome)

        if valor is None:
            continue

        if chave(valor) not in validos:
            erros[nome] = f"Filtro de {rotulo_campo} inválido."
        else:
            filtros[nome] = chave(valor)

    valor = pegar("estado")

    if valor is not None:
        if valor.upper() in ESTADOS:
            filtros["estado"] = valor.upper()
        else:
            erros["estado"] = "Filtro de estado inválido."

    # ---------- textos ----------

    for nome in ("q", "raca", "cidade"):

        valor = sanitizar_busca(pegar(nome))

        if valor:
            filtros[nome] = valor

    # ---------- idade (em meses) ----------

    minimo = _inteiro(
        pegar("idade_min"), "idade_min", erros, 0, IDADE_MAXIMA_MESES
    )
    maximo = _inteiro(
        pegar("idade_max"), "idade_max", erros, 0, IDADE_MAXIMA_MESES
    )

    faixa = pegar("faixa_idade")

    if faixa is not None:

        if chave(faixa) not in FAIXAS_IDADE:
            erros["faixa_idade"] = "Faixa de idade inválida."

        else:
            faixa_min, faixa_max = FAIXAS_IDADE[chave(faixa)]

            # Se também houver idade_min/idade_max, vale a interseção
            if faixa_min is not None:
                minimo = faixa_min if minimo is None else max(minimo, faixa_min)

            if faixa_max is not None:
                maximo = faixa_max if maximo is None else min(maximo, faixa_max)

    if minimo is not None:
        filtros["idade_min"] = minimo

    if maximo is not None:
        filtros["idade_max"] = maximo

    # ---------- sim / não ----------

    for nome, destino in (
        ("castrado", "castrado"),
        ("vacinado", "vacinado"),
        ("convive_criancas", "convive_criancas"),
        ("convive_caes", "convive_caes"),
        ("convive_gatos", "convive_gatos"),
        ("necessidades_especiais", "possui_necessidades_especiais"),
    ):
        valor = _filtro_sim_nao(pegar(nome), nome, erros)

        if valor is not None:
            filtros[destino] = valor

    # ---------- temperamento ----------

    valor = pegar("temperamento")

    if valor is not None:

        itens = [chave(i) for i in valor.split(",") if i.strip()]

        if any(i not in TEMPERAMENTOS_VALORES for i in itens):
            erros["temperamento"] = "Filtro de temperamento inválido."

        elif itens:
            filtros["temperamento"] = list(dict.fromkeys(itens))

    # ---------- paginação ----------

    pagina = _inteiro(pegar("pagina"), "pagina", erros, 1, 100000)
    por_pagina = _inteiro(
        pegar("por_pagina"), "por_pagina", erros, 1, POR_PAGINA_MAXIMO
    )

    filtros["pagina"] = pagina or 1
    filtros["por_pagina"] = por_pagina or POR_PAGINA_PADRAO

    return filtros, erros


# ==========================================
# FOTOS
# ==========================================

def detectar_imagem(conteudo):
    """
    Descobre o tipo REAL da imagem olhando os primeiros bytes
    (o tipo informado pelo navegador pode ser falso).

    Retorna (tipo_mime, extensao) ou (None, None).
    """

    if conteudo[:3] == b"\xff\xd8\xff":
        return "image/jpeg", "jpg"

    if conteudo[:8] == b"\x89PNG\r\n\x1a\n":
        return "image/png", "png"

    if conteudo[:4] == b"RIFF" and conteudo[8:12] == b"WEBP":
        return "image/webp", "webp"

    return None, None
