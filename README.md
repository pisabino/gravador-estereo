# Gravador Estéreo

Aplicativo de bandeja para **Windows 10/11** que grava cada ligação de um softphone em um **único MP3 estéreo**: microfone do analista no canal esquerdo e voz do cliente no canal direito. Tudo local, sem nuvem e sem API paga.

> Projeto desenvolvido durante a Pós em Automação Inteligente: RPA, IA e Hiperautomação (PUC Minas).
> **Transparência de autoria:** o código foi escrito com assistência de IA (Claude Code), a partir de requisitos, testes e decisões definidos e revisados por mim. A especificação, os testes e o histórico de decisões estão em `docs/`.

## Telas

Ilustrações de referência (mockups reconstruídos a partir de `docs/INTERFACE.md` e `design-tokens.json`, com dados fictícios). O código-fonte HTML está em `docs/mockups/telas.html`.

| Janela principal (gravando) | Ajustes | Assistente |
|---|---|---|
| ![Janela principal](capturas/01_principal_gravando.png) | ![Ajustes](capturas/05_ajustes_disparos.png) | ![Assistente](capturas/18_assistente_3.png) |

## Problema

Em atendimentos por telefone, o contexto da conversa se perde: o ticket registra só o que o analista digitou. Gravar manualmente cada ligação é trabalhoso, gera arquivos soltos e, sem separação de vozes, a gravação fica difícil de ouvir e de processar depois (por exemplo, por transcrição ou por IA).

## Solução

- **Detecção automática** do início e do fim da ligação, pelo som do softphone e pelo uso do microfone, com pausa, aviso de fim e limite de segurança.
- **Um MP3 por atendimento**, nomeado por data e ticket (`03-12 15h30 - Ticket 12345.mp3`), organizado em pastas por mês.
- **Separação de vozes:** a captura do cliente (loopback WASAPI) e a do analista (microfone) vão para canais distintos. Um **filtro adaptativo no domínio da frequência (FDAF)** remove o vazamento da voz do cliente que o microfone capta quando o analista usa caixa de som.
- **Registro em CSV** (`registro_gravacoes.csv`, abre direto no Excel) com ticket, data, horários, duração, forma de início e observações.

## Como funciona

1. Captura de dois canais em blocos de 50 ms (`audio.py`), cada um em sua thread.
2. A cada segundo, uma **máquina de estados** (`deteccao.py`) decide iniciar, avisar ou parar, a partir do som por programa, do registro do microfone e da fala do analista.
3. Ao final: conversão para 16 kHz, descarte de ligações sem fala do analista, corte do silêncio final, cancelamento de vazamento e gravação do MP3 com tags ID3.

Mais detalhes em `docs/ARQUITETURA.md`, `docs/AUDIO.md` e `docs/DETECCAO.md`.

## Privacidade (LGPD)

Gravação de voz é dado pessoal. Por design: nenhum envio de áudio, nenhuma telemetria, tudo em disco local. A regra 8 do `AGENTS.md` proíbe adicionar upload ou compartilhamento sem decisão explícita do responsável. Prazo de guarda e limpeza automática estão previstos como próximo passo, a ser definido com a área jurídica.

## Testes

- `python testes/teste_logica.py src` cobre sensibilidade da detecção, início pelo microfone, tempo do aviso e leitura/gravação das configurações. Roda em qualquer sistema.
- `python testes/teste_ui.py src saida [claro|escuro]` abre todas as telas com áudio simulado e gera as capturas (Linux precisa de Xvfb e python3-tk).
- Cenários de aceite para Windows real em `docs/TESTES.md`.

## Decisões e limitações

O histórico de versões, as decisões (com o motivo) e as limitações conhecidas estão em `docs/DECISOES.md`. Exemplos: o registro do Windows sobre o microfone vinha vazio na máquina de referência, então a detecção passou a usar o som do programa; o fim automático gerava vários arquivos por atendimento, então o padrão virou "o analista para, o gravador avisa".

Limitações: só Windows 10/11; o Windows mede som por programa, não por aba; com caixa de som a separação reduz, mas não elimina, a voz do cliente no microfone; "sem fala" é medido por energia, não por reconhecimento de voz.

## Próximos passos

Transcrição local com Whisper, pausa automática em reuniões (Meet, Teams, Zoom), prazo de guarda e limpeza automática, hash do arquivo no CSV para integridade.

## Estrutura

```
src/g55/      módulos do aplicativo (áudio, detecção, interface, configuração)
src/          ponto de entrada, build do executável, requirements
docs/         especificação, arquitetura, detecção, áudio, configuração, interface, testes, decisões
testes/       teste de lógica e teste de interface com áudio simulado
capturas/     telas de referência (mockups com dados fictícios)
AGENTS.md     guia para agentes de IA e desenvolvedores
```

## Executar

Instalação das dependências: `pip install -r src/requirements.txt` (Python 3.12 ou 3.13, Windows). Para gerar o executável, rode `src/gerar_executavel.bat`. O uso, para quem grava, está em `src/LEIA-ME.md`.
