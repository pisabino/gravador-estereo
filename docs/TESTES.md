# Testes e critérios de aceite

## 1. Testes automatizados

| Arquivo | Como rodar | Cobre |
|---|---|---|
| `testes/teste_logica.py` | `python testes/teste_logica.py src` | Sensibilidade, início pelo microfone, tempo do aviso, ida e volta das chaves do config |
| `testes/teste_melhorias.py` | `python testes/teste_melhorias.py src` | Com áudio sintético: partes emendadas, SHA-256, volume, juntar retorno, correção de ticket, conversão do CSV antigo, prazo de guarda e exclusão, recuperação e conserto do WAV, pré-gravação alinhada, passa-alta, normalização sem estouro, ticket copiado, reconhecimento de reunião, gravação vazia; 6.1: ganho até +20 dB com teto pelo chiado, arquivo preso na correção, exclusão pelo usuário |
| `testes/teste_ui.py` | `python testes/teste_ui.py src saida [claro\|escuro]` (Linux: Xvfb, python3-tk e ImageMagick `import`) | Abre todas as telas com áudio simulado e dados fictícios, mede os tempos, aplica perfis, salva e gera 39 capturas (6.1: saída errada, som baixo, Ajustes gravando, confirmação do ticket, excluir, correção com arquivo preso e correção real) |
| pyflakes | `python -m pyflakes src/g55` | Importações e nomes sem uso |

Todos precisam terminar sem falhas antes de qualquer entrega. Compare as capturas com `capturas/`.

Observações sobre o `teste_ui.py`:

- Usa `GravadorFalso`, `MonitorFalso` e som fictício do Chrome; não abre áudio de verdade. No Windows, a captura usa `PIL.ImageGrab`.
- Cria 3 gravações de hoje e 4 com mais de 90 dias numa pasta temporária, para a janela Gravações e a aba LGPD.
- Desliga a verificação automática ao abrir (`verificar_ao_abrir`) para o diálogo não cobrir as capturas.
- Não roda o ciclo do app (chama `mainloop` direto): os medidores recebem valores fixos para a captura.

## 2. Cenários de aceite (Windows real)

