"""
Testes das regras de validação (não precisam de internet, Flask nem Supabase).

Como rodar, na pasta do projeto:

    python -m unittest discover -s tests -v
"""

import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

import rule
import rule_animal as regras


class TestEmail(unittest.TestCase):

    def test_validos(self):
        for email in (
            "ana@gmail.com", "ana.souza@empresa.com.br", "a+tag@sub.dominio.org",
            "x_y-z@meu-site.io", "  ana@gmail.com  ", "user@xn--d1acufc.xn--p1ai",
            "a" * 64 + "@teste.com",
        ):
            self.assertTrue(rule.email_valido(email), email)

    def test_invalidos(self):
        for email in (
            "", "   ", "ana", "ana@", "@gmail.com", "ana@gmail", "ana@@gmail.com",
            "ana@gmail..com", ".ana@gmail.com", "ana.@gmail.com", "an..a@gmail.com",
            "ana @gmail.com", "ana@-gmail.com", "ana@gmail-.com", "ana@gmail.c",
            "ana@gmail.123", "ana@localhost", "ana@[127.0.0.1]", "á@gmail.com",
            "ana@gmail.com\nbcc:x@y.com", "a" * 65 + "@teste.com",
            "a@" + "b" * 64 + ".com", "a@" + ("b" * 60 + ".") * 5 + "com",
        ):
            self.assertFalse(rule.email_valido(email), repr(email))

    def test_tipos_estranhos_nao_quebram(self):
        for valor in (None, 123, [], {}, True):
            self.assertFalse(rule.email_valido(valor))
            self.assertEqual(rule.normalizar_email(valor), "")

    def test_normalizar(self):
        self.assertEqual(rule.normalizar_email("  Ana@Gmail.COM "), "ana@gmail.com")


class TestSenha(unittest.TestCase):

    def test_minimo_6_caracteres(self):
        self.assertFalse(rule.senha_valida("12345"))
        self.assertTrue(rule.senha_valida("123456"))
        self.assertIn("pelo menos 6", rule.mensagem_senha("abc"))

    def test_vazia_ou_so_espacos(self):
        for senha in ("", "      ", None, 123456):
            self.assertFalse(rule.senha_valida(senha))
            self.assertEqual(rule.mensagem_senha(senha), "Digite uma senha.")

    def test_maximo_72_bytes(self):
        self.assertTrue(rule.senha_valida("a" * 72))
        self.assertFalse(rule.senha_valida("a" * 73))
        self.assertFalse(rule.senha_valida("é" * 37))        # 74 bytes


class TestTelefoneENome(unittest.TestCase):

    def test_telefone(self):
        self.assertTrue(rule.telefone_valido("(81) 99999-8888"))
        self.assertFalse(rule.telefone_valido("9999-8888"))
        self.assertFalse(rule.telefone_valido(81999998888))

    def test_nome(self):
        self.assertTrue(rule.nome_valido("Ana Souza"))
        self.assertFalse(rule.nome_valido("Ana"))
        self.assertFalse(rule.nome_valido(None))


BASE = {
    "nome": "Thor", "especie": "cachorro", "idade": 30, "cidade": "Recife",
    "estado": "PE", "descricao": "Dócil", "telefone_contato": "81999998888",
}


