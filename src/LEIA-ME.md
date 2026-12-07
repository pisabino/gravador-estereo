# Gravador Estéreo · versão 4.0

Programa para Windows que grava as ligações do softphone num único MP3 estéreo, pede o número do ticket e registra ticket, data e hora. Funciona só na máquina, sem serviço pago.

## O que mudou na versão 4.0

**Visual do Painel de Status.** Fundo branco, cartões com borda cinza clara, botão principal preto e etiquetas em tons pastel (cinza "Pronto", vermelho "Gravando", laranja "Salvando", azul "Pausado"). O ícone perto do relógio usa o mesmo logo do headset, na cor do estado. Há tema escuro opcional em **Ajustes > Programa**.

**Central de ajustes reformulada**, com menu lateral:

| Página | O que controla |
|---|---|
| Disparos | Perfil rápido (Automático, Semiautomático, Manual) · Início automático ou manual · Sensibilidade (alta 1 s, normal 2 s, baixa 3 s) · Começar também pelo microfone · Descartar se ninguém falar · Fim automático, com aviso ou manual · Silêncio para encerrar (30 s a 2 min) · Tempo do aviso (1 a 3 min) · Limite de segurança |
| Ticket e salvamento | Quando perguntar o ticket (no fim, no início, nos dois, nunca) · Tempo para responder (1, 3, 5 min ou esperar) |
| Pausa e avisos | Duração da pausa pelo atalho · Bipe · Notificações do Windows |
| Áudio | Microfone, saída, barras de teste e separação das vozes |
| softphone | Onde o softphone roda e a ligação de teste |
| Arquivos | Pasta e qualidade do MP3 |
| Programa | Manter na frente · Abrir com o Windows · Tema · Atalhos de teclado editáveis (valem na hora, sem reabrir) |
| Diagnóstico | Versão, modo observado, abrir log e configuração, esquecer o que foi aprendido, restaurar padrões |

Novas chaves no `config.ini`: `sensibilidade`, `iniciar_pelo_microfone`, `descartar_sem_voz`, `aviso_fim`, `aviso_fim_seg`, `ticket_espera_min`, `pausa_atalho_min`, `sons`, `notificacoes`, `tema`. As configurações antigas continuam valendo.

## O que mudou na versão 3.8

- Chave **Detecção automática** no topo da janela principal. Ligada, a gravação começa sozinha quando o softphone toca som. Desligada, o agente grava pelo botão ou Ctrl+Alt+G. A escolha fica salva e também aparece em **Ajustes > Gravação**.

## O que mudou na versão 3.7

**Janela principal mais simples**, focada em gravar, informar o ticket e seguir para a próxima:

- cronômetro, campo **Ticket** e botão **Iniciar / Parar gravação**;
- uma linha com **Pausar**, **Gravações** e **Ajustes**;
- no rodapé, o que o gravador está ouvindo (ex.: `chrome.exe: ● tocando`) e o link **Detectar agora**.

**Ticket:**

- A janelinha que pedia o ticket no início da gravação vem **desligada**. Digite o ticket no campo da janela principal a qualquer momento.
- Ao parar, se o campo estiver vazio, o gravador pergunta: "Deseja informar o ticket antes de salvar?", com **Salvar** e **Salvar sem ticket**. A pergunta aparece centralizada sobre a janela principal.

**Central de configurações** (botão **Ajustes**), em abas:

| Aba | O que tem |
|---|---|
| Gravação | Começar a gravar sozinho · Parar sozinho no fim da ligação · Limite de segurança (desligado, 5, 10, 15 ou 30 min) · Perguntar o ticket antes de salvar (desligado = salvamento automático) · Pedir o ticket no início · Remover vazamento entre as vozes · Manter a janela na frente · Abrir com o Windows |
| Áudio | Microfone e saída, com barras de volume para testar |
| softphone | Onde o softphone roda e a ligação de teste |
| Arquivos | Pasta das gravações e qualidade do MP3 |

O **assistente passo a passo** continua disponível na própria central.

## O que mudou na versão 3.6

**Fim dos mini arquivos.** O fim automático cortava o atendimento a cada pausa longa entre o cliente e o analista. Agora:

