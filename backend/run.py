from datetime import timedelta
from functools import wraps

from flask import (
    Flask, render_template, request, jsonify, session, redirect, url_for
)
from werkzeug.exceptions import HTTPException

import rule
import os
import secrets
import time

import httpx

from supabase import create_client, Client

# O nome da classe de opções mudou entre versões do supabase-py
try:
    from supabase import ClientOptions
except ImportError:
    try:
        from supabase.client import ClientOptions
    except ImportError:
        from supabase import SyncClientOptions as ClientOptions

from dotenv import load_dotenv

from animais import criar_blueprint_animais
import rule_animal
from solicitacoes import criar_blueprint_solicitacoes


# ==========================================
# CARREGAR .ENV
# ==========================================

caminho_env = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    ".env"
)

load_dotenv(caminho_env)


def variavel_obrigatoria(nome):

    valor = os.getenv(nome)

    if not valor:
        raise RuntimeError(
            f"A variável {nome} não foi encontrada. "
            f"Crie o arquivo .env na raiz do projeto "
            f"(use o .env.example como modelo)."
        )

    return valor


# ==========================================
# CONFIGURAÇÃO DO FLASK
# ==========================================

app = Flask(
    __name__,
    template_folder="../templates",
    static_folder="../static"
)


# Chave usada para assinar o cookie de sessão (login).
# Se não existir no .env, uma chave temporária é criada
# (o login é perdido sempre que o servidor reiniciar).
app.secret_key = os.getenv("SECRET_KEY")

if not app.secret_key:
    print(
        "AVISO: SECRET_KEY não definida no .env. "
        "Usando chave temporária."
    )
    app.secret_key = secrets.token_hex(32)

app.config["SESSION_COOKIE_HTTPONLY"] = True    # JavaScript não lê o cookie
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"   # não é enviado em POST de outros sites

# O login dura 7 dias (depois disso a pessoa entra de novo)
app.config["PERMANENT_SESSION_LIFETIME"] = timedelta(days=7)

# Tamanho máximo de uma requisição: fotos + folga para os dados do formulário
app.config["MAX_CONTENT_LENGTH"] = (
    rule_animal.LIMITE_FOTOS * rule_animal.TAMANHO_MAXIMO_FOTO
    + 1024 * 1024
)


# ==========================================
# CONEXÃO COM SUPABASE
# ==========================================

SUPABASE_URL = variavel_obrigatoria("SUPABASE_URL")
SUPABASE_PUBLISHABLE_KEY = variavel_obrigatoria("SUPABASE_PUBLISHABLE_KEY")
SUPABASE_SERVICE_ROLE_KEY = variavel_obrigatoria("SUPABASE_SERVICE_ROLE_KEY")

# Endereço do site (usado nos links enviados por e-mail)
BASE_URL = os.getenv("BASE_URL", "http://127.0.0.1:5000").rstrip("/")

# Com o site em HTTPS, o cookie de login só trafega criptografado.
# (Em http://127.0.0.1 precisa ficar desligado, senão o login não funciona.)
app.config["SESSION_COOKIE_SECURE"] = BASE_URL.startswith("https://")


# ==========================================
# CAPTCHA (CLOUDFLARE TURNSTILE)
# ==========================================

# Chave PÚBLICA: vai para o navegador (aparece no HTML).
TURNSTILE_SITE_KEY = variavel_obrigatoria("TURNSTILE_SITE_KEY")

# Chave SECRETA: fica só no servidor, nunca vai para o HTML.
TURNSTILE_SECRET_KEY = variavel_obrigatoria("TURNSTILE_SECRET_KEY")

TURNSTILE_URL = (
    "https://challenges.cloudflare.com/turnstile/v0/siteverify"
)


def novo_cliente():
    """
    Cria um cliente Supabase NOVO a cada uso.

    O cliente guarda a sessão do último usuário que fez
    login. Se ele fosse compartilhado, um usuário poderia
    herdar a sessão de outro. O fluxo "implicit" faz os
    links de e-mail chegarem com #access_token (e não com
    ?code=), pois o código PKCE ficaria preso ao Python.
    """

    return create_client(
        SUPABASE_URL,
        SUPABASE_PUBLISHABLE_KEY,
        options=ClientOptions(
            flow_type="implicit",
            persist_session=False,
            auto_refresh_token=False
        )
    )


