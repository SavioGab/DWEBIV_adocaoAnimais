// ==========================================
// ANIMAIS DISPONÍVEIS - ADOTAPET
// ==========================================
//
// Os filtros são aplicados NO SERVIDOR:  GET /api/animais?especie=gato&cidade=Recife...
// Cada campo do formulário de filtros tem o mesmo "name" do parâmetro da API.
//
// Segurança: tudo que vem do banco (nome, raça, cidade...) é colocado
// na página com textContent — nunca com innerHTML — para que ninguém
// consiga injetar HTML/JavaScript pelo cadastro de um animal.


// ==========================================
// ELEMENTOS DA PÁGINA
// ==========================================

const formularioFiltros = document.getElementById("formulario-filtros");
const botaoLimpar = document.getElementById("limpar-filtros");
const resumoResultado = document.getElementById("resumo-resultado");

const listaAnimais = document.getElementById("lista-animais");
const carregando = document.getElementById("carregando");
const erroAnimais = document.getElementById("erro-animais");
const nenhumAnimal = document.getElementById("nenhum-animal");
const botaoVerMais = document.getElementById("ver-mais");

const POR_PAGINA = 12;
const IMAGEM_PADRAO = "/static/img/pet-placeholder.svg";

// Campos de filtro (o "name" é o nome do parâmetro na API)
const camposFiltro = Array.from(formularioFiltros.elements)
    .filter(campo => campo.name);

let paginaAtual = 1;
let buscaAtual = 0;       // descarta respostas antigas se o filtro mudou
let temporizador = null;


// ==========================================
// PARÂMETROS DA URL <-> FILTROS
// ==========================================

function filtrosDoFormulario() {

    const parametros = new URLSearchParams();

    camposFiltro.forEach(campo => {

        const valor = campo.value.trim();

        if (valor) {
            parametros.set(campo.name, valor);
        }
    });

    return parametros;
}

// Permite abrir /animais?especie=gato&cidade=Recife (ex.: busca da página inicial)
function preencherFiltrosDaUrl() {

    const parametros = new URLSearchParams(window.location.search);

    camposFiltro.forEach(campo => {

        const valor = parametros.get(campo.name);

        if (valor === null) {
            return;
        }

        campo.value = valor;

        // select com valor que não existe fica sem seleção: volta ao padrão
        if (campo.tagName === "SELECT" && campo.selectedIndex === -1) {
            campo.selectedIndex = 0;
        }
    });

    // Se algum filtro avançado veio preenchido, abre "Mais filtros"
    const avancados = formularioFiltros.querySelector(".mais-filtros");

    if (avancados && Array.from(avancados.querySelectorAll("[name]"))
        .some(campo => campo.value !== "")) {
        avancados.open = true;
    }
}

function atualizarUrl() {

    const texto = filtrosDoFormulario().toString();

    history.replaceState(
        null,
        "",
        window.location.pathname + (texto ? `?${texto}` : "")
    );
}


// ==========================================
// BUSCAR NA API
// ==========================================

async function buscarAnimais(reiniciar) {

    const numeroDaBusca = ++buscaAtual;

    if (reiniciar) {
        paginaAtual = 1;
        listaAnimais.innerHTML = "";
        resumoResultado.textContent = "";
    }

    carregando.hidden = false;
    erroAnimais.hidden = true;
    nenhumAnimal.hidden = true;
    botaoVerMais.hidden = true;

    const parametros = filtrosDoFormulario();

    parametros.set("pagina", paginaAtual);
    parametros.set("por_pagina", POR_PAGINA);

    try {

        const resposta = await fetch(`/api/animais?${parametros}`);

        if (!resposta.ok) {
            throw new Error("Erro ao buscar animais.");
        }

        const dados = await resposta.json();

        // Chegou uma resposta de uma busca que já foi substituída
        if (numeroDaBusca !== buscaAtual) {
            return;
        }

        carregando.hidden = true;

        const animais = dados.animais || [];

        animais.forEach(animal => {
            listaAnimais.appendChild(criarCardAnimal(animal));
        });

        nenhumAnimal.hidden = listaAnimais.children.length > 0;

        botaoVerMais.hidden = !dados.tem_mais;
        botaoVerMais.disabled = false;

        const total = dados.total || 0;

        resumoResultado.textContent =
            total === 1
                ? "1 animal encontrado"
                : `${total} animais encontrados`;

    } catch (erro) {

        if (numeroDaBusca !== buscaAtual) {
            return;
        }

        console.error("Erro ao carregar animais:", erro);

        carregando.hidden = true;
        erroAnimais.hidden = false;

        // Falhou ao carregar mais: volta a página e deixa tentar de novo
        if (!reiniciar) {
            paginaAtual -= 1;
            botaoVerMais.hidden = false;
            botaoVerMais.disabled = false;
        }
    }
}