- **Padrão: "você para".** A gravação **começa sozinha** quando o softphone toca som e **continua gravando** até você clicar em **Parar gravação** (ou Ctrl+Alt+G, ou o menu do ícone perto do relógio). Pausas, esperas e silêncios não cortam mais a ligação: sai **um arquivo por atendimento**.
- **Aviso de fim:** quando a ligação parece ter terminado (a saída do softphone fechada e ninguém falando por 90 s), o gravador dá um bipe e mostra "A ligação parece ter terminado. Clique em Parar gravação". Ele só avisa, não para.
- **Limite de segurança:** se a gravação ficar 10 min sem ninguém falar (o analista esqueceu de parar), ela é encerrada e salva sozinha, sem o silêncio do final. O tempo fica em `limite_seguranca_min` no `config.ini` (0 desliga).
- **Chave "Parar sozinho quando a ligação terminar"** na janela e no assistente. Ligada, a gravação para sozinha no fim da ligação, agora com esperas maiores (60 s de silêncio ou 45 s com a saída do softphone fechada) para não dividir o atendimento.

## O que mudou na versão 3.5

- **Correção: a gravação automática não voltava depois da pausa.** Ao retomar, o gravador esperava a "ligação atual" acabar, e só considerava a ligação acabada quando a saída de áudio do Chrome fechava. Com uma aba de reunião ou de vídeo aberta, a saída do Chrome fica aberta para sempre, e a gravação automática nunca voltava. Agora:
  - ao **retomar**, a detecção recomeça do zero, sem espera;
  - depois de uma **parada manual**, a detecção volta 5 s depois que o softphone para de tocar som, mesmo com a saída do Chrome aberta;
  - se a saída do Chrome já estava aberta antes da ligação, o fim da ligação é decidido pelo silêncio normal (30 s), e ligações seguidas não se juntam num arquivo só.
- **Novo botão "Detectar ligação agora"** (também no menu do ícone perto do relógio). Ele tira a pausa, recomeça a detecção e, se o softphone estiver tocando naquele momento, já começa a gravar. Use quando perceber que uma ligação não começou a ser gravada.
- **Nova linha "Ouvindo chrome.exe: ● tocando / ○ em silêncio"** na janela. Ela mostra ao vivo o que o gravador está ouvindo. Quando aparece "aguardando a ligação atual terminar", ele está esperando o fim de uma ligação que foi parada na mão.

## O que mudou na versão 3.4.1

- O campo **Ticket** fica limpo assim que cada gravação termina (ou é descartada), pronto para a próxima ligação.

## O que mudou na versão 3.4

- **Pausa mais simples.** O botão **Pausar gravação automática** abre um painel em vez de um menu em cascata:
  1. Clique no motivo: **Reunião**, **Intervalo**, **Almoço** ou **Outro**. O tempo já vem sugerido (1 h, 15 min, 1 h e 30 min).
  2. Se quiser, troque o tempo: 15 min, 30 min, 1 h, 2 h ou "Até eu retomar". O painel mostra a que horas a gravação volta.
  3. Clique em **Pausar** ou tecle Enter. Um duplo clique no motivo pausa direto, com o tempo sugerido.
- Durante a pausa, a janela mostra **quanto falta** (ex.: "Intervalo · volta às 15:30 (faltam 12 min)"), com os botões **Retomar agora** e **+15 min**.

## O que mudou na versão 3.3

Correção feita a partir do `gravador.log` de uma máquina real com a extensão do softphone no Chrome:

- Nessa máquina, o **Windows não informa** que o Chrome está usando o microfone. O sinal do microfone nunca aparecia, e a versão 3.2 exigia esse sinal para começar a gravar. Agora o microfone é **opcional**.
- **Início:** quando o softphone começa a tocar som (toque ou voz do cliente).
- **Fim:** quando a **saída de áudio do softphone fecha**. No log real, ela abriu no início da ligação e fechou no fim (14:47:24 → 14:59:30). Se a saída ficar aberta, vale a regra de silêncio.
- O **teste do assistente** agora identifica o softphone pelo som, ignorando o FxSound e músicas que já estavam tocando.
- Reproduzindo o log real, a versão 3.3 começaria a gravar às 14:47:26, pararia às 14:59:34 e gravaria a ligação das 15:05, que não tinha sido gravada.

## O que mudou na versão 3.2

- **Modo pausa** por motivo e tempo (reformulado na versão 3.4).

  Quando o tempo acaba, a gravação automática volta sozinha, com um bipe e um aviso.
