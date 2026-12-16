// ==========================================
// LOGIN - ADOTAPET
// ==========================================


// ==========================================
// ELEMENTOS DA PÁGINA
// ==========================================

const formLogin = document.getElementById("formLogin");

const email = document.getElementById("email");
const senha = document.getElementById("senha");

const erroEmail = document.getElementById("erro-email");
const erroSenha = document.getElementById("erro-senha");

const mensagemLogin = document.getElementById("mensagem-login");

const botaoEntrar = document.getElementById("botaoEntrar");
const botaoSenha = document.getElementById("botaoSenha");


// ==========================================
// MOSTRAR / ESCONDER SENHA
// ==========================================

botaoSenha.addEventListener("click", function () {

    if (senha.type === "password") {

        senha.type = "text";

        botaoSenha.textContent = "🙈";

        botaoSenha.setAttribute(
            "aria-label",
            "Esconder senha"
        );

    } else {

        senha.type = "password";

        botaoSenha.textContent = "👁";

        botaoSenha.setAttribute(
            "aria-label",
            "Mostrar senha"
        );
    }

});


// ==========================================
// PARA ONDE IR DEPOIS DO LOGIN
// ==========================================
//
// Páginas protegidas (ex.: /doar-animal) mandam para /login?proximo=/doar-animal.
// Só aceitamos caminhos DO PRÓPRIO SITE: um link malicioso como
// ?proximo=https://site-falso.com (ou //site-falso.com) é ignorado.

function destinoDepoisDoLogin() {

    const proximo = new URLSearchParams(window.location.search).get("proximo");

    if (
        proximo &&
        proximo.startsWith("/") &&
        !proximo.startsWith("//") &&
        !proximo.includes("\\")
    ) {
        return proximo;
    }

    return "/";
}


// ==========================================
// FUNÇÃO PARA LIMPAR MENSAGENS
// ==========================================

function limparMensagens() {

    erroEmail.textContent = "";
    erroSenha.textContent = "";
    mensagemLogin.textContent = "";

    erroEmail.style.display = "none";
    erroSenha.style.display = "none";
    mensagemLogin.style.display = "none";

}


// ==========================================
// LOGIN
// ==========================================

formLogin.addEventListener("submit", async function (event) {

    event.preventDefault();

    limparMensagens();


    // ======================================
    // VALIDAÇÃO DO E-MAIL
    // ======================================

    if (email.value.trim() === "") {

        erroEmail.textContent =
            "Digite seu e-mail.";

        erroEmail.style.display = "block";

        email.focus();

        return;
    }


    if (mensagemEmail(email.value)) {

        erroEmail.textContent =
            mensagemEmail(email.value);

        erroEmail.style.display = "block";

        email.focus();

        return;
    }


    // ======================================
    // VALIDAÇÃO DA SENHA
    // ======================================

    if (senha.value.trim() === "") {

        erroSenha.textContent =
            "Digite sua senha.";

        erroSenha.style.display = "block";

        senha.focus();

        return;
    }


    // ======================================
    // CAPTCHA (OBRIGATÓRIO)
    // ======================================

    botaoEntrar.disabled = true;
    botaoEntrar.textContent = "Verificando...";
    const tokenCaptcha = await obterTokenCaptcha();

    if (!tokenCaptcha) {
        botaoEntrar.disabled = false;
        botaoEntrar.textContent = "Entrar";

        mensagemLogin.textContent = mensagemCaptcha();

        mensagemLogin.style.display = "block";

        return;
    }


    // ======================================
    // PREPARAR DADOS
    // ======================================

    const dadosLogin = {

        email: email.value.trim(),

        senha: senha.value,

        captcha: tokenCaptcha

    };


    // ======================================
    // DESABILITAR BOTÃO
    // ======================================

    botaoEntrar.disabled = true;

    botaoEntrar.textContent =
        "Entrando...";


    try {

        // ==================================
        // ENVIAR PARA O BACK-END
        // ==================================

        const resposta = await fetch(
            "/api/login",
            {

                method: "POST",

                headers: {
                    "Content-Type": "application/json"
                },

                body: JSON.stringify(
                    dadosLogin
                )

            }
        );


        // ==================================
        // RECEBER RESPOSTA
        // ==================================

        const resultado =
            await resposta.json();


        // ==================================
        // LOGIN BEM-SUCEDIDO
        // ==================================

        if (resposta.ok) {

            // A sessão fica num cookie criado pelo servidor.
            // Nada precisa ser guardado no navegador.
            window.location.href = destinoDepoisDoLogin();

            return;
        }


        // ==================================
        // ERRO DE LOGIN
        // ==================================

        mensagemLogin.textContent =
            resultado.mensagem ||
            "E-mail ou senha incorretos.";

        mensagemLogin.style.display =
            "block";


    } catch (erro) {

        // ==================================
        // ERRO DE CONEXÃO
        // ==================================

        mensagemLogin.textContent =
            "Não foi possível conectar ao servidor. Tente novamente.";

        mensagemLogin.style.display =
            "block";


        console.error(
            "Erro ao realizar login:",
            erro
        );


    } finally {

        // ==================================
        // DEVOLVE O BOTÃO
        // ==================================

        botaoEntrar.disabled = false;

        botaoEntrar.textContent =
            "Entrar";

        // O token do captcha só vale uma vez
        reiniciarCaptcha();

    }

});