// ==========================================
// CARD DO ANIMAL
// ==========================================

function criarLinha(rotulo, valor) {

    const linha = document.createElement("p");
    const destaque = document.createElement("strong");

    destaque.textContent = `${rotulo}: `;

    linha.appendChild(destaque);
    linha.appendChild(document.createTextNode(valor));

    return linha;
}

function criarCardAnimal(animal) {

    const card = document.createElement("article");
    card.classList.add("card-animal");


    // ----- imagem -----

    const imagem = document.createElement("img");

    imagem.classList.add("imagem-animal");
    imagem.loading = "lazy";
    imagem.src = animal.foto_principal || IMAGEM_PADRAO;
    imagem.alt = `Foto de ${animal.nome}`;

    imagem.addEventListener("error", function () {
        this.src = IMAGEM_PADRAO;
    }, { once: true });


    // ----- informações -----

    const informacoes = document.createElement("div");
    informacoes.classList.add("informacoes-animal");

    const titulo = document.createElement("h2");
    const link = document.createElement("a");

    link.href = `/detalhe?id=${encodeURIComponent(animal.id)}`;
    link.textContent = animal.nome;
    titulo.appendChild(link);

    informacoes.appendChild(titulo);
    informacoes.appendChild(criarLinha("Espécie", animal.especie_rotulo || animal.especie));

    // raça pode ser nula (peixe, tartaruga, réptil...)
    if (animal.raca) {
        informacoes.appendChild(criarLinha("Raça", animal.raca));
    }

    informacoes.appendChild(criarLinha("Idade", animal.idade_texto));
    informacoes.appendChild(criarLinha("Sexo", animal.sexo_rotulo));
    informacoes.appendChild(criarLinha("Localização", animal.localizacao));


    // ----- selos -----

    const selos = [];

    if (animal.castrado === true) selos.push("Castrado");
    if (animal.vacinado === true) selos.push("Vacinado");
    if (animal.convive_criancas === true) selos.push("Convive com crianças");
    if (animal.possui_necessidades_especiais === true) selos.push("Necessidades especiais");

    if (selos.length > 0) {

        const area = document.createElement("div");
        area.classList.add("selos-animal");

        selos.forEach(textoSelo => {
            const selo = document.createElement("span");
            selo.classList.add("selo");
            selo.textContent = textoSelo;
            area.appendChild(selo);
        });

        informacoes.appendChild(area);
    }


    // ----- status e botão -----

    const status = document.createElement("span");
    status.classList.add("status-disponivel");
    status.textContent = "Disponível para adoção";

    // Por enquanto o site só permite CONHECER os animais (a adoção
    // em si ainda não existe): o botão leva à página de detalhes.
    const botaoDetalhes = document.createElement("a");
    botaoDetalhes.classList.add("botao-detalhes");
    botaoDetalhes.href = `/detalhe?id=${encodeURIComponent(animal.id)}`;
    botaoDetalhes.textContent = "Ver detalhes";

    informacoes.appendChild(status);
    informacoes.appendChild(botaoDetalhes);

    card.appendChild(imagem);
    card.appendChild(informacoes);

    return card;
}


// ==========================================
// EVENTOS
// ==========================================

function aplicarFiltros() {

    clearTimeout(temporizador);

    atualizarUrl();
    buscarAnimais(true);
}

camposFiltro.forEach(campo => {

    if (campo.tagName === "SELECT") {

        // selects: busca na hora
        campo.addEventListener("change", aplicarFiltros);

    } else {

        // textos: espera a pessoa parar de digitar
        campo.addEventListener("input", () => {
            clearTimeout(temporizador);
            temporizador = setTimeout(aplicarFiltros, 350);
        });
    }
});

// Enter no campo de pesquisa não recarrega a página
formularioFiltros.addEventListener("submit", evento => {
    evento.preventDefault();
    aplicarFiltros();
});

botaoLimpar.addEventListener("click", () => {

    formularioFiltros.reset();

    aplicarFiltros();
});

botaoVerMais.addEventListener("click", () => {

    botaoVerMais.disabled = true;

    paginaAtual += 1;

    buscarAnimais(false);
});


// ==========================================
// INICIAR PÁGINA
// ==========================================

preencherFiltrosDaUrl();
buscarAnimais(true);
