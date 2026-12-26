# Especificação funcional · Gravador Estéreo 7.0.0

Requisitos numerados (RF = funcional, RN = não funcional) com critérios de aceite.
Independe da linguagem. A implementação de referência está em `src/`.

## 1. Contexto

- O softphone é usado por analistas de atendimento, normalmente como extensão do Chrome.
- O softphone não libera o áudio das ligações e não integra com o sistema de tickets.
- O objetivo é ter, em cada máquina, um arquivo de áudio por atendimento, identificado pelo ticket,
  para consulta e para transcrição futura, guardado só pelo tempo necessário.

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
- **RF07** Acrescentar uma linha em `registro_gravacoes.csv` com as colunas de `REGISTRO_E_LGPD.md`,
  incluindo o SHA-256 do MP3.
- **RF08** Avisar no status e no CSV quando uma faixa ficou sem áudio.
- **RF09** Gravação sem áudio (menos de 0,5 s) é descartada com o motivo no log, sem erro.

### Gravação: segurança e qualidade (6.0)

- **RF50** Recuperação: o áudio bruto vai para o disco a cada 3 s, numa pasta por gravação em
  `%APPDATA%\GravadorEstereo\em_andamento`, com `info.json` (início, origem, ticket digitado, pid).
  Na abertura seguinte, a pergunta "Recuperar gravação?" oferece Recuperar, Descartar ou Depois.
  A recuperada é salva normalmente, com origem "recuperada". Pastas antigas `gravador_estereo_*` da pasta
  temporária (versões anteriores) também são encontradas.
- **RF51** Pré-gravação (opcional, desligada por padrão): enquanto aguarda, guarda na memória os últimos
  N segundos (padrão 5, máximo 15) do microfone e da saída. Ela só fica ligada com a detecção automática ativa;
  ao iniciar uma gravação (automática ou manual) com ela ligada, esse trecho entra no começo da gravação e o horário de início recua os N segundos. Fica anotado no CSV.
- **RF52** Volume: ao salvar, cada faixa passa por filtro passa-alta de 80 Hz e por ajuste de volume
  (alvo de RMS 3300 na fala, ganho entre 0,5 e 10 na 6.1; o ganho para antes de o ruído de fundo, percentil 20 dos
  blocos, passar de RMS 450; limite suave). O ajuste em dB vai para Observações.
  Opção para desligar.
- **RF53** Espaço em disco: abaixo de 100 MB livres (pasta das gravações ou pasta de dados), não inicia e avisa.
  Abaixo de 1 GB, avisa no máximo uma vez por hora.
- **RF54** Troca de dispositivo: se uma faixa ficar 3 s sem receber blocos (headset desconectado), fechar a
  parte atual e continuar numa nova parte, no dispositivo configurado ou no padrão do Windows.
  Ao salvar, as partes são emendadas mantendo o alinhamento. A troca vai para o CSV e para o cartão.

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
- **RF55** Retorno do cliente (6.0): se uma gravação começar até `juntar_janela_seg` (60 s) depois do fim da
  anterior salva com sucesso, o cartão mostra "Juntar com a ligação das HH:MM". Marcado, ao salvar o
  áudio novo é emendado ao anterior com 1 s de silêncio, o MP3 anterior é substituído, a linha do CSV é
  atualizada ("Inclui o retorno das HH:MM.") e o ticket é herdado se o campo estiver vazio.
  As faixas da última gravação ficam em `%APPDATA%\GravadorEstereo\recente` por 10 minutos.

### Ticket

- **RF20** Campo Ticket na janela principal, editável a qualquer momento; aceita só dígitos;
  fica limpo ao fim de cada gravação. O valor digitado vai para o `info.json` (recuperação).
- **RF21** Pergunta do ticket configurável: no fim (se o campo estiver vazio), no início, nos dois, nunca.
- **RF22** A pergunta do fim não bloqueia: a próxima ligação continua sendo detectada.
  Sem resposta no tempo configurado (1, 3, 5 min ou esperar), salva com o ticket do campo ou como "Sem ticket".
- **RF23** (6.1) Confirmação ao parar: a janela "Ticket da ligação" mostra a hora e a duração, o campo já
  preenchido com o ticket digitado, "Salvar", "Usar o copiado: N" (se houver ticket copiado na ligação ou nos 10 min
  antes, diferente do digitado) e "Deixar sem ticket". Com `confirmar_ticket_fim` (padrão sim), aparece mesmo com o
  campo preenchido.