class TestCadastroAnimal(unittest.TestCase):

    def validar(self, **extra):
        return regras.validar_animal({**BASE, **extra})

    def test_minimo_valido(self):
        campos, erros = self.validar()
        self.assertEqual(erros, {})
        self.assertEqual(campos["sexo"], "nao_informado")
        self.assertIsNone(campos["porte"])
        self.assertIsNone(campos["vacinado"])

    def test_obrigatorios(self):
        _, erros = regras.validar_animal({})
        self.assertEqual(
            set(erros), {"nome", "especie", "idade", "cidade", "estado", "descricao",
                          "telefone_contato"}
        )

    def test_telefone_contato(self):
        for valor in ("81999998888", "(81) 99999-8888", "8133334444"):
            self.assertEqual(self.validar(telefone_contato=valor)[1], {}, valor)

        for valor in (None, "", "999998888", "00999998888", "81899998888",
                      "81999998888a", 81999998888):
            self.assertIn("telefone_contato",
                          self.validar(telefone_contato=valor)[1], repr(valor))

    def test_campos_proibidos_sao_ignorados(self):
        campos, _ = self.validar(usuario_id=99, id=5, status="ADOTADO", criado_em="x")
        for campo in ("usuario_id", "id", "status", "criado_em"):
            self.assertNotIn(campo, campos)

    def test_acentos_e_maiusculas_nas_opcoes(self):
        campos, erros = self.validar(especie="Réptil", sexo="Fêmea", porte="MÉDIO")
        self.assertEqual(erros, {})
        self.assertEqual(
            (campos["especie"], campos["sexo"], campos["porte"]),
            ("reptil", "femea", "medio"),
        )

    def test_raca_nao_se_aplica(self):
        for especie in ("peixe", "tartaruga", "reptil"):
            campos, _ = self.validar(especie=especie, raca="Qualquer")
            self.assertIsNone(campos["raca"])
        campos, _ = self.validar(especie="gato", raca="  Siamês ")
        self.assertEqual(campos["raca"], "Siamês")

    def test_sim_nao_nao_sei(self):
        campos, erros = self.validar(
            vacinado="sim", castrado="não", convive_gatos="nao_sei",
            convive_caes=True, convive_criancas=False,
        )
        self.assertEqual(erros, {})
        self.assertIs(campos["vacinado"], True)
        self.assertIs(campos["castrado"], False)
        self.assertIsNone(campos["convive_gatos"])
        self.assertIs(campos["convive_caes"], True)
        self.assertIs(campos["convive_criancas"], False)
        self.assertIn("vacinado", self.validar(vacinado="talvez")[1])

    def test_saude_so_com_o_que_o_banco_guarda(self):
        campos, erros = self.validar(
            possui_alergia="sim", necessidades_especiais="  Usa remédio  "
        )
        self.assertEqual(erros, {})
        self.assertIs(campos["possui_alergia"], True)
        self.assertEqual(campos["necessidades_especiais"], "Usa remédio")

        campos, _ = self.validar(possui_alergia="nao", necessidades_especiais="   ")
        self.assertIs(campos["possui_alergia"], False)
        self.assertIsNone(campos["necessidades_especiais"])        # vazio = nada informado

        self.assertIn("possui_alergia", self.validar(possui_alergia="talvez")[1])
        self.assertIn(
            "necessidades_especiais",
            self.validar(necessidades_especiais="x" * 501)[1],
        )

    def test_campos_sem_coluna_no_banco_sao_ignorados(self):
        # histórico, detalhe de alergia, tratamento e medicamentos não têm
        # coluna nas tabelas: se passassem, o banco recusaria o cadastro
        campos, erros = self.validar(
            historico="x", alergias="frango", faz_tratamento=True,
            tratamento="x", usa_medicamento=True, medicamentos="y",
            possui_necessidades_especiais=True,
        )
        self.assertEqual(erros, {})
        for campo in (
            "historico", "alergias", "faz_tratamento", "tratamento",
            "usa_medicamento", "medicamentos", "possui_necessidades_especiais",
        ):
            self.assertNotIn(campo, campos)

    def test_idade(self):
        self.assertEqual(self.validar(idade="18")[0]["idade"], 18)
        self.assertEqual(self.validar(idade=18.0)[0]["idade"], 18)
        for ruim in (0, -1, 1201, "abc", 1.5, True, None, []):
            self.assertIn("idade", self.validar(idade=ruim)[1], ruim)

    def test_idade_texto(self):
        self.assertEqual(regras.idade_texto(1), "1 mês")
        self.assertEqual(regras.idade_texto(5), "5 meses")
        self.assertEqual(regras.idade_texto(12), "1 ano")
        self.assertEqual(regras.idade_texto(24), "2 anos")
        self.assertEqual(regras.idade_texto(30), "2 anos e 6 meses")
        self.assertEqual(regras.idade_texto(13), "1 ano e 1 mês")

    def test_temperamento(self):
        campos, erros = self.validar(temperamento=["Calmo", "brincalhão", "calmo"])
        self.assertEqual(erros, {})
        self.assertEqual(campos["temperamento"], ["calmo", "brincalhao"])
        self.assertIn("temperamento", self.validar(temperamento=["bravo"])[1])
        self.assertIn("temperamento", self.validar(temperamento="calmo")[1])

    def test_estado(self):
        self.assertEqual(self.validar(estado="pe")[0]["estado"], "PE")
        self.assertIn("estado", self.validar(estado="ZZ")[1])
        self.assertIn("estado", self.validar(estado="Pernambuco")[1])

    def test_textos_limpos_e_limitados(self):
        campos, _ = self.validar(nome="  Thor   Jr  ", descricao="a\x00b\x07c")
        self.assertEqual(campos["nome"], "Thor Jr")
        self.assertEqual(campos["descricao"], "abc")
        self.assertIn("nome", self.validar(nome="x" * 81)[1])
        self.assertIn("descricao", self.validar(descricao="   ")[1])
        self.assertIn("nome", self.validar(nome=123)[1])

    def test_parcial_so_valida_o_que_veio(self):
        campos, erros = regras.validar_animal({"nome": "Novo"}, parcial=True)
        self.assertEqual((campos, erros), ({"nome": "Novo"}, {}))
        _, erros = regras.validar_animal({"idade": 0}, parcial=True)
        self.assertIn("idade", erros)
        campos, _ = regras.validar_animal(
            {"especie": "peixe"}, parcial=True, especie_atual="gato"
        )
        self.assertIsNone(campos["raca"])

    def test_dados_que_nao_sao_objeto(self):
        for dados in (None, [], "x", 5):
            self.assertIn("geral", regras.validar_animal(dados)[1])


