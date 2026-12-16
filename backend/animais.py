# ==========================================
# MÓDULO DE ANIMAIS - ADOTAPET (API)
# ==========================================
#
# Rotas:
#
#   GET    /api/animais/opcoes               opções fixas do formulário
#   GET    /api/animais                      lista (só DISPONIVEL) com filtros
#   POST   /api/animais                      cadastra            (login)
#   GET    /api/animais/<id>                 detalhes
#   PATCH  /api/animais/<id>                 atualiza dados/status (dono)
#   DELETE /api/animais/<id>                 exclui o anúncio    (dono)
#   POST   /api/animais/<id>/fotos           adiciona fotos      (dono)
#   DELETE /api/animais/<id>/fotos/<nome>    remove uma foto     (dono)
#   GET    /api/meus-animais                 anúncios do usuário (login)
#
# ONDE FICAM OS DADOS (nada além do que já existe no Supabase)
#   tabela animal                 dados principais
#   tabela especificacoes_animal  vacinado, castrado, alergia,
#                                 necessidade_especial e temperamento
#                                 (a convivência viaja junto do temperamento:
#                                 veja rule_animal.codificar_temperamento)
#   Storage, bucket "animais-fotos"
#                                 as fotos, em animais/<id_animal>/<arquivo>.
#                                 Não há tabela de fotos: a lista de fotos de um
#                                 animal é a lista de arquivos da pasta dele.
#
# SEGURANÇA
#   O cliente `supabase_admin` usa a chave SERVICE_ROLE, que ignora as
#   regras de acesso (RLS) do banco. Por isso TODA regra de quem pode
#   fazer o quê está aqui, no código:
#     * o dono do anúncio vem da SESSÃO, nunca do corpo da requisição;
#     * toda alteração/exclusão do animal filtra também pelo dono;
#     * a chave SERVICE_ROLE nunca é enviada ao navegador.

import json
import os
import re
import time
import uuid
from concurrent.futures import ThreadPoolExecutor

from flask import Blueprint, jsonify, request

import rule_animal as regras


BUCKET = os.getenv("SUPABASE_BUCKET_FOTOS", "animais-fotos")

TABELA_ANIMAL = "animal"
TABELA_ESPECIFICACOES = "especificacoes_animal"
TABELA_SOLICITACOES = "solicitacoes_adocao"

# Colunas de animal usadas nos cards da listagem
COLUNAS_LISTA = (
    "id_animal, id_usuario_associado, nome, especie, raca, idade, "
    "sexo, porte, localizacao, disponibilidade"
)

# O que a listagem precisa de especificacoes_animal (para os selos do card)
COLUNAS_ESPECIFICACOES_LISTA = (
    "vacinado, castrado, alergia, necessidade_especial, temperamento"
)

# Filtros que dependem de especificacoes_animal (exigem juntar as tabelas)
FILTROS_DE_ESPECIFICACOES = (
    "castrado", "vacinado", "possui_necessidades_especiais",
    "convive_criancas", "convive_caes", "convive_gatos", "temperamento",
)

ID_ANIMAL_MAXIMO = 2 ** 31 - 1   # animal.id_animal é int4

# Depois de uma falha ao criar o bucket, espera este tempo antes de tentar de novo
ESPERA_APOS_FALHA_DO_BUCKET = 60   # segundos


def _agora():
    return time.time()

# Fotos no Storage: animais/<id>/<ordem com 3 dígitos>-<código>.<extensão>
PADRAO_FOTO = re.compile(r"^(\d{3})-([0-9a-f]{32})\.(jpg|png|webp)$")