- **RF56** Lembrete (6.0): campo vazio depois de 60 s de gravação ganha contorno âmbar e o texto
  "Informe o ticket desta ligação." Some ao digitar.
- **RF57** Ticket copiado (6.0): o gravador observa a área de transferência. Se o texto copiado for um ticket
  (4 a 8 dígitos, com ou sem "#", "Ticket N" ou link do sistema de tickets `.../Ticket/Edit/N`) até 10 min antes ou
  durante a gravação, aparece "Usar o ticket copiado: N". O que já estava copiado ao abrir o programa é ignorado.
- **RF59** (6.1) "Ouvir" abre uma cópia do MP3 numa pasta temporária, para o player não prender o original.
  Se a correção ou a exclusão encontrar o arquivo preso, a mensagem diz que ele está aberto em outro programa,
  dentro da própria janela, e o caso vai para o log.
- **RF58** Correção de ticket (6.0): na janela Gravações, corrigir o ticket renomeia o MP3, ajusta as tags,
  atualiza a linha do CSV com a nota "Ticket corrigido em dd/mm/aaaa hh:mm (antes: X)" e refaz o SHA-256.

### Pausa

- **RF30** Painel de pausa com motivo (Reunião 60 min, Intervalo 15, Almoço 60, Outro 30) e tempo
  (15 min, 30 min, 1 h, 2 h, até retomar), mostrando a hora de volta.
- **RF31** Durante a pausa nada começa sozinho. A gravação em andamento continua.
  Se for automática, perguntar: Descartar ou Continuar gravando.
- **RF32** A pausa termina sozinha na hora marcada, com bipe e notificação; botão +15 min.
- **RF33** Atalho de pausa (padrão Ctrl+Alt+P) pausa por tempo configurável ou até retomar; de novo, retoma.
- **RF34** Pausa por reunião (6.0): a cada 2 s, os títulos das janelas visíveis são comparados com padrões de
  Meet, Zoom e Teams e com palavras extras configuradas. Com reunião aberta e sem pausa, pausa sozinho
  ("Pausado: reunião aberta (título). Volta quando ela fechar."). Volta 10 s depois que a reunião some.
  Se o analista retomar na mão, aquela reunião (mesmo título) é ignorada até fechar.

### Indicação (6.0)

- **RF60** Medidores "Você" e "Cliente" no painel de diagnóstico, atualizados a cada 250 ms (zerados fora da gravação).
- **RF69** (6.2) Painel de diagnóstico do áudio, de altura fixa, abaixo do cartão: três indicadores (Normal verde,
  Instável âmbar, Erro vermelho; só um aceso durante a gravação, todos apagados fora dela), os medidores, uma
  mensagem de até 3 linhas e uma linha de ações. Uma situação nova só aparece se continuar por 3 s (a troca feita
  pelo analista e a reconexão do fone aparecem na hora). Classificação, na ordem:
  1. até 20 s depois de uma troca, ou nos primeiros 20 s: Normal, "Verificando o áudio...";
  2. fone reconectado no padrão (30 s): Instável; áudio parado que não voltou (10 s): Erro;
  3. algum lado sem blocos há 1 s (cortes curtos): Instável;
  4. softphone tocando em outra saída com o cliente mudo ou baixo: Erro com "Gravar de [saída]";
  5. cliente mudo 20 s com o analista falando, ou microfone mudo com o cliente falando: Erro;
  6. cliente ou microfone com pico máximo < 5% em 20 s: Instável;
  7. senão: Normal, "Tudo certo. Seguem gravando o microfone X e a saída Y."
- **RF71** (6.4, substitui RF69 na janela principal e RF70b/RF70c) Janela principal com o espaçamento da 6.2 e
  altura conforme o conteúdo (sem espaço reservado). O diagnóstico na janela é só um semáforo de três luzes
  (verde Normal, amarela Instável, vermelha Erro; apagadas fora da gravação), com dica ao parar o mouse (o motivo) e
  clique que abre Ajustes > Diagnóstico. Com a luz vermelha, aparece "Resolver" (abre o diagnóstico). A
  classificação e o atraso de 3 s seguem o RF69. Lembrete do ticket só pela borda âmbar. Barra inferior numa linha.