# Cliente administrativo (somente no servidor!)
# Este cliente é usado por várias threads ao mesmo tempo (requisições e
# listagem de fotos). Em HTTP/2 a conexão única falhava de forma
# intermitente; em HTTP/1.1 cada consulta usa a sua conexão do pool.
supabase_admin: Client = create_client(
    SUPABASE_URL,
    SUPABASE_SERVICE_ROLE_KEY,
    options=ClientOptions(
        httpx_client=httpx.Client(http2=False, follow_redirects=True, timeout=30.0),
        persist_session=False,
        auto_refresh_token=False
    )
)


# ==========================================
# SESSÃO DO USUÁRIO
# ==========================================
#
# Depois do login, o cookie de sessão guarda SOMENTE dois números:
#   auth_id     -> id do usuário no Supabase Auth
#   usuario_id  -> usuarios.id_usuario (id da linha na tabela "usuarios")
#
# O cookie é assinado com SECRET_KEY (não dá para alterá-lo), mas não
# é criptografado — por isso nele não vai nome, e-mail nem telefone.
# O perfil é sempre lido do banco (veja /api/me).

def usuario_id_logado():
    """Id do usuário logado (int) ou None."""

    usuario_id = session.get("usuario_id")

    if isinstance(usuario_id, int) and not isinstance(usuario_id, bool):
        return usuario_id

    return None


def login_required(funcao):
    """Só deixa passar quem está logado; senão responde 401."""

    @wraps(funcao)
    def protegida(*args, **kwargs):

        if usuario_id_logado() is None:

            return jsonify({
                "logado": False,
                "mensagem": "Faça login para continuar."
            }), 401

        return funcao(*args, **kwargs)

    return protegida


def perfil_publico(usuario):
    """Só os campos que o próprio usuário pode ver no navegador."""

    return {
        "id": usuario.get("id_usuario"),
        "nome": usuario.get("nome"),
        "email": usuario.get("email"),
        "telefone": usuario.get("telefone"),
    }


@app.context_processor
def injetar_chave_captcha():
    """Deixa {{ turnstile_site_key }} disponível em todos os templates."""

    return {"turnstile_site_key": TURNSTILE_SITE_KEY}


def verificar_captcha(dados):
    """
    Confirma o captcha com a Cloudflare.

    Retorna None quando o captcha é válido. Caso contrário,
    retorna a resposta de erro (já pronta) para a rota devolver.

    O token só vale UMA vez e só é aceito se a Cloudflare
    confirmar. Se a Cloudflare não puder ser consultada, o acesso
    é negado (nunca "libera por padrão").
    """

    token = dados.get("captcha")

    if not token or not isinstance(token, str):

        return jsonify({
            "mensagem":
                "Confirme que você não é um robô."
        }), 400


    try:

        resposta = httpx.post(
            TURNSTILE_URL,
            data={
                "secret": TURNSTILE_SECRET_KEY,
                "response": token,
                "remoteip": request.remote_addr
            },
            timeout=5.0
        )

        resultado = resposta.json()

    except Exception as erro:

        print("Erro ao verificar captcha:", erro)

        return jsonify({
            "mensagem":
                "Não foi possível verificar o captcha. Tente novamente."
        }), 503


    if resultado.get("success") is not True:

        print(
            "Captcha recusado:",
            resultado.get("error-codes")
        )

        codigos = resultado.get("error-codes") or []

        if "invalid-input-secret" in codigos or "missing-input-secret" in codigos:
            return jsonify({
                "mensagem": "A chave secreta do captcha (TURNSTILE_SECRET_KEY) está errada "
                            "no servidor. Avise o administrador."
            }), 503

        if "timeout-or-duplicate" in codigos:
            return jsonify({
                "mensagem": "A verificação expirou ou já foi usada. Aguarde a nova "
                            "verificação terminar e tente de novo."
            }), 400

        return jsonify({
            "mensagem": "Verificação do captcha recusada"
                        + (f" ({', '.join(codigos)})" if codigos else "")
                        + ". Tente novamente."
        }), 400


    return None


