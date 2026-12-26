# Gravador Estéreo

Aplicativo de bandeja para **Windows 10/11** que grava cada ligação de um softphone em um **único MP3 estéreo**: microfone do analista no canal esquerdo e voz do cliente no canal direito. Tudo local, sem nuvem e sem API paga.

> Projeto desenvolvido durante a Pós em Automação Inteligente: RPA, IA e Hiperautomação (PUC Minas).
> **Transparência de autoria:** o código foi escrito com assistência de IA (Claude Code), a partir de requisitos, testes e decisões definidos e revisados por mim. A especificação, os testes e o histórico de decisões estão em `docs/`.

## Telas

Capturas do programa no Windows, geradas por `testes/teste_ui.py` com áudio simulado e dados fictícios.

| Principal (gravando, com erro de áudio) | Ajustes | Gravações |
|---|---|---|
| ![Janela principal](capturas/claro_principal_gravando_avisos.png) | ![Ajustes](capturas/claro_ajustes_disparos.png) | ![Gravações](capturas/claro_gravacoes_hoje.png) |

| Diagnóstico do áudio ao vivo | Prazo de guarda (LGPD) | Tema escuro |
|---|---|---|
| ![Diagnóstico](capturas/claro_ajustes_diagnostico_erro.png) | ![Ajustes LGPD](capturas/claro_ajustes_lgpd.png) | ![Tema escuro](capturas/escuro_principal_normal.png) |

## Instalar

