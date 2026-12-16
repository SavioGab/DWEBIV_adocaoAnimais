# ==========================================
# REGRAS DE VALIDAÇÃO - ADOTAPET
# ==========================================
#
# Todas as funções aceitam qualquer tipo de valor: se o dado não for
# um texto (por exemplo, um número vindo de um JSON malformado), a
# validação simplesmente retorna False em vez de gerar erro 500.


import re


# ==========================================
# VALIDAÇÃO DO NOME
# ==========================================

# Aceita letras (com acento), podendo ter hífen ou apóstrofo
# no meio. Exemplos: "Ana-Maria", "D'Ávila".
PARTE_NOME = re.compile(r"[^\W\d_]+(?:[-'][^\W\d_]+)*")


def nome_valido(nome):

    if not isinstance(nome, str):
        return False

    nomes = nome.strip().split()

    if len(nomes) < 2:
        return False

    if len(nomes[0]) < 3:
        return False

    if len(nomes[-1]) < 3:
        return False

    for nome_atual in nomes:

        if not PARTE_NOME.fullmatch(nome_atual):
            return False

    return True


# ==========================================
# VALIDAÇÃO DO E-MAIL
# ==========================================
#
# Segue as regras práticas do formato usado na internet (RFC 5321/5322,
# na versão sem acentos):
#
#   * no máximo 254 caracteres, parte local com até 64;
#   * um único "@";
#   * parte local: letras, números e  ! # $ % & ' * + / = ? ^ _ ` { | } ~ -
#     com pontos apenas ENTRE os caracteres (sem começar, terminar
#     ou repetir ponto: ".a@x.com", "a.@x.com" e "a..b@x.com" são inválidos);
#   * domínio: partes separadas por ponto, cada uma com 1 a 63 letras,
#     números ou hífens, sem começar/terminar com hífen;
#   * pelo menos um ponto no domínio e extensão (.com, .br...) só com
#     letras (mínimo 2) — endereços como "a@localhost" ou "a@x.123"
#     são recusados.

EMAIL_LOCAL = re.compile(
    r"[A-Za-z0-9!#$%&'*+/=?^_`{|}~-]+"
    r"(?:\.[A-Za-z0-9!#$%&'*+/=?^_`{|}~-]+)*"
)

EMAIL_PARTE_DOMINIO = re.compile(
    r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?"
)

EMAIL_EXTENSAO = re.compile(
    r"(?:[A-Za-z]{2,63}|xn--[A-Za-z0-9-]{1,59})"
)


def normalizar_email(email):
    """Tira espaços e deixa em minúsculas (e-mails não diferenciam)."""

    if not isinstance(email, str):
        return ""

    return email.strip().lower()


def email_valido(email):

    if not isinstance(email, str):
        return False

    email = email.strip()

    if email == "" or len(email) > 254:
        return False

    if email.count("@") != 1:
        return False

    local, dominio = email.split("@")

    if local == "" or len(local) > 64:
        return False

    if EMAIL_LOCAL.fullmatch(local) is None:
        return False

    if len(dominio) > 253:
        return False

    partes = dominio.split(".")

    if len(partes) < 2:
        return False

    for parte in partes:

        if EMAIL_PARTE_DOMINIO.fullmatch(parte) is None:
            return False

    return EMAIL_EXTENSAO.fullmatch(partes[-1]) is not None


# ==========================================
# VALIDAÇÃO DO TELEFONE
# ==========================================

def telefone_valido(telefone):
    """Celular com DDD: 11 dígitos (aceita a máscara, nada de letras)."""
    if not isinstance(telefone, str) or not re.fullmatch(r"[0-9 ()-]+", telefone):
        return False
    return re.fullmatch(
        r"(?:1[1-9]|2[12478]|3[1-578]|4[1-9]|5[1345]|6[1-9]|7[134579]|8[1-9]|9[1-9])9[0-9]{8}",
        re.sub(r"[^0-9]", "", telefone)) is not None


# ==========================================
# VALIDAÇÃO DA SENHA
# ==========================================

SENHA_MINIMA = 6   # mínimo exigido pelo site e pelo Supabase
SENHA_MAXIMA = 72  # limite do algoritmo de senha do Supabase (bcrypt)


