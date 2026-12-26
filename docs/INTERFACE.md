# Interface

Implementação: `src/g55/ui.py` (tema, formas e estilos), `app.py`, `configuracoes.py`, `assistente.py`, `historico.py`.
Cores e medidas: `../design-tokens.json`. Telas de referência: `../capturas/` (prefixos `claro_` e `escuro_`).

## 1. Princípios

- **Leve e nativa:** Tkinter/ttk (vem com o Python), tema base `clam` com estilos próprios. Nada de CustomTkinter.
- **Paleta neutra** em tons de cinza; a cor aparece só no estado (cartão) e em avisos.
- **Tema claro, escuro ou do sistema**, trocado na hora em todas as janelas abertas.
- **Recursos do Windows** (ctypes, sem dependência):
  - `SetProcessDpiAwareness(1)` antes de criar a janela (texto nítido com escala);
  - `DwmSetWindowAttribute` 20 (ou 19) para a barra de título escura e 33 = 2 para cantos arredondados no Windows 11;
  - registro `AppsUseLightTheme` para o tema do sistema;
  - fonte Segoe UI (Semibold nos títulos e botões, Light no cronômetro).
- Todas as medidas passam por `px(n)`: pixels lógicos a 96 dpi vezes a escala do monitor.

## 2. Técnica de desenho (o que garante a leveza)

1. Cada forma (botão, campo, aba, grupo, cartão de estado, chave, opção, barras) é uma imagem desenhada com o
   Pillow em 4× e reduzida com `Image.BOX` (bordas suaves, sem halo).
2. A imagem é **opaca**: assentada sobre a cor de fundo onde vai ficar (`_opaca`). O Tk só copia os pixels, sem
   misturar transparência.
3. A forma pequena é ampliada em 9 partes (`_nove_partes`) até o tamanho típico do controle (`TAMANHO`), para o
   Tk usar um único ladrilho. O miolo tem sempre ao menos 1 px para esticar.
4. Os elementos ttk (`element_create("image", ...)`) usam `border` igual ao raio + 2, `sticky="nswe"`,
   largura e altura mínimas e `padding` de 2 px.
5. Ao trocar o tema, as `PhotoImage` são redesenhadas no lugar com `paste`; nenhum controle é recriado.
6. Os Ajustes montam as 9 abas uma vez. Áudio só abre o monitor de nível quando a aba fica visível.

Medidas no ambiente de teste (6.0): janela principal cerca de 90 ms; Ajustes cerca de 25 ms; troca de aba até
10 ms; troca de tema cerca de 20 ms; janela Gravações cerca de 10 ms.

## 3. Componentes e estilos

| Componente | Estilo ttk | Aparência |
|---|---|---|
| Botão | `TButton` | Branco com borda `#e2e2e6`, raio 9. Escuro: `#33333a` com contorno `#62626d` e texto branco em seminegrito |
| Botão principal | `Primario.TButton`, `PrimarioGrande.TButton` | Grafite com texto claro (escuro: invertido) |
| Botão de perigo | `Perigo.TButton`, `PerigoGrande.TButton` | Vermelho `#e5484d` (escuro: `#c42b36`, texto branco a 5,6:1) |
| Link | `Link.TButton` | Sem borda, na cor da barra inferior |
| Campo e lista | `TEntry`, `TCombobox` | Raio 8; foco com contorno de 1,5 px na cor do texto |
| Campo com lembrete | `Lembrete.TEntry` | Contorno âmbar de 1,5 px |
| Chave liga/desliga | `TCheckbutton` | Imagem 34 × 20, trilho grafite ligado, cinza desligado |
| Opção | `TRadiobutton` | Círculo desenhado |
| Segmentos (chips) | `Segmento.TRadiobutton` via `ui.segmentos` | Escolhido em grafite |
| Abas | `TNotebook.Tab` | Pílula; aba ativa com contorno |
| Grupo | `ui.grupo` → `Grupo.TFrame` | Título discreto acima e contorno arredondado (raio 12) |
| Cartão de estado | `Est{estado}.TFrame` | Raio 16, fundo e borda da cor do estado |
| Botões no cartão | `CartaoPrim.TButton`, `Cartao.TButton` | Pequenos, em seminegrito; cantos desenhados sobre a cor do cartão "gravando" |
| Medidor | `Medidor.Horizontal.TProgressbar` | Barra de 6 px, trilho branco e preenchimento na cor do ponto "gravando" |
| Nível (assistente) | `Nivel.Horizontal.TProgressbar` | Barra de 8 px em cinza |
| Lista | `Treeview`, `Treeview.Heading` | Sem bordas pesadas, cabeçalho em cinza suave |