# ==========================================
# PÁGINAS
# ==========================================

@app.route('/')
def home():
    return render_template("index.html")


@app.route('/cadastro')
def pagina_cadastro():
    return render_template("cadastro.html")


@app.route('/login')
def pagina_login():
    return render_template("login.html")


@app.route('/animais')
def pagina_animais():
    return render_template("animais.html")


@app.route('/doar-animal')
def doar_animal():

    # Só quem está logado cadastra animais: os demais vão para o login
    # e voltam para cá depois de entrar.
    if usuario_id_logado() is None:
        return redirect(url_for("pagina_login", proximo="/doar-animal"))

    return render_template("doar-animais.html")


@app.route('/doar_animal')
def doar_animal_sublinhado():
    return redirect(url_for("doar_animal"))


@app.route('/detalhe')
def pagina_detalhe():
    return render_template("detalhes-animal.html")


@app.route('/auth/confirm')
def confirmar_email():
    return render_template("confirmacao.html")


@app.route('/recuperar-senha')
def pagina_recuperar_senha():
    return render_template("recuperar-senha.html")


@app.route('/redefinir-senha')
def pagina_redefinir_senha():
    return render_template("redefinir-senha.html")


# ==========================================
# CONFIGURAÇÃO PÚBLICA DO SUPABASE
# ==========================================

@app.route('/api/supabase-config')
def supabase_config():

    return jsonify({
        "url": SUPABASE_URL,
        "key": SUPABASE_PUBLISHABLE_KEY
    })


# ==========================================
# DESFAZER CONTA (ROLLBACK DO CADASTRO)
# ==========================================

def desfazer_conta(auth_id):

    try:
        supabase_admin.auth.admin.delete_user(str(auth_id))

    except Exception as erro:
        print("Erro ao desfazer conta:", erro)


# ==========================================
# CADASTRO
# ==========================================

# ==========================================
# E-MAILS E PERFIS
# ==========================================

INTERVALO_EMAIL = 60        # o Supabase exige 60s entre e-mails ao mesmo usuário
ultimo_envio = {}


def segundos_restantes(email):
    passado = time.monotonic() - ultimo_envio.get(email, -INTERVALO_EMAIL)
    return max(0, int(INTERVALO_EMAIL - passado))


def resposta_erro_auth(erro, padrao):
    mensagem, status, aguarde = rule.erro_auth(erro, padrao)
    return jsonify({"mensagem": mensagem, "aguarde": aguarde}), status


def perfil_por(coluna, valor):
    linhas = (
        supabase_admin.table("usuarios")
        .select("id_usuario, auth_id, nome, email, telefone")
        .eq(coluna, valor).limit(1).execute().data
    )
    return linhas[0] if linhas else None


def conta_existe(auth_id):
    if not auth_id:
        return False
    try:
        supabase_admin.auth.admin.get_user_by_id(str(auth_id))
        return True
    except Exception as erro:
        if (getattr(erro, "status", None) == 404
                or getattr(erro, "code", None) == "user_not_found"):
            return False
        raise


def recuperar_perfil(usuario_auth, email):
    """Conta válida sem perfil: religa o perfil órfão ou recria pelos dados do cadastro."""
    antigo = perfil_por("email", email)

    if antigo:
        if (not getattr(usuario_auth, "email_confirmed_at", None)
                or conta_existe(antigo["auth_id"])):
            return None
        supabase_admin.table("usuarios").update(
            {"auth_id": str(usuario_auth.id)}
        ).eq("id_usuario", antigo["id_usuario"]).execute()
        return {**antigo, "auth_id": str(usuario_auth.id)}

    dados = usuario_auth.user_metadata or {}
    if not dados.get("nome"):
        return None

    criado = supabase_admin.table("usuarios").insert({
        "auth_id": str(usuario_auth.id),
        "nome": dados["nome"],
        "email": email,
        "telefone": dados.get("telefone"),
    }).execute().data
    return criado[0] if criado else None


