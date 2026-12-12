# Adota Pet

## Descrição

O Adota Pet é um site desenvolvido para facilitar a adoção de animais. A plataforma permite cadastrar animais disponíveis para adoção e também encontrar animais para adotar.

## Índice

- [Descrição]
- [Descrição Objetiva]
- [Objetivo]
- [Tecnologias]
- [Framework]
- [Banco de Dados]
- [Pré-requisitos]
- [Instalação]
- [Utilização]
- [Integrantes]
- [Orientador]
- [Repositório]
- [Organização do Desenvolvimento]
- [Status do Projeto]

## Descrição Objetiva

O projeto consiste no desenvolvimento de uma plataforma web voltada para a adoção de animais. O sistema terá cadastro de usuários, cadastro de animais, visualização dos animais disponíveis e solicitação de adoção.

## Objetivo

O objetivo do projeto é facilitar o processo de adoção de animais, permitindo que os usuários possam cadastrar animais para adoção, visualizar os animais disponíveis e realizar solicitações de adoção.

## Tecnologias

- HTML
- CSS
- JavaScript
- Python

## Framework

O projeto utiliza o framework Flask, seguindo a arquitetura MVC (Model-View-Controller).

## Banco de Dados

O banco de dados utilizado no projeto é o PostgreSQL.

## Pré-requisitos

Para executar o projeto, será necessário ter instalado:

- Python
- PostgreSQL
- Git
- Um navegador web
- Visual Studio Code ou outro editor de código

## Instalação

Clone o repositório:

```bash
git clone https://github.com/SavioGab/DWEBIV_adocaoAnimais.git
```

Depois, siga as instruções da seção **Como rodar** abaixo.

## Utilização

Após configurar o ambiente (veja **Como rodar**), acesse http://127.0.0.1:5000.

Páginas principais: `/` (início), `/animais` (animais disponíveis, com filtros), `/detalhe?id=<n>` (detalhes do animal), `/doar-animal` (formulário para cadastrar um animal — exige login), `/cadastro`, `/login`, `/recuperar-senha`.

## Integrantes

- William Souza de Andrade Filho
- Sávio Gabriel Silva de Santana
- Gabriela Félix Lima da Silva
- Matheus Felipe de Souza

## Orientador

- Mário Melo

## Repositório

