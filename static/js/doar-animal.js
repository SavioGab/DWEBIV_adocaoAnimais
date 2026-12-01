
document.addEventListener("DOMContentLoaded", () => {

    const formulario = document.getElementById("formulario-doacao");
    const etapas = document.querySelectorAll(".etapa-formulario");
    const indicadores = document.querySelectorAll(".etapas-doacao .etapa");

    const botaoVoltar = document.getElementById("voltar-etapa");
    const botaoProxima = document.getElementById("proxima-etapa");
    const botaoFinalizar = document.getElementById("finalizar-cadastro");

    const campoFotos = document.getElementById("fotos");
    const previsualizacao = document.getElementById("previsualizacao-fotos");

    let etapaAtual = 0;

    function mostrarEtapa(indice) {

        etapas.forEach((etapa, i) => {
            etapa.hidden = i !== indice;
        });

        indicadores.forEach((indicador, i) => {
            indicador.classList.toggle("ativa", i === indice);
            indicador.classList.toggle("concluida", i < indice);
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

    function validarEtapa() {

        const campos = etapas[etapaAtual].querySelectorAll(
            "input[required], select[required], textarea[required]"
        );

        for (const campo of campos) {

            if (!campo.checkValidity()) {
                campo.reportValidity();
                campo.focus();
                return false;
            }
        }

        return true;
    }

    botaoProxima.addEventListener("click", () => {

        if (!validarEtapa()) {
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

    campoFotos.addEventListener("change", () => {

        previsualizacao.innerHTML = "";

        const arquivos = Array.from(campoFotos.files);

        arquivos.forEach(arquivo => {

            if (!arquivo.type.startsWith("image/")) {
                return;
            }

            const imagem = document.createElement("img");

            imagem.src = URL.createObjectURL(arquivo);
            imagem.alt = "Pré-visualização da foto selecionada";

            imagem.style.width = "120px";
            imagem.style.height = "120px";
            imagem.style.objectFit = "cover";
            imagem.style.borderRadius = "10px";
            imagem.style.margin = "5px";

            previsualizacao.appendChild(imagem);

        });

    });

    formulario.addEventListener("submit", (evento) => {

        evento.preventDefault();

        if (!validarEtapa()) {
            return;
        }

        alert(
            "Formulário preenchido com sucesso! " +
            "A integração com o banco de dados será feita posteriormente."
        );

    });

    mostrarEtapa(0);

});
