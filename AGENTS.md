# AGENTS.md · Gravador Estéreo 7.0.0

Instruções para um agente de IA que vai reproduzir, manter ou portar este projeto.
Leia este arquivo inteiro antes de mexer no código.

## 1. O que é

Programa de bandeja para Windows 10/11 que grava cada ligação do softphone
(extensão do Chrome, site ou aplicativo) num único MP3 estéreo:

- canal esquerdo = microfone (analista);
- canal direito = saída de áudio (cliente), capturada por loopback WASAPI.

O analista informa o número do ticket. Cada gravação vira um arquivo
`AAAA-MM Mês\dd-mm HHhMM - Ticket N.mp3` e uma linha em `registro_gravacoes.csv`, com SHA-256.
A gravação pode começar sozinha (detecção pelo som do softphone) ou pelo botão e pelo atalho.
As gravações passam por um prazo de guarda (LGPD), com exclusão confirmada ou automática.

## 2. Regras que não podem ser quebradas

1. **Tudo local.** Nenhuma API paga, nenhum envio de áudio para a nuvem, nenhuma chamada de rede.
2. **Um arquivo por atendimento.** Pausas e esperas dentro da ligação nunca geram arquivos picados.
   O padrão é: começa sozinho, o analista para, o gravador só avisa. O retorno do cliente em até 60 s
   pode ser juntado ao arquivo anterior.
3. **Nada se perde.** O áudio bruto vai para o disco a cada 3 s, numa pasta própria com `info.json`.
   Se o programa cair, a gravação é oferecida para recuperação na próxima abertura.
4. **Nada bloqueia a thread da interface.** Leituras do Windows rodam em `sinais.py`. O salvamento
   roda em thread. Perguntas ao usuário (ticket, pausa, recuperação, LGPD) são janelas não modais.
   Exceções no ciclo são registradas e o ciclo continua.
5. **O gravador nunca detecta a si mesmo.** O próprio executável e o Python são excluídos
   dos sinais de microfone e de som.
6. **Configuração pela interface.** Toda chave do `config.ini` que o usuário precisa mudar tem
   controle nos Ajustes. Configurações antigas continuam sendo lidas.
7. **Interface leve e nativa.** Tkinter/ttk, sem CustomTkinter. Cores e formas só saem de `g55/ui.py`
   (ver `design-tokens.json`). Formas arredondadas são imagens opacas desenhadas uma vez e esticadas em
   9 partes. Nenhuma tela define cor própria.
8. **Textos em português do Brasil**, frases curtas, sem jargão técnico na interface.
9. **LGPD.** Gravação de voz é dado pessoal. Não adicione telemetria, upload ou compartilhamento.
   A exclusão por prazo é definitiva e fica anotada no CSV. O prazo padrão (90 dias) deve ser
   validado com o jurídico de quem for usar.

## 3. Mapa do código (`src/g55`)

| Módulo | Responsabilidade |
|---|---|
| `__init__.py` | `VERSAO` |
| `config.py` | Chaves, padrões, leitura (empresa + usuário), tipagem, gravação atômica, pastas de dados |
| `ui.py` | Paletas clara e escura, cores por estado, fontes, formas arredondadas (PIL), estilos ttk, janela, grupo, combo, segmentos, DWM e DPI do Windows |
| `audio.py` | Dispositivos WASAPI, captura em partes, pré-gravação, conversão 16 kHz, separação de vozes, filtro passa-alta, volume, junção, MP3 + ID3 |
| `registro.py` | CSV (colunas, conversão do formato antigo, atualização), SHA-256, correção de ticket, prazo de guarda e exclusão, leitura de ticket copiado |
| `recuperacao.py` | Pasta de cada gravação em andamento, gravações interrompidas, faixas recentes para juntar |
| `historico.py` | Janela Gravações (hoje e 7 dias, ouvir, mostrar, corrigir ticket) |
| `sessoes.py` | Som por programa (pycaw: `IAudioMeterInformation` por sessão) |
| `sinais.py` | Thread que lê microfone e som a cada 0,5 s e janelas de reunião a cada 2 s |
| `sistema.py` | Microfone em uso (registro), atalhos globais, títulos das janelas, reunião, área de transferência, espaço em disco, bipe, instância única, início com o Windows, log |
| `deteccao.py` | `MonitorLigacao` (decide iniciar e parar) e `DetectorLigacao` (ligação de teste) |
| `assistente.py` | Assistente em 5 passos; base reaproveitada pelos Ajustes |
| `configuracoes.py` | Ajustes em 9 abas, perfis, captura de atalho, aba LGPD |
| `app.py` | Janela principal, ciclo de 250 ms, gravação, pausa (manual e por reunião), indicações, recuperação, LGPD, bandeja |

