# Prompt para reproduzir o projeto em outra plataforma de agentes

Copie o bloco abaixo como primeira mensagem para o agente, junto com esta pasta inteira.

---

Você vai reproduzir (ou manter) o **Gravador Estéreo 4.0**, um programa de bandeja para Windows que grava
cada ligação do softphone num único MP3 estéreo (esquerda: microfone do analista; direita: saída de
áudio do cliente, por loopback) e registra o número do ticket.

Antes de escrever código:

1. Leia `AGENTS.md` inteiro. As regras da seção 2 são obrigatórias.
2. Leia `docs/ESPECIFICACAO.md` (requisitos RF/RN), `docs/DETECCAO.md` (máquina de estados),
   `docs/AUDIO.md`, `docs/CONFIGURACAO.md` e `docs/INTERFACE.md`.
3. Veja as telas em `capturas/` e as cores em `design-tokens.json`.

Tarefa:

- Se a pilha for Python + Windows, parta de `src/` e mantenha a estrutura de módulos.
- Se for outra pilha, implemente os mesmos requisitos e mantenha os nomes das chaves do `config.ini`,
  o formato dos nomes de arquivo e as colunas do CSV.
- Interface em português do Brasil, no visual descrito em `docs/INTERFACE.md`.
- Nenhuma chamada de rede e nenhuma API paga.

Entrega:

- Rode `testes/teste_logica.py` e `testes/teste_ui.py` (ou equivalentes na nova pilha).
- Mostre as capturas das telas lado a lado com as de referência.
- Liste quais cenários de `docs/TESTES.md` (A1 a A14) foram verificados e quais dependem de um Windows real.
- Atualize a versão e a seção "O que mudou" do `LEIA-ME.md`.

Se algo na especificação estiver ambíguo, pergunte antes de decidir. Não invente integrações com o
softphone ou o sistema de tickets: a única documentada está em `docs/DECISOES.md`, seção 4.