- **RF72** (6.4) Ajustes > Diagnóstico: "Áudio ao vivo" (nível e texto sem o prefixo, "Gravar de [saída]" quando há
  sugestão, "Trocar saída" e "Trocar microfone" com o menu de dispositivos, microfone e saída gravados com "com som"
  ou "sem som há N s", onde o softphone toca, medidores; atualiza a cada 250 ms gravando e 1 s parado, só com a aba
  visível); "Eventos" (as 4 mudanças de luz mais recentes, hora e texto em uma linha; ficam até a próxima gravação);
  "Programa" (resumo, abrir log e configuração, esquecer o aprendido, restaurar).
- **RF73** (6.4) Bandeja: com Instável ou Erro durante a gravação, selo âmbar ou vermelho com "!" no ícone e o
  motivo na dica do ícone.
- **RF70c** (6.3, substituído pelo RF71) Janela compacta (521 px de altura no tema claro, a 96 dpi): estado, origem e cronômetro (base + 9)
  numa linha; status em 2 linhas pequenas; medidores lado a lado; mensagem do diagnóstico em 2 linhas; "Juntar" na
  linha de ações do diagnóstico quando ela está livre (ações de erro ou instabilidade têm prioridade); título do
  ticket vira o lembrete e divide a linha com "Usar o copiado: N"; texto da detecção em 1 linha e "+15 min" na linha
  da chave. Ao iniciar, o status mostra "Começou às HH:MM." (os dispositivos aparecem no diagnóstico).
- **RF70b** (6.2) Janela principal de tamanho fixo: status do cartão (2 linhas), "Juntar" (uma linha de botão),
  lembrete e sugestão de ticket, texto da detecção (2 linhas) e mensagem do diagnóstico (3 linhas) têm espaço
  reservado; a janela não muda de tamanho entre os estados.
- **RF61** Canal mudo (6.1): depois de 20 s de gravação, se um lado estiver 20 s sem som enquanto o outro falou nos
  últimos 5 s, mostrar o aviso no cartão (vermelho) e uma notificação (uma por gravação e por lado). "Som" na saída =
  pico ≥ 200 (0,6%, como a detecção); no microfone = pico ≥ 1000 (3%, por causa do ruído do ambiente).
- **RF64** Som baixo (6.1): lado com som nos últimos 20 s, mas pico máximo abaixo de 5% → aviso em âmbar
  ("O som do cliente está baixo..."), sem notificação.
- **RF65** Saída errada (6.1): durante a gravação, o gravador lê o som de cada saída e das sessões do programa do
  softphone nela. Se o softphone estiver tocando numa saída diferente da gravada, o aviso diz isso e oferece
  "Gravar de [saída]" (troca com um clique).
- **RF66** Troca de dispositivo pelo analista (6.1): o aviso oferece "Trocar saída" ou "Trocar microfone" (menu com os
  dispositivos, marcando "em uso" e "com som agora") e "Ajustes de áudio". A troca fecha a parte atual e continua
  numa nova parte (como RF54), anota no CSV e espera 20 s antes de avisar de novo. Não muda a configuração salva.
- **RF67** (6.1) Excluir na janela Gravações: seleção de uma ou várias (Ctrl), confirmação "Excluir N gravações?",
  exclusão definitiva, nota "Áudio excluído pelo usuário em dd/mm/aaaa." no CSV, log.
- **RF62** Janela Gravações: período Hoje ou 7 dias, resumo (quantidade, tempo total, quantas sem ticket),
  lista com Hora, Ticket, Duração e Início; "Sem ticket" em âmbar; arquivo excluído marcado. Ações: Ouvir
  (também duplo clique), Mostrar na pasta, Corrigir ticket, Abrir pasta. Mostra só as gravações do usuário atual.
- **RF63** Notificação ao salvar: "Salvo: Ticket N (mm:ss). Clique em Gravações para ouvir ou corrigir."

### Prazo de guarda (LGPD, 6.0)

- **RF70** Aba LGPD nos Ajustes: modo (Perguntar antes de excluir, Excluir automaticamente, Não excluir) e prazo
  (30, 60, 90, 180 dias ou 1 ano; padrão Perguntar e 90 dias).
- **RF71** Verificar ao abrir o programa (depois da recuperação) e a cada 6 h. Vencida = MP3 com data
  (pelo nome da pasta e do arquivo; senão, pela data do arquivo) anterior a hoje menos o prazo.