### Contraste mínimo no tema escuro (6.0.1)

Texto de botão ≥ 4,5:1, contorno do botão ≥ 2,9:1 sobre o fundo, texto desativado ≥ 4,5:1 (razão de contraste WCAG). Os botões do escuro usam seminegrito. Qualquer cor nova deve manter esses valores.

## 4. Estados

| Estado | Cartão (claro) | Texto | Ponto | Bandeja |
|---|---|---|---|---|
| Pronto | `#eefaf3` / borda `#cdeedb` | `#17663b` | `#2fb36a` | verde |
| Gravando | `#fff1f2` / `#fdd5da` | `#b4233a` | `#ef4058` (pisca a cada 0,5 s) | vermelho |
| Salvando | `#fff8eb` / `#f8e1b0` | `#93560a` | `#eea12c` | âmbar |
| Pausado | `#eff4fc` / `#d3e0f5` | `#2d4f8c` | `#6d8fd0` | azul |

No tema escuro, os mesmos estados em tons fechados (ver tokens).

## 5. Janela principal (6.4: semáforo e altura conforme o conteúdo, ver RF71; abaixo, o histórico 6.2/6.3)

Semáforo: `Luzoff`, `Luznormal`, `Luzinstavel`, `Luzerro` `.TLabel` (um "●" em fonte base + 7 nas cores do ponto de
pronto, salvando e gravando), dica `ui.DicaFlutuante` (estilo `Dica.TLabel`), botão "Resolver" (`AcaoPrim.TButton`).
Ícone da bandeja: `ui.imagem_bandeja(estado, alerta)`.

Todo conteúdo que aparece e some tem espaço reservado (`App._caixa`, quadros com `pack_propagate(False)`),
então a janela tem o mesmo tamanho em todos os estados. Painel de diagnóstico entre o cartão e o Ticket:
indicadores em pílula (`Chipoff`, `Chipnormal`, `Chipinstavel`, `Chiperro` `.TLabel`, cores dos estados pronto,
salvando e gravando), medidores (`Medidor.Horizontal.TProgressbar`, barra verde sobre fundo neutro), mensagem
(`Diag{nivel}.TLabel`, até 3 linhas) e ações (`AcaoPrim.TButton`, `Acao.TButton`).

Versão anterior (6.1), para referência:

Largura fixa (316 px de conteúdo + margens de 16); a altura acompanha o conteúdo. De cima para baixo:

1. **Cartão de estado:** ponto + estado à esquerda; origem e hora à direita ("Automático · 12:09");
   cronômetro grande; status (dispositivos, pausa, avisos). Durante a gravação, também:
   - medidores "Você" e "Cliente";
   - aviso em vermelho negrito (canal mudo, saída errada, headset trocado) ou âmbar (som baixo), com as ações
     "Gravar de [saída]" ou "Trocar saída"/"Trocar microfone" e "Ajustes de áudio";
   - botão "Juntar com a ligação das HH:MM" (marcado: "Será juntada à das HH:MM · desfazer", em grafite).
2. **Ticket:** rótulo, campo grande; abaixo, lembrete âmbar e "Usar o ticket copiado: N", quando houver.
3. Botão grande: "Iniciar gravação" (grafite) ou "Parar gravação" (vermelho).
4. **Grupo** com a chave "Detecção automática" e o texto do que está sendo ouvido; na pausa, o texto da pausa
   em âmbar e o botão "+15 min".
5. Três botões: Pausar/Retomar (Retomar em grafite), Gravações, Ajustes.
6. **Barra inferior:** sinal ao vivo, "Detectar agora" (link), atalhos e versão (ou o último arquivo salvo).

## 6. Ajustes (680 × altura da maior aba)