class TestFiltros(unittest.TestCase):

    def ler(self, **args):
        return regras.ler_filtros(args)

    def test_padroes(self):
        filtros, erros = self.ler()
        self.assertEqual(erros, {})
        self.assertEqual((filtros["pagina"], filtros["por_pagina"]), (1, 12))

    def test_valores_validos(self):
        filtros, erros = self.ler(
            especie="Gato", sexo="femea", porte="pequeno", cidade="Recife",
            estado="pe", castrado="sim", vacinado="nao", convive_criancas="sim",
            convive_caes="nao", convive_gatos="sim", necessidades_especiais="sim",
            temperamento="calmo, Carinhoso", raca="Siamês",
        )
        self.assertEqual(erros, {})
        self.assertEqual(filtros["especie"], "gato")
        self.assertEqual(filtros["estado"], "PE")
        self.assertIs(filtros["castrado"], True)
        self.assertIs(filtros["vacinado"], False)
        self.assertIs(filtros["possui_necessidades_especiais"], True)
        self.assertEqual(filtros["temperamento"], ["calmo", "carinhoso"])

    def test_todos_e_vazio_sao_sem_filtro(self):
        filtros, erros = self.ler(especie="todos", sexo="", castrado="qualquer")
        self.assertEqual(erros, {})
        for campo in ("especie", "sexo", "castrado"):
            self.assertNotIn(campo, filtros)

    def test_invalidos(self):
        for args in (
            {"especie": "dragao"}, {"sexo": "x"}, {"porte": "gigante"},
            {"estado": "ZZ"}, {"castrado": "talvez"}, {"faixa_idade": "velho"},
            {"idade_min": "abc"}, {"idade_max": "-1"}, {"temperamento": "bravo"},
            {"pagina": "0"}, {"por_pagina": "51"},
        ):
            self.assertTrue(self.ler(**args)[1], args)

    def test_faixas_de_idade(self):
        filtros, _ = self.ler(faixa_idade="filhote")
        self.assertEqual((filtros.get("idade_min"), filtros["idade_max"]), (None, 11))
        filtros, _ = self.ler(faixa_idade="idoso")
        self.assertEqual((filtros["idade_min"], filtros.get("idade_max")), (96, None))
        filtros, _ = self.ler(faixa_idade="jovem", idade_min="20", idade_max="60")
        self.assertEqual((filtros["idade_min"], filtros["idade_max"]), (20, 35))

    def test_busca_de_texto_nao_vira_comando(self):
        # vírgula, parênteses, curingas e pontos mudariam o filtro no banco
        filtros, _ = self.ler(q="zzz,nome.ilike.%)(*")
        self.assertEqual(filtros["q"], "zzznomeilike")
        filtros, _ = self.ler(q="%%__")
        self.assertNotIn("q", filtros)
        filtros, _ = self.ler(cidade="São José-do_Rio")
        self.assertEqual(filtros["cidade"], "São José-doRio")