@app.route('/api/cadastro', methods=['POST'])
def cadastro():

    dados = request.get_json(silent=True)

    if not isinstance(dados, dict) or not dados:
        return jsonify({
            "mensagem": "Nenhum dado foi enviado."
        }), 400

    nome = dados.get("nome")
    email = rule.normalizar_email(dados.get("email"))
    telefone = dados.get("telefone")
    senha = dados.get("senha")
    confirmar_senha = dados.get("confirmarSenha")


    # ==========================================
    # VALIDAÇÕES
    # ==========================================

    erro_campo = rule.mensagem_nome(nome) or rule.mensagem_email(email)

    if erro_campo:
        return jsonify({"mensagem": erro_campo}), 400

    if not telefone or not rule.telefone_valido(telefone):
        return jsonify({
            "mensagem": "Telefone inválido: informe DDD e celular (11 dígitos)."
        }), 400

    telefone = "".join(c for c in telefone if c.isdigit())
    nome = " ".join(nome.split())


    erro_senha = rule.mensagem_senha(senha)

    if erro_senha:
        return jsonify({
            "mensagem": erro_senha
        }), 400


    if not confirmar_senha:
        return jsonify({
            "mensagem": "Confirme sua senha."
        }), 400


    if not rule.senhas_iguais(senha, confirmar_senha):
        return jsonify({
            "mensagem": "As senhas não são iguais."
        }), 400


    # ==========================================
    # CAPTCHA (OBRIGATÓRIO)
    # ==========================================

    erro_captcha = verificar_captcha(dados)

    if erro_captcha:
        return erro_captcha


    # ==========================================
    # CRIAR USUÁRIO NO SUPABASE AUTH
    # ==========================================

    try:

        resposta_auth = novo_cliente().auth.sign_up({

            "email": email,

            "password": senha,

            "options": {

                "data": {
                    "nome": nome,
                    "telefone": telefone
                },

                "email_redirect_to":
                    f"{BASE_URL}/auth/confirm"
            }
        })


    except Exception as erro:

        print(
            "Erro ao criar usuário no Auth:",
            erro
        )

        return resposta_erro_auth(
            erro, "Não foi possível criar a conta: falha no serviço de autenticação."
        )


    # ==========================================
    # VERIFICAR USUÁRIO
    # ==========================================

    if not resposta_auth.user:

        return jsonify({
            "mensagem":
                "Não foi possível criar a conta."
        }), 500


    # Com a confirmação de e-mail ativa, o Supabase NÃO
    # devolve erro quando o e-mail já existe: devolve um
    # usuário "falso" com a lista de identities vazia.
    identidades = getattr(resposta_auth.user, "identities", None)

    if identidades is not None and len(identidades) == 0:

        return jsonify({
            "mensagem":
                "Este e-mail já está cadastrado."
        }), 409


    auth_id = str(resposta_auth.user.id)

    try:
        ja_tem = perfil_por("auth_id", auth_id)
        antigo = None if ja_tem else perfil_por("email", email)
        em_uso = bool(antigo) and conta_existe(antigo["auth_id"])
    except Exception as erro:
        # Sem saber se a conta já tinha perfil, não apaga nada
        print("Erro ao consultar perfil:", erro)
        return jsonify({"mensagem": "Banco de dados indisponível. Tente novamente."}), 503

    if em_uso:
        desfazer_conta(auth_id)
        return jsonify({"mensagem": "Este e-mail já possui um perfil cadastrado."}), 409

    # Perfil órfão (antigo) é religado no primeiro login
    if not ja_tem and not antigo:
        try:
            supabase_admin.table("usuarios").insert({
                "auth_id": auth_id,
                "nome": nome,
                "email": email,
                "telefone": telefone
            }).execute()
        except Exception as erro:
            print("Erro ao salvar dados do usuário:", erro)
            desfazer_conta(auth_id)
            texto = str(erro).lower()
            if "duplicate key" in texto and "telefone" in texto:
                return jsonify({"mensagem": "Este telefone já está em outra conta."}), 409
            return jsonify({"mensagem": "Não foi possível salvar seu perfil."}), 500

    ultimo_envio[email] = time.monotonic()

    if getattr(resposta_auth, "session", None):
        mensagem = "Conta criada! Você já pode entrar."
    elif ja_tem:
        mensagem = ("Esse cadastro aguardava confirmação. Reenviamos o link; se não "
                    "lembrar a senha, use \"Esqueci minha senha\".")
    else:
        mensagem = "Conta criada! Confirme pelo link enviado ao seu e-mail."

    return jsonify({"mensagem": mensagem}), 200