- **Pausa rápida:** **Ctrl+Alt+P** pausa até você retomar. Apertando de novo, retoma. A pausa também fica no menu do ícone perto do relógio.
- Se houver uma gravação automática em andamento ao pausar, o gravador pergunta: **Descartar** (era a reunião) ou **Continuar gravando** (era um cliente). A ligação em andamento termina sozinha normalmente.
- Durante a pausa, o botão **Iniciar gravação** e o Ctrl+Alt+G continuam funcionando para gravar na mão.
- **Firefox** entrou como opção no assistente.

## Reuniões no Chrome: isole o softphone (recomendado)

O gravador diferencia **programas**, não abas. Com o softphone e as reuniões no mesmo Chrome, ele não tem como saber qual som é de qual. A solução definitiva é deixar um navegador só para o softphone:

1. Abra o **Microsoft Edge** (já vem no Windows).
2. Instale a extensão do softphone pela Chrome Web Store. Na primeira vez, o Edge pede para permitir extensões de outras lojas.
3. Faça login no softphone pelo Edge e use o Edge **só para o softphone**. As reuniões continuam no Chrome.
4. No gravador: **Configurar > softphone > Microsoft Edge** e faça a ligação de teste.

Pronto: reuniões, vídeos e qualquer outro som do Chrome deixam de iniciar gravações. A pausa continua útil para intervalos e almoço.

Também existe extensão do softphone para Firefox, mas ela é mais antiga que a do Chrome. Se o Edge não puder ser usado, confirme com o suporte da softphone se a versão do Firefox atende.

## O que mudou na versão 3.1

- **Funciona com a extensão do softphone no Chrome.** A extensão deixa o microfone aberto o tempo todo, mesmo sem ligação. Por isso a versão 3 não percebia quando uma ligação começava. Agora o gravador também usa o **som que o softphone toca no fone** (toque e voz do cliente):
  - a gravação começa quando o softphone passa a tocar som;
  - a gravação termina depois de 30 s sem som do softphone e sem fala do analista, e esse silêncio do final é cortado.
- O gravador **descobre sozinho** se o softphone segura o microfone. O teste do assistente também mostra isso.
- **Toque não atendido** (ninguém falou no microfone) é descartado, sem perguntar ticket.
- O log registra cada mudança dos sinais: microfone, som do softphone e saída de áudio.

**Quem já usa a versão 3:** depois de atualizar, clique em **Configurar** e refaça a **ligação de teste** no passo softphone.

## O que mudou na versão 3

- **Assistente de configuração** dentro do programa. Não é mais preciso editar arquivo no Bloco de Notas.
- **Escolha de microfone e saída** numa lista, com barras de volume para conferir na hora.
- **Detecção do softphone guiada.** O assistente pergunta se ele roda no Chrome, no Edge ou num aplicativo instalado, ou descobre sozinho com uma ligação de teste.
- **Correção da gravação automática que parava de funcionar:**
  - No `.exe`, o gravador se confundia com ele mesmo usando o microfone e não reconhecia o fim da ligação.
  - A pergunta do ticket no fim da ligação travava a detecção da ligação seguinte. Agora ela não trava.
  - Um erro inesperado podia desligar a detecção até reabrir o programa. Agora o erro vai para o log e a detecção continua.
- **Um único MP3 estéreo por ligação**, com nome curto e pasta por mês.
- **Log** em `%APPDATA%\GravadorEstereo\gravador.log`, para investigar quando algo não gravar.

## Para quem distribui: gerar o GravadorEstereo.exe (uma vez)

1. Em qualquer Windows, instale o Python 3.12 ou 3.13 em python.org, marcando **Add python.exe to PATH**.
2. Dê duplo clique em `gerar_executavel.bat`. Leva alguns minutos.
3. Ao final, abre a pasta `dist` com o **GravadorEstereo.exe**. É o único arquivo que os analistas precisam.

Alguns antivírus desconfiam de executáveis novos gerados dessa forma. Se o antivírus bloquear, peça à TI para liberar o arquivo ou assinar o executável.

## Para o analista: primeira vez

1. Copie o `GravadorEstereo.exe` para uma pasta, por exemplo `Documentos\GravadorEstereo`, e abra.
2. O assistente abre sozinho:
   1. **Áudio:** escolha o headset no microfone e na saída. Fale e toque um som para ver as barras mexerem.
   2. **softphone:** escolha onde ele roda ou deixe em "detectar". Clique em **Fazer ligação de teste**, faça ou atenda uma ligação curta e desligue. O gravador mostra o que encontrou.
   3. **Gravações:** escolha a pasta, a qualidade e se ele deve abrir junto com o Windows.
3. Clique em **Concluir**.

Para mudar qualquer coisa depois, clique em **Configurar**.