class TestFotos(unittest.TestCase):

    def test_detecta_pelo_conteudo(self):
        self.assertEqual(regras.detectar_imagem(b"\xff\xd8\xff\xe0abc"), ("image/jpeg", "jpg"))
        self.assertEqual(regras.detectar_imagem(b"\x89PNG\r\n\x1a\nxxx"), ("image/png", "png"))
        self.assertEqual(regras.detectar_imagem(b"RIFF\0\0\0\0WEBPxxx"), ("image/webp", "webp"))

    def test_recusa_o_que_nao_e_imagem(self):
        for conteudo in (b"", b"MZ\x90\x00", b"<svg onload=alert(1)>", b"GIF89a", b"%PDF-1.4"):
            self.assertEqual(regras.detectar_imagem(conteudo), (None, None))


class TestOpcoes(unittest.TestCase):

    def test_conforme_o_combinado(self):
        self.assertEqual(
            regras.ESPECIES_VALORES,
            ("cachorro", "gato", "coelho", "ave", "peixe", "tartaruga",
             "reptil", "roedor", "outro"),
        )
        self.assertEqual(
            regras.TEMPERAMENTOS_VALORES,
            ("calmo", "agitado", "brincalhao", "carinhoso", "independente",
             "timido", "sociavel", "amigavel"),
        )
        self.assertEqual(regras.STATUS, ("DISPONIVEL", "ADOTADO"))
        self.assertEqual(len(regras.ESTADOS), 27)

    def test_codigo_so_grava_colunas_que_existem_no_banco(self):
        """Colunas reais das tabelas (conforme o diagrama do banco)."""

        colunas_animal = {
            "id_animal", "id_usuario_associado", "nome", "especie", "raca",
            "idade", "sexo", "porte", "localizacao", "descricao",
            "disponibilidade", "telefone_contato",
        }
        colunas_especificacoes = {
            "id_especificacao_animal", "id_animal", "vacinado", "castrado",
            "alergia", "necessidade_especial", "temperamento",
        }

        gravadas_em_animal = (
            set(regras.COLUNAS_ANIMAL)
            | {"raca", "porte", "localizacao", "disponibilidade", "id_usuario_associado"}
        )

        self.assertTrue(gravadas_em_animal <= colunas_animal, gravadas_em_animal - colunas_animal)

        gravadas_em_especificacoes = (
            set(regras.COLUNAS_ESPECIFICACOES.values()) | {"temperamento"}
        )

        self.assertTrue(
            gravadas_em_especificacoes <= colunas_especificacoes,
            gravadas_em_especificacoes - colunas_especificacoes,
        )

    def test_status(self):
        self.assertEqual(regras.STATUS_DISPONIVEL, "DISPONIVEL")
        self.assertEqual(regras.STATUS_ADOTADO, "ADOTADO")


