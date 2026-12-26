# Decisões, limitações e próximos passos

## 1. Histórico de versões

| Versão | Mudança principal |
|---|---|
| 7.0 | Versão empacotada para Windows: instalador `.msi` por usuário, gerado e testado no GitHub Actions |
| Antes da 3.0 | Gravação em WAV; depois MP3 e separação de vozes por filtro adaptativo |
| 3.0 | Interface CustomTkinter, executável único, assistente |
| 3.1 a 3.3 | Detecção pelo som do programa (o registro do microfone vinha vazio); fim pela saída de áudio fechada |
| 3.4 | Painel de pausa com motivo e tempo; campo Ticket limpo a cada gravação |
| 3.5 | Correção da detecção depois da pausa; botão Detectar agora; sinal ao vivo |
| 3.6 | Fim dos arquivos picados: começa sozinho, o analista para, o gravador avisa; limite de segurança |
| 3.7 | Janela enxuta; pergunta do ticket no fim; central de configurações em abas |
| 3.8 | Chave Detecção automática na janela principal |
| 4.0 | Visual padronizado; central de ajustes com 8 páginas e controle de cada disparo; atalhos editáveis; tema |
| 4.1 | Desempenho, seletor sem piscar, atalhos com alternativa por teclado e captura de teclas, contraste do tema escuro |
| 5.0 | Interface refeita em Tkinter/ttk (sem CustomTkinter), paleta neutra, modo escuro, recursos nativos do Windows |
| 5.1 | Cantos arredondados (formas em imagem opaca esticadas em 9 partes), chave liga/desliga, cores suaves por estado |
| 6.4 | Semáforo na janela principal; detalhes, ações e eventos em Ajustes > Diagnóstico; selo na bandeja; altura conforme o conteúdo |
| 6.3 | Janela principal compacta (720 → 521 px), mesmas funções |
| 6.2 | Diagnóstico do áudio em painel fixo (Normal, Instável, Erro), atraso de 3 s, janela de tamanho fixo |
| 6.1 | Uso real: correção de ticket com arquivo preso, excluir gravações, Ajustes durante a gravação, aviso de som com troca de dispositivo, limite da saída e volume para voz baixa, janelas sobre a principal, confirmação do ticket ao parar |
| 6.0.1 | Contraste dos botões no tema escuro |
| 6.0 | Recuperação, pré-gravação, volume, SHA-256, troca de headset, medidores, canal mudo, lembrete e sugestão de ticket, janela Gravações, pausa por reunião, juntar retorno, prazo de guarda (LGPD) |

## 2. Decisões