## No dia a dia

1. Ao atender, a gravação **começa sozinha**, com um bipe agudo. Abre uma janelinha pedindo o **ticket**.
2. Ao desligar, clique em **Parar gravação** (ou Ctrl+Alt+G). Se esquecer, o gravador avisa quando a ligação parecer encerrada. Com a chave "Parar sozinho" ligada, ela para sozinha.
3. Se o ticket não foi informado durante a ligação, aparece uma pergunta ao lado da janela. Ela **não trava** a próxima ligação. Sem resposta em 3 minutos, salva como "Sem ticket".

Também dá para gravar na mão: pelo botão, pelo atalho **Ctrl+Alt+G** ou pelo menu do ícone perto do relógio. Para reuniões e intervalos, use **Pausar gravação automática** ou **Ctrl+Alt+P**.

## Onde ficam as gravações

```
Gravações\
  registro_gravacoes.csv
  2026-11 Novembro\
    27-11 15h30 - Ticket 12345.mp3
    27-11 16h02 - Ticket 12398.mp3
    27-11 16h40 - Sem ticket.mp3
```

- **Um MP3 por ligação.** O lado esquerdo tem a voz do analista e o direito, a voz do cliente.
- Para achar uma ligação, digite o número do ticket na busca do Explorer.
- O `registro_gravacoes.csv` abre no Excel e tem ticket, data, início, fim, duração, usuário e arquivo.
- O texto "Áudio gravado do ticket X em data e hora" também vai dentro do MP3 (Propriedades > Detalhes).
- Tamanho por hora de ligação: Econômica cerca de 22 MB, Normal 29 MB, Alta 43 MB.

## Como o gravador sabe que a ligação começou

Não existe integração direta com o softphone. A cada segundo, o gravador consulta duas informações do Windows: qual programa está usando o microfone e quanto som cada programa está tocando.

| Situação | Começa quando | Termina quando |
|---|---|---|
| O Windows mostra o softphone abrindo e soltando o microfone | o softphone abre o microfone | o softphone solta o microfone |
| O microfone não aparece ou fica aberto sempre (extensão do Chrome) | o softphone toca som no fone (toque ou voz do cliente) | padrão: quando você clica em Parar. Com "Parar sozinho" ligado: 45 s com a saída do softphone fechada, ou 60 s sem som e sem fala |

O programa observado depende de onde o softphone roda:

| Onde o softphone roda | O que o gravador observa |
|---|---|
| Site ou extensão no Chrome | `chrome.exe` |
| Site ou extensão no Edge | `msedge.exe` |
| Extensão no Firefox | `firefox.exe` |
| Aplicativo instalado | o programa encontrado na ligação de teste ou escolhido no assistente |

Limitações:

- **O gravador não distingue abas do mesmo navegador.** Se o softphone e as reuniões estiverem no mesmo navegador, a reunião também inicia uma gravação. Isole o softphone no Edge (veja acima) ou use a **pausa**. Sem fala do analista, a gravação é descartada sozinha.
- No padrão "você para", se o analista esquecer de parar e outra ligação começar, as duas ficam no mesmo arquivo. O aviso de fim existe para evitar isso.
- Se o Windows não informar o som dos programas, o teste do assistente avisa. Nesse caso, use "Não gravar sozinho" e o atalho Ctrl+Alt+G.

## Separação das vozes

O microfone grava o som bruto, sem o cancelamento de eco que o softphone aplica na ligação. Por isso ele capta um pouco da voz do cliente que sai do fone. Ao final da ligação, o gravador remove esse vazamento. Isso leva cerca de 2 minutos por hora de ligação, e o resultado aparece no CSV.

Para ficar melhor: use headset; desmarque **Ouvir este dispositivo** nas propriedades do microfone no Windows; desligue o **retorno de microfone (sidetone)** no software do headset.

## Quando algo não gravar

Envie o arquivo `%APPDATA%\GravadorEstereo\gravador.log`. Ele mostra quando o softphone abriu e soltou o microfone, quais programas estavam usando o microfone e quando cada gravação começou, parou e foi salva.

## Padrões para a empresa (opcional)

Um `config.ini` colocado ao lado do `.exe` serve como padrão para todas as máquinas, por exemplo com a pasta de rede das gravações. O que o analista escolhe no assistente tem prioridade.

```ini
[geral]
pasta_gravacoes = \\servidor\gravacoes\Gravações
modo_softphone = chrome
mp3_kbps = 32
```
