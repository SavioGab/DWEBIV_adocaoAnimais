# ==========================================
# SOLICITAÇÕES DE ADOÇÃO - ADOTAPET (API)
# ==========================================
#
#   POST  /api/animais/<id>/solicitacoes   envia               (login)
#   GET   /api/solicitacoes-adocao         recebidas/enviadas  (login)
#   PATCH /api/solicitacoes-adocao/<id>    aceita ou recusa    (anunciante)
#
# Precisa de database/solicitacoes_adocao.sql aplicado no Supabase.
# O contato do anunciante só sai para o interessado de uma solicitação ACEITA.

from flask import Blueprint, jsonify, request

import rule_animal as regras
from animais import ID_ANIMAL_MAXIMO, TABELA_ANIMAL, TABELA_SOLICITACOES

RESPOSTAS = ("ACEITA", "RECUSADA")


def criar_blueprint_solicitacoes(supabase_admin, login_required, usuario_id_logado):

    bp = Blueprint("solicitacoes", __name__)
    tabela = supabase_admin.table

    def erro(mensagem, status):
        return jsonify({"mensagem": mensagem}), status

    def erro_servidor(contexto, excecao, mensagem):
        print(f"Erro ({contexto}):", excecao)
        return erro(mensagem, 500)

    def buscar_animal(animal_id):
        linhas = (
            tabela(TABELA_ANIMAL)
            .select("id_usuario_associado, disponibilidade")
            .eq("id_animal", animal_id).limit(1).execute().data
        )
        return linhas[0] if linhas else None

    def mudar_disponibilidade(animal_id, dono, de, para):
        return (
            tabela(TABELA_ANIMAL).update({"disponibilidade": para})
            .eq("id_animal", animal_id).eq("id_usuario_associado", dono)
            .eq("disponibilidade", de).execute().data
        )

    def desfazer_reserva(animal_id, dono):
        if animal_id is None:
            return
        try:
            mudar_disponibilidade(
                animal_id, dono, regras.STATUS_ADOTADO, regras.STATUS_DISPONIVEL)
        except Exception as excecao:
            print("Erro ao desfazer a adoção:", excecao)

    def por_id(nome_tabela, chave, colunas, ids):
        if not ids:
            return {}
        linhas = tabela(nome_tabela).select(colunas).in_(chave, list(ids)).execute().data
        return {linha[chave]: linha for linha in linhas or []}

    @bp.route("/api/animais/<int:animal_id>/solicitacoes", methods=["POST"])
    @login_required
    def solicitar(animal_id):
        uid = usuario_id_logado()

        if not 0 < animal_id <= ID_ANIMAL_MAXIMO:
            return erro("Animal não encontrado.", 404)

        try:
            animal = buscar_animal(animal_id)

            if animal is None:
                return erro("Animal não encontrado.", 404)

            if animal["id_usuario_associado"] == uid:
                return erro("Você não pode solicitar a adoção do seu próprio animal.", 403)

            if animal["disponibilidade"] != regras.STATUS_DISPONIVEL:
                return erro("Esse animal não está mais disponível para adoção.", 409)

            criada = tabela(TABELA_SOLICITACOES).insert({
                "id_animal": animal_id,
                "id_interessado": uid,
                "id_anunciante": animal["id_usuario_associado"],
                "status": "PENDENTE",
            }).execute().data[0]

        except Exception as excecao:
            # 23505 = já existe (vale também para dois cliques simultâneos)
            if getattr(excecao, "code", None) == "23505":
                return erro("Você já enviou uma solicitação para este animal.", 409)

            return erro_servidor("solicitar adoção", excecao,
                                 "Não foi possível enviar sua solicitação.")

        return jsonify({
            "mensagem": "Solicitação enviada com sucesso!",
            "solicitacao": {"id": criada["id_solicitacao"], "status": criada["status"]},
        }), 201

    @bp.route("/api/solicitacoes-adocao")
    @login_required
    def listar():
        uid = usuario_id_logado()

        def buscar(coluna):
            return (
                tabela(TABELA_SOLICITACOES).select("*").eq(coluna, uid)
                .order("data_solicitacao", desc=True).execute().data or []
            )

        try:
            recebidas = buscar("id_anunciante")
            enviadas = buscar("id_interessado")
            todas = recebidas + enviadas

            animais = por_id(
                TABELA_ANIMAL, "id_animal", "id_animal, nome, telefone_contato",
                {s["id_animal"] for s in todas})

            usuarios = por_id(
                "usuarios", "id_usuario", "id_usuario, nome, telefone",
                {s[c] for s in todas for c in ("id_interessado", "id_anunciante")})

        except Exception as excecao:
            return erro_servidor("listar solicitações", excecao,
                                 "Não foi possível carregar as solicitações.")

        def item(s):
            return {
                "id": s["id_solicitacao"],
                "animal_id": s["id_animal"],
                "animal_nome": animais.get(s["id_animal"], {}).get("nome"),
                "interessado_nome": usuarios.get(s["id_interessado"], {}).get("nome"),
                "data": s["data_solicitacao"],
                "status": s["status"],
            }

        def item_enviado(s):
            dados = item(s)

            if s["status"] == "ACEITA":
                anunciante = usuarios.get(s["id_anunciante"], {})
                dados["anunciante_nome"] = anunciante.get("nome")
                # anúncio antigo, sem telefone próprio: usa o da conta
                dados["anunciante_telefone"] = (
                    animais.get(s["id_animal"], {}).get("telefone_contato")
                    or anunciante.get("telefone"))

            return dados

        return jsonify({
            "recebidas": [item(s) for s in recebidas],
            "enviadas": [item_enviado(s) for s in enviadas],
        }), 200

    @bp.route("/api/solicitacoes-adocao/<int:solicitacao_id>", methods=["PATCH"])
    @login_required
    def responder(solicitacao_id):
        uid = usuario_id_logado()
        dados = request.get_json(silent=True)
        novo = dados.get("status") if isinstance(dados, dict) else None

        if novo not in RESPOSTAS:
            return erro("Status inválido. Use ACEITA ou RECUSADA.", 400)

        if solicitacao_id >= 2 ** 63:
            return erro("Solicitação não encontrada.", 404)

        reservado = None    # animal marcado como ADOTADO nesta requisição

        try:
            linhas = (
                tabela(TABELA_SOLICITACOES).select("*")
                .eq("id_solicitacao", solicitacao_id).limit(1).execute().data
            )

            if not linhas:
                return erro("Solicitação não encontrada.", 404)

            if linhas[0]["id_anunciante"] != uid:
                return erro("Só o anunciante pode responder a esta solicitação.", 403)

            if linhas[0]["status"] != "PENDENTE":
                return erro("Essa solicitação já foi respondida.", 409)

            animal_id = linhas[0]["id_animal"]

            if novo == "ACEITA":
                # Marca como ADOTADO só se ainda estiver disponível (uma única
                # operação): assim só um pedido por animal pode ser aceito.
                if not mudar_disponibilidade(
                        animal_id, uid, regras.STATUS_DISPONIVEL, regras.STATUS_ADOTADO):
                    return erro("Esse animal não está mais disponível para adoção.", 409)

                reservado = animal_id

            # só muda se ainda estiver PENDENTE (em uma única operação)
            alteradas = (
                tabela(TABELA_SOLICITACOES).update({"status": novo})
                .eq("id_solicitacao", solicitacao_id)
                .eq("id_anunciante", uid)
                .eq("status", "PENDENTE").execute().data
            )

        except Exception as excecao:
            desfazer_reserva(reservado, uid)
            return erro_servidor("responder solicitação", excecao,
                                 "Não foi possível responder à solicitação.")

        if not alteradas:
            desfazer_reserva(reservado, uid)
            return erro("Essa solicitação já foi respondida.", 409)

        # Adotado: os outros pedidos pendentes deste animal são recusados
        if reservado:
            try:
                (tabela(TABELA_SOLICITACOES).update({"status": "RECUSADA"})
                 .eq("id_animal", reservado).eq("status", "PENDENTE").execute())
            except Exception as excecao:
                print("Erro ao recusar os demais pedidos:", excecao)

        return jsonify({
            "mensagem": f"Solicitação {novo.lower()}.",
            "solicitacao": {"id": solicitacao_id, "status": novo},
        }), 200

    return bp
