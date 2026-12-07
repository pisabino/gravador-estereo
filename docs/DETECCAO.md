# Detecção da ligação

Implementação: `src/g55/deteccao.py`, classe `MonitorLigacao`. O app chama
`atualizar(agora, apps_no_mic, som, ultima_voz_analista, ultimo_som_saida)` uma vez por segundo.
O retorno é `"iniciar"`, `"parar"` ou `None`.

## 1. Sinais lidos a cada segundo

| Sinal | Fonte | Observação |
|---|---|---|
| `apps_no_mic` | Registro `HKCU\...\CapabilityAccessManager\ConsentStore\microphone` (e `NonPackaged`): `LastUsedTimeStop == 0` e `LastUsedTimeStart > 0` | Em várias máquinas vem sempre vazio. Nunca depender só dele |
| `som` | pycaw: em cada dispositivo de saída ativo, cada sessão de áudio dá `ativo` (sessão aberta) e `pico` (0..1). Agregado por nome do executável | `None` quando o Windows não informa (detecção pelo som indisponível) |
| `ultima_voz_analista` | Instante do último bloco do microfone gravado com pico ≥ 1000 (int16) | Só durante a gravação |
| `ultimo_som_saida` | Mesmo, na faixa do cliente | Só durante a gravação |

Programas ignorados no som: `fxsound.exe`, `audiodg.exe`, `explorer.exe`, `gravador_estereo.exe`,
`python.exe`, `pythonw.exe`, `systemsettings.exe`. Programas filtrados pelo modo:
chrome → `chrome.exe`; edge → `msedge.exe`; firefox → `firefox.exe`; app → lista configurada;
detectar sem lista → qualquer programa.

## 2. Estados

| Estado | Significado |
|---|---|
| Armado | Esperando uma ligação |
| Suprimido | Acabou de haver parada manual ou configuração; espera a ligação atual terminar |
| Gravando (automática) | Decide aviso, fim e limite |
| Gravando (manual) | O monitor não decide nada; só o analista para |
| Pausado (no app) | O app ignora `"iniciar"`; o monitor continua observando |

## 3. Regras de início (estado Armado)

1. Microfone: o programa alvo passou de fechado para aberto há ≤ 3 s, o programa **não** segura o
   microfone e `iniciar_pelo_microfone` está ligado → `"iniciar"` (motivo "microfone aberto pelo softphone").
2. Som: `som` disponível e, nos últimos 3 s, pelo menos `segundos_com_som` com pico ≥ `limiar_som`
   → `"iniciar"` (motivo "som da ligação no softphone").

Sensibilidade → (`limiar_som`, `segundos_com_som`): alta (0,003; 1), normal (0,005; 2), baixa (0,01; 3).

## 4. Aprendizado: o softphone segura o microfone?

`segura_microfone` começa `None` (ou o valor salvo) e vira `True` quando:

- na primeira leitura o microfone já estava aberto e o programa em silêncio;
- o microfone ficou aberto ≥ 90 s sem gravação;
- uma gravação terminou por silêncio com o microfone ainda aberto.

Quando `True`, o microfone deixa de decidir início e fim; vale o som. O valor é salvo no config.

## 5. Liberação da supressão

Sai de Suprimido quando o microfone que abriu de verdade foi solto, ou quando o microfone não decide
e o softphone está há ≥ 5 s sem som. `reiniciar()` (retomar pausa, Detectar agora) limpa a supressão e o histórico.

## 6. Fim da gravação automática

Função `_motivo_fim(espera_minima)`. Retorna o motivo ou `None`:

1. O microfone estava aberto na gravação e foi solto há ≥ `espera_fim_seg` (4 s) → "microfone liberado".
2. Se o microfone decide (programa abre e solta): esperar o caso 1.
3. Com `som` disponível:
   - sessão de saída do programa fechada há ≥ max(espera_fim_seg, 45 s, espera_minima), sem som do
     programa e sem voz do analista nesse tempo → "saída de áudio fechada";
   - senão, silêncio: o cliente (som do programa) **e** o analista calados por `limite`, onde
     `limite` = `silencio_fim_ativo_seg` (max(60, 2 × silencio_fim_seg)) se a sessão abriu por causa
     desta ligação, ou `silencio_fim_seg` se a sessão já estava aberta antes (aba de reunião, vídeo).
4. Sem `som`: silêncio na faixa gravada do cliente e do analista por `silencio_fim_seg`.
5. O limite final nunca é menor que `espera_minima`.

Uso:

| Modo de fim | Chamada | Resultado |
|---|---|---|
| Automático (`parar_sozinho`) | `_motivo_fim(0)` | `"parar"` |
| Avisar / Manual | `_motivo_fim(aviso_fim_seg)` | `parece_encerrada = True`; o app avisa só se `aviso_fim` |
| Avisar / Manual + limite | silêncio mínimo entre cliente e analista ≥ `limite_seguranca_seg` | `"parar"` com corte do silêncio |

## 7. Eventos do app

- `iniciou(agora, automatico)`: marca o início, se a sessão já estava aberta (`sessao_ja_aberta`:
  aberta mais de 10 s antes do primeiro som) e se o microfone estava aberto.
- `parou(manual, por_silencio)`: manual → Suprimido.
- `suprimir()`: depois de salvar a configuração (não gravar a ligação de teste).
- `tocando_agora(agora, janela)`: usado pelo rodapé e pelo Detectar agora.

## 8. Relação com as funções da 6.0

A máquina de estados não mudou desde a 4.1. As funções novas ficam no app, em volta dela:

| Função | Onde | Efeito na detecção |
|---|---|---|
| Pausa por reunião | `App._verificar_reuniao` | Pausa automática: o app ignora `"iniciar"`, como na pausa manual |
| Pré-gravação | `App._gerenciar_pre` | Liga só com início automático ativo, sem pausa, sem gravação, fora dos Ajustes e fora da saída. Não interfere nos sinais (o próprio processo é excluído) |
| Juntar retorno | `App._oferecer_juntar` | Nenhum: a gravação começa normalmente; a junção acontece ao salvar |
| Troca de headset | `App._verificar_gravando` | A gravação continua; os instantes de último som passam a vir dos canais novos |

## 9. Ligação de teste (assistente)

`DetectorLigacao` observa a cada 0,5 s. Fases: aguardando início → aguardando fim → concluído.
Identifica o programa pelo microfone (programa novo abrindo o microfone) ou pelo som
(programa que toca som por 2 s seguidos, com preferência para navegadores, ignorando os que já tocavam
antes do teste). O fim do teste é o microfone solto ou 4 s sem som e com a saída fechada.
Ao concluir, `modo_para_programa()` converte o executável em modo (chrome, edge, firefox ou app).
Tempo limite: 3 minutos.
