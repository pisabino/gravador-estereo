# AGENTS.md · Gravador Estéreo 4.0

Instruções para um agente de IA que vai reproduzir, manter ou portar este projeto.
Leia este arquivo inteiro antes de mexer no código.

## 1. O que é

Programa de bandeja para Windows 10/11 que grava cada ligação do softphone
(extensão do Chrome, site ou aplicativo) num único MP3 estéreo:

- canal esquerdo = microfone (analista);
- canal direito = saída de áudio (cliente), capturada por loopback WASAPI.

O analista informa o número do ticket. Cada gravação vira um arquivo
`AAAA-MM Mês\dd-mm HHhMM - Ticket N.mp3` e uma linha em `registro_gravacoes.csv`.
A gravação pode começar e terminar sozinha (detecção pelo som do softphone) ou pelo botão/atalho.

## 2. Regras que não podem ser quebradas

1. **Tudo local.** Nenhuma API paga, nenhum envio de áudio para a nuvem.
2. **Um arquivo por atendimento.** Pausas e esperas dentro da ligação nunca podem gerar
   arquivos picados. O padrão é: começa sozinho, o analista para, o gravador só avisa.
3. **Nada bloqueia o ciclo de detecção.** Perguntas ao usuário (ticket, pausa) são janelas
   não modais. Exceções no ciclo são registradas e o ciclo continua.
4. **O gravador nunca detecta a si mesmo.** O próprio executável e o Python são excluídos
   dos sinais de microfone e som.
5. **Configuração pela interface.** Toda chave do `config.ini` tem controle na tela Ajustes.
   Configurações antigas continuam sendo lidas (compatibilidade).
6. **Visual do Painel de Status.** Todas as cores e componentes saem de `g55/tema.py`
   (ver `design-tokens.json`). Nenhuma tela define cor própria.
7. **Textos em português do Brasil**, frases curtas, sem jargão técnico na interface.
8. **LGPD.** Gravação de voz é dado pessoal. Não adicione telemetria, upload ou
   compartilhamento sem decisão explícita do responsável.

## 3. Mapa do código (`src/g55`)

| Módulo | Responsabilidade |
|---|---|
| `__init__.py` | `VERSAO` |
| `config.py` | Chaves, padrões, leitura (empresa + usuário), tipagem, gravação atômica |
| `tema.py` | Tokens de cor, fontes, componentes (cartão, botões, chave, segmentado, pílula), logo e ícone da bandeja |
| `audio.py` | Dispositivos WASAPI, captura em WAV, conversão 16 kHz, separação de vozes, MP3 + ID3, CSV |
| `sessoes.py` | Som por programa (pycaw: `IAudioMeterInformation` por sessão) |
| `sistema.py` | Microfone em uso (registro), atalhos globais, bipe, instância única, início com o Windows, log |
| `deteccao.py` | `MonitorLigacao` (decide iniciar/parar) e `DetectorLigacao` (ligação de teste do assistente) |
| `assistente.py` | Assistente em 5 passos; base reaproveitada pela central de ajustes |
| `configuracoes.py` | Central de ajustes com menu lateral (8 páginas) |
| `app.py` | Janela principal, ciclo de 250 ms, gravação, pausa, pergunta do ticket, bandeja |

## 4. Como trabalhar

- Python 3.12 ou 3.13. Dependências em `src/requirements.txt`.
- Teste de lógica (qualquer sistema): `python testes/teste_logica.py src`
- Teste de interface com áudio simulado (Linux + Xvfb ou Windows):
  `python testes/teste_ui.py src pasta_capturas [claro|escuro]`
- Build: `src/gerar_executavel.bat` num Windows. Gera `dist/GravadorEstereo.exe`.
- Antes de entregar: rodar os dois testes, conferir as capturas e atualizar
  `VERSAO` e o `LEIA-ME.md` (seção "O que mudou").

## 5. Ao portar para outra pilha

A especificação funcional está em `docs/ESPECIFICACAO.md` e não depende de Python.
Os pontos que dependem do Windows estão em `docs/ARQUITETURA.md`, seção "Dependências da plataforma".
Mantenha os nomes das chaves do `config.ini` para que configurações existentes continuem valendo.

## 6. Documentos

| Arquivo | Conteúdo |
|---|---|
| `PROMPT_REPRODUCAO.md` | Prompt pronto para colar em outra plataforma de agentes |
| `docs/ESPECIFICACAO.md` | Requisitos, comportamentos e critérios de aceite |
| `docs/ARQUITETURA.md` | Módulos, ciclo, threads, dependências da plataforma |
| `docs/DETECCAO.md` | Sinais e máquina de estados da detecção |
| `docs/AUDIO.md` | Captura, separação de vozes, MP3, nomes, CSV |
| `docs/CONFIGURACAO.md` | Todas as chaves do `config.ini` |
| `docs/INTERFACE.md` | Telas, componentes e tokens |
| `docs/TESTES.md` | Cenários de aceite |
| `docs/DECISOES.md` | Histórico de decisões, limitações e próximos passos |
| `design-tokens.json` | Cores e medidas do tema |
| `config.ini.exemplo` | Configuração comentada |
| `capturas/` | Telas de referência da v4.0 |
