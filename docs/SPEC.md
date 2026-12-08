# Projeto 06: Limpeza e Padronização de Dados Cadastrais

| Item | Valor |
|---|---|
| Repositório | `limpeza-dados-cadastrais` |
| Pacote Python | `limpeza` |
| Negócio fictício | **Clínica Vet Patas & Cia**: clínica veterinária que juntou cadastros de clientes do sistema antigo, de planilhas e do WhatsApp |
| Dificuldade | ⭐⭐ |
| Categoria 99Freelas | Banco de Dados · Análise de Dados |
| Topics GitHub | `python` `pandas` `data-cleaning` `cpf` `validacao` `deduplicacao` `portfolio` |

> Leia antes o `00-GUIA-GERAL.md`.

---

## 1. O problema do cliente

A clínica vai migrar para um sistema novo e precisa importar 5 mil clientes. A base está um caos: nomes em CAIXA ALTA ou minúsculo, CPFs com e sem pontuação (alguns inválidos), telefones de 10 formatos, datas misturadas e o mesmo cliente cadastrado 3 vezes. O sistema novo **rejeita** a importação.

**Pitch:** "Limpa, valida e deduplica bases de cadastro bagunçadas e entrega um arquivo pronto para importar, com relatório do que foi corrigido."

> Analogia: é uma lavanderia de dados. Entra roupa misturada e manchada; sai tudo lavado, dobrado, separado por cor, com um bilhete do que não deu para salvar.

---

## 2. Escopo (MVP)

### Regras de limpeza por campo

| Campo | Regras |
|---|---|
| **Nome** | trim, espaços duplos, Title Case **com exceções** (`da`, `de`, `do`, `das`, `dos`, `e` minúsculos; "D'Ávila"); remover números e símbolos estranhos; marcar como suspeito se tiver só 1 palavra |
| **CPF** | só dígitos, completar zeros à esquerda (Excel come os zeros!), **validar dígitos verificadores**, rejeitar sequências (`111.111.111-11`), formatar `000.000.000-00` |
| **Telefone** | só dígitos, remover `+55`/`0` de operadora, identificar celular (9 dígitos começando com 9) x fixo, acrescentar 9 em celular antigo de 8 dígitos quando o DDD for válido, formatar `(11) 98765-4321`; validar DDD contra a lista oficial |
| **E-mail** | minúsculo, trim, validar formato, corrigir erros comuns de domínio (`gmial.com` → `gmail.com`, `hotmial` → `hotmail`, `.con` → `.com`) e registrar a correção |
| **Data de nascimento** | aceitar `dd/mm/aaaa`, `dd-mm-aa`, `aaaa-mm-dd` e serial do Excel; rejeitar datas futuras ou idade > 110 |
| **CEP** | 8 dígitos, completar zeros, formatar `00000-000` |
| **UF** | sigla maiúscula válida; converter nome por extenso ("São Paulo" → `SP`) |
| **Cidade** | Title Case, remover acentos duplicados; opcional: normalizar contra uma lista de municípios |

### Deduplicação
1. **Duplicata exata**: mesmo CPF válido → mesma pessoa.
2. **Duplicata provável** (sem CPF): nome normalizado (sem acento, minúsculo) **muito parecido** (similaridade ≥ 90% com `rapidfuzz`) + mesmo telefone **ou** mesmo e-mail.
3. Ao juntar duplicatas: manter o registro **mais completo** e preencher campos vazios com os dos outros (merge). Guardar os IDs de origem numa coluna `ids_mesclados`.

### Saídas (um Excel com abas)
- `Base_Limpa`: pronta para importação, colunas padronizadas.
- `Pendencias`: registros que precisam de revisão humana (CPF inválido, nome suspeito, possível duplicata com similaridade entre 80 e 90%), com o **motivo**.
- `Alteracoes`: log campo a campo (`id`, `campo`, `valor_original`, `valor_novo`, `regra`).
- `Resumo`: tabela + gráfico de barras: total de registros, corrigidos por campo, duplicatas removidas, pendências e % de qualidade antes x depois.

Também exportar `Base_Limpa` em **CSV UTF-8 com `;`**, o formato que costuma ser pedido para importação.

### Extras
- Consultar CEP numa API pública (ViaCEP) para completar endereço (com cache e modo offline).
- Configurar via YAML quais colunas são quais (para servir para qualquer base).
- Interface Streamlit: arrastar a planilha → ver o antes e depois → baixar.

