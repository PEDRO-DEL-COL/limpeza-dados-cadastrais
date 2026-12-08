# Contexto
Projeto de portfólio público. A especificação completa está em docs/SPEC.md: siga-a.
Plano por etapas na seção 9 da SPEC.

# Regras
- Windows + PowerShell. Python 3.11+, ambiente em .venv.
- Só dados fictícios (gerados por scripts/gerar_dados.py).
- Nada de credenciais no código; use .env (que está no .gitignore).
- Antes de considerar uma etapa pronta: rode `pytest` e rode o programa de ponta a ponta.
- Mantenha o README atualizado quando mudar comandos ou estrutura.
- Commits pequenos, mensagens em português no padrão "tipo: descrição".
- Cada regra de limpeza é uma função pura: recebe o valor e devolve (valor_novo, status, mensagem).
- Falso positivo na deduplicação (juntar pessoas diferentes) é pior que falso negativo: na dúvida, vai para Pendências.
