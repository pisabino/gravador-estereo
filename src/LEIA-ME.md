# Gravador Estéreo · versão 7.0.0

Programa para Windows que grava as ligações do softphone num único MP3 estéreo, pede o número do ticket e registra ticket, data e hora. Funciona só na máquina, sem serviço pago.

## Instalador (.msi)

O programa agora pode ser instalado por um `.msi`:

- **Para quem instala:** duplo clique no `GravadorEstereo-7.0.0.msi`. Não pede administrador (instala só para o usuário), em `%LOCALAPPDATA%\Programs\GravadorEstereo`, com atalhos no Menu Iniciar e na Área de Trabalho.
- **Atualizar:** instalar uma versão mais nova substitui a anterior sozinha. Uma versão mais antiga é bloqueada ("Já existe uma versão mais nova...").
- **Desinstalar:** em Configurações > Aplicativos > Aplicativos instalados > Gravador Estéreo. Gravações, `registro_gravacoes.csv` e configuração (`%APPDATA%\GravadorEstereo`) **não** são apagados.
- **Iniciar com o Windows:** se estava ligado no `.exe` solto, passa a apontar para o instalado na primeira vez que ele abrir.
- **Instalação em massa (TI):** `msiexec /i GravadorEstereo-7.0.0.msi /qn` (sem janelas), na sessão de cada usuário.

### Como gerar e testar (num Windows)

1. Instale o Python 3.12 ou 3.13 e o WiX Toolset: com o .NET SDK 8, `dotnet tool install --global wix --version 5.0.2` (o WiX 3.14 também serve).
2. Rode `gerar_instalador.bat`. Ele gera o `.exe` e depois o `dist\GravadorEstereo-X.Y.Z.msi`.
3. Rode `testar_instalador.bat`. Ele instala sem perguntas, confere pasta, atalhos, registro e "Aplicativos instalados", abre o programa, desinstala e confere que gravações e configuração ficaram. Para terminar com ele instalado: `testar_instalador.bat -ManterInstalado`.

Arquivos: `instalador/GravadorEstereo.wxs` (fonte do instalador; o UpgradeCode não pode mudar), `instalador/testar_instalador.ps1` e `instalador/verificar_msi.py` (confere um MSI sem instalar, no Linux com msitools).

O Windows SmartScreen pode avisar "Editor desconhecido" porque o instalador não tem assinatura digital. Para distribuir na empresa, vale assinar com o certificado de assinatura da própria empresa, se houver, ou liberar o arquivo com a TI.

## O que mudou na versão 7.0

**Versão empacotada para Windows.** Reúne as melhorias da 6.1 à 6.4, com instalador `.msi` por usuário, gerado e testado num Windows limpo pelo GitHub Actions. Corrige também a exclusão do próprio `GravadorEstereo.exe` dos sinais de som, que a 6.0.1 deste repositório não reconhecia pelo nome.

## O que mudou na versão 6.4

**Janela principal com semáforo; detalhes em Ajustes > Diagnóstico.**

- **Semáforo do áudio:** três luzes (verde, amarela, vermelha) abaixo do cartão de estado. Uma acende durante a gravação; fora dela ficam apagadas. A luz só muda se a situação continuar por 3 s. Parar o mouse sobre as luzes mostra o motivo; clicar abre Ajustes > Diagnóstico.
- **Resolver:** com a luz vermelha, aparece o botão "Resolver", que abre o diagnóstico com as ações.
- **Ajustes > Diagnóstico** ganhou:
  - **Áudio ao vivo:** situação, "Gravar de [saída]" (quando o softphone toca em outra saída), "Trocar saída", "Trocar microfone", microfone e saída gravados com o estado de cada lado, onde o softphone está tocando e os medidores. Atualiza 4 vezes por segundo durante a gravação.
  - **Eventos:** as 4 últimas mudanças de luz da gravação, com hora. Continuam visíveis depois que a gravação termina.
  - **Programa:** versão, log, configuração, esquecer o aprendido e restaurar, numa seção só.
