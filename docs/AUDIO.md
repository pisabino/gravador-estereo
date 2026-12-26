# Áudio

Implementação: `src/g55/audio.py` (captura e processamento) e `src/g55/recuperacao.py` (pastas e recentes).

## 1. Dispositivos

- `listar_microfones_e_saidas()`: dispositivos WASAPI de entrada e saída, mais os padrões do Windows.
- `encontrar_dispositivos(pa, nome_mic, nome_saida)`: procura pelo nome exato e depois por parte do nome;
  vazio = padrão do Windows. Para a saída, devolve também o dispositivo de loopback correspondente.

## 2. Captura

| Peça | Comportamento |
|---|---|
| `CanalGravacao(pa, dispositivo, caminho, prefixo, limiar)` | Abre o dispositivo no formato nativo (int16, taxa e canais do dispositivo), blocos de 50 ms. O callback põe na fila e marca `ultimo_bloco`, `ultimo_som` (pico ≥ `limiar`: 1000 no microfone, 200 na saída), os picos dos últimos 30 s (`pico_recente`) e `nivel` (pico/32768 com decaimento 0,8). A thread grava o WAV e faz `flush` + `fsync` a cada 3 s. `prefixo` (bytes) entra no começo: é a pré-gravação |
| `GeradorSilencio` | Toca zeros na saída durante a gravação. Sem isso o loopback não entrega blocos em silêncio e a faixa do cliente encolhe e sai do tempo |
| `Gravador` | Junta os dois canais e o gerador. Grava em partes na pasta da gravação: `_bruto_analista.wav`, `_bruto_cliente.wav`, depois `_bruto_analista_2.wav` etc. |
| `Gravador.sem_dados(3)` | Faixas sem blocos há 3 s (headset desconectado) |
| `Gravador.reabrir()` | Fecha a parte atual e abre a próxima no dispositivo configurado; se falhar, no padrão do Windows. Guarda a troca em `trocas` |
| `Gravador.trocar(microfone, saida)` | Troca escolhida pelo analista (6.1): fecha a parte e abre a próxima no dispositivo escolhido; se falhar, volta aos anteriores |
| `Gravador.pico_recente(20)` | (microfone, saída): maior pico dos últimos 20 s, para "baixo" |
| `Gravador.niveis()` | (nível do microfone, nível da saída) para os medidores; 0 se não chegou bloco em 0,5 s |
| `PreGravador(cfg, segundos)` | Abre microfone, loopback e gerador de silêncio e guarda os últimos N segundos em `deque`. `parar()` devolve os dois trechos alinhados pelo fim (`alinhar_pre`); menos de 0,2 s = nada |
| `MonitorNivel` | Barras de nível do assistente e da aba Áudio (não grava) |

## 3. Pasta de cada gravação e recuperação

