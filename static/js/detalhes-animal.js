
// ==========================================
// DETALHES DO ANIMAL - ADOTAPET
// ==========================================

(() => {
    "use strict";

    const IMAGEM_PADRAO = "/static/img/pet-placeholder.svg";

    const TEMPERAMENTOS = {
        calmo: "Calmo",
        agitado: "Agitado",
        brincalhao: "Brincalhão",
        carinhoso: "Carinhoso",
        independente: "Independente",
        timido: "Tímido",
        sociavel: "Sociável",
        amigavel: "Amigável"
    };

    let idDoAnimal = null;
    let animalAtual = null;

    // ==========================================
    // ELEMENTOS E AUXILIARES
    // ==========================================

    function elemento(id) {
        return document.getElementById(id);
    }

    function mostrarErro(texto) {
        const detalhe = elemento("detalhe-animal");
        const mensagem = elemento("mensagem-detalhe");

        if (detalhe) detalhe.hidden = true;

        if (mensagem) {
            mensagem.hidden = false;
            mensagem.classList.add("mensagem-erro-animais");
            mensagem.textContent = texto;
        }
    }

    function adicionarFato(lista, rotulo, valor) {
        if (!lista) return;

        const termo = document.createElement("dt");
        const descricao = document.createElement("dd");

        termo.textContent = rotulo;
        descricao.textContent =
            valor === null || valor === undefined || valor === ""
                ? "Não informado"
                : String(valor);

        lista.append(termo, descricao);
    }

    function simNaoTexto(valor) {
        if (valor === true || valor === "SIM" || valor === "sim") {
            return "Sim";
        }

        if (valor === false || valor === "NAO" || valor === "NÃO" ||
            valor === "nao" || valor === "não") {
            return "Não";
        }

        return "Não informado";
    }

    function limpar(el) {
        if (el) el.replaceChildren();
    }

    function texto(id, valor) {
        const el = elemento(id);
        if (el) el.textContent = valor ?? "";
    }

    // ==========================================
    // FOTOS
    // ==========================================

    function desenharFotos(animal) {
        const grande = elemento("foto-grande");
        const miniaturas = elemento("miniaturas");

        if (!grande) return;

        limpar(miniaturas);

        const fotos = Array.isArray(animal.fotos)
            ? animal.fotos
            : [];

        function trocarFoto(url, posicao) {
            grande.src = url || IMAGEM_PADRAO;
            grande.alt = `Foto ${posicao + 1} de ${animal.nome}`;
        }

        grande.onerror = function () {
            this.onerror = null;
            this.src = IMAGEM_PADRAO;
        };

        if (fotos.length === 0) {
            grande.src = IMAGEM_PADRAO;
            grande.alt = `${animal.nome} ainda não tem foto`;
            return;
        }

        function urlFoto(foto) {
            return typeof foto === "string" ? foto : foto?.url;
        }

        trocarFoto(urlFoto(fotos[0]), 0);

        if (!miniaturas || fotos.length <= 1) return;

        fotos.forEach((foto, posicao) => {
            const url = urlFoto(foto);

            if (!url) return;

            const botao = document.createElement("button");
            const imagem = document.createElement("img");

            botao.type = "button";
            botao.classList.add("miniatura");
            botao.setAttribute(
                "aria-label",
                `Ver foto ${posicao + 1}`
            );

            imagem.src = url;
            imagem.alt = "";
            imagem.onerror = () => {
                botao.hidden = true;
            };

            botao.appendChild(imagem);

            botao.addEventListener("click", () => {
                trocarFoto(url, posicao);
            });

            miniaturas.appendChild(botao);
        });
    }

    // ==========================================
    // RESUMO
    // ==========================================

    function desenharResumo(animal) {
        const selo = elemento("selo-status");
        const disponivel = animal.status === "DISPONIVEL";

        if (selo) {
            selo.textContent = disponivel
                ? "Disponível para adoção"
                : "Adotado";

            selo.classList.toggle("status-adotado", !disponivel);
        }

        texto("nome-animal", animal.nome);

        const fatos = elemento("fatos-animal");
        limpar(fatos);

        adicionarFato(
            fatos,
            "Espécie",
            animal.especie_rotulo || animal.especie
        );

        if (animal.raca) {
            adicionarFato(fatos, "Raça", animal.raca);
        }

        adicionarFato(fatos, "Idade", animal.idade_texto);
        adicionarFato(fatos, "Sexo", animal.sexo_rotulo || animal.sexo);

        if (animal.porte_rotulo || animal.porte) {
            adicionarFato(
                fatos,
                "Porte",
                animal.porte_rotulo || animal.porte
            );
        }

        adicionarFato(fatos, "Localização", animal.localizacao);
    }

    // ==========================================
    // DESCRIÇÃO
    // ==========================================

    function desenharTextos(animal) {
        texto("descricao-animal", animal.descricao);
    }

    // ==========================================
    // SAÚDE
    // ==========================================

    function desenharSaude(animal) {
        const lista = elemento("saude-animal");
        limpar(lista);

        adicionarFato(lista, "Vacinado", simNaoTexto(animal.vacinado));
        adicionarFato(lista, "Castrado", simNaoTexto(animal.castrado));
        adicionarFato(
            lista,
            "Alergias",
            simNaoTexto(animal.possui_alergia)
        );

        adicionarFato(
            lista,
            "Necessidades especiais",
            animal.necessidades_especiais || "Nenhuma informada"
        );
    }

    // ==========================================
    // PERSONALIDADE
    // ==========================================

    function desenharTemperamento(animal) {
        const bloco = elemento("bloco-temperamento");
        const area = elemento("temperamento-animal");

        limpar(area);

        const lista = Array.isArray(animal.temperamento)
            ? animal.temperamento
            : [];

        if (bloco) {
            bloco.hidden = lista.length === 0;
        }

        if (!area) return;

        lista.forEach(valor => {
            const selo = document.createElement("span");

            selo.classList.add("selo");

            selo.textContent =
                TEMPERAMENTOS[valor] ||
                String(valor).charAt(0).toUpperCase() +
                String(valor).slice(1);

            area.appendChild(selo);
        });
    }

    // ==========================================
    // CONVIVÊNCIA
    // ==========================================

    function desenharConvivencia(animal) {
        const lista = elemento("convivencia-animal");
        limpar(lista);

        adicionarFato(
            lista,
            "Crianças",
            simNaoTexto(animal.convive_criancas)
        );

        adicionarFato(
            lista,
            "Outros cães",
            simNaoTexto(animal.convive_caes)
        );

        adicionarFato(
            lista,
            "Outros gatos",
            simNaoTexto(animal.convive_gatos)
        );

        adicionarFato(
            lista,
            "Outros animais",
            simNaoTexto(animal.convive_outros_animais)
        );

        adicionarFato(
            lista,
            "Pessoas desconhecidas",
            simNaoTexto(animal.convive_desconhecidos)
        );
    }

    // ==========================================
    // ANUNCIANTE E AÇÕES DO DONO
    // ==========================================

    function desenharAnunciante(animal) {
        const doador = animal.doador || {};

        texto(
            "anunciante",
            doador.nome ? `Anunciado por ${doador.nome}` : ""
        );
    }

    function desenharAcoesDoDono(animal) {
        const acoes = elemento("acoes-dono");

        if (acoes) {
            acoes.hidden = !animal.eh_dono || animal.status !== "DISPONIVEL";
        }
    }

    // ==========================================
    // SOLICITAÇÃO DE ADOÇÃO
    // ==========================================

    function avisarSolicitacao(mensagem) {
        const area = elemento("mensagem-solicitacao");

        if (!area) return;

        area.textContent = mensagem;
        area.hidden = !mensagem;
    }

   function desenharAcoesAdocao(animal) {
    const acoes = elemento("acoes-adocao");
    const botao = elemento("botao-adotar");

    const disponivel = animal.status === "DISPONIVEL";

    if (acoes) {
        acoes.hidden = animal.eh_dono ||
            (!disponivel && animal.status_solicitacao !== "ACEITA");
    }

    if (!botao) return;

    botao.disabled = false;
    botao.textContent = "Quero adotar";

    avisarSolicitacao("");

    const status = animal.status_solicitacao;

    if (status === "PENDENTE") {
        botao.disabled = true;
        botao.textContent = "Solicitação enviada";

        avisarSolicitacao(
            "Aguardando a resposta do anunciante."
        );
    }

    if (status === "RECUSADA") {
        botao.disabled = true;
        botao.textContent = "Solicitação recusada";

        avisarSolicitacao(
            "O anunciante recusou sua solicitação."
        );
    }

    if (status === "ACEITA") {
        botao.disabled = true;
        botao.textContent = "Solicitação aceita";

        avisarSolicitacao(
            "Sua solicitação de adoção foi aceita!"
        );
    }
}
 async function solicitarAdocao() {
        const botao = elemento("botao-adotar");

        if (!botao || botao.disabled || !idDoAnimal) return;

        if (!animalAtual || animalAtual.eh_dono) return;

        if (animalAtual.status !== "DISPONIVEL") return;

        const confirmou = confirm(
            "Deseja enviar uma solicitação de adoção para este animal?"
        );

        if (!confirmou) return;

        botao.disabled = true;
        botao.textContent = "Enviando...";
        avisarSolicitacao("");

        try {
            const resposta = await fetch(
                `/api/animais/${idDoAnimal}/solicitacoes`,
                {
                    method: "POST",
                    headers: {
                        "Accept": "application/json"
                    }
                }
            );

            let dados = {};

            try {
                dados = await resposta.json();
            } catch (_) {
                // Resposta sem JSON.
            }

            if (resposta.status === 401) {
                avisarSolicitacao(
                    "Você precisa entrar na sua conta para solicitar a adoção."
                );
                return;
            }

            if (resposta.status === 404) {
                avisarSolicitacao(
                    "O envio de solicitações ainda não está disponível no sistema."
                );
                return;
            }

            if (!resposta.ok) {
                avisarSolicitacao(
                    dados.mensagem ||
                    dados.erro ||
                    "Não foi possível enviar sua solicitação."
                );
                return;
            }

            avisarSolicitacao(
                dados.mensagem || "Solicitação enviada com sucesso!"
            );

            botao.textContent = "Solicitação enviada";

        } catch (erro) {
            console.error("Erro ao solicitar adoção:", erro);

            avisarSolicitacao(
                "Não foi possível conectar ao servidor. Tente novamente."
            );

        } finally {
            if (botao.textContent === "Enviando...") {
                botao.disabled = false;
                botao.textContent = "Quero adotar";
            }
        }
    }

    // ==========================================
    // EXCLUIR ANÚNCIO
    // ==========================================

    function avisarAcao(mensagem) {
        const area = elemento("mensagem-acao");

        if (!area) return;

        area.textContent = mensagem;
        area.hidden = !mensagem;
    }

    async function chamarApi(url, opcoes) {
        avisarAcao("");

        try {
            const resposta = await fetch(url, opcoes);

            let dados = {};

            try {
                dados = await resposta.json();
            } catch (_) {
                // Resposta sem JSON.
            }

            if (!resposta.ok) {
                avisarAcao(
                    dados.mensagem ||
                    dados.erro ||
                    "Não foi possível concluir a ação."
                );

                return null;
            }

            return dados;

        } catch (erro) {
            console.error("Erro na chamada à API:", erro);

            avisarAcao(
                "Não foi possível conectar ao servidor. Tente novamente."
            );

            return null;
        }
    }

    async function excluirAnuncio() {
        if (!animalAtual || !animalAtual.eh_dono) return;

        const confirmou = confirm(
            "Excluir este anúncio de vez? Essa ação não pode ser desfeita."
        );

        if (!confirmou) return;

        const botao = elemento("botao-excluir");

        if (botao) botao.disabled = true;

        const dados = await chamarApi(
            `/api/animais/${idDoAnimal}`,
            {
                method: "DELETE",
                headers: {
                    "Accept": "application/json"
                }
            }
        );

        if (dados) {
            window.location.href = "/animais";
        } else if (botao) {
            botao.disabled = false;
        }
    }

    // ==========================================
    // DESENHAR ANIMAL COMPLETO
    // ==========================================

    function desenharAnimal(animal) {
        if (!animal || !animal.nome) {
            mostrarErro("Não foi possível encontrar os dados deste animal.");
            return;
        }

        animalAtual = animal;

       document.title = `${animal.nome} - AdotaPet`;

        desenharFotos(animal);
        desenharResumo(animal);
        desenharAnunciante(animal);
        desenharAcoesDoDono(animal);
        desenharAcoesAdocao(animal);
        desenharTextos(animal);
        desenharSaude(animal);
        desenharTemperamento(animal);
        desenharConvivencia(animal);

        const mensagem = elemento("mensagem-detalhe");
        const detalhe = elemento("detalhe-animal");

        if (mensagem) mensagem.hidden = true;
        if (detalhe) detalhe.hidden = false;
    }

    // ==========================================
    // CARREGAR ANIMAL
    // ==========================================

    async function carregarAnimal() {
        if (!/^\d+$/.test(idDoAnimal || "")) {
            mostrarErro("Animal não encontrado.");
            return;
        }

        try {
            const resposta = await fetch(
                `/api/animais/${idDoAnimal}`,
                {
                    headers: {
                        "Accept": "application/json"
                    }
                }
            );

            if (resposta.status === 404) {
                mostrarErro(
                    "Animal não encontrado. O anúncio pode ter sido removido."
                );
                return;
            }

            if (!resposta.ok) {
                throw new Error("Erro ao carregar o animal.");
            }

            const dados = await resposta.json();

            // Aceita tanto { animal: {...} } quanto o objeto direto.
            const animal = dados.animal || dados;

            desenharAnimal(animal);

        } catch (erro) {
            console.error("Erro ao carregar animal:", erro);

            mostrarErro(
                "Não foi possível carregar o animal. Tente novamente."
            );
        }
    }

    // ==========================================
    // INICIAR QUANDO O HTML ESTIVER CARREGADO
    // ==========================================

    function iniciar() {
        idDoAnimal = new URLSearchParams(
            window.location.search
        ).get("id");

        const botaoAdotar = elemento("botao-adotar");
        const botaoExcluir = elemento("botao-excluir");

        // Só registra o evento se o botão existir.
        if (botaoAdotar) {
            botaoAdotar.addEventListener(
                "click",
                solicitarAdocao
            );
        }

        if (botaoExcluir) {
            botaoExcluir.addEventListener(
                "click",
                excluirAnuncio
            );
        }

        carregarAnimal();
    }

    if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", iniciar);
    } else {
        iniciar();
    }
   
})();