- **Espaçamento da 6.2 de volta**, com o cronômetro grande. A janela cresce e diminui conforme o conteúdo ("Juntar", sugestão de ticket, "Resolver"), sem espaço vazio reservado.
- **Bandeja:** com instabilidade ou erro, o ícone ganha um selo âmbar ou vermelho e a dica mostra o motivo.
- **Ticket:** o lembrete é só a borda âmbar do campo.
- **Barra inferior numa linha:** sinal ao vivo e "Detectar agora". Os atalhos aparecem em Ajustes > Programa; se o atalho de gravar falhar, o aviso vai para o status.

## O que mudou na versão 6.3

**Janela principal compacta:** de 720 para 521 px de altura (28% menor), com as mesmas funções e tamanho fixo.

| Parte | Antes | Agora |
|---|---|---|
| Cartão de estado | Estado, cronômetro grande, dispositivos e espaço do "Juntar" | Estado, origem e cronômetro numa linha; status em até 2 linhas ("Começou às 19:50.") |
| Diagnóstico | Medidores em 2 linhas, mensagem de 3 linhas | Medidores lado a lado; mensagens reescritas para 2 linhas; os dispositivos aparecem na mensagem Normal |
| Juntar com a ligação anterior | Linha própria no cartão | Na linha de ações do diagnóstico, quando ela está livre (sem erro ou instabilidade) |
| Ticket | Título, campo e uma linha para lembrete e sugestão | O título vira o lembrete ("Ticket · informe o número", em âmbar) e "Usar o copiado" fica na mesma linha |
| Detecção automática | Texto em 2 linhas e "+15 min" ao lado do texto | Texto em 1 linha; "+15 min" na linha da chave |

## O que mudou na versão 6.2

**Diagnóstico do áudio em painel fixo.** A janela principal tem sempre o mesmo tamanho: avisos, ações, "Juntar", lembrete e sugestão de ticket ocupam espaços reservados e não empurram mais a tela.

Abaixo do cartão de estado fica o painel do áudio da ligação:

| Indicador | Quando acende | O que o painel diz |
|---|---|---|
| **Normal** (verde) | Os dois lados chegando bem | Quais saídas seguem gravando: "Tudo certo. Seguem gravando o microfone X e a saída Y." Nos primeiros 20 s: "Verificando o áudio..." |
| **Instável** (âmbar) | Som do cliente ou do microfone baixo; cortes curtos no áudio; fone desconectado e gravação seguindo no padrão do Windows | O que está oscilando e que a gravação continua. Ações: Trocar saída (ou microfone) e Ajustes de áudio |
| **Erro** (vermelho) | Um lado sem som há 20 s enquanto o outro fala; o softphone tocando em outra saída; áudio que parou e não voltou | Qual é o erro e como resolver. Ações: Gravar de [saída], Trocar saída ou microfone, Ajustes de áudio |

- Uma situação nova só aparece depois de continuar por **3 s**. Assim o painel não pisca com oscilações rápidas. Exceção: a troca de dispositivo feita pelo analista aparece na hora.
- Os medidores "Você" e "Cliente" ficam no painel. Fora da gravação, os indicadores ficam apagados.
- Erros notificam uma vez por gravação e vão para o log, como antes.

## O que mudou na versão 6.1

Pontos levantados no uso real.

| # | Ponto | O que mudou |
|---|---|---|
| 1 | Corrigir ticket não renomeava | "Ouvir" agora abre uma cópia do MP3, então o player não prende o original. Se o arquivo estiver preso, o erro aparece dentro da janela de correção ("o arquivo está aberto em outro programa"), e não só no rodapé. A correção fica no log. A lista mostra o nome novo na hora |
| 2 | Excluir gravações | Botão **Excluir** na janela Gravações, com confirmação. Dá para escolher várias com Ctrl. A exclusão é definitiva e a linha do CSV recebe "Áudio excluído pelo usuário em dd/mm/aaaa." |
| 3 | Ajustes durante a gravação | Os Ajustes abrem mesmo gravando. O que é do som da ligação (microfone, saída, detecção) passa a valer na próxima ligação; o resto vale na hora. Os atalhos continuam ativos para parar a gravação. Ligação de teste e troca de atalho ficam para depois |
| 4 | Som baixo ou mudo | O aviso no cartão traz ações: **Gravar de [saída]** (quando o softphone está tocando em outra saída, troca com um clique), **Trocar saída** ou **Trocar microfone** (lista os dispositivos e marca onde há som agora) e **Ajustes de áudio**. A troca acontece no meio da ligação, sem perder o que já foi gravado |
| 5 | Cliente "sem som", mas audível no fundo | O aviso usava um limite de 3% de volume para a saída. Voz de telefone, ainda mais passando pelo FxSound, chega abaixo disso. O limite da saída passou para 0,6%, o mesmo da detecção. O aviso agora separa **mudo** (vermelho) de **baixo** (âmbar). Ao salvar, o volume de voz baixa sobe até 10x (+20 dB, antes 4x), sem aumentar o chiado de fundo acima de um teto |
| 6 | Janelas atrás do gravador | Ajustes, Gravações, assistente, pausa e diálogos ficam sempre acima da janela do gravador, inclusive com "Manter na frente" ligado |
| 7 | Confirmação do ticket ao parar | Ao parar, a janela oferece: informar o ticket (já preenchido com o do campo), **Usar o copiado: N** (se houver um ticket copiado na ligação ou nos 10 min antes) ou **Deixar sem ticket**. Opção em Ajustes > Ticket: "Confirmar ao parar, mesmo com o ticket já preenchido" (ligada por padrão) |

