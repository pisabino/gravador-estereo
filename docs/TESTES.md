# Testes e critérios de aceite

## 1. Testes automatizados

| Arquivo | Como rodar | Cobre |
|---|---|---|
| `testes/teste_logica.py` | `python testes/teste_logica.py src` | Sensibilidade, início pelo microfone, tempo do aviso, ida e volta das chaves do config |
| `testes/teste_ui.py` | `python testes/teste_ui.py src saida [claro\|escuro]` (Linux precisa de Xvfb e python3-tk) | Abre todas as telas com áudio simulado, aplica perfis, salva, gera capturas |

Os dois precisam terminar sem falhas antes de qualquer entrega. As telas de `capturas/` são mockups de referência (`docs/mockups/telas.html`); compare o layout, não os pixels.

## 2. Cenários de aceite (Windows real)

| ID | Dado | Quando | Então |
|---|---|---|---|
| A1 | Perfil Semiautomático, softphone no Chrome | Uma ligação toca e é atendida | A gravação começa em até 3 s, com bipe e pílula "Gravando" |
| A2 | A1 em andamento | O cliente fica 2 min em espera | A gravação continua; no máximo um aviso de fim |
| A3 | A1 em andamento | O analista clica em Parar com o campo Ticket vazio | Aparece a pergunta; a detecção continua ativa |
| A4 | A3 | Ninguém responde por 3 min | Salva "dd-mm HHhMM - Sem ticket.mp3" e a linha no CSV |
| A5 | Ticket 12345 digitado | O analista para | Salva "… - Ticket 12345.mp3" sem perguntar; o campo fica vazio |
| A6 | MP3 gerado | Ouvir em fone estéreo | Analista só à esquerda, cliente só à direita, em sincronia |
| A7 | Ligação toca e não é atendida | O toque para | Gravação descartada (sem fala do analista) |
| A8 | Pausa "Reunião 1 h" | Som de reunião no Chrome | Nada começa; às HH:MM a pausa termina com bipe |
| A9 | Gravação automática em andamento | O analista pausa | Pergunta Descartar ou Continuar gravando |
| A10 | Perfil Automático, silêncio 60 s | A ligação termina | Para sozinha, corta o silêncio final, salva |
| A11 | Perfil Manual | Uma ligação toca | Nada começa; Ctrl+Alt+G inicia e para |
| A12 | Atalho trocado para ctrl+alt+r em Ajustes | Salvar e apertar ctrl+alt+r | Grava sem reabrir o programa |
| A13 | Gravação esquecida aberta | 10 min sem ninguém falar | Encerra e salva sozinha |
| A14 | Ajustes > Diagnóstico > Restaurar | Confirmar e Salvar | Disparos, ticket, avisos e programa voltam ao padrão; headset, pasta e softphone ficam |