| ID | Dado | Quando | Então |
|---|---|---|---|
| A1 | Perfil Semiautomático, softphone no Chrome | Uma ligação toca e é atendida | A gravação começa em até 3 s, com bipe e cartão "Gravando" |
| A2 | A1 em andamento | O cliente fica 2 min em espera | A gravação continua; no máximo um aviso de fim |
| A3 | A1 em andamento | O analista clica em Parar com o campo Ticket vazio | Aparece a pergunta; a detecção continua ativa |
| A4 | A3 | Ninguém responde por 3 min | Salva "dd-mm HHhMM - Sem ticket.mp3" e a linha no CSV |
| A5 | Ticket 12345 digitado | O analista para | Salva "... - Ticket 12345.mp3" sem perguntar; o campo fica vazio |
| A6 | MP3 gerado | Ouvir em fone estéreo | Analista só à esquerda, cliente só à direita, em sincronia |
| A7 | Ligação toca e não é atendida | O toque para | Gravação descartada (sem fala do analista) |
| A8 | Pausa "Reunião 1 h" | Som de reunião no Chrome | Nada começa; na hora marcada a pausa termina com bipe |
| A9 | Gravação automática em andamento | O analista pausa | Pergunta Descartar ou Continuar gravando |
| A10 | Perfil Automático, silêncio 60 s | A ligação termina | Para sozinha, corta o silêncio final, salva |
| A11 | Perfil Manual | Uma ligação toca | Nada começa; Ctrl+Alt+G inicia e para |
| A12 | Atalho trocado para ctrl+alt+r em Ajustes | Salvar e apertar ctrl+alt+r | Grava sem reabrir o programa |
| A13 | Gravação esquecida aberta | 10 min sem ninguém falar | Encerra e salva sozinha |
| A14 | Ajustes > Diagnóstico > Restaurar | Confirmar e Salvar | Disparos, ticket, avisos, programa e LGPD voltam ao padrão; headset, pasta e softphone ficam |
| A15 | Ajustes > Programa | Clicar no campo e apertar Ctrl+Alt+K | O campo mostra "Ctrl + Alt + K" e a etiqueta de estado |
| A16 | Ctrl+Alt+G já usado por outro programa | Abrir o gravador e apertar Ctrl+Alt+G | A gravação começa; o log registra "ouvindo o teclado" |
| A17 | Tema escuro | Abrir todas as telas | Textos, bordas, chaves, medidores e listas legíveis |
| A18 | Gravação em andamento | Encerrar o processo pelo Gerenciador de Tarefas e abrir de novo | "Recuperar gravação?"; Recuperar salva o MP3 com origem "recuperada" e o ticket digitado |
| A19 | Pré-gravação ligada | Uma ligação é detectada | O MP3 começa cerca de 5 s antes; o CSV tem "Inclui 5 s antes da detecção." |
| A20 | Cliente com voz baixa | Salvar | As duas vozes em volume parecido; Observações com o ajuste em dB |
| A21 | Gravação em andamento | Desconectar o headset USB | A gravação continua no dispositivo padrão; aviso no cartão; troca anotada no CSV |
| A22 | Menos de 1 GB livre | Iniciar uma gravação | Notificação de pouco espaço (abaixo de 100 MB, não inicia) |
| A23 | Gravação em andamento | Tirar o fone do computador por 20 s enquanto o analista fala | Aviso "Sem som do cliente há 20 s" e notificação |
| A24 | Campo Ticket vazio | 1 min de gravação | Contorno âmbar e "Informe o ticket desta ligação." |
| A25 | Copiar "#12345" no sistema de tickets | Uma gravação começa em até 10 min | Aparece "Usar o ticket copiado: 12345"; clicar preenche o campo |
| A26 | Janela Gravações | Corrigir o ticket de uma gravação | Arquivo renomeado, CSV com o ticket novo, nota do antigo e SHA-256 novo |
| A27 | Detecção ligada | Abrir uma reunião no Meet (aba na frente) | Pausa sozinha; ao fechar, volta em cerca de 10 s |
| A28 | Uma gravação acabou de ser salva | O cliente liga de volta em até 60 s e o analista marca "Juntar" | Um único MP3 com as duas partes e 1 s entre elas; CSV com "Inclui o retorno das HH:MM." |
| A29 | Gravações com mais de 90 dias, modo Perguntar | Abrir o programa | Diálogo do prazo; "Lembrar amanhã" não pergunta de novo no mesmo dia e pergunta no dia seguinte; "Excluir agora" apaga os MP3 e anota no CSV |
| A30 | Ajustes > LGPD | Trocar o prazo para 30 dias | A contagem muda na hora; "Excluir agora" pede confirmação |
| A31 | Gravação ouvindo o FxSound e o softphone tocando no fone Realtek | 20 s de ligação | Aviso "O softphone está tocando em ..."; "Gravar de ..." troca a saída e a gravação continua |
| A32 | Cliente com volume baixo | 20 s de ligação | Aviso âmbar de som baixo; o MP3 sai com o cliente audível (ganho anotado no CSV) |
| A33 | Gravação em andamento | Abrir Ajustes, mudar o tema e salvar | Tema muda na hora; a gravação continua; Ctrl+Alt+G para a gravação |
| A34 | Janela Gravações | Ouvir uma gravação, deixar o player aberto e corrigir o ticket | O arquivo é renomeado (o player abriu uma cópia) |
| A35 | Janela Gravações | Selecionar duas com Ctrl e Excluir | Confirmação; os MP3 somem; o CSV anota "excluído pelo usuário" |
| A36 | "Manter na frente" ligado | Abrir Ajustes e Gravações e clicar na janela principal | Ajustes e Gravações continuam visíveis acima dela |
| A37 | Ticket 12345 digitado e 12341 copiado | Parar | Janela com o campo preenchido, "Usar o copiado: 12341" e "Deixar sem ticket" |
| A38 | Gravação normal | Durante a ligação | Indicador Normal aceso e "Seguem gravando o microfone X e a saída Y"; a janela não muda de tamanho |
| A39 | Gravação | Tirar o fone por 2 s e recolocar | O painel não pisca (a situação durou menos de 3 s) |
| A40 | Gravação ouvindo a saída errada | 20 s de ligação + 3 s | Indicador Erro, mensagem com a saída certa e "Gravar de ..."; depois da troca, Normal |
| A41 | Gravação com erro (softphone em outra saída) | 20 s + 3 s | Luz vermelha e "Resolver"; o ícone da bandeja ganha selo vermelho; "Resolver" abre Ajustes > Diagnóstico com "Gravar de ..." |
| A42 | Ajustes > Diagnóstico aberto durante a gravação | Falar e ouvir | Medidores e "com som" ou "sem som há N s" mudam ao vivo; os eventos aparecem com hora |
| A43 | Janela principal | Começar e terminar gravações | A janela cresce só quando aparece "Juntar", sugestão ou "Resolver", e volta depois |
| A44 | Windows sem administrador | Duplo clique no MSI | Instala em %LOCALAPPDATA%\Programs\GravadorEstereo, atalhos no Menu Iniciar e na Área de Trabalho, sem pedir senha |
| A45 | 7.0.0 instalado | Instalar uma versão mais nova | Substitui a anterior; só uma aparece em Aplicativos instalados |
| A46 | Programa instalado | Desinstalar | Pasta e atalhos somem; gravações, CSV e %APPDATA%\GravadorEstereo ficam |

Teste automático no Windows: `testar_instalador.bat` (cobre A44 e A46). No Linux: `instalador/verificar_msi.py`.
O GitHub Actions (`.github/workflows/instalador.yml`) roda os testes, gera o MSI num Windows limpo e executa o teste do instalador.