## 4. Como trabalhar

- Python 3.12 ou 3.13. Dependências em `src/requirements.txt`. No Linux, para testar, `python3-tk` e Xvfb.
- Teste de lógica: `python testes/teste_logica.py src`
- Teste das melhorias da 6.0 (áudio sintético): `python testes/teste_melhorias.py src`
- Teste de interface com áudio simulado: `python testes/teste_ui.py src pasta_capturas [claro|escuro]`
- Verificação estática: `python -m pyflakes src/g55` deve sair limpo.
- Build: `src/gerar_executavel.bat` num Windows. Gera `dist/GravadorEstereo.exe`.
- Instalador: `src/gerar_instalador.bat` (Windows + WiX 4+ ou 3) gera `dist/GravadorEstereo-X.Y.Z.msi`, por usuário e sem
  administrador. `src/testar_instalador.bat` instala, confere, desinstala e confere. No Linux, `wixl` (msitools) gera um MSI
  de teste e `python src/instalador/verificar_msi.py a.msi b.msi` confere regras ICE38/ICE64 e a atualização. O
  `UpgradeCode` em `src/instalador/GravadorEstereo.wxs` nunca muda.
- CI: `.github/workflows/instalador.yml` roda os testes, gera as capturas e o MSI e testa a instalação num Windows limpo.
- Antes de entregar: rodar os quatro itens acima, comparar as capturas com `capturas/` e atualizar
  `VERSAO`, o `src/LEIA-ME.md` (seção "O que mudou") e o `config.ini.exemplo`.

## 5. Ao portar para outra pilha

A especificação funcional está em `docs/ESPECIFICACAO.md` e não depende de Python.
Os pontos que dependem do Windows estão em `docs/ARQUITETURA.md`, seção "Dependências da plataforma".
Mantenha os nomes das chaves do `config.ini`, o formato dos nomes de arquivo e as colunas do CSV,
para que configurações e registros existentes continuem valendo.

## 6. Documentos

| Arquivo | Conteúdo |
|---|---|
| `PROMPT_REPRODUCAO.md` | Prompt pronto para colar em outra plataforma de agentes |
| `docs/ESPECIFICACAO.md` | Requisitos e critérios de aceite |
| `docs/ARQUITETURA.md` | Módulos, ciclo, threads, fluxo, dependências da plataforma |
| `docs/DETECCAO.md` | Sinais e máquina de estados da detecção |
| `docs/AUDIO.md` | Captura, recuperação, separação de vozes, volume, junção, MP3, nomes |
| `docs/REGISTRO_E_LGPD.md` | CSV, SHA-256, correção de ticket, prazo de guarda e exclusão |
| `docs/CONFIGURACAO.md` | Todas as chaves do `config.ini` |
| `docs/INTERFACE.md` | Telas, componentes, estados e técnica de desenho |
| `docs/TESTES.md` | Testes automatizados e cenários de aceite |
| `docs/DECISOES.md` | Histórico, decisões, limitações e próximos passos |
| `design-tokens.json` | Cores, fontes, raios e tamanhos de janela |
| `config.ini.exemplo` | Configuração comentada |
| `capturas/` | Telas de referência da 7.0 (claro e escuro), geradas no Windows com dados fictícios |
