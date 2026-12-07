# Arquitetura

## 1. Visão em camadas

```
 Interface (Tkinter/ttk + ui.py)    app.py · configuracoes.py · assistente.py · historico.py
        │  ciclo 250 ms
        ▼
 Decisão                            deteccao.py (MonitorLigacao, DetectorLigacao)
        │  sinais 1×/s (última leitura)
        ▼
 Sinais do Windows                  sinais.py (thread) → sistema.py (microfone, janelas, área de
                                    transferência, disco) · sessoes.py (som por programa)
 Captura e arquivo                  audio.py (WASAPI, partes, pré-gravação, separação, volume, MP3)
 Registro e guarda                  registro.py (CSV, SHA-256, correção, prazo) · recuperacao.py
 Persistência                       config.py (config.ini) · log
```

## 2. Ciclo principal (`App.ciclo`, a cada 250 ms)

1. Processa a fila de eventos (atalhos, bandeja, status e notificações vindos das threads).
2. Encerra o programa se pedido e não houver gravação nem salvamento pendente.
3. Durante a gravação: atualiza o cronômetro, pisca o ponto e alimenta os medidores com `Gravador.niveis()`
   (valor exibido = min(100, √nível × 140)).
4. Atualiza a contagem da pausa; retoma se a pausa venceu.
5. Uma vez por segundo:
   - `_verificar_gravando`: headset desconectado, canal mudo, lembrete de ticket, sugestão de ticket copiado;
   - `_verificar_clipboard`: lê a área de transferência só quando o número de sequência do Windows muda;
   - `_gerenciar_pre`: liga ou desliga a pré-gravação conforme o estado;
   - `_verificar_reuniao`: pausa ou retoma pela reunião;
   - detecção: pega a última leitura do `LeitorSinais`, chama `MonitorLigacao.atualizar`, registra mudanças de
     sinal, atualiza o rodapé, avisa fim provável, inicia ou para.
6. A cada 60 s: limpa as faixas recentes com mais de 10 min. A cada 6 h: `verificar_lgpd`.
7. Qualquer exceção é registrada no log e o ciclo é reagendado.

Na abertura: `limpar_recente(forcar=True)` e, 1,5 s depois, `verificar_ao_abrir` (recuperação; se não houver
nada a recuperar, verificação LGPD; com recuperação, a LGPD fica para depois da escolha).

## 3. Threads

| Thread | Função |
|---|---|
| Principal (Tk) | Interface e decisões; nunca lê o Windows diretamente (exceto a área de transferência, barata) |
| Leitor de sinais (`sinais.py`) | Registro do microfone e som por programa a cada 0,5 s; títulos das janelas a cada 2 s (inicia COM na própria thread) |
| 2 × escrita de WAV | Uma por faixa, esvaziando a fila do callback; `flush` + `fsync` a cada 3 s |
| Callbacks PortAudio | Recebem blocos de 50 ms, marcam último bloco, último som e nível |
| Pré-gravação | Callbacks que guardam os últimos N segundos em `deque` (só quando ligada e aguardando) |
| Salvamento | `finalizar_gravacao` depois de parar; espera a gravação anterior terminar antes de juntar; devolve status pela fila |
| Recuperação | `finalizar_gravacao` de uma pasta interrompida |
| Atalhos | `GerenciadorAtalhos`: `RegisterHotKey`; se recusado, gancho `WH_KEYBOARD_LL` só para aquela combinação |
| Bandeja | `pystray.run_detached` |

Comunicação entre threads: `queue.Queue` de eventos lida pelo ciclo. Nenhuma thread mexe na interface.
O CSV é protegido por uma trava (`registro._TRAVA`).

## 4. Fluxo de uma gravação

```
iniciar(origem)
  ├ _espaco_ok (bloqueia abaixo de 100 MB)
  ├ recuperacao.criar_pasta(inicio, origem)        → em_andamento\AAAAMMDD-HHMMSS_xxx\info.json
  ├ pre = PreGravador.parar() se estiver ligado    → trecho dos últimos N s (alinhado pelo fim)
  ├ Gravador.iniciar(pasta, pre)                    → GeradorSilencio + 2 CanalGravacao (_bruto_*.wav)
  └ mostra medidores; _oferecer_juntar
durante: ticket digitado → info.json; sem dados 3 s → Gravador.reabrir() → _bruto_*_2.wav
parar(automatico, motivo, por_silencio)
  ├ monitor.parou(...); Gravador.parar
  ├ ultima_info = {inicio, fim, ticket, pronto: Event, ok}
  ├ ticket no campo / automática sem voz / pergunta desligada → salvar
  └ senão → pergunta não modal (tempo limite) → salvar(ticket)
salvar(ticket) em thread
  ├ se juntar: espera a anterior (Event) e lê recuperacao.ler_recente()
  └ finalizar_gravacao → MP3 + CSV (SHA-256) + recente → eventos "salvo" e "notificar"
```

## 5. Dependências da plataforma (o que portar)

| Necessidade | Windows (implementação atual) | Alternativa ao portar |
|---|---|---|
| Captura do microfone | WASAPI via PyAudioWPatch | Qualquer API de captura |
| Captura do que toca na saída | Loopback WASAPI | macOS: ScreenCaptureKit/BlackHole; Linux: monitor do PulseAudio/PipeWire |
| Som por programa | `IAudioSessionManager2` + `IAudioMeterInformation` (pycaw) | PipeWire por nó; macOS sem equivalente simples |
| Programa usando o microfone | Registro `CapabilityAccessManager` | Opcional; o som basta |
| Títulos das janelas (reunião) | `EnumWindows` + `IsWindowVisible` + `GetWindowTextW` (ctypes) | wmctrl/xdotool; macOS: CGWindowList |
| Área de transferência | `GetClipboardSequenceNumber` + leitura do Tk | Leitura periódica comparando o texto (já implementado como alternativa) |
| Espaço em disco | `shutil.disk_usage` | Igual |
| Atalho global | `RegisterHotKey` com alternativa `WH_KEYBOARD_LL` | Biblioteca de hotkeys da plataforma |
| Barra de título escura e cantos | `DwmSetWindowAttribute` (atributos 20/19 e 33) | Opcional |
| Nitidez com escala | `SetProcessDpiAwareness(1)` | Opcional |
| Tema do sistema | Registro `AppsUseLightTheme` | Equivalente da plataforma |
| Bandeja | pystray | Equivalente da plataforma |
| Início com o sistema | `HKCU\...\Run` | LaunchAgent, autostart .desktop |
| Instância única | Mutex nomeado | Arquivo de trava |
| MP3 e tags | lameenc + mutagen | Qualquer codificador LAME e biblioteca ID3 |

## 6. Pacote executável

PyInstaller `--onefile --windowed`, com `--collect-submodules g55` e `pycaw`, `--hidden-import comtypes.stream`,
`pystray._win32`, `pyaudiowpatch` e `PIL.ImageTk`. Sem CustomTkinter. Ver `src/gerar_executavel.bat`.
