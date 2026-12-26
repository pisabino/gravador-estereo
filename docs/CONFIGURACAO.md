# Configuração

Arquivo do usuário: `%APPDATA%\GravadorEstereo\config.ini`, seção `[geral]`.
Padrões da empresa (opcional): `config.ini` ao lado do executável. Ordem de leitura:
padrões do código → arquivo da empresa → arquivo do usuário. Valores vazios são ignorados.
Booleanos aceitam `sim`, `s`, `1`, `true`, `yes`. Gravação atômica (`.tmp` + troca).
Modelo comentado: `../config.ini.exemplo`.

| Chave | Tipo / valores | Padrão | Tela |
|---|---|---|---|
| pasta_gravacoes | caminho | Documentos\Gravações | Arquivos |
| mp3_kbps | 16, 24, 32, 40, 48, 56, 64 | 32 | Arquivos |
| microfone | parte do nome; vazio = padrão | vazio | Áudio |
| saida | parte do nome; vazio = padrão | vazio | Áudio |
| limpar_vazamento | bool | sim | Áudio |
| normalizar_volume | bool | sim | Áudio |
| alerta_canal_mudo | bool | sim | Áudio |
| modo_softphone | detectar, chrome, edge, firefox, app, manual | detectar | Softphone |
| apps_ligacao | lista de .exe separada por vírgula | vazio | Softphone (ligação de teste) |
| segura_microfone | sim, nao, vazio (descobrir) | vazio | Diagnóstico (esquecer) |
| inicio_automatico | bool | sim | Janela principal e Disparos |
| sensibilidade | alta, normal, baixa | normal | Disparos |
| iniciar_pelo_microfone | bool | sim | Disparos |
| descartar_sem_voz | bool | sim | Disparos |
| parar_sozinho | bool | nao | Disparos (Fim = Automático) |
| aviso_fim | bool | sim | Disparos (Fim = Avisar) |
| aviso_fim_seg | inteiro ≥ 30 | 90 | Disparos |
| silencio_fim_seg | inteiro ≥ 10 | 60 | Disparos |
| espera_fim_seg | inteiro ≥ 1 | 4 | só no arquivo |
| limite_seguranca_min | inteiro ≥ 0 (0 desliga) | 10 | Disparos |
| pre_gravacao | bool | nao | Disparos (só com Início = Automático) |
| pre_gravacao_seg | inteiro 1 a 15 | 5 | só no arquivo |
| juntar_retorno | bool | sim | Disparos |
| juntar_janela_seg | inteiro ≥ 10 | 60 | só no arquivo |
| pedir_ticket_inicio | bool | nao | Ticket |
| perguntar_ticket_final | bool | sim | Ticket |
| ticket_espera_min | inteiro ≥ 0 (0 espera sempre) | 3 | Ticket |
| lembrar_ticket | bool | sim | Ticket |
| confirmar_ticket_fim | bool | sim | Ticket ("Confirmar ao parar, mesmo com o ticket já preenchido") |
| sugerir_ticket_copiado | bool | sim | Ticket |
| pausa_atalho_min | inteiro ≥ 0 (0 até retomar) | 0 | Pausa |
| sons | bool | sim | Pausa |
| notificacoes | bool | sim | Pausa |
| pausa_reuniao | bool | sim | Pausa |
| palavras_reuniao | lista separada por vírgula | vazio | Pausa ("Outras palavras") |
| retencao_modo | perguntar, automatico, desligado | perguntar | LGPD |
| retencao_dias | inteiro ≥ 1 (tela: 30, 60, 90, 180, 365) | 90 | LGPD |
| retencao_adiada_ate | data ISO | vazio | definido por "Lembrar amanhã" |
| manter_na_frente | bool | sim | Programa |
| tema | claro, escuro, sistema | claro | Programa |
| atalho | texto, ex.: ctrl+alt+g | ctrl+alt+g | Programa |
| atalho_pausa | texto | ctrl+alt+p | Programa |
| assistente_concluido | bool | nao | definido ao concluir o assistente |

Mapeamentos da tela Disparos:

| Tela | Chaves |
|---|---|
| Início Automático / Manual | inicio_automatico = sim / nao |
| Fim Automático | parar_sozinho = sim, aviso_fim = sim |
| Fim Avisar | parar_sozinho = nao, aviso_fim = sim |
| Fim Manual | parar_sozinho = nao, aviso_fim = nao |
| Ticket No fim / No início / Início e fim / Nunca | (pedir_ticket_inicio, perguntar_ticket_final) = (nao, sim) / (sim, nao) / (sim, sim) / (nao, nao) |

Compatibilidade: `modo_automatico = nao` de versões antigas vira `modo_softphone = manual`.
Um `config.ini` da 4.x ou 5.x continua valendo: as chaves novas assumem o padrão.
Valor inválido em `retencao_modo` vira `perguntar`.
Pastas de dados em `%APPDATA%\GravadorEstereo`:

| Pasta ou arquivo | Uso |
|---|---|
| `config.ini` | Configuração do usuário |
| `gravador.log` | Log (gira em 2 MB) |
| `em_andamento\` | Uma pasta por gravação ainda não salva (recuperação) |
| `recente\` | Faixas da última gravação por 10 min (juntar retorno) |

Fora do config: log em `%APPDATA%\GravadorEstereo\gravador.log` (gira em 2 MB) e início com o Windows em
`HKCU\Software\Microsoft\Windows\CurrentVersion\Run\GravadorEstereo` com `--minimizado`.