@app.route('/api/login', methods=['POST'])
def login():

    dados = request.get_json(silent=True)

    if not isinstance(dados, dict) or not dados:

        return jsonify({
            "mensagem":
                "Nenhum dado foi enviado."
        }), 400


    email = rule.normalizar_email(dados.get("email"))

    senha = dados.get("senha")


    # ==========================================
    # VALIDAÇÕES
    # ==========================================

    if not email or not rule.email_valido(email):

        return jsonify({
            "mensagem":
                "E-mail inválido."
        }), 400


    if not isinstance(senha, str) or senha.strip() == "":

        return jsonify({
            "mensagem":
                "Digite sua senha."
        }), 400


    # ==========================================
    # CAPTCHA (OBRIGATÓRIO)
    # ==========================================

    erro_captcha = verificar_captcha(dados)

    if erro_captcha:
        return erro_captcha


    # ==========================================
    # LOGIN NO SUPABASE AUTH
    # ==========================================

    try:

        resposta_auth = (

            novo_cliente().auth.sign_in_with_password({

                "email": email,

                "password": senha
            })
        )


    except Exception as erro:

        print(
            "Erro no login:",
            erro
        )

        return resposta_erro_auth(
            erro, "Não foi possível entrar: falha no serviço de autenticação."
        )


    # ==========================================
    # VERIFICAR USUÁRIO
    # ==========================================

    if not resposta_auth.user:

        return jsonify({
            "mensagem":
                "E-mail ou senha incorretos."
        }), 401


    auth_id = resposta_auth.user.id

    try:
        usuario = (perfil_por("auth_id", auth_id)
                   or recuperar_perfil(resposta_auth.user, email))
    except Exception as erro:
        print("Erro ao buscar perfil:", erro)
        return jsonify({"mensagem": "Não foi possível carregar os dados do usuário."}), 500

    if not usuario:
        return jsonify({
            "mensagem": "Senha correta, mas o perfil não foi encontrado. Avise o administrador."
        }), 404


    # ==========================================
    # INICIAR SESSÃO (COOKIE ASSINADO PELO SERVIDOR)
    # ==========================================

    session.clear()

    session.permanent = True

    session["auth_id"] = str(auth_id)
    session["usuario_id"] = usuario["id_usuario"]


    # ==========================================
    # RESPOSTA
    # ==========================================

    return jsonify({

        "mensagem":
            "Login realizado com sucesso!",

        "usuario":
            perfil_publico(usuario)
    }), 200


# ==========================================
# RECUPERAÇÃO DE SENHA
# ==========================================

