# API de animais — contrato entre front-end e back-end

Todas as respostas são JSON. Erros sempre trazem `"mensagem"` (texto pronto para
mostrar ao usuário); erros de validação trazem também `"erros"` (por campo).

```json
{ "mensagem": "Informe o nome do animal.", "erros": { "nome": "Informe o nome do animal." } }
```

## Rotas

| Método | Rota | Quem pode | O que faz |
|---|---|---|---|
| GET | `/api/animais/opcoes` | todos | opções fixas (espécies, raças sugeridas, limites...) |
| GET | `/api/animais` | todos | lista animais **DISPONIVEL**, com filtros e paginação |
| POST | `/api/animais` | logado | cadastra um animal (com fotos) |
| GET | `/api/animais/<id>` | todos | detalhes de um animal |
| PATCH | `/api/animais/<id>` | **dono** | atualiza dados e/ou status |
| DELETE | `/api/animais/<id>` | **dono** | exclui o anúncio, as especificações e as fotos |
| POST | `/api/animais/<id>/fotos` | **dono** | adiciona fotos (máx. 5 no total) |
| DELETE | `/api/animais/<id>/fotos/<foto_id>` | **dono** | remove uma foto |
| GET | `/api/meus-animais` | logado | anúncios do usuário |

Códigos: `200` ok · `201` criado · `400` dados inválidos · `401` não está logado ·
`403` anúncio de outra pessoa · `404` não encontrado · `409` animal já indisponível ·
`413` envio grande demais · `500` erro no servidor.

### Solicitações de adoção (login)

* `POST /api/animais/<id>/solicitacoes`: cria como `PENDENTE` (`201`; `403` próprio animal; `409` repetida ou indisponível).
* `GET /api/solicitacoes-adocao`: `{ "recebidas": [], "enviadas": [] }`, cada item com `id`, `animal_id`, `animal_nome`, `interessado_nome`, `data`, `status`. Enviadas `ACEITA` trazem também `anunciante_nome` e `anunciante_telefone`.
* `PATCH /api/solicitacoes-adocao/<id>`: `{ "status": "ACEITA" | "RECUSADA" }`, só o anunciante e só uma vez.
* `GET /api/animais/<id>` traz `status_solicitacao` (`null`, `PENDENTE`, `ACEITA`, `RECUSADA`).
* O cadastro exige `telefone_contato` (DDD + número), que nunca aparece nas rotas de animais.

## Regras de segurança

* Só usuário logado cadastra. O **dono vem da sessão**: `usuario_id` (ou `id_usuario_associado`)
  enviado no corpo é ignorado.
* PATCH, DELETE e fotos só funcionam no **próprio** anúncio (senão `403`).
* **Status:** `{"status": "ADOTADO"}` só vale se o animal ainda estiver `DISPONIVEL` — a
  verificação e a troca acontecem em uma única operação do banco (senão `409`). O registro
  **nunca é apagado** por isso.
* As rotas de animais não enviam contato do anunciante, só o nome resumido (`"Ana S."`).
* `usuario_id` nunca é enviado ao navegador; use `eh_dono`.

## O animal (formato de saída)

Campos "sim / não / não sei" são `true` / `false` / `null`.

```json
{
  "id": 7,
  "nome": "Thor",
  "especie": "cachorro",         "especie_rotulo": "Cachorro",
  "raca": "Labrador",            // null quando não se aplica
  "idade": 30,                   // em MESES
  "idade_texto": "2 anos e 6 meses",
  "sexo": "macho",               "sexo_rotulo": "Macho",
  "porte": "grande",             "porte_rotulo": "Grande",   // null quando não se aplica
  "cidade": "Recife", "estado": "PE", "localizacao": "Recife - PE",
  "status": "DISPONIVEL",        // ou "ADOTADO"
  "vacinado": true, "castrado": false,
  "possui_necessidades_especiais": false,
  "temperamento": ["calmo", "amigavel"],
  "convive_criancas": true, "convive_caes": null, "convive_gatos": false,
  "fotos": [ { "id": 1, "url": "https://.../animais-fotos/animais/7/abc.jpg", "ordem": 0 } ],
  "foto_principal": "https://.../abc.jpg",   // null se não houver foto
  "eh_dono": false,              // true se o usuário logado cadastrou este animal
  "criado_em": "2026-12-05T18:45:00+00:00"
}
```

`cidade` e `estado` vêm de `localizacao` (`"Recife - PE"`). Se a localização antiga não tiver
sigla (ex.: `"Caruaru"`), `estado` vem `null`.

**Só em `GET /api/animais/<id>` (e nas respostas de POST/PATCH/fotos)** vêm também:
`descricao`, `historico`, `possui_alergia`, `alergias`, `faz_tratamento`, `tratamento`,
`usa_medicamento`, `medicamentos`, `necessidades_especiais`, `convive_outros_animais`,
`convive_desconhecidos` e `doador`:

```json
"doador": { "nome": "Ana S." }
```

A listagem **não** traz `descricao`, `historico` nem os dados de saúde detalhados.

### Listagem

```json
{ "animais": [ ... ], "total": 37, "pagina": 1, "por_pagina": 12, "tem_mais": true }
```

## Onde cada campo fica no banco