---

## 3. Dados de entrada

`scripts/gerar_dados.py` cria `dados/entrada/clientes_baguncados.xlsx` com **~5.000 registros** (~4.000 pessoas únicas + ~1.000 duplicatas com variações), gerados a partir de uma base "limpa" com `Faker('pt_BR')`, depois "sujados" de propósito:

- Nome: CAIXA ALTA, minúsculo, espaços extras, abreviações ("Ma. da Silva")
- CPF: sem pontuação, com zeros perdidos (`1234567890`), 3% inválidos
- Telefone: `11987654321`, `(11)98765-4321`, `+55 11 9 8765 4321`, `8765-4321` sem DDD, fixo
- E-mail: domínios com erro, maiúsculas, espaços
- Datas em 4 formatos, alguns serial do Excel
- Duplicatas: mesmo CPF com nome escrito diferente; sem CPF com telefone igual

**Importante:** o gerador salva também `dados/entrada/_gabarito.xlsx` (a base limpa original e quais IDs são a mesma pessoa), para medir a **precisão** da limpeza nos testes.

---

## 4. Uso
```powershell
python -m limpeza --entrada dados/entrada/clientes_baguncados.xlsx --saida dados/saida/
```

## 5. Stack
- `pandas`, `openpyxl`, `rapidfuzz` (similaridade), `unidecode`
- `validate-docbr` (CPF) **ou** sua própria função de dígito verificador (melhor para o portfólio: mostra que você entende a regra)
- `typer`, `rich`, `faker`, `pytest`; extras: `requests`, `streamlit`

## 6. Estrutura
```
src/limpeza/
├── __main__.py
├── main.py
├── regras/
│   ├── nome.py
│   ├── documento.py     # CPF/CNPJ
│   ├── telefone.py
│   ├── email.py
│   ├── data.py
│   └── endereco.py      # CEP, UF, cidade
├── deduplicacao.py
├── registro_alteracoes.py
└── relatorio.py
config/ddds_validos.txt
```
Cada regra é uma **função pura**: recebe o valor e devolve `(valor_novo, status, mensagem)`. Isso deixa os testes triviais.

---

## 7. Critérios de aceite
- [ ] ≥ 98% dos CPFs válidos do gabarito recuperados corretamente (inclusive os que perderam zeros).
- [ ] 100% dos CPFs inválidos do gabarito vão para Pendências.
- [ ] Deduplicação: ≥ 95% das duplicatas do gabarito encontradas, com **≤ 1% de falsos positivos** (pessoas diferentes mescladas). Falso positivo é pior que falso negativo; documente isso no README.
- [ ] Telefones formatados corretamente em ≥ 97% dos casos.
- [ ] Log de alterações tem uma linha para cada mudança.
- [ ] 5.000 registros processados em < 30 s.

## 8. Testes mínimos
- CPF: válidos, inválidos, sequências, zeros à esquerda, com e sem pontuação.
- Nomes: "MARIA DA SILVA" → "Maria da Silva"; "joão d'ávila" → "João D'Ávila".
- Telefone: os 6 formatos acima.
- E-mail: correção de domínio.
- Datas: 4 formatos + serial + futura.
- Deduplicação em mini-base de 10 linhas com casos conhecidos.
- Métricas de precisão contra o gabarito.

---

## 9. Plano de implementação
1. Estrutura + `gerar_dados.py` (limpa → suja → gabarito).
2. Regras de cada campo + testes (uma por vez).
3. Registro de alterações + aplicação na base inteira.
4. Deduplicação + merge + testes de precisão.
5. Relatório Excel e CSV, CLI, README (com a tabela de precisão!) e GIF.
6. Extras: Streamlit, ViaCEP.

---

## 10. Material de portfólio
- **GIF:** planilha bagunçada (dar zoom nos piores exemplos) → comando → Base_Limpa lado a lado → aba Resumo.
- **Antes x Depois no README:** tabela com 5 linhas originais e as mesmas limpas. É o print mais forte do portfólio inteiro.
- **Descrição para o 99Freelas:**
  > Limpeza e padronização de bases de clientes/cadastros: nomes, CPF (com validação), telefones, e-mails, datas e CEP, além de remoção de duplicatas inteligente. Entrego a base pronta para importar no sistema novo, uma lista de pendências para revisão e um relatório de tudo o que foi corrigido.
