# Testes e critérios de aceite

## 1. Testes automatizados

| Arquivo | Como rodar | Cobre |
|---|---|---|
| `testes/teste_logica.py` | `python testes/teste_logica.py src` | Sensibilidade, início pelo microfone, tempo do aviso, ida e volta das chaves do config |
| `testes/teste_melhorias.py` | `python testes/teste_melhorias.py src` | Com áudio sintético: partes emendadas, SHA-256, volume, juntar retorno, correção de ticket, conversão do CSV antigo, prazo de guarda e exclusão, recuperação e conserto do WAV, pré-gravação alinhada, passa-alta, normalização sem estouro, ticket copiado, reconhecimento de reunião, gravação vazia |
| `testes/teste_ui.py` | `python testes/teste_ui.py src saida [claro\|escuro]` (Linux: Xvfb, python3-tk e ImageMagick `import`) | Abre todas as telas com áudio simulado e dados fictícios, mede os tempos, aplica perfis, salva e gera 28 capturas |
| pyflakes | `python -m pyflakes src/g55` | Importações e nomes sem uso |

Todos precisam terminar sem falhas antes de qualquer entrega. Compare as telas geradas com os mockups de `capturas/` (layout, não pixels).

Observações sobre o `teste_ui.py`:

- Usa `GravadorFalso`, `MonitorFalso` e som fictício do Chrome; não abre áudio de verdade.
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