[GitHub - Adota Pet](https://github.com/SavioGab/DWEBIV_adocaoAnimais)

## Organização do Desenvolvimento

O desenvolvimento do projeto será organizado utilizando Git e GitHub.

A branch `dev` será utilizada para o desenvolvimento e realização dos testes. Depois que as funcionalidades estiverem concluídas e testadas, elas serão integradas à branch `main`.

A branch `main` será mantida com a versão estável do projeto.

## Status do Projeto

Em desenvolvimento.

## Como rodar

```bash
python -m venv venv
venv\Scripts\activate          # Windows  (Linux/Mac: source venv/bin/activate)
pip install -r requirements.txt
copy .env.example .env         # Linux/Mac: cp .env.example .env  -> preencha o .env
python backend/run.py
```

Acesse http://127.0.0.1:5000

## Configuração obrigatória no Supabase

Em **Authentication → URL Configuration**, adicione em *Redirect URLs*:

- `http://127.0.0.1:5000/auth/confirm`
- `http://127.0.0.1:5000/redefinir-senha`

Sem isso, os links de confirmação de e-mail e de redefinição de senha
não levam para o site. Ao publicar o projeto, adicione também as URLs
do domínio final (e ajuste `BASE_URL` no `.env`).

## Captcha

O cadastro, o login e a recuperação de senha exigem captcha
(Cloudflare Turnstile), verificado no servidor. O `.env.example` já traz
chaves de **teste** que sempre aprovam. Para publicar o site, crie um
widget gratuito em https://dash.cloudflare.com (menu Turnstile), adicione
o domínio do site e coloque as chaves reais em `TURNSTILE_SITE_KEY` e
`TURNSTILE_SECRET_KEY`.

## Banco de dados

Para as solicitações de adoção, rode `database/solicitacoes_adocao.sql` no SQL Editor do
Supabase (cria a tabela `solicitacoes_adocao` e a coluna `animal.telefone_contato`).

| Tabela | O que o site grava nela |
|---|---|
| `usuarios` | `id_usuario` (PK), `nome`, `email` (único), `telefone`, `data_cadastro`, `auth_id` (uuid, FK para `auth.users.id`) |
| `animal` | `id_animal` (PK), `id_usuario_associado` (quem cadastrou), `nome`, `especie`, `raca`, `idade`, `sexo`, `porte`, `localizacao`, `descricao`, `disponibilidade` |
| `especificacoes_animal` | uma linha por animal (`id_animal`): `vacinado`, `castrado`, `alergia`, `necessidade_especial`, `temperamento` |

**Fotos:** ficam no Supabase Storage, no bucket `animais-fotos`, em `animais/<id_animal>/`.
O bucket é criado pelo próprio site (público) na primeira vez que for preciso; não existe
tabela de fotos: as fotos de um animal são os arquivos da pasta dele.

Como cada informação é guardada:

| Informação | Onde / formato |
|---|---|
| quem cadastrou | `animal.id_usuario_associado` (vem do login, nunca do navegador) |
| idade | `animal.idade`, em **meses** (o formulário pede anos + meses) |
| cidade e estado | `animal.localizacao`, no formato `Recife - PE` |
| raça / porte "não se aplica" | texto vazio `''` (essas colunas não aceitam NULL) |
| status | `animal.disponibilidade` = `DISPONIVEL` ou `ADOTADO` |
| possui alergia | `especificacoes_animal.alergia` (`true` / `false` / vazio = não informado) |
| necessidades especiais, tratamento, medicamentos | texto livre em `especificacoes_animal.necessidade_especial` (preenchido = tem; vazio = nada informado) |
| temperamento **e convivência** | tudo em `especificacoes_animal.temperamento`, separado por vírgula, ex.: `calmo,carinhoso,criancas_sim,gatos_nao` |

A convivência (crianças, cães, gatos, outros animais, desconhecidos) não tem colunas
próprias, então viaja junto do temperamento como `<quem>_sim` ou `<quem>_nao`. Esse formato
é conhecido por um único lugar, `backend/rule_animal.py` (funções `codificar_temperamento` /
`decodificar_temperamento`). Se um dia o banco ganhar colunas próprias, é só ali que se muda.

**Não existem** no banco, portanto o site não pede nem mostra: histórico de vida, detalhe
das alergias, tratamento e medicamentos separados, e data de cadastro.

O formato das requisições e respostas está em [`docs/API_ANIMAIS.md`](docs/API_ANIMAIS.md).

## Como cadastrar animais (e remover os de teste)

O site **não traz animais de exemplo**: tudo que aparece em "Animais recentes" (início)
e em `/animais` vem do banco. Para adicionar:

1. Inicie o site, crie uma conta e entre (**Criar conta** / **Entrar**).
2. Clique em **Quero doar** (ou **+ Colocar meu pet para adoção**, ou abra `/doar-animal`).
3. Preencha as 4 etapas (informações básicas, saúde, temperamento e convivência,
   descrição e fotos). Dá para enviar até 5 fotos; a primeira é a principal.
4. Ao terminar, você é levado à página do animal, que já aparece na lista.

Para **remover** um animal (por exemplo, os de teste): abra o seu perfil (botão no topo)
→ **Meus pets anunciados** → **Excluir**; ou entre na página do animal e use
**Excluir anúncio**. A exclusão apaga também a linha de `especificacoes_animal` e as fotos.
Só quem cadastrou o animal consegue excluí-lo.

> **Atenção:** o cadastro pelo site grava em `animal`, em `especificacoes_animal` e no Storage.
> Se for inserir direto pelo *Table Editor* do Supabase, use `disponibilidade = DISPONIVEL`,
> `raca` e `porte` como texto vazio quando não houver, `localizacao` como `Cidade - UF`,
> `idade` em meses, `sexo` = `macho` / `femea` / `nao_informado` e `especie` = `cachorro`,
> `gato`, `coelho`, `ave`, `peixe`, `tartaruga`, `reptil`, `roedor` ou `outro`. O animal aparece
> no site, só que sem fotos e sem as informações de saúde (a linha de `especificacoes_animal` é opcional).

## O que o site faz hoje

O visitante pode **navegar** pelos animais (lista com filtros e página de detalhes).
Quem está logado pode **solicitar a adoção**; o anunciante aceita ou recusa, e o contato
dele só aparece para o interessado aprovado. A rota `PATCH /api/animais/<id>` já aceita mudar o status para
`ADOTADO` (verificando antes se o animal ainda está disponível), mas nenhuma tela usa isso ainda.

## Segurança

- A chave `SUPABASE_SERVICE_ROLE_KEY` fica **somente** no servidor (`.env`).
  O navegador recebe apenas a URL e a chave *publishable*, em `/api/supabase-config`.
  Como a service role ignora o RLS, as regras de "quem pode o quê" estão no
  código (`backend/animais.py`): o dono vem da sessão e toda alteração filtra pelo dono (`id_usuario_associado`).
- **Sessão:** depois do login o cookie (assinado com `SECRET_KEY`, `HttpOnly`,
  `SameSite=Lax`, 7 dias) guarda só `auth_id` e `usuario_id` (o `usuarios.id_usuario`). O perfil é lido
  do banco a cada `/api/me`; se a conta deixar de existir, o login deixa de valer.
  Em HTTPS (`BASE_URL` começando com `https://`) o cookie também passa a ser `Secure`.
- **Senha:** de 6 a 72 caracteres (validado no navegador e no servidor).
  **E-mail:** formato validado em `backend/rule.py` e normalizado em minúsculas.
- **Mantenha o RLS ligado** (sem policies) em `usuarios`, `animal` e `especificacoes_animal`,
  no painel do Supabase (Table Editor → a tabela → "RLS enabled"). A chave publishable
  vai ao navegador: sem RLS, qualquer pessoa poderia ler ou alterar essas tabelas direto,
  ignorando as regras do Flask. O site acessa tudo pela service role, que ignora o RLS.

## Testes

```bash
python -m unittest discover -s tests -v
```

Cobrem as regras de validação (e-mail, senha, cadastro de animal, filtros, fotos)
e a tradução para as colunas das tabelas (inclusive temperamento + convivência).
Não precisam de internet nem do Supabase.