1. Baixe o `GravadorEstereo-7.0.0.msi` em [Releases](https://github.com/pisabino/gravador-estereo/releases).
2. Dê dois cliques. A instalação é por usuário e não pede administrador.
3. Siga o assistente na primeira abertura: headset, softphone, pasta e uma ligação de teste.

O instalador não tem assinatura digital, então o Windows SmartScreen pode avisar "Editor desconhecido". O `SHA256SUMS.txt` da release permite conferir o arquivo. Ao desinstalar, as gravações, o registro e a configuração são mantidos.

## Problema

Em atendimentos por telefone, o contexto da conversa se perde: o ticket registra só o que o analista digitou. Gravar manualmente cada ligação é trabalhoso, gera arquivos soltos e, sem separação de vozes, a gravação fica difícil de ouvir e de processar depois (por exemplo, por transcrição ou por IA).

## Solução

- **Detecção automática** do início e do fim da ligação, pelo som do softphone e pelo uso do microfone, com pausa, aviso de fim e limite de segurança.
- **Um MP3 por atendimento**, nomeado por data e ticket (`03-12 15h30 - Ticket 12345.mp3`), organizado em pastas por mês.
- **Separação de vozes:** a captura do cliente (loopback WASAPI) e a do analista (microfone) vão para canais distintos. Um **filtro adaptativo no domínio da frequência (FDAF)** remove o vazamento da voz do cliente que o microfone capta quando o analista usa caixa de som.
- **Registro em CSV** (`registro_gravacoes.csv`, abre direto no Excel) com ticket, data, horários, duração, forma de início, observações e **SHA-256** do arquivo.

### Novidades da versão 7

- **Instalador `.msi`** por usuário, gerado e testado num Windows limpo pelo GitHub Actions (instala, abre, desinstala e confere).
- **Semáforo do áudio** na janela principal (normal, instável, erro) e botão "Resolver", que abre o diagnóstico ao vivo em Ajustes.
- **Troca de saída ou microfone durante a ligação**, com sugestão da saída em que o softphone está tocando.
- **Voz baixa:** limite de som revisto e ganho de até +20 dB, com teto para não aumentar o chiado.
- **Janela Gravações:** excluir com confirmação, e correção de ticket que funciona mesmo depois de ouvir o arquivo.
- **Confirmação do ticket ao parar**, com o número copiado como sugestão, e Ajustes disponíveis durante a gravação.

### Novidades da versão 6

- **Recuperação:** a gravação é escrita em partes, com `fsync` a cada 3 s. Se o computador cair, o programa oferece recuperar a ligação interrompida.
- **Qualidade de áudio:** pré-gravação opcional dos 5 s anteriores, filtro passa-alta, equilíbrio de volume pela fala (RMS, com limite) e aviso de canal mudo ou de headset trocado durante a ligação.
- **Ticket:** lembrete quando o campo fica vazio, sugestão do número copiado (de texto ou de link do sistema de tickets) e **correção de ticket** depois da gravação, que renomeia o arquivo, ajusta as tags ID3 e atualiza o registro.
- **Janela Gravações:** lista do dia ou dos últimos 7 dias, com ouvir, mostrar na pasta e corrigir ticket.
- **Pausa por reunião** (pelo título da janela) e **juntar retorno**, por escolha do analista, quando o cliente liga de volta em até 1 minuto.
- **Prazo de guarda (LGPD):** o programa pergunta, exclui automaticamente ou não faz nada quando as gravações passam do prazo (padrão: perguntar, 90 dias). A exclusão fica anotada no registro, que é mantido.
- **Interface reescrita em Tkinter/ttk**, leve para hardware modesto: formas desenhadas com Pillow, tema claro, escuro ou do sistema, e recursos nativos do Windows (DPI, barra de título escura).

## Como funciona

1. Captura de dois canais em blocos curtos (`audio.py`), cada um em sua thread.
2. A cada segundo, uma **máquina de estados** (`deteccao.py`, com sinais em `sinais.py`) decide iniciar, avisar ou parar, a partir do som por programa, do registro do microfone e da fala do analista.
3. Ao final: conversão para 16 kHz, descarte de ligações sem fala do analista, corte do silêncio final, cancelamento de vazamento e gravação do MP3 com tags ID3. O registro e o hash ficam em `registro.py`; a recuperação, em `recuperacao.py`.

Mais detalhes em `docs/ARQUITETURA.md`, `docs/AUDIO.md`, `docs/DETECCAO.md` e `docs/REGISTRO_E_LGPD.md`.

## Privacidade (LGPD)

Gravação de voz é dado pessoal. Por design: nenhum envio de áudio, nenhuma telemetria, tudo em disco local. A regra 8 do `AGENTS.md` proíbe adicionar upload ou compartilhamento sem decisão explícita do responsável.

O prazo de guarda é configurável. O padrão segue o art. 19 do Decreto 13.135/2026 (gravações do SAC de setores regulados, mínimo de 90 dias) e os arts. 15 e 16 da LGPD (eliminar dados pessoais quando deixam de ser necessários). O decreto se aplica a setores regulados: cada operação confirma se ele vale para o seu caso, e a aba LGPD do aplicativo traz esse lembrete.

## Testes

- `python testes/teste_logica.py src` cobre sensibilidade da detecção e leitura/gravação das configurações. Roda em qualquer sistema.
- `python testes/teste_melhorias.py src` cobre recuperação, registro, hash, correção de ticket, prazo de guarda, volume, reuniões e ticket copiado.
- `python testes/teste_ui.py src saida [claro|escuro]` abre todas as telas com áudio simulado, mede tempos e gera capturas (Linux precisa de Xvfb e Tkinter).
- `src/testar_instalador.bat` instala o MSI, confere, abre o programa, desinstala e confere de novo.
- Cenários de aceite para Windows real em `docs/TESTES.md`.

## Teste em Windows

O workflow `.github/workflows/instalador.yml` roda todos os testes num Windows limpo, com áudio simulado, e testa o instalador. A base desta versão foi usada pelo autor em Windows 11, em ligações reais. Os itens que ainda dependem de validação específica estão em `docs/DECISOES.md`, seção 3.

## Decisões e limitações

O histórico de versões, as decisões (com o motivo) e as limitações conhecidas estão em `docs/DECISOES.md`. Exemplos: o registro do Windows sobre o microfone vinha vazio na máquina de referência, então a detecção passou a usar o som do programa; o fim automático gerava vários arquivos por atendimento, então o padrão virou "o analista para, o gravador avisa"; o CustomTkinter pesava em hardware modesto, então a interface foi refeita em Tkinter/ttk.

Limitações: só Windows 10/11; a exclusão por prazo considera todo `.mp3` da pasta configurada, então use uma pasta dedicada às gravações; o Windows mede som por programa, não por aba; com caixa de som a separação reduz, mas não elimina, a voz do cliente no microfone; "sem fala" é medido por energia, não por reconhecimento de voz.

## Próximos passos

Transcrição local com Whisper, motivo e resultado do atendimento no CSV, criptografia das gravações em repouso e registro do hash fora da máquina, se a integridade precisar valer como prova.

## Novidades: complemento de IA para o contexto da ligação

O Gravador entrega o MP3 da ligação; `prompts/extrair-contexto-audio.md` é
um prompt complementar (Google Gemini ou outra IA com leitura de áudio)
que ouve esse MP3 e devolve um resumo estruturado por assunto — pontos
discutidos, referências técnicas citadas, dúvidas (respondidas ou em
aberto) e pendências de cada lado, pronto para colar no ticket.

Não está integrado ao aplicativo (sem chamadas de IA nem upload — mantém a
regra de privacidade por design da seção acima); é um passo manual
seguinte, pensado para quem usa o MP3 gerado como anexo de um ticket de
suporte. É a mesma lógica (sanitizada) usada no projeto irmão
[`resumo-atendimento-ia`](https://github.com/pisabino/resumo-atendimento-ia),
cujo prompt principal já incorpora esse mesmo tipo de contexto de ligação
quando há áudio anexado.

## Estrutura

```
src/g55/      módulos do aplicativo (áudio, detecção, registro, recuperação, interface, configuração)
src/          ponto de entrada, build do executável e do instalador, requirements
docs/         especificação, arquitetura, detecção, áudio, registro e LGPD, configuração, interface, testes, decisões
testes/       testes de lógica, de melhorias e de interface com áudio simulado
capturas/     telas de referência, com dados fictícios
prompts/      prompt complementar de IA para extrair contexto da ligação a partir do MP3
AGENTS.md     guia para agentes de IA e desenvolvedores
```

## Executar pelo código

Instalação das dependências: `pip install -r src/requirements.txt` (Python 3.12 ou 3.13, Windows). Para gerar o executável, rode `src/gerar_executavel.bat`; para o instalador, `src/gerar_instalador.bat` (precisa do WiX). O uso, para quem grava, está em `src/LEIA-ME.md`.

## Licença

MIT. Veja o arquivo `LICENSE`.
