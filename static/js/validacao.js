// Regras dos campos (espelham backend/rule.py) e máscara de telefone.

function mensagemEmail(valor) {
    const v = valor.trim();
    if (!v) return "Digite seu e-mail.";
    if (v.length < 6) return "O e-mail deve ter pelo menos 6 caracteres.";
    if (v.length > 254) return "O e-mail deve ter no máximo 254 caracteres.";
    const partes = v.split("@");
    if (partes.length !== 2 || !partes[0]) return "Use um único @, com texto antes dele.";
    if (partes[0].length > 64) return "Antes do @ são aceitos até 64 caracteres.";
    if (!/^[A-Za-z0-9!#$%&'*+/=?^_`{|}~-]+(\.[A-Za-z0-9!#$%&'*+/=?^_`{|}~-]+)*$/.test(partes[0])) {
        return "Há caracteres ou pontos inválidos antes do @.";
    }
    if (!/^([A-Za-z0-9]([A-Za-z0-9-]{0,61}[A-Za-z0-9])?\.)+([A-Za-z]{2,63}|xn--[A-Za-z0-9-]{1,59})$/.test(partes[1])) {
        return "Domínio incompleto ou inválido (ex.: nome@exemplo.com).";
    }
    return "";
}

function mensagemSenha(v) {
    if (!v.trim()) return "Digite uma senha.";
    if (v.length < 6) return "A senha deve ter pelo menos 6 caracteres.";
    if (new TextEncoder().encode(v).length > 72) {
        return "A senha deve ter no máximo 72 caracteres (acentos contam em dobro).";
    }
    return "";
}

function mensagemNome(valor) {
    const partes = valor.trim().split(/\s+/);
    if (!valor.trim()) return "Digite seu nome completo.";
    if (partes.length < 2) return "Informe nome e sobrenome.";
    if (!partes.every(p => /^\p{L}+([-']\p{L}+)*$/u.test(p))) {
        return "Use apenas letras, espaços, hífen ou apóstrofo no nome.";
    }
    if (partes[0].length < 3 || partes[partes.length - 1].length < 3) {
        return "O primeiro e o último nome precisam ter pelo menos 3 letras.";
    }
    return "";
}

const DDD = /^(1[1-9]|2[12478]|3[1-578]|4[1-9]|5[1345]|6[1-9]|7[134579]|8[1-9]|9[1-9])/;

// aceitaFixo: o contato do anúncio pode ser fixo (10 dígitos)
function mensagemTelefone(valor, aceitaFixo) {
    const n = valor.replace(/\D/g, "");
    if (!n) return "Digite um telefone com DDD.";
    if (n.length >= 2 && !DDD.test(n)) return "DDD inválido.";
    if (!aceitaFixo && n.length >= 3 && n[2] !== "9") return "O celular deve começar com 9 depois do DDD.";
    if (n.length === 11 && n[2] === "9") return "";
    if (aceitaFixo && n.length === 10 && /[2-5]/.test(n[2])) return "";
    return aceitaFixo
        ? "Telefone incompleto ou inválido (10 ou 11 dígitos)."
        : "O celular deve ter 11 dígitos, com DDD.";
}

function mascararTelefone(valor) {
    const n = valor.replace(/\D/g, "").slice(0, 11);
    if (n.length <= 2) return n ? "(" + n : "";
    const resto = n.slice(2);
    const corte = n.length > 10 ? 5 : 4;
    return "(" + n.slice(0, 2) + ") " +
        (resto.length <= corte ? resto : resto.slice(0, corte) + "-" + resto.slice(corte));
}

function mostrarErroCampo(id, texto) {
    const saida = document.getElementById(id);
    if (!saida) return;
    saida.textContent = texto;
    saida.style.display = texto ? "block" : "none";
}

function contagemRegressiva(botao, segundos, textoFinal) {
    botao.disabled = true;
    const passo = () => {
        if (segundos <= 0) {
            botao.disabled = false;
            botao.textContent = textoFinal;
            return;
        }
        botao.textContent = `Aguarde ${segundos--}s`;
        setTimeout(passo, 1000);
    };
    passo();
}

// Validação durante o preenchimento
document.addEventListener("DOMContentLoaded", () => {
    const ligar = (id, saida, regra) => {
        const campo = document.getElementById(id);
        if (!campo) return;
        const checar = () => mostrarErroCampo(saida, regra(campo.value));
        campo.addEventListener("blur", () => { if (campo.value) checar(); });
        campo.addEventListener("input", () => {
            const aviso = document.getElementById(saida);
            if (aviso && aviso.textContent) checar();
        });
    };

    // Na doação, "nome" é o do animal: não vale a regra de nome completo
    if (document.getElementById("telefone_contato") === null) {
        ligar("nome", "erro-nome", mensagemNome);
    }
    ligar("email", "erro-email", mensagemEmail);
    if (document.querySelector('#senha[autocomplete="new-password"]')) {
        ligar("senha", "erro-senha", mensagemSenha);
    }

    const telefone = document.getElementById("telefone");
    if (telefone) {
        telefone.addEventListener("input", () => {
            telefone.value = mascararTelefone(telefone.value);
            const digitos = telefone.value.replace(/\D/g, "").length;
            const erro = mensagemTelefone(telefone.value);
            // enquanto digita, só avisa do que já está errado
            mostrarErroCampo("erro-telefone",
                digitos === 11 || /DDD|começar/.test(erro) && digitos ? erro : "");
        });
        telefone.addEventListener("blur", () => {
            if (telefone.value) mostrarErroCampo("erro-telefone", mensagemTelefone(telefone.value));
        });
    }

    const contato = document.getElementById("telefone_contato");
    if (contato) {
        contato.maxLength = 15;
        contato.addEventListener("input", () => {
            contato.value = mascararTelefone(contato.value);
            contato.setCustomValidity(contato.value ? mensagemTelefone(contato.value, true) : "");
        });
    }
});
