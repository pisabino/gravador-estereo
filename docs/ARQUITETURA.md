# Arquitetura

## 1. Visão em camadas

```
 Interface (CustomTkinter)        app.py · configuracoes.py · assistente.py · tema.py
        │  ciclo 250 ms
        ▼
 Decisão                          deteccao.py (MonitorLigacao, DetectorLigacao)
        │  sinais 1×/s
        ▼
 Sinais do Windows                sistema.py (registro do microfone) · sessoes.py (som por programa)
 Captura e arquivo                audio.py (WASAPI, separação, MP3, CSV)
 Persistência                     config.py (config.ini) · log
```

## 2. Ciclo principal (`App.ciclo`, a cada 250 ms)

1. Processa a fila de eventos (atalhos, bandeja, status vindos das threads).
2. Encerra o programa se pedido e não houver gravação nem salvamento pendente.
3. Atualiza o cronômetro e a contagem da pausa; retoma se a pausa venceu.
4. Uma vez por segundo: lê os sinais, chama `MonitorLigacao.atualizar`, registra mudança de sinais no log,
   atualiza o rodapé, avisa fim provável, inicia ou para.
5. Qualquer exceção é registrada no log e o ciclo é reagendado.

## 3. Threads

| Thread | Função |
|---|---|
| Principal (Tk) | Interface e decisões |
| 2 × escrita de WAV | Uma por faixa, esvaziando a fila do callback de áudio |
| Callbacks PortAudio | Recebem blocos de 50 ms, marcam o último som |
| Salvamento | `finalizar_gravacao` depois de parar; devolve status pela fila |
| Atalhos | Uma por atalho global (`RegisterHotKey` + laço de mensagens); trocada com `WM_QUIT` |
| Bandeja | `pystray.run_detached` |

Comunicação entre threads: `queue.Queue` de eventos lida pelo ciclo. Nenhuma thread mexe na interface.

## 4. Fluxo de uma gravação

```
iniciar(origem)
  └ Gravador.iniciar → GeradorSilencio + 2 CanalGravacao (WAV brutos em pasta temporária)
parar(automatico, motivo, por_silencio)
  ├ monitor.parou(...)
  ├ Gravador.parar
  ├ ticket no campo? → salvar
  ├ automática sem voz / saindo / pergunta desligada → salvar
  └ senão → pergunta não modal (tempo limite) → salvar(ticket)
salvar(ticket) em thread
  └ finalizar_gravacao → MP3 + CSV → evento "salvo"
```

## 5. Dependências da plataforma (o que portar)

| Necessidade | Windows (implementação atual) | Alternativa ao portar |
|---|---|---|
| Captura do microfone | WASAPI via PyAudioWPatch | Qualquer API de captura |
| Captura do que toca na saída | Loopback WASAPI | macOS: ScreenCaptureKit/BlackHole; Linux: monitor do PulseAudio/PipeWire |
| Som por programa | `IAudioSessionManager2` + `IAudioMeterInformation` (pycaw) | PipeWire por nó; macOS sem equivalente simples |
| Programa usando o microfone | Registro `CapabilityAccessManager` | Opcional; o som basta |
| Atalho global | `RegisterHotKey` | Biblioteca de hotkeys da plataforma |
| Bandeja | pystray | Equivalente da plataforma |
| Início com o sistema | `HKCU\...\Run` | LaunchAgent, autostart .desktop |
| Instância única | Mutex nomeado | Arquivo de trava |
| MP3 | lameenc | Qualquer codificador LAME |

## 6. Pacote executável

PyInstaller `--onefile --windowed`, coletando `customtkinter` (dados), `g55` e `pycaw` (submódulos),
`comtypes.stream`, `pystray._win32` e `pyaudiowpatch`. Ver `src/gerar_executavel.bat`.