- `recuperacao.criar_pasta(inicio, origem)`: `%APPDATA%\GravadorEstereo\em_andamento\AAAAMMDD-HHMMSS_xxxx\`
  com `info.json` = {inicio, origem, ticket, pid}. Gravação atômica do JSON.
- O ticket digitado durante a gravação é salvo no `info.json` (`atualizar_ticket`).
- Com pré-gravação, `inicio` recua `pre_seg` segundos.
- `interrompidas(ativa)`: pastas em `em_andamento` (e pastas antigas `gravador_estereo_*` da pasta temporária)
  com `_bruto_analista*.wav`, exceto a gravação atual. Pastas sem bruto são apagadas. Duração lida dos WAV.
- `preparar_para_recuperar(pasta)`: corrige os cabeçalhos WAV (44 bytes) pelo tamanho real do arquivo,
  porque um WAV interrompido fica com tamanho zero no cabeçalho.
- Recuperar = `finalizar_gravacao` com origem "recuperada" e o ticket do `info.json`.

## 4. Processamento (`finalizar_gravacao`)

1. `_carregar_faixas`: cada parte de cada faixa vira mono 16 kHz (`converter_para_mono16k`: média dos canais e
   reamostragem linear, em blocos). As partes de mesmo índice são completadas com zeros até o mesmo tamanho e
   emendadas. Assim, uma troca de headset não desalinha as faixas.
2. Menos de 0,5 s de áudio no total: descarta ("a gravação ficou sem áudio").
3. Descarte por falta de fala: se `descartar_sem_voz` e a faixa do analista tiver < 0,5 s de fala
   (blocos de 20 ms com RMS ≥ 500), apaga tudo e devolve `None`.
4. Corte do silêncio final quando o fim foi por silêncio (mantém ≥ 2 s).
5. `separar_vozes` (se `limpar_vazamento` e as duas faixas tiverem pico ≥ 300):
   - `cancelar_vazamento(microfone, saída)`: FDAF particionado (blocos de 256, 24 partições),
     com supressão residual; desvia sozinho quando não há vazamento (ERLE baixo, percentil 80);
   - depois `cancelar_vazamento(saída, microfone_limpo)` para o retorno da voz do analista.
6. Volume (se `normalizar_volume`), em cada faixa:
   - `passa_alta(x, corte=80)`: subtrai a média móvel de 1/80 s (tira ronco e componente contínua);
   - `normalizar(x)`: blocos de 20 ms; fala = blocos com RMS ≥ max(120, 0,3 × percentil 95);
     fala = blocos com RMS ≥ max(40, 0,3 × percentil 95) (6.1); com pelo menos 0,5 s de fala,
     ganho = 3300 / RMS da fala, limitado entre 0,5 e 10, e no máximo 450 / RMS do ruído (percentil 20);
     limite suave acima de 24000 (tanh até 32000). Ganho ≥ 1 dB vai para Observações.
7. Junção (se `juntar_com`): lê `recente\analista.wav` e `recente\cliente.wav`, monta anterior + 1 s de silêncio +
   atual, herda o ticket e o início da anterior. Mesmo nome de arquivo: substitui; nome diferente (ticket novo):
   cria o novo, apaga o anterior e a linha do CSV passa a apontar para o novo.
8. `salvar_mp3_estereo`: intercala esquerda (analista) e direita (cliente), lameenc com
   `bit_rate = 2 × kbps`, qualidade 2, em blocos de 30 s; arquivo `.parcial` trocado no fim.
   Tags ID3 com mutagen (TIT2, TPE1, TALB, TDRC, COMM).
9. SHA-256 do MP3 e linha no CSV (`registro.acrescentar` ou `registro.atualizar` na junção).
10. `guardar_recente`: faixas processadas e metadados em `%APPDATA%\GravadorEstereo\recente`, apagados depois de
    10 min (ou ao abrir o programa).
11. Remove a pasta da gravação.

Observações gravadas no CSV: redução do vazamento em dB, volume ajustado, trocas de dispositivo
("Áudio continuou em <dispositivo> às HH:MM (headset desconectado)."), pré-gravação ("Inclui N s antes da detecção.")
e avisos de faixa sem áudio.

## 5. Nomes

| Item | Regra |
|---|---|
| Pasta do mês | `f"{inicio:%Y-%m} {MESES[mes]}"`, ex.: `2026-12 Dezembro` |
| Arquivo | `f"{inicio:%d-%m %Hh%M} - Ticket {n}"` ou `- Sem ticket`, ex.: `03-12 15h30 - Ticket 12345.mp3` |
| Repetido | ` (2)`, ` (3)` antes da extensão |
| Ticket | só dígitos (`limpar_ticket`) |

## 6. Constantes

| Nome | Valor | Uso |
|---|---|---|
| `TAXA_SAIDA` | 16000 | Taxa do MP3 |
| `LIMIAR_SILENCIO` | 300 | Faixa sem áudio útil (pico int16) |
| `LIMIAR_VOZ` | 1000 | "Último som" do microfone |
| `LIMIAR_SAIDA` | 200 | "Último som" da saída (6.1) |
| `NIVEL_BAIXO` | 0,05 | Pico máximo em 20 s abaixo disso = som baixo (6.1) |
| Descarga no disco | 3 s | Recuperação |
| Sem dados | 3 s | Headset desconectado |
| Pré-gravação | 5 s (1 a 15) | `pre_gravacao_seg` |
| Recentes | 10 min | Janela para juntar o retorno |
| Passa-alta | 80 Hz | Volume |
| Alvo de volume | RMS 3300 (cerca de -20 dBFS), ganho 0,5 a 10, teto pelo ruído (RMS 450) | Volume |