Abas: Disparos, Ticket, Pausa, Áudio, Softphone, Arquivos, LGPD, Programa, Diagnóstico. Rodapé fixo:
"Assistente passo a passo", "Cancelar", "Salvar". Esc fecha (ou só cancela a captura de atalho).

| Aba | Conteúdo |
|---|---|
| Disparos | Perfil (segmentos Automático, Semiautomático, Manual); Início (como começa, sensibilidade, começar pelo microfone, descartar sem fala, incluir os 5 s anteriores); Fim (como termina, silêncio, aviso, limite, oferecer juntar) |
| Ticket | Quando perguntar, se ninguém responder, lembrar depois de 1 min, sugerir ticket copiado; texto sobre o arquivo e o CSV |
| Pausa | Duração da pausa pelo atalho; Reuniões (pausar sozinho, outras palavras); Avisos (bipe, notificações) |
| Áudio | Microfone e saída com nível ao vivo; remover vazamento, equilibrar volume, avisar canal mudo |
| Softphone | Onde o softphone roda e ligação de teste |
| Arquivos | Pasta e qualidade do MP3 |
| LGPD | Ver `REGISTRO_E_LGPD.md` |
| Programa | Tema, manter na frente, iniciar com o Windows, atalhos com captura de teclas |
| Diagnóstico | Versão, modo observado, log, configuração, esquecer aprendizado, restaurar padrões |

Opções que não se aplicam ficam desabilitadas (ex.: pré-gravação e sensibilidade com Início = Manual;
"Outras palavras" com a pausa por reunião desligada; prazo com "Não excluir").

### Captura de atalho (aba Programa)

Botão-campo com a combinação atual ("Ctrl + Alt + G"). Clique: "Aperte as teclas...". Modificadores aparecem
enquanto seguros; a tecla final é lida pelo código físico (Windows `keycode`), então AltGr e Shift no ABNT2 não
alteram a letra. Exige um modificador e letra, número ou F1 a F12. Esc cancela só a captura. Uma etiqueta
mostra: Livre, Funcionando, Usado por outro programa (o gravador vai ouvir o teclado), Não funcionou ou
Combinação inválida.

## 7. Outras janelas

| Janela | Tamanho | Conteúdo |
|---|---|---|
| Assistente | 560 × 520 | "Passo N de 5" e barra de passos; Boas-vindas, Áudio, Softphone, Gravações, Resumo; Voltar e Avançar/Concluir |
| Pausar gravação automática | 420 × 250 | Motivo (segmentos), tempo (15 min a Até retomar), hora de volta, Cancelar e Pausar |
| Gravações | 560 × 460 | Ver `REGISTRO_E_LGPD.md` |
| Corrigir ticket | 340 × 170 | Campo, Cancelar e Salvar |
| Ticket da ligação (fim) | 400 × 180 (200 com copiado) | "Ligação das HH:MM encerrada (mm:ss)", campo preenchido + "Salvar", "Usar o copiado: N", "Deixar sem ticket" |
| Excluir gravações | 380 × 190 | Contagem, aviso de exclusão definitiva, Cancelar e Excluir (vermelho) |
| Gravação em andamento | 380 × 170 | Ao pausar com gravação automática: Descartar ou Continuar gravando |
| Gravação não salva | 400 × 200 | "Recuperar gravação?", data, hora e duração; Depois, Descartar, Recuperar |
| Prazo de guarda (LGPD) | 420 × 210 | Contagem, tamanho, data mais antiga; Lembrar amanhã, Excluir agora |

Janelas secundárias (6.1): centralizadas sobre a principal, sem redimensionar, com a principal como janela dona
(ficam sempre acima dela) quando ela está visível; na frente dos outros programas quando a principal está em
"Manter na frente". Perguntas (ticket, recuperação, LGPD, gravação em andamento) ficam sempre na frente.
Todas registradas para trocar de tema juntas.

## 8. Textos

Português do Brasil, frases curtas, sem termos internos. Botões com verbos no infinitivo
("Iniciar gravação", "Detectar agora", "Excluir agora"). Avisos dizem o que conferir
("Sem som do cliente há 20 s. Confira a saída de áudio (fone).").