| Decisão | Motivo |
|---|---|
| Tudo local, sem API paga | Requisito do projeto |
| Um MP3 estéreo por ligação | Um arquivo fácil de achar; os canais mantêm as vozes separadas |
| Início pelo som do programa | O registro do Windows sobre o microfone vinha sempre vazio na máquina de referência |
| Fim manual com aviso como padrão | O fim por silêncio gerava vários arquivos por atendimento |
| Pergunta do ticket no fim, não modal | A janela no início não ficava na frente; a modal travava a detecção |
| Excluir o próprio executável dos sinais | O gravador se detectava usando o microfone |
| Tkinter/ttk no lugar do CustomTkinter (5.0) | O CustomTkinter desenhava cada controle como imagem e pesava em hardware modesto (Ajustes: 475 ms na 4.1, 22 ms na 5.0) |
| Formas opacas e grandes (5.1) | Imagem com transparência e miolo pequeno deixavam cada ação com cerca de 1 s de atraso |
| Redução com `Image.BOX` | O LANCZOS criava um halo claro nas bordas |
| Gancho de teclado só como alternativa | `RegisterHotKey` é o caminho padrão; o gancho entra só quando o Windows recusa a combinação |
| Gravação em partes e `fsync` a cada 3 s (6.0) | Uma queda não pode levar a ligação inteira; uma troca de headset não pode parar a gravação |
| Pasta de andamento em `%APPDATA%` (6.0) | A pasta temporária do Windows pode ser limpa por ferramentas de limpeza |
| Pré-gravação desligada por padrão | Mantém o microfone aberto o tempo todo; quem liga escolhe |
| Volume por RMS da fala, não por pico | Um estalo não pode definir o volume da ligação inteira |
| Juntar retorno só por escolha do analista | Juntar sozinho poderia misturar dois clientes diferentes |
| Pausa por reunião pelo título da janela | O Windows mede som por programa, não por aba; o título é o sinal disponível sem extensão no navegador |
| Ticket copiado só como sugestão | O texto copiado pode não ser do cliente da ligação |
| SHA-256 no CSV | Mostrar que o áudio não foi alterado depois de salvo |
| Prazo configurável, padrão perguntar aos 90 dias | O decreto do SAC fixa um mínimo e a LGPD pede guardar só o necessário; a decisão do projeto é seguir o piso de 90 dias; a aplicabilidade depende do setor da operação |
| Exclusão sem Lixeira, CSV mantido | Excluir de fato o dado pessoal e manter o histórico das ligações sem a voz |
| "Ouvir" abre uma cópia (6.1) | O player do Windows prende o MP3 aberto e a correção de ticket falhava sem aviso visível |
| Limite de som da saída igual ao da detecção (6.1) | Voz de telefone pelo FxSound chegava abaixo de 3% e o aviso dizia "sem som" com o cliente falando |
| Trocar dispositivo não muda a configuração (6.1) | A troca resolve a ligação atual; mudar o padrão fica a cargo do analista em Ajustes > Áudio |
| Ajustes gravando sem trocar o detector (6.1) | Um detector novo no meio da ligação perderia o fim da gravação em curso |
| Atraso de 3 s no diagnóstico (6.2) | Oscilações rápidas faziam o aviso aparecer e sumir; a tela mudava de tamanho a cada aviso |
| Semáforo na janela e detalhes nos Ajustes (6.4) | A janela principal fica limpa para o dia a dia; quem precisa investigar abre o diagnóstico com um clique |
| Chrome dedicado descartado | Não aplicável na operação |

## 3. Limitações

- Só Windows 10/11.
- O Windows mede som por programa, não por aba: reunião no mesmo navegador do softphone parece ligação.
  A pausa por reunião ajuda, mas só enxerga a aba que está na frente.
- Com caixa de som, a separação reduz mas não elimina a voz do cliente no microfone.
- "Sem fala" é medido por energia, não por reconhecimento de voz.
- Áudio sem criptografia no disco local.
- O SHA-256 fica no mesmo CSV que o usuário pode editar: mostra alteração acidental, não prova contra fraude.
- A exclusão por prazo vale só para a pasta configurada na máquina; cópias feitas pelo usuário não são vistas.
- A exclusão por prazo considera **todo arquivo `.mp3` da pasta configurada**, inclusive os que não são gravações do programa (quando o nome não segue o padrão, vale a data de modificação). Use uma pasta dedicada às gravações e deixe o modo em "Perguntar", que mostra a contagem antes de excluir.
- O instalador não tem assinatura digital: o SmartScreen pode avisar "Editor desconhecido".
- A base desta versão (6.4.1) foi usada pelo autor em Windows 11, em ligações reais. Ainda dependem de validação
  específica: troca de headset, títulos das janelas de reunião, área de transferência e tempo das telas em
  hardware modesto.

## 4. Próximos passos

1. Integração oficial do Softphone (webhook PUSH): dois envios por ligação, início e término, com
   `branch_mask` (ramal), `call_id`, `call_status` e `call_url_audio`. Configuração em
   Admin > Configurações > Integrações. Validar com o administrador: valores de status, reenvio,
   autenticação da URL do áudio. Manual: consulte o fornecedor do softphone
2. Transcrição local com Whisper (.txt ao lado do MP3).
3. Motivo e resultado do atendimento no CSV.
4. Criptografia das gravações em repouso (por exemplo, pasta protegida pelo EFS ou BitLocker).
5. Registro do SHA-256 fora da máquina, se a integridade precisar valer como prova.
