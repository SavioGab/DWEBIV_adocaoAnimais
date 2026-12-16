// ==========================================
// CAPTCHA (Cloudflare Turnstile)
// ==========================================
//
// O widget NÃO roda ao abrir a página: ele é criado quando a pessoa
// começa a preencher o formulário (ou ao enviar, se ainda não existir),
// e fica visível para ela poder concluir a verificação, se pedida.
//
// Erros que o Turnstile resolve sozinho (nova tentativa automática)
// não derrubam o envio. Cada token vale UMA vez: depois de usado, o
// widget é reiniciado para gerar o próximo.

const ESPERA_MAXIMA_CAPTCHA = 40000;   // ms

const ERROS_CAPTCHA = {
    "110100": "A chave do site do Turnstile (TURNSTILE_SITE_KEY) é inválida.",
    "110110": "A chave do site do Turnstile (TURNSTILE_SITE_KEY) não foi encontrada.",
    "400020": "A chave do site do Turnstile (TURNSTILE_SITE_KEY) é inválida.",
    "400070": "A chave do Turnstile está desativada no painel da Cloudflare.",
    "110200": "Este domínio não está autorizado no Turnstile. Adicione-o em Hostname Management, no painel da Cloudflare.",
    "200100": "A data e hora do dispositivo estão erradas. Ajuste o relógio e recarregue a página.",
    "200500": "Não foi possível carregar a verificação. Desative bloqueadores de conteúdo e libere challenges.cloudflare.com."
};

// Sem nova tentativa possível: falha na hora, com explicação
const ERROS_CAPTCHA_FATAIS = ["110100", "110110", "110200", "200100", "400020", "400070"];

let widgetCaptcha = null;
let tokenCaptcha = "";
let codigoErroCaptcha = "";
let motivoCaptcha = "";
let esperandoCaptcha = [];


function mensagemCaptcha() {
    return motivoCaptcha ||
        "A verificação de segurança não foi concluída. Aguarde ela terminar e tente novamente.";
}

function descreverErroCaptcha(codigo) {
    return ERROS_CAPTCHA[codigo] ||
        `A verificação de segurança falhou (código ${codigo}). Tente novamente; ` +
        "se persistir, desative VPN e extensões ou troque de rede.";
}

function usarTokenCaptcha() {
    const token = tokenCaptcha;
    tokenCaptcha = "";
    return token;
}

function liberarCaptcha() {
    if (esperandoCaptcha.length) {
        esperandoCaptcha.shift()(usarTokenCaptcha());
    }
}

function turnstilePronto() {
    return new Promise(resolver => {
        let tentativas = 0;
        const verificar = () => {
            if (window.turnstile) return resolver(true);
            if (++tentativas > 100) return resolver(false);
            setTimeout(verificar, 100);
        };
        verificar();
    });
}

async function iniciarCaptcha() {
    const area = document.querySelector("[data-captcha]");

    if (!area) return false;
    if (widgetCaptcha !== null) return true;

    if (!(await turnstilePronto())) {
        motivoCaptcha = descreverErroCaptcha("200500");
        return false;
    }

    if (widgetCaptcha !== null) return true;   // outro evento criou antes

    widgetCaptcha = window.turnstile.render(area, {
        sitekey: area.dataset.captcha,
        language: "pt-br",
        callback(token) {
            tokenCaptcha = token;
            codigoErroCaptcha = "";
            liberarCaptcha();
        },
        "expired-callback"() {
            tokenCaptcha = "";
        },
        "error-callback"(codigo) {
            codigoErroCaptcha = String(codigo || "");
            if (ERROS_CAPTCHA_FATAIS.includes(codigoErroCaptcha)) {
                motivoCaptcha = descreverErroCaptcha(codigoErroCaptcha);
                liberarCaptcha();
            }
            return false;   // o Turnstile tenta de novo sozinho
        },
        "timeout-callback"() {
            window.turnstile.reset(widgetCaptcha);
        }
    });

    return true;
}

async function obterTokenCaptcha() {
    motivoCaptcha = "";

    if (!(await iniciarCaptcha())) return "";

    if (tokenCaptcha) return usarTokenCaptcha();

    return new Promise(resolver => {
        const prazo = setTimeout(() => {
            motivoCaptcha = codigoErroCaptcha
                ? descreverErroCaptcha(codigoErroCaptcha)
                : "A verificação demorou demais. Conclua-a no quadro acima do botão e tente novamente.";
            esperandoCaptcha = esperandoCaptcha.filter(f => f !== concluir);
            resolver("");
        }, ESPERA_MAXIMA_CAPTCHA);

        const concluir = token => {
            clearTimeout(prazo);
            resolver(token);
        };

        esperandoCaptcha.push(concluir);
    });
}

function reiniciarCaptcha() {
    tokenCaptcha = "";

    if (window.turnstile && widgetCaptcha !== null) {
        window.turnstile.reset(widgetCaptcha);
    }
}

// Começa a verificação quando a pessoa começa a usar o formulário
document.addEventListener("DOMContentLoaded", () => {
    const area = document.querySelector("[data-captcha]");
    const formulario = area && area.closest("form");

    if (formulario) {
        formulario.addEventListener("focusin", iniciarCaptcha, { once: true });
    }
});