Sobre o item 5: num log real, o Windows registrava o softphone tocando enquanto o gravador avisava "sem som do cliente". A gravação estava ouvindo a saída **FxSound Speakers**. Se o cliente continuar baixo, confira em Ajustes > Áudio se a saída certa é o FxSound ou o fone (Realtek). O botão "Trocar saída" mostra em qual delas há som durante a ligação.

## O que mudou na versão 6.0.1

**Mais contraste nos botões do tema escuro.** O tema claro não mudou.

| Item (tema escuro) | Antes | Agora |
|---|---|---|
| Texto do botão vermelho (Parar gravação, Excluir agora) | 3,9:1 (3,4:1 com o mouse em cima) | 5,6:1 (6,7:1) |
| Contorno dos botões sobre o fundo | 1,4:1 | 2,9:1 |
| Texto dos botões | cinza-claro, peso normal | branco, seminegrito (Segoe UI Semibold) |
| Texto de botão desativado | 3,3:1 | 5,6:1 |

Os valores são a razão de contraste da WCAG. O mínimo recomendado para texto é 4,5:1 e, para contornos, 3:1.

## O que mudou na versão 6.0

### Gravação

- **Nada se perde se o programa fechar.** O áudio vai para o disco a cada 3 s. Se o PC desligar ou o programa travar, ao abrir de novo aparece "Recuperar gravação?" com Recuperar, Descartar ou Depois. A gravação recuperada entra no CSV com início "recuperada".
- **Pré-gravação (opcional):** guarda os 5 s anteriores ao início automático, para não perder o "alô". Liga em Ajustes > Disparos. O microfone fica aberto enquanto aguarda.
- **Volume equilibrado:** ao salvar, as duas vozes ficam num volume parecido e o ruído grave (ar-condicionado, mesa) sai com um filtro de 80 Hz. Liga e desliga em Ajustes > Áudio.
- **Espaço em disco:** abaixo de 1 GB livre, o gravador avisa. Abaixo de 100 MB, não inicia.
- **SHA-256 no CSV:** cada gravação ganha a impressão digital do arquivo. Se o MP3 for alterado, ela deixa de bater.
- **Troca de headset no meio da ligação:** se o headset desconectar, a gravação continua no dispositivo padrão e o aviso aparece no cartão. A troca fica anotada no CSV.

### Indicação

- **Medidores ao vivo** de "Você" e "Cliente" no cartão de gravação.
- **Canal mudo:** se um lado ficar 20 s sem som enquanto o outro fala, aparece um aviso no cartão e uma notificação.
- **Lembrete de ticket:** depois de 1 minuto com o campo vazio, ele ganha contorno âmbar.
- **Janela Gravações** (botão Gravações): lista de hoje ou dos últimos 7 dias, com hora, ticket, duração e início. Dá para ouvir, mostrar na pasta e **corrigir o ticket**. A correção renomeia o arquivo, ajusta o MP3 e o CSV, e anota o ticket anterior.
- **Notificação ao salvar**, com o ticket e a duração.

### Comportamento