| Campo da API | Tabela.coluna |
|---|---|
| `nome`, `especie`, `raca`, `idade`, `sexo`, `porte`, `descricao`, `historico` | `animal` (mesmo nome) |
| `cidade` + `estado` | `animal.localizacao` (`"Recife - PE"`) |
| `status` | `animal.disponibilidade` |
| dono | `animal.id_usuario_associado` |
| `vacinado`, `castrado` | `especificacoes_animal` (mesmo nome) |
| `possui_alergia` / `alergias` | `especificacoes_animal.alergia` / `descricao_alergia` |
| `faz_tratamento` / `tratamento`, `usa_medicamento` / `medicamentos` | `especificacoes_animal` (mesmo nome) |
| `possui_necessidades_especiais` / `necessidades_especiais` | `especificacoes_animal.possui_necessidade_especial` / `necessidade_especial` |
| `temperamento` | `especificacoes_animal.temperamento` (`"calmo,amigavel"`) |
| `convive_*` | `especificacoes_animal` (mesmo nome) |
| `fotos` | `fotos_animal` (`id_foto`, `id_animal`, `url`, `caminho`, `ordem`) |

Leituras usam a view `vw_animais` (junta `animal` + `especificacoes_animal`); gravações vão
direto nas tabelas.

## Cadastrar — `POST /api/animais`

`multipart/form-data` com:

* `dados` — texto JSON com os campos abaixo
* `fotos` — um ou mais arquivos (campo repetido). Até **5**, JPG/PNG/WEBP, **5 MB** cada.
  A primeira é a foto principal. O tipo é conferido pelo **conteúdo** do arquivo.

(`application/json` com os mesmos campos também funciona, só que sem fotos.)

Resposta `201`: `{ "mensagem": "...", "id": 7, "animal": { ... } }`

Se algo falhar no meio (especificações ou fotos), o cadastro é desfeito: não sobra anúncio pela metade.

| Campo | Obrigatório | Valores / observações |
|---|---|---|
| `nome` | sim | até 80 caracteres |
| `especie` | sim | `cachorro` `gato` `coelho` `ave` `peixe` `tartaruga` `reptil` `roedor` `outro` |
| `raca` | não | texto livre (até 80). Ignorada para `peixe`, `tartaruga`, `reptil` |
| `idade` | sim | número inteiro de **meses** (1 a 1200). O formulário converte anos+meses |
| `sexo` | não | `macho` `femea` `nao_informado` (padrão) |
| `porte` | não | `pequeno` `medio` `grande`, ou vazio quando não se aplica |
| `cidade` | sim | até 80 caracteres |
| `estado` | sim | sigla: `PE`, `SP`... |
| `descricao` | sim | até 3000 |
| `historico` | não | até 3000 |
| `vacinado`, `castrado` | não | `true` / `false` / `null` (também aceita `"sim"`, `"nao"`, `"nao_sei"`) |
| `possui_alergia` + `alergias` | não | `alergias` (até 500) só vale se `possui_alergia` for `true` |
| `faz_tratamento` + `tratamento` | não | idem |
| `usa_medicamento` + `medicamentos` | não | idem |
| `possui_necessidades_especiais` + `necessidades_especiais` | não | idem |
| `temperamento` | não | lista com `calmo` `agitado` `brincalhao` `carinhoso` `independente` `timido` `sociavel` `amigavel` |
| `convive_criancas` `convive_caes` `convive_gatos` `convive_outros_animais` `convive_desconhecidos` | não | `true` / `false` / `null` |

Se `alergias` (ou tratamento, medicamentos, necessidades) vier preenchido sem a pergunta sim/não,
entende-se como **sim**; se a pergunta for **não**, o texto é descartado.

## Atualizar — `PATCH /api/animais/<id>` (JSON)

Envie **só** o que mudou, com os mesmos nomes e regras do cadastro. Se só `cidade` (ou só
`estado`) vier, a outra parte da localização é mantida. Para o status:

```json
{ "status": "ADOTADO" }      // verifica se ainda está DISPONIVEL; senão 409
{ "status": "DISPONIVEL" }   // reativa o anúncio
```

## Filtros — `GET /api/animais?...`

Valor vazio ou `todos` = sem filtro. Os filtros se combinam (E).

| Parâmetro | Valores |
|---|---|
| `q` | texto livre: procura em nome, raça e localização |
| `especie` | `cachorro` `gato` `coelho` `ave` `peixe` `tartaruga` `reptil` `roedor` `outro` |
| `raca` | parte do nome da raça |
| `sexo` | `macho` `femea` `nao_informado` |
| `porte` | `pequeno` `medio` `grande` |
| `cidade` | parte do nome da cidade (não casa com a sigla do estado) |
| `estado` | sigla (`PE`) |
| `faixa_idade` | `filhote` (< 1 ano) · `jovem` (1 a < 3) · `adulto` (3 a 8, inclusive) · `idoso` (8+) |
| `idade_min`, `idade_max` | idade em **meses** (combina com `faixa_idade`) |
| `castrado`, `vacinado` | `sim` · `nao` |
| `convive_criancas`, `convive_caes`, `convive_gatos` | `sim` · `nao` |
| `necessidades_especiais` | `sim` · `nao` |
| `temperamento` | lista separada por vírgula (ex.: `calmo,carinhoso`): precisa ter todos |
| `pagina`, `por_pagina` | padrão `1` e `12` (máximo 50) |

Exemplo: `/api/animais?especie=gato&cidade=Recife&castrado=sim&convive_criancas=sim`

Os filtros `sim`/`nao` olham só animais em que a informação foi preenchida:
`castrado=nao` **não** inclui quem ficou como "não sei informar".