def criar_blueprint_animais(
    supabase_admin, supabase_url, login_required, usuario_id_logado
):
    """
    Monta as rotas de animais.

    Recebe do run.py o que elas precisam (cliente do banco, decorator
    de login...). Assim este arquivo não importa o run.py e não há
    importação circular.
    """

    bp = Blueprint("animais", __name__)

    tabela_animal = lambda: supabase_admin.table(TABELA_ANIMAL)
    tabela_especificacoes = lambda: supabase_admin.table(TABELA_ESPECIFICACOES)
    armazenamento = lambda: supabase_admin.storage.from_(BUCKET)

    estado_bucket = {"pronto": False, "ultima_falha": 0.0}


    # ======================================
    # RESPOSTAS PADRONIZADAS
    # ======================================

    def erro(mensagem, status, **extra):
        return jsonify({"mensagem": mensagem, **extra}), status


    def erro_validacao(erros):
        """400 com a mensagem do primeiro erro + todos os erros por campo."""

        primeira = next(iter(erros.values()))

        return erro(primeira, 400, erros=erros)


    def erro_servidor(contexto, excecao, mensagem):
        print(f"Erro ({contexto}):", excecao)

        return erro(mensagem, 500)


    # ======================================
    # LER UMA LINHA DO BANCO
    # ======================================

    def achatar_especificacoes(linha):
        """A linha de especificacoes_animal que vem dentro da do animal."""

        especificacoes = linha.get("especificacoes_animal")

        # Dependendo da relação entre as tabelas, o banco devolve um objeto
        # ou uma lista com um objeto. Aceita os dois (e "sem linha").
        if isinstance(especificacoes, list):
            especificacoes = especificacoes[0] if especificacoes else None

        return especificacoes or {}


    def achatar(linha):
        """
        Junta a linha de `animal` com a de `especificacoes_animal`
        (que vem dentro dela) em um único dicionário simples.
        """

        especificacoes = achatar_especificacoes(linha)

        temperamento, convivencia = regras.decodificar_temperamento(
            especificacoes.get("temperamento")
        )

        necessidades = (especificacoes.get("necessidade_especial") or "").strip()

        return {
            "id": linha["id_animal"],
            "usuario_id": linha["id_usuario_associado"],
            "nome": linha["nome"],
            "especie": linha["especie"],
            "raca": (linha.get("raca") or "").strip() or None,
            "idade": linha["idade"],
            "sexo": linha["sexo"],
            "porte": (linha.get("porte") or "").strip() or None,
            "localizacao": linha.get("localizacao"),
            "descricao": linha.get("descricao"),
            "status": linha["disponibilidade"],
            "vacinado": especificacoes.get("vacinado"),
            "castrado": especificacoes.get("castrado"),
            "possui_alergia": especificacoes.get("alergia"),
            "necessidades_especiais": necessidades or None,
            "temperamento": temperamento,
            **convivencia,
        }


    def buscar_animal(animal_id):
        """Linha completa do animal (com especificações) ou None."""

        if not 0 < animal_id <= ID_ANIMAL_MAXIMO:
            return None

        resposta = (
            tabela_animal()
            .select("*, especificacoes_animal(*)")
            .eq("id_animal", animal_id)
            .limit(1)
            .execute()
        )

        return resposta.data[0] if resposta.data else None


    # ======================================
    # FOTOS (SUPABASE STORAGE)
    # ======================================

    def url_publica(caminho):
        return (
            f"{supabase_url.rstrip('/')}/storage/v1/object/public/"
            f"{BUCKET}/{caminho}"
        )


    def garantir_bucket():
        """
        Cria o bucket de fotos (público) se ele ainda não existir.
        Assim não é preciso criar nada à mão no painel do Supabase.
        """

        if estado_bucket["pronto"]:
            return

        # Se a criação falhou há pouco, não insiste a cada requisição
        if _agora() - estado_bucket["ultima_falha"] < ESPERA_APOS_FALHA_DO_BUCKET:
            return

        try:
            supabase_admin.storage.create_bucket(
                BUCKET, options={"public": True}
            )

        except Exception as excecao:

            texto = str(excecao).lower()

            # "já existe" é o resultado esperado quando o bucket já foi criado
            if "already exists" not in texto and "duplicate" not in texto:
                estado_bucket["ultima_falha"] = _agora()
                print("Aviso: não foi possível criar o bucket de fotos:", excecao)
                return

        estado_bucket["pronto"] = True


    def com_bucket(operacao):
        """
        Executa uma operação no Storage garantindo que o bucket existe.
        Se o bucket tiver sido apagado com o site no ar ("Bucket not found"),
        recria e tenta mais uma vez.
        """

        garantir_bucket()

        try:
            return operacao()

        except Exception as excecao:

            if "bucket not found" not in str(excecao).lower():
                raise

            estado_bucket["pronto"] = False

            garantir_bucket()

            return operacao()


    def listar_fotos(animal_id):
        """Fotos do animal (os arquivos da pasta dele), em ordem."""

        def consultar():
            return com_bucket(
                lambda: armazenamento().list(f"animais/{animal_id}"))

        try:
            itens = consultar() or []
        except Exception as excecao:
            # falha de rede passageira: tenta mais uma vez antes de desistir
            print(f"Repetindo a listagem de fotos do animal {animal_id}:", excecao)
            itens = consultar() or []

        fotos = []

        for item in itens:

            nome = item.get("name") if isinstance(item, dict) else None

            correspondencia = PADRAO_FOTO.match(nome or "")

            if correspondencia:
                fotos.append({
                    "nome": nome,
                    "ordem": int(correspondencia.group(1)),
                    "url": url_publica(f"animais/{animal_id}/{nome}"),
                })

        fotos.sort(key=lambda foto: foto["nome"])

        return fotos


    def fotos_por_animal(ids):
        """
        {id_do_animal: [fotos]}.
        Cada animal é uma pasta no Storage, então são várias consultas;
        elas rodam ao mesmo tempo. Se uma falhar, o animal só aparece
        sem foto (a página não quebra).
        """

        ids = list(ids)

        if not ids:
            return {}

        garantir_bucket()

        def buscar(animal_id):
            try:
                return animal_id, listar_fotos(animal_id)

            except Exception as excecao:
                print(f"Erro ao listar fotos do animal {animal_id}:", excecao)
                return animal_id, []

        with ThreadPoolExecutor(max_workers=min(8, len(ids))) as grupo:
            return dict(grupo.map(buscar, ids))


    def ler_fotos_enviadas(arquivos, ja_existentes=0):
        """
        Confere as fotos ANTES de gravar qualquer coisa.
        Retorna (lista_de_(bytes, mime, extensao), mensagem_de_erro).
        """

        arquivos = [a for a in arquivos if a and a.filename]

        if ja_existentes + len(arquivos) > regras.LIMITE_FOTOS:
            return [], (
                f"Cada animal pode ter no máximo "
                f"{regras.LIMITE_FOTOS} fotos."
            )

        validas = []

        for arquivo in arquivos:

            # Lê 1 byte a mais que o limite só para saber se passou
            conteudo = arquivo.read(regras.TAMANHO_MAXIMO_FOTO + 1)

            if len(conteudo) > regras.TAMANHO_MAXIMO_FOTO:
                return [], "Cada foto deve ter no máximo 5 MB."

            mime, extensao = regras.detectar_imagem(conteudo)

            if mime is None:
                return [], "Envie apenas fotos JPG, PNG ou WEBP."

            validas.append((conteudo, mime, extensao))

        return validas, None


    def remover_arquivos(caminhos):
        """Apaga arquivos do bucket (sem interromper se falhar)."""

        if not caminhos:
            return

        try:
            armazenamento().remove(list(caminhos))

        except Exception as excecao:
            print("Erro ao remover arquivos do Storage:", excecao)


    def salvar_fotos(animal_id, fotos, ordem_inicial=0):
        """
        Envia as fotos ao Storage.
        Se algo falhar, apaga o que já tinha sido enviado e repete o erro.
        """

        if not fotos:
            return

        enviados = []

        try:

            for posicao, (conteudo, mime, extensao) in enumerate(fotos):

                caminho = (
                    f"animais/{animal_id}/"
                    f"{ordem_inicial + posicao:03d}-{uuid.uuid4().hex}.{extensao}"
                )

                com_bucket(lambda: armazenamento().upload(
                    caminho,
                    conteudo,
                    {
                        "content-type": mime,
                        "cache-control": "31536000",
                    }
                ))

                enviados.append(caminho)

        except Exception:
            remover_arquivos(enviados)
            raise


    # ======================================
    # SERIALIZAÇÃO (JSON DE SAÍDA)
    # ======================================

    def serializar(plana, fotos, uid, completo=False):
        """
        Formato de um animal na API (a partir do dicionário de `achatar`).

        Campos "sim / não / não sei" são true / false / null.
        `idade` é em MESES (`idade_texto` já vem pronta para exibir).
        `eh_dono` diz se o usuário logado é quem cadastrou o animal.
        """

        fotos = fotos or []

        cidade, estado = regras.dividir_localizacao(plana.get("localizacao"))

        animal = {
            "id": plana["id"],
            "nome": plana["nome"],
            "especie": plana["especie"],
            "especie_rotulo": regras.rotulo(regras.ESPECIES, plana["especie"]),
            "raca": plana["raca"],
            "idade": plana["idade"],
            "idade_texto": regras.idade_texto(plana["idade"]),
            "sexo": plana["sexo"],
            "sexo_rotulo": regras.rotulo(regras.SEXOS, plana["sexo"]),
            "porte": plana["porte"],
            "porte_rotulo": regras.rotulo(regras.PORTES, plana["porte"]),
            "cidade": cidade,
            "estado": estado,
            "localizacao": plana.get("localizacao"),
            "status": plana["status"],
            "vacinado": plana["vacinado"],
            "castrado": plana["castrado"],
            # Sem coluna própria: tem necessidade especial quando o texto existe
            "possui_necessidades_especiais":
                True if plana["necessidades_especiais"] else None,
            "temperamento": plana["temperamento"],
            "convive_criancas": plana["convive_criancas"],
            "convive_caes": plana["convive_caes"],
            "convive_gatos": plana["convive_gatos"],
            "fotos": [
                {"id": f["nome"], "url": f["url"], "ordem": f["ordem"]}
                for f in fotos
            ],
            "foto_principal": fotos[0]["url"] if fotos else None,
            "eh_dono": uid is not None and plana["usuario_id"] == uid,
        }

        if completo:
            for campo in (
                "descricao", "possui_alergia", "necessidades_especiais",
                "convive_outros_animais", "convive_desconhecidos",
            ):
                animal[campo] = plana[campo]

        return animal


    def serializar_lista(linhas, uid):

        planas = [achatar(l) for l in linhas]

        fotos = fotos_por_animal([p["id"] for p in planas])

        return [serializar(p, fotos.get(p["id"]), uid) for p in planas]


    def animal_completo(animal_id, uid):
        """Animal já no formato da API, com todas as fotos."""

        linha = buscar_animal(animal_id)

        if linha is None:
            return None

        fotos = listar_fotos(animal_id)

        return serializar(achatar(linha), fotos, uid, completo=True)


    def nome_resumido(nome):
        """'Maria Souza Lima' -> 'Maria L.' (não expõe o nome inteiro)"""

        partes = (nome or "").split()

        if len(partes) >= 2:
            return f"{partes[0]} {partes[-1][0].upper()}."

        return partes[0] if partes else "Doador"


    # ======================================
    # GRAVAR NO BANCO
    # ======================================

    def inserir(tabela, coluna_id, dados):
        """
        Insere uma linha. O normal é o banco numerar o id sozinho; se a
        coluna de id dessa tabela não faz isso, calcula o próximo número
        e tenta de novo.
        """

        try:
            return supabase_admin.table(tabela).insert(dados).execute()

        except Exception as excecao:

            texto = str(excecao).lower()

            if coluna_id not in texto or "null" not in texto:
                raise

            ultimo = (
                supabase_admin.table(tabela)
                .select(coluna_id)
                .order(coluna_id, desc=True)
                .limit(1)
                .execute()
            ).data

            proximo = (ultimo[0][coluna_id] if ultimo else 0) + 1

            return supabase_admin.table(tabela).insert(
                {**dados, coluna_id: proximo}
            ).execute()


    def exigir_dono(animal_id, uid):
        """
        Confere se o animal existe e se é do usuário logado.
        Retorna (linha, None) ou (None, resposta_de_erro).
        """

        linha = buscar_animal(animal_id)

        if linha is None:
            return None, erro("Animal não encontrado.", 404)

        if linha["id_usuario_associado"] != uid:
            return None, erro(
                "Você só pode alterar os seus próprios anúncios.", 403
            )

        return linha, None


    def salvar_especificacoes(animal_id, dados):
        """
        Atualiza a linha de especificacoes_animal do animal.
        Animais antigos podem não ter essa linha: nesse caso ela é criada.
        """

        if not dados:
            return

        resposta = (
            tabela_especificacoes()
            .update(dados)
            .eq("id_animal", animal_id)
            .execute()
        )

        if not resposta.data:
            inserir(
                TABELA_ESPECIFICACOES, "id_especificacao_animal",
                {**dados, "id_animal": animal_id}
            )


    def desfazer_cadastro(animal_id):
        """Apaga um cadastro que ficou pela metade (sem interromper)."""

        try:
            tabela_especificacoes().delete().eq("id_animal", animal_id).execute()
            tabela_animal().delete().eq("id_animal", animal_id).execute()

        except Exception as excecao:
            print("Erro ao desfazer cadastro:", excecao)


    # ======================================
    # FILTROS DA LISTAGEM
    # ======================================

    def aplicar_filtros(consulta, f):
        """Aplica os filtros em uma consulta à tabela animal."""

        if "especie" in f:
            consulta = consulta.eq("especie", f["especie"])

        if "sexo" in f:
            consulta = consulta.eq("sexo", f["sexo"])

        if "porte" in f:
            consulta = consulta.eq("porte", f["porte"])

        # A localização é "Cidade - UF": a sigla é sempre o final do texto
        if "estado" in f:
            consulta = consulta.ilike("localizacao", f"% - {f['estado']}")

        # Os textos já vêm "limpos" (sem vírgula, parêntese ou curinga)
        if "cidade" in f:
            # "% - __" prende o trecho à parte da CIDADE (antes da sigla)
            consulta = consulta.ilike("localizacao", f"%{f['cidade']}% - __")

        if "raca" in f:
            consulta = consulta.ilike("raca", f"%{f['raca']}%")

        if "q" in f:
            t = f["q"]
            consulta = consulta.or_(
                f"nome.ilike.%{t}%,raca.ilike.%{t}%,localizacao.ilike.%{t}%"
            )

        if "idade_min" in f:
            consulta = consulta.gte("idade", f["idade_min"])

        if "idade_max" in f:
            consulta = consulta.lte("idade", f["idade_max"])

        # ---- os filtros abaixo olham a tabela especificacoes_animal ----

        esp = f"{TABELA_ESPECIFICACOES}."

        for campo in ("castrado", "vacinado"):
            if campo in f:
                consulta = consulta.eq(esp + campo, str(f[campo]).lower())

        # a convivência é guardada no texto de temperamento ("criancas_sim")
        for campo in ("convive_criancas", "convive_caes", "convive_gatos"):
            if campo in f:
                token = regras.token_convivencia(campo, f[campo])
                consulta = consulta.ilike(esp + "temperamento", f"%{token}%")

        for item in f.get("temperamento", []):
            consulta = consulta.ilike(esp + "temperamento", f"%{item}%")

        if "possui_necessidades_especiais" in f:

            if f["possui_necessidades_especiais"]:
                # "%_%" = qualquer texto com pelo menos 1 caractere
                consulta = consulta.ilike(esp + "necessidade_especial", "%_%")

            else:
                consulta = consulta.is_(esp + "necessidade_especial", "null")

        return consulta


    # ======================================
    # OPÇÕES FIXAS
    # ======================================

    @bp.route("/api/animais/opcoes")
    def opcoes():

        return jsonify({

            "especies": [
                {
                    "valor": valor,
                    "rotulo": texto,
                    "aceita_raca": valor not in regras.ESPECIES_SEM_RACA,
                }
                for valor, texto in regras.ESPECIES
            ],

            "sexos": [
                {"valor": v, "rotulo": t} for v, t in regras.SEXOS
            ],

            "portes": [
                {"valor": v, "rotulo": t} for v, t in regras.PORTES
            ],

            "temperamentos": [
                {"valor": v, "rotulo": t} for v, t in regras.TEMPERAMENTOS
            ],

            "convivencia": [
                {"campo": c, "rotulo": t} for c, t in regras.CONVIVENCIA
            ],

            "faixas_idade": list(regras.FAIXAS_IDADE.keys()),

            "estados": list(regras.ESTADOS),

            "racas": regras.RACAS_SUGERIDAS,

            "limites": {
                "fotos": regras.LIMITE_FOTOS,
                "tamanho_foto_mb": regras.TAMANHO_MAXIMO_FOTO // (1024 * 1024),
                "idade_maxima_meses": regras.IDADE_MAXIMA_MESES,
            },

        })


    # ======================================
    # LISTAR (SOMENTE DISPONÍVEIS)
    # ======================================

    @bp.route("/api/animais")
    def listar_animais():

        filtros, erros = regras.ler_filtros(request.args)

        if erros:
            return erro_validacao(erros)

        pagina = filtros["pagina"]
        por_pagina = filtros["por_pagina"]
        inicio = (pagina - 1) * por_pagina

        # "!inner" = só entram animais que TÊM linha em especificacoes_animal
        # que passe nos filtros. Sem filtro desse tipo, a junção é opcional
        # (animal sem especificações também aparece).
        precisa_juntar = any(c in filtros for c in FILTROS_DE_ESPECIFICACOES)

        juncao = (
            f"{TABELA_ESPECIFICACOES}"
            f"{'!inner' if precisa_juntar else ''}"
            f"({COLUNAS_ESPECIFICACOES_LISTA})"
        )

        try:

            consulta = (
                tabela_animal()
                .select(f"{COLUNAS_LISTA}, {juncao}", count="exact")
                .eq("disponibilidade", regras.STATUS_DISPONIVEL)
            )

            resposta = (
                aplicar_filtros(consulta, filtros)
                .order("id_animal", desc=True)      # mais recentes primeiro
                .range(inicio, inicio + por_pagina - 1)
                .execute()
            )

            linhas = resposta.data or []

            animais = serializar_lista(linhas, usuario_id_logado())

        except Exception as excecao:
            return erro_servidor(
                "listar animais", excecao,
                "Não foi possível carregar os animais."
            )

        total = resposta.count if resposta.count is not None else len(animais)

        return jsonify({
            "animais": animais,
            "total": total,
            "pagina": pagina,
            "por_pagina": por_pagina,
            "tem_mais": inicio + len(animais) < total,
        }), 200


    # ======================================
    # CADASTRAR
    # ======================================

    @bp.route("/api/animais", methods=["POST"])
    @login_required
    def cadastrar_animal():

        # O dono é SEMPRE o usuário logado
        uid = usuario_id_logado()

        # Aceita:
        #   * multipart/form-data: campo "dados" (JSON) + arquivos "fotos"
        #   * application/json: só os dados, sem fotos
        arquivos = []

        if request.mimetype == "multipart/form-data":

            try:
                dados = json.loads(request.form.get("dados") or "")
            except ValueError:
                dados = None

            arquivos = request.files.getlist("fotos")

        else:
            dados = request.get_json(silent=True)

        if not isinstance(dados, dict) or not dados:
            return erro("Nenhum dado foi enviado.", 400)

        campos, erros = regras.validar_animal(dados)

        fotos, erro_fotos = ler_fotos_enviadas(arquivos)

        if erro_fotos:
            erros["fotos"] = erro_fotos

        if erros:
            return erro_validacao(erros)

        dados_animal, dados_especificacoes = regras.para_banco(campos)

        dados_animal["id_usuario_associado"] = uid
        dados_animal["disponibilidade"] = regras.STATUS_DISPONIVEL

        # 1. a linha do animal
        try:
            resposta = inserir(TABELA_ANIMAL, "id_animal", dados_animal)

        except Exception as excecao:
            return erro_servidor(
                "cadastrar animal", excecao,
                "Não foi possível cadastrar o animal. Tente novamente."
            )

        if not resposta.data:
            return erro(
                "Não foi possível cadastrar o animal. Tente novamente.", 500
            )

        animal_id = resposta.data[0]["id_animal"]

        # 2. as especificações e 3. as fotos
        # Se algo falhar, o cadastro é desfeito: não sobra anúncio pela metade.
        try:
            dados_especificacoes["id_animal"] = animal_id

            inserir(
                TABELA_ESPECIFICACOES, "id_especificacao_animal",
                dados_especificacoes
            )

            salvar_fotos(animal_id, fotos)

        except Exception as excecao:

            desfazer_cadastro(animal_id)

            return erro_servidor(
                "salvar especificações/fotos", excecao,
                "Não foi possível concluir o cadastro. Tente novamente."
            )

        try:
            animal = animal_completo(animal_id, uid)

        except Exception as excecao:
            print("Erro ao reler animal cadastrado:", excecao)
            animal = None

        return jsonify({
            "mensagem": "Animal cadastrado com sucesso!",
            "id": animal_id,
            "animal": animal,
        }), 201


    # ======================================
    # DETALHES
    # ======================================

    @bp.route("/api/animais/<int:animal_id>")
    def detalhar_animal(animal_id):

        uid = usuario_id_logado()

        try:

            linha = buscar_animal(animal_id)

            if linha is None:
                return erro("Animal não encontrado.", 404)

            animal = serializar(
                achatar(linha), listar_fotos(animal_id), uid, completo=True
            )

            doador = (
                supabase_admin
                .table("usuarios")
                .select("nome")
                .eq("id_usuario", linha["id_usuario_associado"])
                .limit(1)
                .execute()
            )

        except Exception as excecao:
            return erro_servidor(
                "detalhar animal", excecao,
                "Não foi possível carregar o animal."
            )

        # Solicitação do usuário logado para este animal (se houver).
        # Uma falha aqui não derruba a página de detalhes.
        minha = []

        if uid is not None:
            try:
                minha = (
                    supabase_admin.table(TABELA_SOLICITACOES)
                    .select("status")
                    .eq("id_animal", animal_id)
                    .eq("id_interessado", uid)
                    .limit(1)
                    .execute()
                ).data
            except Exception as excecao:
                print("Erro ao buscar solicitação:", excecao)

        animal["status_solicitacao"] = minha[0]["status"] if minha else None

        nome_doador = doador.data[0].get("nome") if doador.data else None

        # Só o nome resumido: nenhum dado de contato é enviado.
        animal["doador"] = {"nome": nome_resumido(nome_doador)}

        return jsonify({"animal": animal}), 200


    # ======================================
    # ATUALIZAR (DADOS E/OU STATUS)
    # ======================================

    @bp.route("/api/animais/<int:animal_id>", methods=["PATCH"])
    @login_required
    def atualizar_animal(animal_id):

        uid = usuario_id_logado()

        dados = request.get_json(silent=True)

        if not isinstance(dados, dict) or not dados:
            return erro("Nenhum dado foi enviado.", 400)

        try:
            atual, resposta_erro = exigir_dono(animal_id, uid)

        except Exception as excecao:
            return erro_servidor(
                "buscar animal", excecao,
                "Não foi possível carregar o animal."
            )

        if resposta_erro:
            return resposta_erro

        campos, erros = regras.validar_animal(
            dados, parcial=True, especie_atual=atual["especie"]
        )

        novo_status = None

        if "status" in dados:

            valor = dados.get("status")

            if isinstance(valor, str) and valor.strip().upper() in regras.STATUS:
                novo_status = valor.strip().upper()
            else:
                erros["status"] = "Status inválido. Use DISPONIVEL ou ADOTADO."

        if erros:
            return erro_validacao(erros)

        if not campos and novo_status is None:
            return erro("Nenhum campo válido para atualizar.", 400)

        # temperamento e convivência dividem a mesma coluna: precisa do
        # valor atual para mudar um sem apagar o outro
        especificacoes_atuais = achatar_especificacoes(atual)

        dados_animal, dados_especificacoes = regras.para_banco(
            campos,
            localizacao_atual=atual.get("localizacao"),
            temperamento_atual=especificacoes_atuais.get("temperamento"),
        )

        if novo_status is not None:
            dados_animal["disponibilidade"] = novo_status

        try:

            if dados_animal:

                # O filtro pelo dono é uma segunda barreira: mesmo se
                # houvesse um erro acima, nunca altera anúncio de outra pessoa.
                consulta = (
                    tabela_animal()
                    .update(dados_animal)
                    .eq("id_animal", animal_id)
                    .eq("id_usuario_associado", uid)
                )

                # Para marcar como ADOTADO o animal precisa AINDA estar
                # disponível. A verificação e a troca acontecem juntas,
                # em uma única operação do banco.
                if novo_status == regras.STATUS_ADOTADO:
                    consulta = consulta.eq(
                        "disponibilidade", regras.STATUS_DISPONIVEL
                    )

                resposta = consulta.execute()

                if not resposta.data:

                    if novo_status == regras.STATUS_ADOTADO:
                        return erro(
                            "Esse animal não está mais disponível "
                            "para adoção.", 409
                        )

                    return erro("Animal não encontrado.", 404)

            salvar_especificacoes(animal_id, dados_especificacoes)

            animal = animal_completo(animal_id, uid)

        except Exception as excecao:
            return erro_servidor(
                "atualizar animal", excecao,
                "Não foi possível atualizar o animal."
            )

        return jsonify({
            "mensagem": "Animal atualizado com sucesso!",
            "animal": animal,
        }), 200


    # ======================================
    # EXCLUIR ANÚNCIO
    # ======================================

    @bp.route("/api/animais/<int:animal_id>", methods=["DELETE"])
    @login_required
    def excluir_animal(animal_id):

        uid = usuario_id_logado()

        try:
            linha, resposta_erro = exigir_dono(animal_id, uid)

            if resposta_erro:
                return resposta_erro

            # Excluir apagaria também o histórico de quem adotou
            if linha["disponibilidade"] == regras.STATUS_ADOTADO:
                return erro(
                    "Animais adotados ficam no histórico e não podem "
                    "ser excluídos.", 409
                )

            try:
                fotos = listar_fotos(animal_id)
            except Exception as excecao:
                print("Erro ao listar fotos para excluir:", excecao)
                fotos = []

            # Primeiro as especificações (dependem do animal)...
            tabela_especificacoes().delete().eq("id_animal", animal_id).execute()

            # ...depois o animal.
            (
                tabela_animal()
                .delete()
                .eq("id_animal", animal_id)
                .eq("id_usuario_associado", uid)
                .execute()
            )

        except Exception as excecao:
            return erro_servidor(
                "excluir animal", excecao,
                "Não foi possível excluir o anúncio."
            )

        # Apaga os arquivos das fotos no Storage
        remover_arquivos([f"animais/{animal_id}/{f['nome']}" for f in fotos])

        return jsonify({"mensagem": "Anúncio excluído."}), 200


    # ======================================
    # ADICIONAR / REMOVER FOTOS DE UM ANÚNCIO
    # ======================================

    @bp.route("/api/animais/<int:animal_id>/fotos", methods=["POST"])
    @login_required
    def adicionar_fotos(animal_id):

        uid = usuario_id_logado()

        try:
            _, resposta_erro = exigir_dono(animal_id, uid)

            if resposta_erro:
                return resposta_erro

            existentes = listar_fotos(animal_id)

            fotos, erro_fotos = ler_fotos_enviadas(
                request.files.getlist("fotos"),
                ja_existentes=len(existentes)
            )

            if erro_fotos:
                return erro(erro_fotos, 400, erros={"fotos": erro_fotos})

            if not fotos:
                return erro("Nenhuma foto foi enviada.", 400)

            proxima_ordem = max((f["ordem"] for f in existentes), default=-1) + 1

            salvar_fotos(animal_id, fotos, proxima_ordem)

            animal = animal_completo(animal_id, uid)

        except Exception as excecao:
            return erro_servidor(
                "adicionar fotos", excecao,
                "Não foi possível enviar as fotos. Tente novamente."
            )

        return jsonify({
            "mensagem": "Fotos adicionadas!",
            "animal": animal,
        }), 201


    @bp.route(
        "/api/animais/<int:animal_id>/fotos/<nome_foto>",
        methods=["DELETE"]
    )
    @login_required
    def remover_foto(animal_id, nome_foto):

        uid = usuario_id_logado()

        # O "id" da foto é o nome do arquivo (veja "fotos" no animal)
        if not PADRAO_FOTO.match(nome_foto):
            return erro("Foto não encontrada.", 404)

        try:
            _, resposta_erro = exigir_dono(animal_id, uid)

            if resposta_erro:
                return resposta_erro

            if nome_foto not in [f["nome"] for f in listar_fotos(animal_id)]:
                return erro("Foto não encontrada.", 404)

        except Exception as excecao:
            return erro_servidor(
                "remover foto", excecao,
                "Não foi possível remover a foto."
            )

        remover_arquivos([f"animais/{animal_id}/{nome_foto}"])

        return jsonify({"mensagem": "Foto removida."}), 200


    # ======================================
    # MEUS ANÚNCIOS
    # ======================================

    @bp.route("/api/meus-animais")
    @login_required
    def meus_animais():

        uid = usuario_id_logado()

        try:
            resposta = (
                tabela_animal()
                .select(
                    f"{COLUNAS_LISTA}, "
                    f"{TABELA_ESPECIFICACOES}({COLUNAS_ESPECIFICACOES_LISTA})"
                )
                .eq("id_usuario_associado", uid)
                .order("id_animal", desc=True)
                .execute()
            )

            animais = serializar_lista(resposta.data or [], uid)

        except Exception as excecao:
            return erro_servidor(
                "listar meus animais", excecao,
                "Não foi possível carregar os seus anúncios."
            )

        return jsonify({"animais": animais}), 200


    return bp
