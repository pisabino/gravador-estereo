# Gravador Estéreo 7.0.0 · pacote de reprodução

Pasta para entregar o projeto a outra plataforma de agentes de IA (ou a outro desenvolvedor).

| Item | Conteúdo |
|---|---|
| `AGENTS.md` | Comece por aqui: regras, mapa do código, como testar |
| `PROMPT_REPRODUCAO.md` | Prompt pronto para colar no agente |
| `docs/` | Especificação, arquitetura, detecção, áudio, registro e LGPD, configuração, interface, testes, decisões |
| `design-tokens.json` | Cores, fontes, raios e tamanhos (gerado de `src/g55/ui.py`) |
| `config.ini.exemplo` | Todas as chaves, comentadas |
| `src/` | Código-fonte (Python), `gerar_executavel.bat`, `gerar_instalador.bat` e o LEIA-ME de uso |
| `testes/` | Teste de lógica, teste das melhorias da 6.0 e teste de interface com áudio simulado |
| `capturas/` | Telas de referência nos temas claro e escuro, com dados fictícios |

Na 6.1 (uso real): "Ouvir" por cópia e correção de ticket com erro visível, excluir gravações, Ajustes durante a
gravação, aviso de som mudo ou baixo com troca de dispositivo na hora, limite de som da saída e volume para voz
baixa, janelas sempre acima da principal e confirmação do ticket ao parar (com o número copiado). Detalhes em
`src/LEIA-ME.md` e nos requisitos marcados "(6.1)" em `docs/ESPECIFICACAO.md`.

Diferenças para o pacote da 4.1:

- A interface foi refeita em Tkinter/ttk na 5.0 (o `tema.py` com CustomTkinter saiu; entrou o `ui.py`).
- A 6.0 trouxe recuperação de gravação, pré-gravação, volume, SHA-256, medidores, alertas, janela Gravações,
  pausa por reunião, junção do retorno, ticket copiado e prazo de guarda (LGPD).
- Novos módulos: `registro.py`, `recuperacao.py` e `historico.py`. Novo documento: `docs/REGISTRO_E_LGPD.md`.
