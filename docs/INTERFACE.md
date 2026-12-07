# Interface

Visual copiado do Painel de Status da equipe de suporte. Cores e medidas: `../design-tokens.json`.
Telas de referência: `../capturas/`.

## 1. Linguagem visual

- Fundo branco; cartões com borda 1 px `#e5e7eb` e raio 12.
- Botão principal preto `#111111`, texto branco, raio 8. Secundário branco com borda.
- Botões segmentados: trilho `#f3f4f6`, item escolhido preto com texto branco.
- Etiquetas (pílulas) com fundo, texto e borda pastel: cinza, vermelho, laranja, azul, verde.
- Chave liga/desliga desenhada como imagem 42 × 24 (trilho preto e bolinha branca quando ligada).
  A chave nativa do CustomTkinter some sobre fundo branco.
- Logo: quadrado preto arredondado com headset branco. O ícone da bandeja usa o mesmo desenho na cor do estado.
- Fonte Segoe UI. Títulos em negrito; descrições em cinza `#6b7280`.
- Tema escuro com os pares de cor do arquivo de tokens.

## 2. Janela principal (400 × 624)

1. Cabeçalho: logo 40 px, "Gravador Estéreo" / "Equipe de Suporte", pílula de estado
   (Pronto cinza, ● Gravando vermelho, Salvando laranja, ⏸ Pausado azul). Separador.
2. Cartão "Detecção automática" com descrição dinâmica e chave.
3. Cartão "Chamada": pílula de origem e hora (verde automático, azul manual) durante a gravação;
   cronômetro 42 px; status; campo Ticket centralizado; botão "● Iniciar gravação" (preto) ou
   "■ Parar gravação" (vermelho).
4. Faixa de informação: texto do modo; na pausa vira faixa laranja com motivo, hora de volta e "+15 min".
5. Três botões: Pausar/Retomar (Retomar fica preto), Gravações, Ajustes.
6. Rodapé cinza claro: sinal ao vivo, "Detectar agora", atalhos e versão (ou último arquivo salvo).

## 3. Ajustes (880 × 660)

Menu lateral cinza claro (logo, "Ajustes", 8 itens, versão no pé); item ativo preto.
Conteúdo com rolagem; cada página: título, descrição e grupos em cartões, cada opção numa linha
(título, descrição, controle à direita ou embaixo). Rodapé fixo: "Assistente passo a passo",
"Cancelar", "Salvar". Opções que não se aplicam ficam desabilitadas (ex.: Silêncio para encerrar só com
Fim = Automático). Página Disparos começa com três cartões de perfil; o ativo ganha borda preta de 2 px.

## 4. Assistente (620 × 600)

Cabeçalho com logo, "Configurar o gravador", pílula "Passo N de 5" e barra de progresso preta.
Passos: Boas-vindas; Áudio (listas e barras de nível verdes); softphone (opções de rádio e ligação de teste);
Gravações (pasta, qualidade, chaves); Resumo (tabela). Rodapé: Voltar e Avançar/Concluir.

## 5. Diálogos

- Pausa (440 × 440): quatro cartões de motivo (escolhido preto), segmentado de duração,
  pílula azul "Volta sozinha às HH:MM", Cancelar e Pausar. Duplo clique no motivo pausa direto.
- Ticket no fim (360 × 220): "Ligação das HH:MM encerrada", campo, "Salvar sem ticket" e "Salvar".
- Gravação em andamento ao pausar: "Descartar" (texto vermelho) e "Continuar gravando" (preto).

## 6. Textos

Português do Brasil, frases curtas, sem termos internos. Estados e botões usam verbos no infinitivo
("Iniciar gravação", "Detectar agora").