- **Pausa em reunião:** se houver uma janela de Meet, Teams ou Zoom aberta, a gravação automática pausa sozinha e volta 10 s depois que a reunião fecha. O gravador olha o título das janelas. No navegador, vale a aba que está na frente. Dá para incluir outras palavras em Ajustes > Pausa.
- **Retorno do cliente:** se uma nova gravação começar até 60 s depois da anterior, aparece "Juntar com a ligação das HH:MM". Ao marcar, as duas viram um único MP3, com o mesmo ticket.
- **Ticket copiado:** se você copiar um número de ticket (ou um link do sistema de tickets) até 10 min antes ou durante a ligação, o gravador sugere usar esse número.

### Prazo de guarda (LGPD)

Nova aba **Ajustes > LGPD**:

| Opção | O que faz |
|---|---|
| Perguntar antes de excluir (padrão) | mostra quantas gravações passaram do prazo e pede confirmação. "Lembrar amanhã" adia a pergunta |
| Excluir automaticamente | exclui sozinho, sem perguntar |
| Não excluir | não verifica |

- Prazos: 30, 60, 90 (padrão), 180 dias ou 1 ano.
- A verificação roda ao abrir o programa e a cada 6 horas. A aba mostra quantas gravações passaram do prazo e tem o botão "Excluir agora", com confirmação.
- A exclusão é definitiva (não passa pela Lixeira). O `registro_gravacoes.csv` é mantido e a linha recebe a nota "Áudio excluído em dd/mm/aaaa".

**Base do prazo de 90 dias.** O Decreto 13.135/2026 (art. 19) pede que o SAC dos setores regulados guarde as gravações por **no mínimo** 90 dias. A LGPD (Lei 13.709/2018, arts. 15 e 16) pede que dados pessoais, como a voz, sejam eliminados quando deixam de ser necessários. Os 90 dias são um ponto de partida, não um prazo fechado. **Valide o prazo e o modo de exclusão com o jurídico antes de colocar em uso.**

### Testado e a validar

- Testado com áudio simulado: partes do arquivo, recuperação, pré-gravação, volume, juntar, SHA-256, correção de ticket, exclusão por prazo, leitura de ticket copiado e detecção de reunião pelo título. Interface conferida nos temas claro e escuro: Ajustes em cerca de 25 ms e troca de aba em até 10 ms.
- **Só dá para validar num Windows real:** troca de headset no meio da ligação, títulos das janelas de reunião, leitura da área de transferência e o tempo das telas em hardware modesto.

## O que mudou na versão 5.1

- **Visual mais moderno:**
  - cantos arredondados em botões, campos, listas, abas (em formato de pílula), grupos e barras;
  - chave liga/desliga no lugar da caixa de marcar;
  - no Windows 11, a própria janela também fica com cantos arredondados.
- **Cores suaves por estado:** o estado e o tempo ficam num cartão que muda de cor:

  | Estado | Cor do cartão |
  |---|---|
  | Pronto | verde-claro |
  | Gravando | rosa-claro, com o ponto piscando enquanto grava |
  | Salvando | âmbar-claro |
  | Pausado | azul-claro |

  O botão de parar fica em vermelho suave. No tema escuro, as mesmas cores aparecem em tons fechados.
- **Mesma leveza da 5.0:** janela principal em cerca de 90 ms, Ajustes em cerca de 16 ms e troca de aba em até 7 ms (medido no ambiente de teste).
  - As formas são imagens pequenas desenhadas uma vez e esticadas pelo próprio Tk.
  - As imagens não têm transparência: o Tk só as copia para a tela, sem misturar pixel a pixel com o fundo.

## O que mudou na versão 5.0

**Interface nova, leve e nativa.** A interface foi refeita com o Tkinter/ttk, que já vem com o Python. O CustomTkinter saiu do projeto: ele desenhava cada botão como imagem e pesava em máquinas simples.

| Medida (mesma máquina) | 4.1 | 5.0 |
|---|---|---|
| Abrir a janela principal | 275 ms | 105 ms |
| Abrir os Ajustes | 475 ms | 22 ms (as 8 abas) |
| Trocar de aba nos Ajustes | até 20 ms | até 8 ms |
| Trocar o tema | não era na hora | 6 ms |
| Memória com a janela aberta | 51 MB | 45 MB |

