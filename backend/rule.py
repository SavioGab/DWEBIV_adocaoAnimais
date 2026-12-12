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

    if not isinstance(telefone, str):
        return False

    numeros = ""

    for caractere in telefone:

        if caractere.isdigit():
            numeros += caractere

    if len(numeros) != 11:
        return False

    return True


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
