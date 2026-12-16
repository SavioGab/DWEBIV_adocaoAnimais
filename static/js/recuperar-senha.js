const formRecuperarSenha =
    document.getElementById("formRecuperarSenha");

const email =
    document.getElementById("email");

const erroEmail =
    document.getElementById("erro-email");

const mensagemRecuperacao =
    document.getElementById("mensagem-recuperacao");

const botaoEnviar =
    document.getElementById("botaoEnviar");


function limparMensagens() {

    erroEmail.textContent = "";
    mensagemRecuperacao.textContent = "";
    mensagemRecuperacao.classList.remove("sucesso");

    erroEmail.style.display = "none";
    mensagemRecuperacao.style.display = "none";
}


formRecuperarSenha.addEventListener(
    "submit",
    async function (event) {

        event.preventDefault();

        limparMensagens();


        // ==========================================
        // VALIDAR E-MAIL
        // ==========================================

        if (email.value.trim() === "") {

            erroEmail.textContent =
                "Digite seu e-mail.";

            erroEmail.style.display =
                "block";

            email.focus();

            return;
        }


        if (mensagemEmail(email.value)) {

            erroEmail.textContent =
                mensagemEmail(email.value);

            erroEmail.style.display =
                "block";

            email.focus();

            return;
        }


        // ==========================================
        // CAPTCHA (OBRIGATÓRIO)
        // ==========================================

        botaoEnviar.disabled = true;
        botaoEnviar.textContent = "Verificando...";
        const tokenCaptcha = await obterTokenCaptcha();

        if (!tokenCaptcha) {
            botaoEnviar.disabled = false;
            botaoEnviar.textContent = "Enviar link";

            mensagemRecuperacao.textContent = mensagemCaptcha();

            mensagemRecuperacao.style.display = "block";

            return;
        }


        // ==========================================
        // ENVIAR PEDIDO
        // ==========================================

        botaoEnviar.disabled = true;

        botaoEnviar.textContent =
            "Enviando...";


        let espera = 0;

        try {

            const resposta = await fetch(
                "/api/recuperar-senha",
                {
                    method: "POST",

                    headers: {
                        "Content-Type":
                            "application/json"
                    },

                    body: JSON.stringify({
                        email: email.value.trim(),
                        captcha: tokenCaptcha
                    })
                }
            );


            const resultado =
                await resposta.json();
            espera = resultado.aguarde || 0;


            // ==========================================
            // SUCESSO
            // ==========================================

            if (resposta.ok) {

                mensagemRecuperacao.textContent =
                    resultado.mensagem;

                mensagemRecuperacao.classList.add("sucesso");

                mensagemRecuperacao.style.display =
                    "block";

                email.value = "";

                return;
            }


            // ==========================================
            // ERRO
            // ==========================================

            mensagemRecuperacao.textContent =
                resultado.mensagem ||
                "Não foi possível enviar o link.";

            mensagemRecuperacao.style.display =
                "block";


        } catch (erro) {

            mensagemRecuperacao.textContent =
                "Não foi possível conectar ao servidor. Tente novamente.";

            mensagemRecuperacao.style.display =
                "block";

            console.error(
                "Erro ao recuperar senha:",
                erro
            );


        } finally {

            botaoEnviar.disabled = false;

            botaoEnviar.textContent =
                "Enviar link";

            // O token do captcha só vale uma vez
            reiniciarCaptcha();
            if (espera) contagemRegressiva(botaoEnviar, espera, "Enviar link");
        }
    }
);