- **RF72** Modo Perguntar: diálogo "N gravações passaram de D dias", com tamanho e data da mais antiga,
  "Excluir agora" e "Lembrar amanhã" (fechar a janela também adia). Adiar grava `retencao_adiada_ate`
  com a data de amanhã; a pergunta volta nesse dia.
- **RF73** A aba LGPD mostra a contagem ao vivo e tem "Excluir agora" com confirmação em dois cliques.
- **RF74** Exclusão definitiva (sem Lixeira). A linha do CSV fica, com a nota
  "Áudio excluído em dd/mm/aaaa (prazo de guarda de N dias)." Pastas de mês vazias são removidas.
- **RF75** A aba explica a base: Decreto 13.135/2026 art. 19 (mínimo de 90 dias no SAC regulado) e LGPD
  arts. 15 e 16 (eliminar quando não for mais necessário), com a recomendação de validar com o jurídico.

### Configuração e programa

- **RF40** Assistente na primeira execução: boas-vindas, áudio (com barras de nível), softphone
  (com ligação de teste que descobre o programa pelo microfone ou pelo som), pasta e qualidade, resumo.
- **RF49** (6.1) Ajustes durante a gravação: abrem normalmente, com o aviso "Gravação em andamento". Microfone,
  saída e detecção valem a partir da próxima ligação (o detector novo é criado quando a gravação termina); o resto
  vale na hora. Os atalhos seguem ativos; captura de atalho, ligação de teste e assistente ficam indisponíveis.
  A detecção do fim continua funcionando com os Ajustes abertos.
- **RF68** (6.1) Janelas secundárias (Ajustes, Gravações, assistente, pausa, diálogos) ficam acima da janela principal
  (janela dona), inclusive com "Manter na frente". Com a principal escondida na bandeja, as perguntas aparecem
  sozinhas, na frente dos outros programas.
- **RF41** Ajustes com 9 abas: Disparos, Ticket, Pausa, Áudio, Softphone, Arquivos, LGPD, Programa, Diagnóstico.
  Salvar valida e aplica sem reiniciar.
- **RF42** Perfis rápidos: Automático, Semiautomático (padrão), Manual; combinações diferentes
  aparecem como "personalizado".
- **RF43** Atalhos capturados pelo teclado (clique e aperte), validados (modificador + letra, número ou F1 a F12,
  diferentes entre si) e trocados ao salvar. Se o Windows recusar a combinação, ouvir o teclado direto;
  mostrar o estado de cada atalho.
- **RF44** Tema claro (padrão), escuro ou do sistema, trocado na hora em todas as janelas abertas.
- **RF45** Ícone na bandeja na cor do estado, com menu; fechar a janela só esconde.
- **RF46** Instância única; início com o Windows opcional (minimizado).
- **RF47** Diagnóstico: versão, modo observado, abrir log e configuração, esquecer o que foi aprendido,
  restaurar padrões (sem mexer em headset, pasta e softphone).
- **RF48** Log em arquivo com cada mudança de sinal, início, fim, motivo, trocas de dispositivo, alertas,
  recuperações e exclusões por prazo.

## 3. Requisitos não funcionais

- **RN01** Windows 10 ou 11; executável único, sem instalação.
- **RN02** Nenhuma chamada de rede.
- **RN03** Ciclo da interface a cada 250 ms; verificações de gravação, área de transferência, pré-gravação e
  reunião a cada 1 s; uma exceção no ciclo não para a detecção. Leitura dos sinais do Windows fora da thread
  da interface.
- **RN04** Desempenho de referência (ambiente de teste): janela principal em cerca de 90 ms, Ajustes em cerca
  de 25 ms (9 abas), troca de aba em até 10 ms, troca de tema em cerca de 20 ms.
- **RN05** Configuração, CSV e `info.json` gravados de forma atômica (arquivo temporário + troca).
- **RN06** Uso de disco: cerca de 29 MB por hora a 32 kbps por canal.
- **RN07** Interface em português do Brasil, paleta neutra, cores suaves só nos estados, tema claro e escuro.
- **RN08** Pré-gravação desligada por padrão, porque mantém o microfone aberto o tempo todo.

## 4. Critérios de aceite principais

Ver `TESTES.md`. Uma entrega só é aceita quando os testes automatizados passam e os cenários A1 a A30
foram verificados (os que dependem de Windows real, num Windows real).
