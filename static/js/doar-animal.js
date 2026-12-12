// ==========================================
// CADASTRAR ANIMAL - ADOTAPET
// ==========================================
//
// Envia o formulário para  POST /api/animais  (multipart/form-data):
//
//   dados -> JSON com os campos do animal (veja docs/API_ANIMAIS.md)
//   fotos -> os arquivos de imagem (até 5)
//
// O dono do anúncio NÃO é enviado: o servidor usa o usuário logado.

document.addEventListener("DOMContentLoaded", () => {

    const formulario = document.getElementById("formulario-doacao");
    const etapas = document.querySelectorAll(".etapa-formulario");
    const indicadores = document.querySelectorAll(".etapas-doacao .etapa");

    const botaoVoltar = document.getElementById("voltar-etapa");
    const botaoProxima = document.getElementById("proxima-etapa");
    const botaoFinalizar = document.getElementById("finalizar-cadastro");

    const campoFotos = document.getElementById("fotos");
    const previsualizacao = document.getElementById("previsualizacao-fotos");
    const mensagem = document.getElementById("mensagem-doacao");

    const campoEspecie = document.getElementById("especie");
    const campoRaca = document.getElementById("campo-raca");
    const entradaRaca = document.getElementById("raca");
    const sugestoesRaca = document.getElementById("sugestoes-raca");

    const idadeAnos = document.getElementById("idade_anos");
    const idadeMeses = document.getElementById("idade_meses");

    const LIMITE_FOTOS = 5;
    const TAMANHO_MAXIMO = 5 * 1024 * 1024;
    const TIPOS_ACEITOS = ["image/jpeg", "image/png", "image/webp"];

    // Usado só se /api/animais/opcoes não responder
    const ESPECIES_SEM_RACA = ["peixe", "tartaruga", "reptil"];

    let etapaAtual = 0;
    let urlsFotos = [];
    let opcoes = null;
    let enviando = false;


    // ==========================================
    // MENSAGEM NA TELA
    // ==========================================

    function mostrarMensagem(texto, tipo) {

        mensagem.textContent = texto;
        mensagem.classList.toggle("sucesso", tipo === "sucesso");
        mensagem.hidden = false;
    }

    function limparMensagem() {

        mensagem.hidden = true;
        mensagem.textContent = "";
    }


    // ==========================================
    // ETAPAS
    // ==========================================

    function mostrarEtapa(indice) {

        etapas.forEach((etapa, i) => {
            etapa.hidden = i !== indice;
        });

        indicadores.forEach((indicador, i) => {
            indicador.classList.toggle("ativa", i === indice);
            indicador.classList.toggle("concluida", i < indice);

            if (i === indice) {
                indicador.setAttribute("aria-current", "step");
            } else {
                indicador.removeAttribute("aria-current");
            }
        });

        botaoVoltar.disabled = indice === 0;
        botaoProxima.hidden = indice === etapas.length - 1;
        botaoFinalizar.hidden = indice !== etapas.length - 1;

        etapaAtual = indice;

        window.scrollTo({
            top: 0,
            behavior: "smooth"
        });
    }

    // A idade é digitada em anos e meses e enviada à API em MESES.
    // Retorna o total de meses, ou null se estiver inválida.
    function lerIdade() {

        const anos = Number(idadeAnos.value || 0);
        const meses = Number(idadeMeses.value || 0);

        if (!Number.isInteger(anos) || !Number.isInteger(meses)) {
            return null;
        }

        if (anos < 0 || meses < 0 || meses > 11) {
            return null;
        }

        const total = anos * 12 + meses;

        return total >= 1 && total <= 1200 ? total : null;
    }

    [idadeAnos, idadeMeses].forEach(campo => {
        campo.addEventListener("input", () => {
            idadeAnos.setCustomValidity("");
        });
    });

    function validarEtapa(indice) {

        // Em ordem de tela: campos obrigatórios + idade
        const campos = etapas[indice].querySelectorAll(
            "input[required], select[required], textarea[required], #idade_anos"
        );

        for (const campo of campos) {

            if (campo === idadeAnos) {

                if (lerIdade() === null) {
                    mostrarEtapa(indice);
                    idadeAnos.setCustomValidity(
                        "Informe a idade em anos e/ou meses (mínimo 1 mês; meses de 0 a 11)."
                    );
                    idadeAnos.reportValidity();
                    idadeAnos.focus();
                    return false;
                }

                continue;
            }

            if (!campo.checkValidity()) {
                mostrarEtapa(indice);
                campo.reportValidity();
                campo.focus();
                return false;
            }
        }

        return true;
    }

    function validarEtapasAnteriores(indiceDestino) {

        for (let i = 0; i < indiceDestino; i++) {
            if (!validarEtapa(i)) {
                return false;
            }
        }

        return true;
    }

    botaoProxima.addEventListener("click", () => {

        if (!validarEtapa(etapaAtual)) {
            return;
        }

        if (etapaAtual < etapas.length - 1) {
            mostrarEtapa(etapaAtual + 1);
        }
    });

    botaoVoltar.addEventListener("click", () => {

        if (etapaAtual > 0) {
            mostrarEtapa(etapaAtual - 1);
        }
    });

    // Permite clicar diretamente nos indicadores das etapas.
    indicadores.forEach((indicador, indice) => {

        indicador.addEventListener("click", () => {

            // Ao voltar, não precisa validar.
            if (indice <= etapaAtual) {
                mostrarEtapa(indice);
                return;
            }

            // Ao avançar, verifica as etapas anteriores.
            if (validarEtapasAnteriores(indice)) {
                mostrarEtapa(indice);
            }
        });
    });

    // Enter dentro de um campo não envia o formulário: só avança.
    formulario.addEventListener("keydown", (evento) => {

        if (evento.key !== "Enter" || evento.target.tagName !== "INPUT") {
            return;
        }

        evento.preventDefault();

        if (etapaAtual < etapas.length - 1) {
            botaoProxima.click();
        }
    });


    // ==========================================
    // RAÇA (SUGESTÕES POR ESPÉCIE)
    // ==========================================

    function especieAceitaRaca(especie) {

        if (opcoes) {

            const info = opcoes.especies.find(e => e.valor === especie);

            return !info || info.aceita_raca;
        }

        return !ESPECIES_SEM_RACA.includes(especie);
    }

    function atualizarRaca() {

        const especie = campoEspecie.value;
        const aceita = especieAceitaRaca(especie);

        // Peixe, tartaruga e réptil: raça não se aplica.
        campoRaca.hidden = !aceita;

        if (!aceita) {
            entradaRaca.value = "";
        }

        sugestoesRaca.innerHTML = "";

        const lista = (opcoes && opcoes.racas[especie]) || [];

        lista.forEach(nome => {
            const opcao = document.createElement("option");
            opcao.value = nome;
            sugestoesRaca.appendChild(opcao);
        });
    }

    campoEspecie.addEventListener("change", atualizarRaca);

    async function carregarOpcoes() {

        try {

            const resposta = await fetch("/api/animais/opcoes");

            if (resposta.ok) {
                opcoes = await resposta.json();
            }

        } catch (erro) {
            // Sem as sugestões o campo continua funcionando como texto livre.
            console.error("Erro ao carregar opções:", erro);
        }

        atualizarRaca();
    }


    // ==========================================
    // FOTOS
    // ==========================================

    function limparPrevisualizacao() {

        urlsFotos.forEach(url => URL.revokeObjectURL(url));
        urlsFotos = [];
        previsualizacao.innerHTML = "";
    }

    function recusarFotos(texto) {

        campoFotos.value = "";
        limparPrevisualizacao();
        mostrarMensagem(texto);
    }

    campoFotos.addEventListener("change", () => {

        limparPrevisualizacao();
        limparMensagem();

        const arquivos = Array.from(campoFotos.files);

        if (arquivos.length > LIMITE_FOTOS) {
            recusarFotos(`Você pode selecionar no máximo ${LIMITE_FOTOS} fotos.`);
            return;
        }

        for (const arquivo of arquivos) {

            if (!TIPOS_ACEITOS.includes(arquivo.type)) {
                recusarFotos("Selecione apenas fotos JPG, PNG ou WEBP.");
                return;
            }

            if (arquivo.size > TAMANHO_MAXIMO) {
                recusarFotos("Cada foto deve ter no máximo 5 MB.");
                return;
            }
        }

        arquivos.forEach((arquivo, posicao) => {

            const imagem = document.createElement("img");
            const url = URL.createObjectURL(arquivo);

            urlsFotos.push(url);

            imagem.src = url;
            imagem.alt = posicao === 0
                ? "Pré-visualização da foto principal"
                : `Pré-visualização da foto ${posicao + 1}`;
            imagem.classList.add("foto-preview");

            if (posicao === 0) {
                imagem.classList.add("foto-principal");
            }

            previsualizacao.appendChild(imagem);
        });
    });


    // ==========================================
    // MONTAR OS DADOS PARA A API
    // ==========================================

    function texto(id) {
        return document.getElementById(id).value.trim();
    }

    // "sim" -> true | "nao" -> false | "nao_sei" -> null
    function simNao(id) {

        const valor = document.getElementById(id).value;

        if (valor === "sim") return true;
        if (valor === "nao") return false;

        return null;
    }

    function coletarDados() {

        const dados = {
            nome: texto("nome"),
            especie: texto("especie"),
            raca: campoRaca.hidden ? "" : texto("raca"),
            idade: lerIdade(),                   // a API recebe em MESES
            sexo: texto("sexo"),
            porte: texto("porte"),
            cidade: texto("cidade"),
            estado: texto("estado"),
            telefone_contato: texto("telefone_contato").replace(/\D/g, ""),
            descricao: texto("descricao"),

            vacinado: simNao("vacinado"),
            castrado: simNao("castrado"),
            possui_alergia: simNao("possui_alergia"),
            necessidades_especiais: texto("necessidades_especiais"),

            temperamento: Array.from(
                document.querySelectorAll('input[name="temperamento"]:checked')
            ).map(campo => campo.value)
        };

        [
            "convive_criancas",
            "convive_caes",
            "convive_gatos",
            "convive_outros_animais",
            "convive_desconhecidos"
        ].forEach(campo => {
            dados[campo] = simNao(campo);
        });

        return dados;
    }


    // ==========================================
    // MOSTRAR O ERRO NO CAMPO CERTO
    // ==========================================

    // campo da API -> elemento da tela
    function elementoDoCampo(campo) {

        if (campo === "idade") return idadeAnos;

        if (campo === "temperamento") {
            return document.querySelector('input[name="temperamento"]');
        }

        return document.getElementById(campo);
    }

    function irParaCampo(campo) {

        const elemento = elementoDoCampo(campo);

        if (!elemento) {
            return;
        }

        const secao = elemento.closest(".etapa-formulario");
        const indice = Array.from(etapas).indexOf(secao);

        if (indice >= 0) {
            mostrarEtapa(indice);
            elemento.focus();
        }
    }


    // ==========================================
    // ENVIAR
    // ==========================================

    formulario.addEventListener("submit", async (evento) => {

        evento.preventDefault();

        if (enviando) {
            return;
        }

        limparMensagem();

        for (let i = 0; i < etapas.length; i++) {
            if (!validarEtapa(i)) {
                return;
            }
        }

        const corpo = new FormData();

        corpo.append("dados", JSON.stringify(coletarDados()));

        Array.from(campoFotos.files).forEach(arquivo => {
            corpo.append("fotos", arquivo);
        });

        enviando = true;
        botaoFinalizar.disabled = true;
        botaoFinalizar.textContent = "Cadastrando...";

        try {

            // Não definir Content-Type: o navegador coloca o correto
            // (multipart com o "boundary").
            const resposta = await fetch("/api/animais", {
                method: "POST",
                body: corpo
            });

            let resultado = {};

            try {
                resultado = await resposta.json();
            } catch (erro) {
                // resposta sem JSON: segue com a mensagem padrão
            }

            // ---------- cadastrado ----------
            if (resposta.ok) {

                mostrarMensagem(
                    resultado.mensagem || "Animal cadastrado!",
                    "sucesso"
                );

                window.location.href = `/detalhe?id=${resultado.id}`;

                return;
            }

            // ---------- não está logado ----------
            if (resposta.status === 401) {

                mostrarMensagem(
                    "Sua sessão expirou. Entre novamente para cadastrar o animal."
                );

                setTimeout(() => {
                    window.location.href =
                        "/login?proximo=" + encodeURIComponent("/doar-animal");
                }, 1800);

                return;
            }

            // ---------- erro de validação / servidor ----------
            mostrarMensagem(
                resultado.mensagem || "Não foi possível cadastrar o animal."
            );

            if (resultado.erros) {
                irParaCampo(Object.keys(resultado.erros)[0]);
            }

        } catch (erro) {

            console.error("Erro ao cadastrar animal:", erro);

            mostrarMensagem(
                "Não foi possível conectar ao servidor. Tente novamente."
            );

        } finally {

            enviando = false;
            botaoFinalizar.disabled = false;
            botaoFinalizar.textContent = "Cadastrar animal";
        }
    });

    window.addEventListener("pagehide", limparPrevisualizacao);

    mostrarEtapa(0);
    carregarOpcoes();

});
