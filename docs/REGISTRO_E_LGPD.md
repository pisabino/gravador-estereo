# Registro, integridade e prazo de guarda (LGPD)

Implementação: `src/g55/registro.py`, `src/g55/historico.py` e `App.verificar_lgpd` em `src/g55/app.py`.

## 1. Registro CSV

`registro_gravacoes.csv` na pasta das gravações, separador `;`, UTF-8 com BOM (abre direto no Excel).

| Coluna | Exemplo |
|---|---|
| Ticket | 12345 |
| Data | 03/12/2026 |
| Início | 15:30:12 |
| Fim | 15:41:03 |
| Duração | 10:51 |
| Usuário | variável USERNAME |
| Início da gravação | automático, manual, atalho ou recuperada |
| Arquivo | `2026-12 Dezembro\03-12 15h30 - Ticket 12345.mp3` (relativo à pasta) |
| Observações | vazamento em dB, volume, trocas de dispositivo, pré-gravação, avisos, junção, correção, exclusão |
| SHA-256 | 64 caracteres hexadecimais do MP3 |

Regras de escrita:

- Toda escrita passa por `_TRAVA` (duas gravações salvas ao mesmo tempo não se atrapalham).
- Acrescentar: anexa uma linha. Se o cabeçalho for de versão antiga (sem SHA-256), reescreve o arquivo inteiro
  com as colunas atuais (as que faltam ficam vazias).
- Alterar (`atualizar`): lê tudo, muda a linha pelo campo Arquivo (comparação sem diferença de maiúsculas),
  acrescenta a nota em Observações e grava num `.tmp` trocado no fim (`os.replace`).
- CSV aberto no Excel (PermissionError): erro `RegistroOcupado` com a mensagem
  "O registro está aberto em outro programa. Feche o Excel e tente de novo."

## 2. Integridade (SHA-256)

- Calculado em blocos de 1 MB depois de gravar o MP3, e refeito na junção e na correção de ticket.
- Serve para mostrar que o arquivo não foi alterado depois de salvo. Para conferir no Windows:
  `certutil -hashfile "arquivo.mp3" SHA256`.

## 3. Correção de ticket

`corrigir_ticket(cfg, caminho, novo)`:

1. Acha a linha pelo arquivo relativo; sem linha, erro "Gravação não encontrada no registro."
2. Monta o nome novo com o mesmo horário (`nome_amigavel`, com ` (2)` se já existir) e renomeia.
3. Ajusta as tags ID3 (título, artista e comentário).
4. Atualiza Ticket, Arquivo e SHA-256 com a nota "Ticket corrigido em dd/mm/aaaa hh:mm (antes: X)."

## 4. Janela Gravações (`historico.JanelaGravacoes`, 560 × 460)

- Período em segmentos: Hoje (1 dia) e 7 dias. Botão Abrir pasta.
- Resumo: "N gravações · M min · K sem ticket".
- Lista (Treeview) com Hora, Ticket, Duração e Início; mais recente primeiro; só as do usuário atual
  (coluna Usuário vazia também aparece). "Sem ticket" em âmbar; arquivo que não existe mais em cinza.
- Ações: Ouvir (duplo clique também), Mostrar na pasta, Excluir, Corrigir ticket (diálogo 360 × 200).
- Seleção múltipla com Ctrl: Ouvir, Mostrar e Corrigir pedem uma; Excluir aceita várias ("Excluir (2)").
- Ouvir abre uma cópia em `%TEMP%\GravadorEstereo_ouvir` (apagada quando a janela abre de novo e o player já a soltou),
  para o player não prender o original. Se mesmo assim o arquivo estiver preso, o erro aparece no diálogo
  ("o arquivo está aberto em outro programa (por exemplo, no player). Feche e tente de novo.").
- Excluir: confirmação, `registro.excluir(..., nota="Áudio excluído pelo usuário em dd/mm/aaaa.")`, log.
- Depois da correção, a lista recarrega e o app atualiza o "último arquivo" do rodapé.

## 5. Prazo de guarda

### Regras

| Chave | Valores | Padrão |
|---|---|---|
| `retencao_modo` | `perguntar`, `automatico`, `desligado` | `perguntar` |
| `retencao_dias` | inteiro ≥ 1 (na tela: 30, 60, 90, 180, 365) | 90 |
| `retencao_adiada_ate` | data ISO ou vazio | vazio |

- Data da gravação: pelo nome (`AAAA-MM ...` na pasta e `dd-mm HHhMM` no arquivo). Se não bater, data de
  modificação do arquivo.
- Vencida: data < hoje − `retencao_dias`. Só arquivos `.mp3` dentro da pasta das gravações (com subpastas).
- Quando verifica: 1,5 s depois de abrir (se não houver recuperação pendente) e a cada 6 h.

### Por modo

| Modo | Comportamento |
|---|---|
| Perguntar | Se `retencao_adiada_ate` > hoje, não pergunta. Senão abre "Prazo de guarda (LGPD)" (420 × 210): "N gravações passaram de D dias", "Somam X. A mais antiga é de dd/mm/aaaa. A exclusão é definitiva (não passa pela Lixeira) e fica anotada no registro." Botões "Lembrar amanhã" e "Excluir agora" (vermelho). Fechar = Lembrar amanhã |
| Automático | Exclui sem perguntar, mostra o resultado no status e notifica |
| Desligado | Não verifica |

Lembrar amanhã grava `retencao_adiada_ate` = amanhã; a pergunta volta nesse dia.

### Exclusão (`registro.excluir`)

1. Remove cada arquivo com `os.remove` (sem Lixeira). Erros são listados, não interrompem.
2. Acrescenta em Observações: "Áudio excluído em dd/mm/aaaa (prazo de guarda de N dias)."
   O CSV continua sendo o histórico das ligações.
3. Remove pastas de mês que ficaram vazias.
4. Log: quantidade, tamanho e erros.

### Aba LGPD dos Ajustes

- Grupo "Prazo de guarda das gravações": "Ao passar do prazo" (modo) e "Prazo". O prazo fica desabilitado
  com "Não excluir".
- Grupo "Agora": contagem ao vivo ("N gravações passaram de D dias (X MB). A mais antiga é de dd/mm/aaaa."),
  "Excluir agora" (primeiro clique vira "Confirmar exclusão") e "Abrir pasta". A contagem usa a pasta e o
  prazo escolhidos na tela, antes de salvar.
- Grupo "Referência" com a base legal abaixo.

## 6. Base legal (para a equipe validar)

- **Decreto 13.135/2026, art. 19:** o SAC dos setores regulados deve guardar as gravações por no mínimo 90 dias.
- **LGPD (Lei 13.709/2018), arts. 15 e 16:** dados pessoais (a voz é dado pessoal) devem ser eliminados quando
  deixam de ser necessários para a finalidade.
- Por isso o prazo é configurável e o padrão é perguntar antes de excluir. A decisão do projeto é seguir o piso de 90 dias do decreto. O decreto se aplica a setores regulados: cada operação confirma se ele vale para o seu caso (a aba LGPD do aplicativo traz esse lembrete).