- **Paleta neutra** em tons de cinza, com tema claro, escuro ou do Windows (Ajustes > Programa > Tema). A cor aparece só no estado: verde pronto, vermelho gravando, âmbar salvando ou em pausa.
- **Recursos do próprio Windows:**
  - barra de título escura no tema escuro;
  - texto nítido em telas com escala de 125% ou 150%;
  - leitura do tema do sistema;
  - fonte Segoe UI;
  - seletores de pasta e de arquivo do Windows.
- **Janela principal compacta:** estado e tempo, campo Ticket, um botão para gravar, a chave Detecção automática e os botões Pausar, Gravações e Ajustes. Embaixo ficam o sinal ao vivo e o Detectar agora.
- **Ajustes em abas:** Disparos, Ticket, Pausa, Áudio, Softphone, Arquivos, Programa e Diagnóstico. As opções são as mesmas da 4.1, em listas de escolha e caixas de marcar.
- **O resto não mudou:** detecção, gravação, ticket, pausa, atalhos e configuração continuam iguais, e o config.ini da 4.x continua valendo.
- **Pacote menor:** o executável não leva mais o CustomTkinter.

## O que mudou na versão 4.1

- **Mais rápido.** A leitura do som dos programas e do microfone saiu da janela e roda em segundo plano. Antes ela travava a janela por um instante a cada segundo. As páginas dos Ajustes são montadas uma vez e depois só trocadas. A troca de página caiu de 50 a 250 ms para menos de 20 ms. As fontes passaram a ser reaproveitadas.
- **Seletores sem piscar.** Os botões de opção (Sensibilidade, Início, Fim etc.) foram refeitos. Agora só o botão que muda é redesenhado.
- **Atalhos mais confiáveis.** Se o Windows recusar a combinação porque outro programa já a usa, o gravador passa a ouvir o teclado direto e o atalho funciona mesmo assim. O motivo fica no log e na página Programa (Funcionando, Ouvindo o teclado ou Não funcionou). Se o atalho de gravar não funcionar, o rodapé da janela avisa.
- **Captura de teclas.** Em Ajustes > Programa, clique no campo e aperte a combinação desejada. Esc cancela. Enquanto os Ajustes estão abertos, os atalhos ficam pausados para não disparar durante a captura.
- **Tema escuro com mais contraste.** Cartões destacados do fundo, bordas e textos secundários mais claros, etiquetas mais fortes e chave desligada visível.

## O que mudou na versão 4.0

**Visual padronizado.** Fundo branco, cartões com borda cinza clara, botão principal preto e etiquetas em tons pastel (cinza "Pronto", vermelho "Gravando", laranja "Salvando", azul "Pausado"). O ícone perto do relógio usa o mesmo logo do headset, na cor do estado. Há tema escuro opcional em **Ajustes > Programa**.

**Central de ajustes reformulada**, com menu lateral:

| Página | O que controla |
|---|---|
| Disparos | Perfil rápido (Automático, Semiautomático, Manual) · Início automático ou manual · Sensibilidade (alta 1 s, normal 2 s, baixa 3 s) · Começar também pelo microfone · Descartar se ninguém falar · Fim automático, com aviso ou manual · Silêncio para encerrar (30 s a 2 min) · Tempo do aviso (1 a 3 min) · Limite de segurança |
| Ticket e salvamento | Quando perguntar o ticket (no fim, no início, nos dois, nunca) · Tempo para responder (1, 3, 5 min ou esperar) |
| Pausa e avisos | Duração da pausa pelo atalho · Bipe · Notificações do Windows |
| Áudio | Microfone, saída, barras de teste e separação das vozes |
| Softphone | Onde o softphone roda e a ligação de teste |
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
| Softphone | Onde o softphone roda e a ligação de teste |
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

Correção feita a partir do `gravador.log` de uma máquina de referência com a extensão do softphone no Chrome:

- Nessa máquina, o **Windows não informa** que o Chrome está usando o microfone. O sinal do microfone nunca aparecia, e a versão 3.2 exigia esse sinal para começar a gravar. Agora o microfone é **opcional**.
- **Início:** quando o softphone começa a tocar som (toque ou voz do cliente).
- **Fim:** quando a **saída de áudio do softphone fecha**. No log real, ela abriu no início da ligação e fechou no fim (cerca de 12 minutos). Se a saída ficar aberta, vale a regra de silêncio.
- O **teste do assistente** agora identifica o softphone pelo som, ignorando o FxSound e músicas que já estavam tocando.
- Reproduzindo o log real, a versão 3.3 começaria a gravar às 14:47:26, pararia às 14:59:34 e gravaria a ligação das 15:05, que não tinha sido gravada.

## O que mudou na versão 3.2

- **Modo pausa** por motivo e tempo (reformulado na versão 3.4).

  Quando o tempo acaba, a gravação automática volta sozinha, com um bipe e um aviso.
- **Pausa rápida:** **Ctrl+Alt+P** pausa até você retomar. Apertando de novo, retoma. A pausa também fica no menu do ícone perto do relógio.
- Se houver uma gravação automática em andamento ao pausar, o gravador pergunta: **Descartar** (era a reunião) ou **Continuar gravando** (era um cliente). A ligação em andamento termina sozinha normalmente.
- Durante a pausa, o botão **Iniciar gravação** e o Ctrl+Alt+G continuam funcionando para gravar na mão.
- **Firefox** entrou como opção no assistente.

## Reuniões no mesmo navegador do softphone

O gravador diferencia **programas**, não abas. Com o softphone e as reuniões no mesmo navegador, ele não tem como saber qual som é de qual. Antes de uma reunião, clique em **Pausar** (ou Ctrl+Alt+P) e escolha Reunião. Quem faz muitas reuniões pode usar o perfil **Manual** em Ajustes > Disparos.

## O que mudou na versão 3.1

- **Funciona com a extensão do softphone no Chrome.** A extensão deixa o microfone aberto o tempo todo, mesmo sem ligação. Por isso a versão 3 não percebia quando uma ligação começava. Agora o gravador também usa o **som que o softphone toca no fone** (toque e voz do cliente):
  - a gravação começa quando o softphone passa a tocar som;
  - a gravação termina depois de 30 s sem som do softphone e sem fala do analista, e esse silêncio do final é cortado.
- O gravador **descobre sozinho** se o softphone segura o microfone. O teste do assistente também mostra isso.
- **Toque não atendido** (ninguém falou no microfone) é descartado, sem perguntar ticket.
- O log registra cada mudança dos sinais: microfone, som do softphone e saída de áudio.

**Quem já usa a versão 3:** depois de atualizar, abra **Ajustes > Softphone** e refaça a **ligação de teste** no passo softphone.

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
   2. **Softphone:** escolha onde ele roda ou deixe em "detectar". Clique em **Fazer ligação de teste**, faça ou atenda uma ligação curta e desligue. O gravador mostra o que encontrou.
   3. **Gravações:** escolha a pasta, a qualidade e se ele deve abrir junto com o Windows.
3. Clique em **Concluir**.

Para mudar qualquer coisa depois, clique em **Ajustes**. O botão **Assistente passo a passo**, dentro dos Ajustes, refaz a configuração inicial.

## No dia a dia

1. Ao atender, a gravação **começa sozinha**, com um bipe agudo. Digite o número no campo **Ticket** quando quiser.
2. Ao desligar, clique em **Parar gravação** (ou Ctrl+Alt+G). Se esquecer, o gravador avisa quando a ligação parecer encerrada. No perfil Automático, ela para sozinha.
3. Se o campo Ticket estiver vazio, aparece uma pergunta. Ela **não trava** a próxima ligação. Sem resposta em 3 minutos, salva como "Sem ticket".

Também dá para gravar na mão: pelo botão, pelo atalho **Ctrl+Alt+G** ou pelo menu do ícone perto do relógio. Para reuniões e intervalos, use **Pausar** ou **Ctrl+Alt+P**. Os atalhos podem ser trocados em Ajustes > Programa.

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
- O `registro_gravacoes.csv` abre no Excel e tem ticket, data, início, fim, duração, usuário, arquivo, observações e SHA-256.
- As gravações em andamento ficam em `%APPDATA%\GravadorEstereo\em_andamento` até serem salvas.
- As gravações passam pelo prazo de guarda de Ajustes > LGPD (padrão: perguntar aos 90 dias).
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