@app.route('/api/recuperar-senha', methods=['POST'])
def recuperar_senha():

    dados = request.get_json(silent=True)


    # ==========================================
    # VERIFICAR DADOS
    # ==========================================

    if not isinstance(dados, dict) or not dados:

        return jsonify({
            "mensagem":
                "Nenhum dado foi enviado."
        }), 400


    email = rule.normalizar_email(dados.get("email"))


    # ==========================================
    # VALIDAR E-MAIL
    # ==========================================

    if not email or not rule.email_valido(email):

        return jsonify({
            "mensagem":
                "Digite um e-mail válido."
        }), 400


    # ==========================================
    # CAPTCHA (OBRIGATÓRIO)
    # ==========================================

    erro_captcha = verificar_captcha(dados)

    if erro_captcha:
        return erro_captcha


    # ==========================================
    # ENVIAR E-MAIL DE RECUPERAÇÃO
    # ==========================================

    espera = segundos_restantes(email)

    if espera:
        return jsonify({
            "mensagem": f"Um e-mail foi pedido há pouco. Aguarde {espera} segundos.",
            "aguarde": espera
        }), 429


    try:

        novo_cliente().auth.reset_password_for_email(

            email,

            {
                "redirect_to":
                    f"{BASE_URL}/redefinir-senha"
            }
        )


    except Exception as erro:

        print(
            "Erro ao enviar recuperação:",
            erro
        )

        return resposta_erro_auth(erro, "Não foi possível enviar o e-mail de recuperação.")


    # ==========================================
    # RESPOSTA
    # ==========================================

    ultimo_envio[email] = time.monotonic()

    return jsonify({
        "aguarde": INTERVALO_EMAIL,

        "mensagem":
            "Se esse e-mail estiver cadastrado, você receberá um link para redefinir sua senha."

    }), 200


# ==========================================
# USUÁRIO LOGADO
# ==========================================

@app.route('/api/me')
def usuario_logado():

    usuario_id = usuario_id_logado()
    auth_id = session.get("auth_id")

    if usuario_id is None or not auth_id:

        return jsonify({
            "logado": False
        }), 401

    # O perfil vem sempre do banco (não do cookie): assim nome e
    # telefone aparecem atualizados e, se a conta deixar de existir,
    # o login deixa de valer na hora.
    try:

        resposta = (

            supabase_admin

            .table("usuarios")

            .select("id_usuario, nome, email, telefone")

            .eq("id_usuario", usuario_id)

            .eq("auth_id", auth_id)

            .limit(1)

            .execute()
        )

    except Exception as erro:

        print("Erro ao buscar perfil:", erro)

        return jsonify({
            "logado": False,
            "mensagem": "Não foi possível carregar o perfil."
        }), 503

    if not resposta.data:

        session.clear()

        return jsonify({
            "logado": False
        }), 401

    return jsonify({
        "logado": True,
        "usuario": perfil_publico(resposta.data[0])
    }), 200


# ==========================================
# LOGOUT
# ==========================================

@app.route('/api/logout', methods=['POST'])
def logout():

    session.clear()

    return jsonify({
        "mensagem": "Logout realizado com sucesso."
    }), 200


# ==========================================
# MÓDULO DE ANIMAIS (/api/animais...)
# ==========================================

app.register_blueprint(
    criar_blueprint_animais(
        supabase_admin=supabase_admin,
        supabase_url=SUPABASE_URL,
        login_required=login_required,
        usuario_id_logado=usuario_id_logado
    )
)


app.register_blueprint(
    criar_blueprint_solicitacoes(
        supabase_admin=supabase_admin,
        login_required=login_required,
        usuario_id_logado=usuario_id_logado
    )
)


# ==========================================
# CABEÇALHOS E ERROS DA API
# ==========================================

@app.after_request
def nao_guardar_cache_da_api(resposta):
    """Respostas da API dependem de quem está logado: nada de cache."""

    if request.path.startswith("/api/"):
        resposta.headers["Cache-Control"] = "no-store"

    return resposta


@app.errorhandler(HTTPException)
def erro_http(erro):
    """Na API, erros (404, 405, 413...) saem em JSON, como as demais respostas."""

    if not request.path.startswith("/api/"):
        return erro

    mensagens = {
        400: "Requisição inválida.",
        404: "Recurso não encontrado.",
        405: "Método não permitido.",
        413: "O envio é grande demais. Use até "
             f"{rule_animal.LIMITE_FOTOS} fotos de no máximo 5 MB cada.",
    }

    return jsonify({
        "mensagem": mensagens.get(erro.code, erro.description)
    }), erro.code


# ==========================================
# INICIAR SERVIDOR
# ==========================================

if __name__ == '__main__':

    app.run(
        debug=os.getenv("FLASK_DEBUG", "1") == "1"
    )