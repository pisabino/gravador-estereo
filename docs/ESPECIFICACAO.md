# Especificação funcional · Gravador Estéreo 4.0

Requisitos numerados (RF = funcional, RN = não funcional) com critérios de aceite.
Independe da linguagem. A implementação de referência está em `src/`.

## 1. Contexto

- O softphone é um softphone usado pela equipe de suporte, normalmente como extensão do Chrome.
- O softphone não libera o áudio das ligações e não integra com o sistema de tickets.
- O objetivo é ter, em cada máquina, um arquivo de áudio por atendimento, identificado pelo ticket,
  para consulta e para transcrição futura.

## 2. Requisitos funcionais

### Gravação

- **RF01** Gravar duas fontes ao mesmo tempo: microfone escolhido (analista) e o que toca na saída
  escolhida (cliente), por loopback.
- **RF02** Gerar um único MP3 estéreo: esquerda analista, direita cliente, 16 kHz,
  taxa por canal configurável (24, 32, 48 kbps; padrão 32).
- **RF03** Manter as duas faixas alinhadas no tempo, inclusive em silêncio
  (tocar silêncio na saída durante a gravação).
- **RF04** Remover o vazamento da voz do cliente no microfone e da voz do analista na saída
  (filtro adaptativo), com opção para desligar.
- **RF05** Salvar em `<pasta>\AAAA-MM Mês\dd-mm HHhMM - Ticket N.mp3`
  (ou `- Sem ticket`), com sufixo ` (2)`, ` (3)` em nomes repetidos.
- **RF06** Gravar tags ID3: título, artista "Ticket N", álbum "Gravações", data e um comentário
  "Áudio gravado do ticket N em dd/mm/aaaa às hh:mm:ss, duração mm:ss. Esquerda: Analista. Direita: Cliente."
- **RF07** Acrescentar uma linha em `<pasta>\registro_gravacoes.csv` (separador `;`, UTF-8 com BOM) com:
  Ticket; Data; Início; Fim; Duração; Usuário; Início da gravação (manual, automático, atalho); Arquivo (relativo); Observações.
- **RF08** Avisar no status e no CSV quando uma faixa ficou sem áudio.

### Início e fim

- **RF10** Início manual pelo botão, atalho global (padrão Ctrl+Alt+G) e menu da bandeja.
- **RF11** Início automático opcional quando o programa do softphone toca som de forma contínua.
  Sensibilidade: alta (1 de 3 s com pico ≥ 0,003), normal (2 de 3 s, ≥ 0,005), baixa (3 de 3 s, ≥ 0,01).
- **RF12** Início automático opcional quando o programa do softphone abre o microfone
  (só para programas que soltam o microfone entre ligações).
- **RF13** Fim da gravação automática, configurável:
  - Automático: para sozinha ao detectar o fim (ver DETECCAO.md);
  - Avisar (padrão): o analista para; o gravador bipa e notifica quando a ligação parece encerrada;
  - Manual: o analista para, sem aviso.
- **RF14** Limite de segurança: gravação automática sem nenhuma fala por N minutos
  (padrão 10; 0 desliga) é encerrada e salva.
- **RF15** Gravação automática sem fala do analista (menos de 0,5 s de fala) é descartada, se a opção
  estiver ligada (toque não atendido).
- **RF16** Ao terminar por silêncio, cortar o silêncio final (mantendo pelo menos 2 s de áudio).
- **RF17** Depois de uma parada manual, não regravar a mesma ligação: a detecção só rearma quando
  o softphone fica 5 s sem som ou solta o microfone.
- **RF18** Botão "Detectar agora": tira a pausa, zera a detecção e, se o softphone estiver tocando, inicia.
- **RF19** Chave "Detecção automática" na janela principal liga e desliga o início automático e fica salva.

### Ticket

- **RF20** Campo Ticket na janela principal, editável a qualquer momento; aceita só dígitos;
  fica limpo ao fim de cada gravação.
- **RF21** Pergunta do ticket configurável: no fim (se o campo estiver vazio), no início, nos dois, nunca.
- **RF22** A pergunta do fim não bloqueia: a próxima ligação continua sendo detectada.
  Sem resposta no tempo configurado (1, 3, 5 min ou esperar), salva como "Sem ticket".

### Pausa

- **RF30** Painel de pausa com motivo (Reunião 60 min, Intervalo 15, Almoço 60, Outro 30) e tempo
  (15 min, 30 min, 1 h, 2 h, até retomar), mostrando a hora de volta.
- **RF31** Durante a pausa nada começa sozinho. A gravação em andamento continua.
  Se for automática, perguntar: Descartar ou Continuar gravando.
- **RF32** A pausa termina sozinha na hora marcada, com bipe e notificação; botão +15 min.
- **RF33** Atalho de pausa (padrão Ctrl+Alt+P) pausa por tempo configurável ou até retomar; de novo, retoma.

### Configuração e programa

- **RF40** Assistente na primeira execução: boas-vindas, headset (com barras de nível), softphone
  (com ligação de teste que descobre o programa pelo microfone ou pelo som), pasta e qualidade, resumo.
- **RF41** Central de ajustes com 8 páginas: Disparos, Ticket e salvamento, Pausa e avisos, Áudio,
  softphone, Arquivos, Programa, Diagnóstico. Salvar valida e aplica sem reiniciar.
- **RF42** Perfis rápidos: Automático, Semiautomático (padrão), Manual; combinações diferentes
  aparecem como "personalizado".
- **RF43** Atalhos editáveis, validados (modificador + letra, número ou F1 a F12, diferentes entre si)
  e trocados na hora.
- **RF44** Tema claro (padrão), escuro ou do sistema.
- **RF45** Ícone na bandeja na cor do estado, com menu; fechar a janela só esconde.
- **RF46** Instância única; início com o Windows opcional (minimizado).
- **RF47** Diagnóstico: versão, modo observado, abrir log e configuração, esquecer o que foi aprendido,
  restaurar padrões (sem mexer em headset, pasta e softphone).
- **RF48** Log em arquivo com cada mudança de sinal, início, fim e motivo.

## 3. Requisitos não funcionais

- **RN01** Windows 10 ou 11; executável único, sem instalação.
- **RN02** Nenhuma chamada de rede.
- **RN03** Ciclo da interface a cada 250 ms; detecção a cada 1 s; uma exceção no ciclo não para a detecção.
- **RN04** Configuração gravada de forma atômica (arquivo temporário + troca).
- **RN05** Uso de disco: cerca de 29 MB por hora a 32 kbps por canal.
- **RN06** Interface em português do Brasil, no visual do Painel de Status.

## 4. Critérios de aceite principais

Ver `TESTES.md`. Uma entrega só é aceita quando os cenários A1 a A14 passam.
