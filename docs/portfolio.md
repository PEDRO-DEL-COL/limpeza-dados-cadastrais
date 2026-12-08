# Material de portfólio

Roteiro para produzir o GIF, os prints e os textos do 99Freelas. Tudo fica em `docs/img/`, e o mesmo material serve para o README e para o portfólio.

## 1. GIF de demonstração (10 a 20 s) com o ScreenToGif

**Preparação**
1. Rode `python scripts/gerar_dados.py` para garantir `dados/entrada/` limpa e apague `dados/saida/` (deixe só o `.gitkeep`).
2. Feche o Excel e outros programas; use tema claro e zoom de fonte confortável (Excel a 110%).
3. Abra o terminal (PowerShell) na raiz do projeto, com a venv ativa (`.venv\Scripts\activate`), e deixe a tela limpa (`cls`).
4. Janela de gravação sugerida: **1280 x 720**, 15 fps. Terminal com fonte grande (14 a 16 pt).

**Roteiro (cenas)**
1. **Antes, com zoom nos piores exemplos (4 a 6 s):** abra `dados/entrada/clientes_baguncados.xlsx` e dê zoom (150%) em linhas com vários defeitos ao mesmo tempo. As mais bagunçadas da base são os ids 603, 1481, 3542, 4041 e 60 (use Ctrl+L e digite o número da linha). Mostre: nomes em CAIXA ALTA e com espaços extras, CPF sem pontuação ou sem os zeros, telefones em formatos diferentes, e-mails como `hotmial.com`, datas como `37859` (serial do Excel) e CEP sem hífen. Dica: filtre a coluna `nome` por texto que começa com espaço para achar os piores.
2. **Comando (3 a 5 s):** no terminal, digite (ou cole) exatamente:
   ```powershell
   python -m limpeza --entrada dados/entrada/clientes_baguncados.xlsx --saida dados/saida/
   ```
   Deixe a tabela "Resultado por campo" e o painel "Resumo" aparecerem (5.000 registros lidos, 952 duplicatas removidas, 410 pendências, qualidade 45% para 95%).
3. **Depois, lado a lado (5 a 8 s):** abra `dados/saida/clientes_limpos.xlsx` na aba `Base_Limpa` e, em outra janela ao lado, a planilha original nas mesmas linhas. Mostre a mesma pessoa (ids 603 e 4041) bagunçada à esquerda e limpa à direita.
4. **Pendências e resumo (3 a 5 s):** mostre a aba `Pendencias` (motivo de cada caso, ex.: CPF inválido) e termine na aba `Resumo` com os dois gráficos de barras.

**Salvar e ativar**
- No ScreenToGif, use o Editor para cortar pausas e exporte em **GIF, até 3 MB** (reduza a janela ou os fps se passar). Salve como `docs/img/demo.gif`.
- No `README.md`, descomente a linha `<!-- ![Demonstração](docs/img/demo.gif) -->` (remova `<!--` e `-->`). A imagem `docs/img/terminal.svg` pode continuar abaixo dela.

## 2. Prints (3) e capa

Salve em `docs/img/`:
- `excel_antes.png`: a planilha bagunçada com zoom em algumas linhas (o print "antes").
- `excel_base_limpa.png`: aba `Base_Limpa` aberta (tabela formatada, filtros, mesmas linhas do print "antes"). Descomente a linha correspondente no README.
- `excel_resumo.png`: aba `Resumo` com os gráficos. Descomente a linha correspondente no README.
- `capa.png` (**1200 x 800**): print lado a lado do antes e do depois com um título grande feito no Canva, como "5.000 cadastros prontos para importar".

O **antes x depois** do README (tabela com 5 linhas originais e as mesmas limpas) é o material mais forte: use também como imagem no portfólio (print da tabela renderizada no GitHub). Para trocar os exemplos, rode `python scripts/gerar_exemplo.py`, que regenera `docs/antes_depois.md`.

## 3. Descrição para o 99Freelas

> Limpeza e padronização de bases de clientes/cadastros: nomes, CPF (com validação), telefones, e-mails, datas e CEP, além de remoção de duplicatas inteligente. Entrego a base pronta para importar no sistema novo, uma lista de pendências para revisão e um relatório de tudo o que foi corrigido.
>
> Nesta demonstração, uma base de 5.000 clientes (nomes em caixa alta, CPFs sem pontuação e alguns inválidos, telefones em 10 formatos, datas misturadas e clientes repetidos) vira uma base limpa em cerca de 4 segundos. O programa não junta pessoas diferentes por engano: na dúvida, o caso vai para a lista de pendências.

**Antes x Depois**
- Antes: importação rejeitada pelo sistema novo, 45% dos dados corretos, o mesmo cliente cadastrado várias vezes.
- Depois: 1 comando, ~4 segundos, base padronizada, log de cada alteração e pendências com o motivo.

## 4. Repositório

- Nome: `limpeza-dados-cadastrais` (público, licença MIT, quando for publicado).
- Descrição sugerida do GitHub: "Limpa, valida e deduplica bases de cadastro bagunçadas e entrega um arquivo pronto para importar, com relatório do que foi corrigido."
- Topics: `python` `pandas` `data-cleaning` `cpf` `validacao` `deduplicacao` `portfolio`
