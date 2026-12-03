
document.addEventListener("DOMContentLoaded", () => {

    const formulario = document.getElementById("formulario-doacao");
    const etapas = document.querySelectorAll(".etapa-formulario");
    const indicadores = document.querySelectorAll(".etapas-doacao .etapa");

    const botaoVoltar = document.getElementById("voltar-etapa");
    const botaoProxima = document.getElementById("proxima-etapa");
    const botaoFinalizar = document.getElementById("finalizar-cadastro");

    const campoFotos = document.getElementById("fotos");
    const previsualizacao = document.getElementById("previsualizacao-fotos");

    const LIMITE_FOTOS = 5;
    const TAMANHO_MAXIMO = 5 * 1024 * 1024;

    let etapaAtual = 0;
    let urlsFotos = [];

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

    function validarEtapa(indice) {
        const campos = etapas[indice].querySelectorAll(
            "input[required], select[required], textarea[required]"
        );

        for (const campo of campos) {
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

    // Permite clicar diretamente nos quadradinhos das etapas.
    indicadores.forEach((indicador, indice) => {
        indicador.addEventListener("click", () => {

            // Ao voltar, não precisa validar as etapas seguintes.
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

    // "Não sei informar" não pode ser marcado junto com outras opções.
    const opcaoNaoSei = document.getElementById("convivencia-nao-sei");
    const opcoesConvivencia = document.querySelectorAll(
        'input[name="convivencia"]'
    );

    if (opcaoNaoSei) {
        opcoesConvivencia.forEach(opcao => {
            opcao.addEventListener("change", () => {

                if (opcao === opcaoNaoSei && opcao.checked) {
                    opcoesConvivencia.forEach(outraOpcao => {
                        if (outraOpcao !== opcaoNaoSei) {
                            outraOpcao.checked = false;
                        }
                    });
                } else if (opcao.checked) {
                    opcaoNaoSei.checked = false;
                }

            });
        });
    }

    function limparPrevisualizacao() {
        urlsFotos.forEach(url => URL.revokeObjectURL(url));
        urlsFotos = [];
        previsualizacao.innerHTML = "";
    }

    // Pré-visualização das fotos.
    campoFotos.addEventListener("change", () => {

        limparPrevisualizacao();

        const arquivos = Array.from(campoFotos.files);

        if (arquivos.length > LIMITE_FOTOS) {
            alert(`Você pode selecionar no máximo ${LIMITE_FOTOS} fotos.`);
            campoFotos.value = "";
            return;
        }

        for (const arquivo of arquivos) {

            if (!arquivo.type.startsWith("image/")) {
                alert("Selecione apenas arquivos de imagem.");
                campoFotos.value = "";
                limparPrevisualizacao();
                return;
            }

            if (arquivo.size > TAMANHO_MAXIMO) {
                alert("Cada foto deve ter no máximo 5 MB.");
                campoFotos.value = "";
                limparPrevisualizacao();
                return;
            }
        }

        arquivos.forEach(arquivo => {

            const imagem = document.createElement("img");
            const url = URL.createObjectURL(arquivo);

            urlsFotos.push(url);

            imagem.src = url;
            imagem.alt = "Pré-visualização da foto selecionada";
            imagem.classList.add("foto-preview");

            previsualizacao.appendChild(imagem);
        });

    });

    // Verifica todas as etapas antes de finalizar.
    formulario.addEventListener("submit", (evento) => {

        evento.preventDefault();

        for (let i = 0; i < etapas.length; i++) {
            if (!validarEtapa(i)) {
                return;
            }
        }

        alert(
            "Validação concluída! O formulário está preenchido, mas ainda precisa ser integrado ao backend."
        );

    });

    window.addEventListener("pagehide", limparPrevisualizacao);

    mostrarEtapa(0);

});
