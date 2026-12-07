# Gravador Estéreo 6.0 · pacote de reprodução

Pasta para entregar o projeto a outra plataforma de agentes de IA (ou a outro desenvolvedor).

| Item | Conteúdo |
|---|---|
| `AGENTS.md` | Comece por aqui: regras, mapa do código, como testar |
| `PROMPT_REPRODUCAO.md` | Prompt pronto para colar no agente |
| `docs/` | Especificação, arquitetura, detecção, áudio, registro e LGPD, configuração, interface, testes, decisões |
| `design-tokens.json` | Cores, fontes, raios e tamanhos (gerado de `src/g55/ui.py`) |
| `config.ini.exemplo` | Todas as chaves, comentadas |
| `src/` | Código-fonte da 6.0 (Python), `gerar_executavel.bat` e o LEIA-ME de uso |
| `testes/` | Teste de lógica, teste das melhorias da 6.0 e teste de interface com áudio simulado |
| `capturas/` | Mockups de referência (claro e escuro), com dados fictícios |

Diferenças para o pacote da 4.1:

- A interface foi refeita em Tkinter/ttk na 5.0 (o `tema.py` com CustomTkinter saiu; entrou o `ui.py`).
- A 6.0 trouxe recuperação de gravação, pré-gravação, volume, SHA-256, medidores, alertas, janela Gravações,
  pausa por reunião, junção do retorno, ticket copiado e prazo de guarda (LGPD).
- Novos módulos: `registro.py`, `recuperacao.py` e `historico.py`. Novo documento: `docs/REGISTRO_E_LGPD.md`.