class TestTraducaoParaOBanco(unittest.TestCase):

    def test_localizacao(self):
        self.assertEqual(regras.montar_localizacao("Recife", "PE"), "Recife - PE")
        self.assertEqual(regras.dividir_localizacao("Recife - PE"), ("Recife", "PE"))
        self.assertEqual(
            regras.dividir_localizacao("Rio - de - Janeiro - RJ"),
            ("Rio - de - Janeiro", "RJ"),
        )
        # texto antigo, sem sigla, não quebra
        self.assertEqual(regras.dividir_localizacao("Caruaru"), ("Caruaru", None))
        self.assertEqual(regras.dividir_localizacao("Recife - XX"), ("Recife - XX", None))
        self.assertEqual(regras.dividir_localizacao(None), (None, None))
        self.assertEqual(regras.dividir_localizacao("   "), (None, None))

    def test_temperamento_e_convivencia_no_mesmo_texto(self):
        self.assertEqual(
            regras.codificar_temperamento(
                ["calmo", "carinhoso"],
                {"convive_criancas": True, "convive_gatos": False, "convive_caes": None},
            ),
            "calmo,carinhoso,criancas_sim,gatos_nao",
        )
        self.assertIsNone(regras.codificar_temperamento([], {}))
        self.assertIsNone(
            regras.codificar_temperamento(None, {"convive_caes": None})
        )

        temperamentos, convivencia = regras.decodificar_temperamento(
            "calmo,carinhoso,criancas_sim,gatos_nao"
        )
        self.assertEqual(temperamentos, ["calmo", "carinhoso"])
        self.assertEqual(
            convivencia,
            {
                "convive_criancas": True, "convive_caes": None,
                "convive_gatos": False, "convive_outros_animais": None,
                "convive_desconhecidos": None,
            },
        )

        # valor antigo digitado à mão: aproveita o que reconhece
        temperamentos, convivencia = regras.decodificar_temperamento(
            "Calmo; Brincalhão / xyz, outros animais_sim"
        )
        self.assertEqual(temperamentos, ["calmo", "brincalhao"])
        self.assertIs(convivencia["convive_outros_animais"], True)

        self.assertEqual(regras.decodificar_temperamento(None)[0], [])

    def test_nenhum_trecho_do_texto_contem_outro(self):
        """Os filtros usam "contém" (ilike %x%): nada pode ser parte de outra opção."""

        tokens = list(regras.TEMPERAMENTOS_VALORES)

        for campo, _ in regras.TOKENS_CONVIVENCIA:
            tokens.append(regras.token_convivencia(campo, True))
            tokens.append(regras.token_convivencia(campo, False))

        for a in tokens:
            for b in tokens:
                if a != b:
                    self.assertNotIn(a, b, (a, b))

    def test_para_banco_cadastro(self):
        campos, erros = regras.validar_animal({
            "nome": "Nemo", "especie": "peixe", "idade": 6, "cidade": "Recife",
            "estado": "pe", "descricao": "Calmo", "raca": "Beta",
            "telefone_contato": "81999998888",
            "possui_alergia": "sim", "necessidades_especiais": "Cego",
            "temperamento": ["calmo", "amigavel"], "convive_criancas": "sim",
            "convive_gatos": "nao",
        })
        self.assertEqual(erros, {})

        animal, especificacoes = regras.para_banco(campos)

        # animal: raça e porte nunca vão como NULL (as colunas não aceitam)
        self.assertEqual(animal["raca"], "")
        self.assertEqual(animal["porte"], "")
        self.assertEqual(animal["localizacao"], "Recife - PE")
        self.assertEqual(animal["idade"], 6)
        self.assertNotIn("cidade", animal)
        self.assertNotIn("estado", animal)

        # especificacoes_animal: nomes reais das colunas
        self.assertEqual(
            especificacoes,
            {
                "vacinado": None, "castrado": None, "alergia": True,
                "necessidade_especial": "Cego",
                "temperamento": "calmo,amigavel,criancas_sim,gatos_nao",
            },
        )

    def test_para_banco_atualizacao_parcial(self):
        self.assertEqual(
            regras.para_banco({"cidade": "Olinda"}, "Recife - PE"),
            ({"localizacao": "Olinda - PE"}, {}),
        )
        self.assertEqual(
            regras.para_banco({"estado": "SP"}, "Recife - PE"),
            ({"localizacao": "Recife - SP"}, {}),
        )
        self.assertEqual(
            regras.para_banco({"castrado": True}),
            ({}, {"castrado": True}),
        )
        # temperamento e convivência dividem a coluna: mudar um mantém o outro
        self.assertEqual(
            regras.para_banco(
                {"convive_caes": True}, temperamento_atual="calmo,criancas_sim"
            ),
            ({}, {"temperamento": "calmo,criancas_sim,caes_sim"}),
        )
        self.assertEqual(
            regras.para_banco(
                {"temperamento": ["timido"]},
                temperamento_atual="calmo,criancas_sim",
            ),
            ({}, {"temperamento": "timido,criancas_sim"}),
        )
        self.assertEqual(
            regras.para_banco(
                {"convive_criancas": None}, temperamento_atual="criancas_sim"
            ),
            ({}, {"temperamento": None}),
        )
        # localização antiga sem sigla: troca só o que veio
        self.assertEqual(
            regras.para_banco({"estado": "PE"}, "Caruaru"),
            ({"localizacao": "Caruaru - PE"}, {}),
        )


if __name__ == "__main__":
    unittest.main()
