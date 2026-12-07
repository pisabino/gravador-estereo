# Áudio

Implementação: `src/g55/audio.py`.

## 1. Dispositivos

- `listar_microfones_e_saidas()`: dispositivos WASAPI de entrada e saída, mais os padrões do Windows.
- `encontrar_dispositivos(pa, nome_mic, nome_saida)`: procura pelo nome exato e depois por parte do nome;
  vazio = padrão do Windows. Para a saída, devolve também o dispositivo de loopback correspondente.

## 2. Captura

| Peça | Comportamento |
|---|---|
| `CanalGravacao` | Abre o dispositivo no formato nativo (int16, taxa e canais do dispositivo), blocos de 50 ms, callback põe na fila, thread grava o WAV. Marca `ultimo_som` quando o pico do bloco ≥ 1000 |
| `GeradorSilencio` | Toca zeros na saída durante a gravação. Sem isso o loopback não entrega blocos em silêncio e a faixa do cliente encolhe e sai do tempo |
| `Gravador` | Junta os dois canais e o gerador. Arquivos `_bruto_analista.wav` e `_bruto_cliente.wav` numa pasta temporária `gravador_estereo_*` |
| `MonitorNivel` | Barras de nível do assistente (não grava) |

## 3. Processamento (`finalizar_gravacao`)

1. `converter_para_mono16k`: média dos canais e reamostragem linear para 16 kHz, em blocos.
2. Descarte: se `descartar_sem_voz` e a faixa do analista tiver < 0,5 s de fala
   (blocos de 20 ms com RMS ≥ 500), apaga tudo e devolve `None`.
3. Corte do silêncio final quando o fim foi por silêncio (mantém ≥ 2 s).
4. `separar_vozes` (se `limpar_vazamento` e as duas faixas tiverem pico ≥ 300):
   - `cancelar_vazamento(microfone, saída)`: FDAF particionado (blocos de 256, 24 partições),
     com supressão residual; desvia sozinho quando não há vazamento (ERLE baixo, percentil 80);
   - depois `cancelar_vazamento(saída, microfone_limpo)` para o retorno da voz do analista.
5. `salvar_mp3_estereo`: intercala esquerda (analista) e direita (cliente), lameenc com
   `bit_rate = 2 × kbps`, qualidade 2, em blocos de 30 s; arquivo `.parcial` trocado no fim.
   Tags ID3 com mutagen (TIT2, TPE1, TALB, TDRC, COMM).
6. Linha no CSV e remoção da pasta temporária.

## 4. Nomes

| Item | Regra |
|---|---|
| Pasta do mês | `f"{inicio:%Y-%m} {MESES[mes]}"`, ex.: `2026-12 Dezembro` |
| Arquivo | `f"{inicio:%d-%m %Hh%M} - Ticket {n}"` ou `- Sem ticket`, ex.: `03-12 15h30 - Ticket 12345.mp3` |
| Repetido | ` (2)`, ` (3)` antes da extensão |
| Ticket | só dígitos (`limpar_ticket`) |

## 5. Registro CSV

`registro_gravacoes.csv` na pasta das gravações, `;`, UTF-8 com BOM (abre direto no Excel).

| Coluna | Exemplo |
|---|---|
| Ticket | 12345 |
| Data | 03/12/2026 |
| Início | 15:30:12 |
| Fim | 15:41:03 |
| Duração | 10:51 |
| Usuário | variável USERNAME |
| Início da gravação | automático, manual ou atalho |
| Arquivo | `2026-12 Dezembro\03-12 15h30 - Ticket 12345.mp3` |
| Observações | redução do vazamento em dB e avisos de faixa vazia |

## 6. Constantes

| Nome | Valor | Uso |
|---|---|---|
| `TAXA_SAIDA` | 16000 | Taxa do MP3 |
| `LIMIAR_SILENCIO` | 300 | Faixa sem áudio útil (pico int16) |
| `LIMIAR_VOZ` | 1000 | Marca "último som" durante a gravação |
