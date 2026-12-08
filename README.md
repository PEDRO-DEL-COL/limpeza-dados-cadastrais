# 🧼 Limpeza de Dados Cadastrais

![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)
![Licença MIT](https://img.shields.io/badge/licen%C3%A7a-MIT-green)
![Testes pytest](https://img.shields.io/badge/testes-pytest-brightgreen)

> Limpa, valida e deduplica uma base de 5.000 clientes bagunçados em cerca de 4 segundos e entrega o arquivo pronto para importar, com relatório do que foi corrigido.

<!-- Quando o GIF existir, descomente a linha abaixo (roteiro em docs/portfolio.md): -->
<!-- ![Demonstração](docs/img/demo.gif) -->

![Saída no terminal](docs/img/terminal.svg)

## O problema
A Clínica Vet Patas & Cia (fictícia) vai migrar para um sistema novo e precisa importar 5 mil clientes. A base juntou o sistema antigo, planilhas e o WhatsApp: nomes em CAIXA ALTA, CPFs com e sem pontuação (alguns inválidos), telefones em 10 formatos, datas misturadas e o mesmo cliente cadastrado várias vezes. O sistema novo **rejeita** a importação.

## A solução
- Padroniza **nome, CPF, telefone, e-mail, data de nascimento, CEP, UF e cidade**, cada campo com sua regra.
- **Valida o CPF pelos dígitos verificadores** (função própria, também para CNPJ), recupera os zeros que o Excel comeu e rejeita sequências como `111.111.111-11`.
- Corrige erros comuns de e-mail (`gmial.com`, `hotmial`, `.con`) e **registra cada correção**.
- **Deduplica** com merge: mesmo CPF, ou nome 90% parecido com mesmo telefone/e-mail. O registro mais completo fica e os campos vazios são preenchidos com os dos outros.
- Entrega um Excel com 4 abas (`Base_Limpa`, `Pendencias`, `Alteracoes`, `Resumo` com gráficos) e o CSV UTF-8 com `;` para importação.
- Na dúvida, **não junta**: o que precisa de olho humano vai para `Pendencias`, com o motivo.

> Analogia: é uma lavanderia de dados. Entra roupa misturada e manchada; sai tudo lavado e dobrado, com um bilhete do que não deu para salvar.

## Antes x Depois
| Antes (manual) | Depois (automatizado) |
|---|---|
| Dias conferindo CPF, telefone e duplicatas linha a linha | 1 comando, ~4 segundos |
| Importação rejeitada pelo sistema novo | Base padronizada + lista de pendências para revisar |
| Qualidade dos dados: 45% das células corretas | 95% (o resto é dado que realmente não existe ou é inválido) |

Cinco registros reais da base de exemplo, antes e depois:

| | Nome | CPF | Telefone | E-mail | Nascimento | CEP |
|---|---|---|---|---|---|---|
| Antes (id 603) | MARIA LUÍSA ASAFE TEIXEIRA GARCIA | 40935513329 | 3591597640 | MARIAGARCIA@HOTMAIL.COM | 37859 | 87554261 |
| **Depois** | Maria Luísa Asafe Teixeira Garcia | 409.355.133-29 | (35) 99159-7640 | mariagarcia@hotmail.com | 26/08/2003 | 87554-261 |
| Antes (id 1481) | Maria Cirino Castro | 8111662874 | +55 96 9 6518 6506 | mariacastro@hotnail.com | 28706 | 15925687 |
| **Depois** | Maria Cirino Castro | 081.116.628-74 | (96) 96518-6506 | mariacastro@hotmail.com | 04/08/1978 | 15925-687 |
| Antes (id 3542) | GUILHERME MENDES | 88418110643 | +55 68 9 8211 2159 | guilherme_mendes4052@outlook.con | 15346 | 94276901 |
| **Depois** | Guilherme Mendes | 884.181.106-43 | (68) 98211-2159 | guilherme_mendes4052@outlook.com | 05/01/1942 | 94276-901 |
| Antes (id 4041) | CAMILA ARAGÃO | 3201969923 | 64996106508 | CAMILAARAGAO34@OUTLOOK.COM | 32851 | 44472999 |
| **Depois** | Camila Aragão | 032.019.699-23 | (64) 99610-6508 | camilaaragao34@outlook.com | 09/12/1989 | 44472-999 |
| Antes (id 60) |   CAUÊ  MOURA  ROCHA  | 51735224880 | +55 63 9 9452 4005 |  caue.rocha@hotmial.com   | 1949-08-07 | 80.795-152 |
| **Depois** | Cauê Moura Rocha | 517.352.248-80 | (63) 99452-4005 | caue.rocha@hotmail.com | 07/08/1949 | 80795-152 |

## Precisão medida contra o gabarito
O gerador cria a base suja a partir de uma base limpa e guarda o **gabarito** (`dados/entrada/_gabarito.xlsx`): o valor correto de cada campo e quais registros são a mesma pessoa. Os testes comparam a saída do programa com ele (`python scripts/gerar_exemplo.py` regenera a tabela).

| Regra | Casos | Acertos | Precisão |
|---|---:|---:|---:|
| CPF | 3.443 | 3.443 | 100% |
| Telefone | 3.831 | 3.831 | 100% |
| E-mail | 3.721 | 3.721 | 100% |
| Data de nascimento | 3.924 | 3.924 | 100% |
| CEP | 3.823 | 3.823 | 100% |
| Cidade | 4.048 | 4.048 | 100% |
| UF | 4.048 | 4.048 | 100% |
| Nome | 3.952 | 3.951 | 99,97% |
| CPF inválido vai para Pendências | 107 | 107 | 100% |
| Telefone inválido vai para Pendências | 91 | 91 | 100% |
| E-mail inválido vai para Pendências | 31 | 31 | 100% |
| Data inválida vai para Pendências | 40 | 40 | 100% |
| CEP inválido vai para Pendências | 29 | 29 | 100% |
| Nome de uma palavra vai para Pendências | 16 | 16 | 100% |
| Duplicatas encontradas (recall) | 950 | 950 | 100% |
| Mesclagens corretas (precisão) | 952 | 952 | 100% |
| Quase duplicatas mandadas para revisão | 50 | 48 | 96,00% |

Como ler:
- **Casos** é quantos registros tinham aquele campo no gabarito; **Acertos** é quantos saíram exatamente como esperado (inclusive CPFs que perderam zeros à esquerda e telefones de 8 dígitos sem o 9).
- **Duplicatas**: das 950 duplicatas com CPF ou com nome parecido + telefone/e-mail, **todas** foram encontradas, e **nenhum grupo mesclado juntou pessoas diferentes** (0 falsos positivos). A base tem armadilhas de propósito: 30 pares de homônimos com CPFs diferentes e 25 pares do tipo "Maria Souza" e "Mario Souza" que dividem o telefone (pai e filho), todos mantidos separados.
- As 50 "quase duplicatas" (nome entre 80% e 90% parecido) **não são mescladas**: vão para `Pendencias`. A tabela mostra quantas foram mandadas para revisão.
- **Falso positivo é pior que falso negativo.** Juntar duas pessoas diferentes destrói dados sem aviso; deixar uma duplicata passar só deixa um cadastro repetido, que aparece na revisão. Por isso o programa recusa juntar quando os CPFs ou as datas de nascimento divergem e nunca junta nomes de uma palavra só.
- Os 100% valem para esta base: os defeitos do gerador são justamente os que as regras conhecem. Em dados reais surgem casos novos (por isso existe a aba `Pendencias`). O único erro de nome é um empate entre duas grafias de mesmo tamanho ("Cardoso" x "Cardoss") em que nada indica qual é a certa.

## Resultado
Baixe [`exemplos/clientes_limpos_exemplo.xlsx`](exemplos/clientes_limpos_exemplo.xlsx) para ver o resultado sem instalar nada (o CSV de importação está em [`exemplos/base_limpa_exemplo.csv`](exemplos/base_limpa_exemplo.csv)).

<!-- ![Aba Base_Limpa](docs/img/excel_base_limpa.png) -->
<!-- ![Aba Resumo](docs/img/excel_resumo.png) -->

| Aba | Conteúdo |
|---|---|
| `Base_Limpa` | Clientes únicos, no padrão do sistema novo, com `ids_mesclados` (de quais cadastros veio cada um) |
| `Pendencias` | O que precisa de revisão humana, com o **motivo**: CPF/telefone/e-mail/data/CEP inválido, nome suspeito, possível duplicata |
| `Alteracoes` | Log campo a campo: `id`, `campo`, `valor_original`, `valor_novo`, `regra` (uma linha para cada mudança) |
| `Resumo` | Indicadores, alterações por campo, % de qualidade antes x depois e dois gráficos de barras |

## Como usar
```powershell
git clone https://github.com/PEDRO-DEL-COL/limpeza-dados-cadastrais.git
cd limpeza-dados-cadastrais
py -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python scripts/gerar_dados.py
python -m limpeza --entrada dados/entrada/clientes_baguncados.xlsx --saida dados/saida/
```

O gerador cria `dados/entrada/clientes_baguncados.xlsx` (5.000 registros: ~4.000 pessoas e ~1.000 duplicatas) e o gabarito. O programa grava `dados/saida/clientes_limpos.xlsx` e `dados/saida/base_limpa.csv`.

| Parâmetro | Descrição | Padrão |
|---|---|---|
| `--entrada`, `-e` | Planilha de entrada (`.xlsx`, `.xls` ou `.csv`) com as colunas `id`, `nome`, `cpf`, `telefone`, `email`, `data_nascimento`, `cep`, `cidade`, `uf` | obrigatório |
| `--saida`, `-s` | Pasta de saída | `dados/saida` |

Códigos de saída: `0` sucesso; `1` não foi possível gravar (arquivo aberto no Excel); `2` entrada inexistente ou ilegível.

## Rodar os testes
```powershell
pytest
```
Os testes cobrem cada regra (CPF válido, inválido, sequência e zeros à esquerda; nomes; os 6 formatos de telefone; e-mail; 4 formatos de data, serial e data futura; CEP; UF), a deduplicação numa mini-base de 10 linhas e, de ponta a ponta, rodam o programa de verdade e conferem a saída contra o gabarito (critérios da SPEC: CPFs recuperados, inválidos em `Pendencias`, deduplicação, telefones, log e tempo < 30 s).

## Regras de limpeza
| Campo | O que faz |
|---|---|
| Nome | Espaços, Title Case com exceções (`da`, `de`, `do`, `das`, `dos`, `e`; `D'Ávila`), remove números e símbolos; uma palavra só vira pendência |
| CPF | Só dígitos, completa zeros, valida os dígitos verificadores, rejeita sequências, formata `000.000.000-00`. Aceita CNPJ (14 dígitos) |
| Telefone | Remove `+55` e `0` de operadora, acrescenta o 9 do celular antigo, valida o DDD contra a lista oficial (`config/ddds_validos.txt`), formata `(11) 98765-4321`. Sem DDD vira pendência |
| E-mail | Minúsculas, trim, valida o formato e corrige domínios com erro de digitação, registrando a correção |
| Data | `dd/mm/aaaa`, `dd-mm-aa`, `aaaa-mm-dd` e serial do Excel; rejeita data futura e idade acima de 110 anos |
| CEP | 8 dígitos, completa zeros, formata `00000-000` |
| UF | Sigla maiúscula; converte o nome por extenso; se a UF é inválida, deduz pela cidade |
| Cidade | Title Case, acento recomposto e grafia oficial pela lista `config/municipios.txt` |

Cada regra é uma função pura: recebe o valor e devolve `(valor_novo, status, mensagem)`.

## Tecnologias
Python · pandas · openpyxl · rapidfuzz · unidecode · rich · typer · Faker · pytest

## Estrutura do projeto
```
config/ddds_validos.txt          # DDDs oficiais
config/municipios.txt            # municípios e UF (restaura acentos e deduz a UF)
dados/entrada/                   # base fictícia suja + gabarito (gerados)
dados/saida/                     # resultado (ignorado pelo git)
docs/SPEC.md                     # especificação
docs/portfolio.md                # roteiro do material de portfólio (GIF, prints, textos)
docs/img/                        # imagens do README
exemplos/                        # resultado pronto (Excel e CSV), para baixar
scripts/gerar_dados.py           # base limpa -> suja -> gabarito (Faker pt_BR, seed 42)
scripts/gerar_exemplo.py         # regenera exemplos, terminal.svg e tabela de precisão
src/limpeza/                     # pacote Python
  regras/                        # nome, documento (CPF/CNPJ), telefone, email, data, endereco
  pipeline.py                    # aplica as regras na base inteira e monta as pendências
  deduplicacao.py                # agrupamento, merge e travas contra falso positivo
  registro_alteracoes.py         # log campo a campo
  precisao.py                    # métricas contra o gabarito
  relatorio.py                   # Excel (4 abas, gráficos) e CSV
  main.py                        # CLI (typer + rich): python -m limpeza
tests/                           # testes (pytest), incluindo o de ponta a ponta
```

## Adaptável para o seu negócio
Precisa de algo parecido? Este projeto pode ser adaptado para as suas planilhas e regras.

---
Feito por **Pedro** · Automação de planilhas e processos com Python e Excel