def mensagem_senha(senha):
    """
    Explica por que a senha foi recusada.
    Retorna None quando a senha é válida.
    """

    if not isinstance(senha, str) or senha.strip() == "":
        return "Digite uma senha."

    if len(senha) < SENHA_MINIMA:
        return f"A senha deve ter pelo menos {SENHA_MINIMA} caracteres."

    if len(senha.encode("utf-8")) > SENHA_MAXIMA:
        return f"A senha deve ter no máximo {SENHA_MAXIMA} caracteres."

    return None


def senha_valida(senha):

    return mensagem_senha(senha) is None


# ==========================================
# CONFIRMAÇÃO DA SENHA
# ==========================================

def senhas_iguais(senha, confirmar_senha):

    if senha != confirmar_senha:
        return False

    return True


# ==========================================
# MENSAGENS ESPECÍFICAS
# ==========================================

def mensagem_nome(nome):
    if not isinstance(nome, str) or not nome.strip():
        return "Digite seu nome completo."
    partes = nome.split()
    if len(nome.strip()) > 100:
        return "O nome deve ter no máximo 100 caracteres."
    if len(partes) < 2:
        return "Informe nome e sobrenome."
    if not all(PARTE_NOME.fullmatch(p) for p in partes):
        return "Use apenas letras, espaços, hífen ou apóstrofo no nome."
    if not nome_valido(nome):
        return "O primeiro e o último nome precisam ter pelo menos 3 letras."
    return None


def mensagem_email(email):
    if not email:
        return "Digite seu e-mail."
    if len(email) < 6:
        return "O e-mail deve ter pelo menos 6 caracteres."
    if len(email) > 254:
        return "O e-mail deve ter no máximo 254 caracteres."
    if not email_valido(email):
        return "E-mail inválido. Use o formato nome@exemplo.com."
    return None


# código do Supabase Auth -> (mensagem, status HTTP)
ERROS_AUTH = {
    "over_email_send_rate_limit": ("O limite de envio de e-mails do serviço foi atingido; nada foi enviado. Tente novamente mais tarde.", 429),
    "over_request_rate_limit": ("Muitas requisições em pouco tempo. Aguarde alguns minutos.", 429),
    "email_address_not_authorized": ("O serviço de e-mail do sistema não está autorizado a enviar para este endereço. Avise o administrador.", 503),
    "email_address_invalid": ("Este endereço de e-mail não é aceito.", 400),
    "user_already_exists": ("Este e-mail já está cadastrado.", 409),
    "email_exists": ("Este e-mail já está cadastrado.", 409),
    "weak_password": ("Senha fraca. Misture letras, números e símbolos.", 400),
    "signup_disabled": ("O cadastro de novas contas está desativado.", 403),
    "email_not_confirmed": ("Confirme seu e-mail antes de entrar. Se o link não chegou, repita o cadastro com o mesmo e-mail para reenviar.", 401),
    "invalid_credentials": ("E-mail ou senha incorretos.", 401),
    "user_banned": ("Esta conta está bloqueada.", 403),
    "captcha_failed": ("A proteção de captcha do Supabase está ativa e deve ser desativada no painel.", 503),
}


def erro_auth(excecao, padrao):
    """(mensagem, status, segundos de espera) para um erro do Supabase Auth."""
    codigo = getattr(excecao, "code", None)
    texto = str(excecao).lower()
    espera = re.search(r"after (\d+) seconds?", texto)

    if espera:
        segundos = int(espera.group(1))
        return f"Aguarde {segundos} segundos antes de pedir outro e-mail.", 429, segundos

    if codigo in ERROS_AUTH:
        return (*ERROS_AUTH[codigo], None)
    if "error sending" in texto:
        return "O serviço de e-mail falhou ao enviar a mensagem. Avise o administrador.", 502, None
    if getattr(excecao, "status", None) == 429:
        return (*ERROS_AUTH["over_request_rate_limit"], None)
    if type(excecao).__name__ in ("AuthRetryableError", "ConnectError", "ConnectTimeout", "ReadTimeout"):
        return "Não foi possível conectar ao serviço de autenticação. Tente novamente.", 503, None

    return padrao, 500, None
