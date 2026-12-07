# Decisões, limitações e próximos passos

## 1. Histórico de versões

| Versão | Mudança principal |
|---|---|
| Antes da 3.0 | Gravação em WAV; depois MP3 e separação de vozes por filtro adaptativo |
| 3.0 | Interface CustomTkinter, executável único, assistente |
| 3.1 a 3.3 | Detecção pelo som do programa (o registro do microfone vinha vazio); fim pela saída de áudio fechada |
| 3.4 | Painel de pausa com motivo e tempo; campo Ticket limpo a cada gravação |
| 3.5 | Correção da detecção depois da pausa; botão Detectar agora; sinal ao vivo |
| 3.6 | Fim dos arquivos picados: começa sozinho, o analista para, o gravador avisa; limite de segurança |
| 3.7 | Janela enxuta; pergunta do ticket no fim; central de configurações em abas |
| 3.8 | Chave Detecção automática na janela principal |
| 4.0 | Visual do Painel de Status; central de ajustes com 8 páginas e controle de cada disparo; atalhos editáveis; tema |

## 2. Decisões

| Decisão | Motivo |
|---|---|
| Tudo local, sem API paga | Requisito do projeto |
| Um MP3 estéreo por ligação | Um arquivo fácil de achar; os canais mantêm as vozes separadas |
| Início pelo som do programa | O registro do Windows sobre o microfone vinha sempre vazio na máquina de referência |
| Fim manual com aviso como padrão | O fim por silêncio gerava vários arquivos por atendimento |
| Pergunta do ticket no fim, não modal | A janela no início não ficava na frente; a modal travava a detecção |
| Excluir o próprio executável dos sinais | O gravador se detectava usando o microfone |
| Chave liga/desliga desenhada em imagem | A chave nativa some sobre fundo branco |
| Chrome dedicado descartado | Não aplicável na operação |

## 3. Limitações

- Só Windows 10/11.
- O Windows mede som por programa, não por aba: reunião no mesmo navegador do softphone parece ligação.
- A captura por processo exige o build 20348 e ainda não separa abas.
- Com caixa de som, a separação reduz mas não elimina a voz do cliente no microfone.
- "Sem fala" é medido por energia, não por reconhecimento de voz.
- Áudio sem criptografia no disco local.

## 4. Próximos passos

1. Integração oficial do softphone (webhook PUSH): dois envios por ligação, início e término, com
   `branch_mask` (ramal), `call_id`, `call_status` e `call_url_audio`. Configuração em
   Admin > Configurações > Integrações. Validar com o administrador: valores de status, reenvio,
   autenticação da URL do áudio. Manual: (manual do fornecedor do softphone)
2. Pausa automática quando houver janela com Meet, Teams ou Zoom no título.
3. Transcrição local com Whisper (.txt ao lado do MP3).
4. Prazo de guarda e limpeza automática, conforme política definida com o jurídico (LGPD).
5. Motivo e resultado do atendimento no CSV.
6. Hash do arquivo no CSV para integridade.
