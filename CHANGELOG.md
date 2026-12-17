# Changelog

Todas as mudanças relevantes do Minihorn são registradas aqui.

O formato segue [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/)
e o projeto adota [Versionamento Semântico](https://semver.org/lang/pt-BR/).

## [Não publicado]

### Adicionado

- Aba **Console**: informações do sistema, estado da aquisição, metadados em
  vigor, telemetria (amostras por segundo) e log unificado do console, do
  `rfstream` e do `bingo_sdhdf` (captura em memória, filtros de nível/origem).
- Conjuntos curados de parâmetros por backend (*Conjunto curado* no Frontend
  RF): frequência central e largura de banda validadas contra os limites da
  fonte escolhida.
- `radioastro-stop` (e `radioastro-viewer --stop`): encerra o console em
  execução lendo o PID gravado em `data/run/viewer.pid`, com espera pelo
  encerramento limpo e escalonamento para `SIGKILL`.
- Aba **Observações** (antes "Histórico") com análise offline completa do
  arquivo aberto: waterfall raw ↔ calibrado, decimação no tempo e acúmulo de
  canais, janela do espectro (área visível ou observação inteira), baseline
  automática/por seleção e espectro com ou sem subtração e calibração.
- `radioastro.application.spectra`: suavização Savitzky-Golay e limites
  robustos de escala compartilhados pelo painel ao vivo e pela análise offline.
- Aba **Tempo Real** separada do **Painel de Controle**: o waterfall, o espectro
  integrado e os comandos ligados a eles (calibração, clipping, baseline e
  marcas de frequência) ficaram só na aba de gráficos; os ajustes, a verificação
  de conexão e o start/stop ficaram no painel.
- Clipping do bandpass (`processing.clip_enabled` / `processing.clip_db`): a
  máscara de canais válidos vem da mediana dos primeiros 60 s da observação e
  vale para o waterfall, para o espectro integrado e para a baseline.
- Cartão **Gravação SDHDF** no Console (arquivo, pasta, tamanho, integrações,
  canais, centro, taxa, modo e compressão) e log `radioastro.sdhdf` com
  criação/retomada, progresso a cada 60 integrações e fechamento.
- `baseline_do_minuto_mais_baixo`: baseline pelo minuto de menor nível dentro do
  recorte de 15 min (usada pelo botão *Capturar baseline*).

### Alterado

- A aba **Controle SDR** passou a se chamar **Painel de Controle**; a parte viva
  do console mora na nova aba **Tempo Real**.
- O seletor *Conjunto curado* virou *Preset*, e o USRP tem escada própria de
  larguras de banda (25, 12,5, 20, 10, 5, 2,5 e 1,25 MS/s).
- Métrica padrão do espectro integrado é a **mediana** (descarta spikes de RFI).
- *Capturar baseline* (antes "Baseline automática") olha no máximo 15 min de
  observação e usa a mediana do minuto mais baixo, em vez da janela mais quieta
  inteira.
- Overflows do USRP não encerram mais a observação: a integração incompleta é
  descartada, o `rfstream` é reconfigurado e a medida continua no mesmo SDHDF,
  com contadores de overflows e retomadas no cartão de status.
- Canais espectrais vão até 8192 (antes 4096); um valor fora da lista, como
  8096, continua aceito quando vem de configuração.
- Metadados da observação em grade rótulo/valor (sem sobreposição de textos) e
  lista com larguras fixas, selo de seleção e botão "Abrir observação".
- `Calibracao.calibrar` aceita matrizes `(tempo, canais)`, permitindo calibrar
  o waterfall inteiro de uma vez.

### Corrigido

- Aba **Observações** quebrava ao abrir (estado vazio desenhava um `Overlay`
  sem elementos, recusado pelo Bokeh) — agora o estado vazio é renderizável e
  há teste de regressão.
- Carregar uma configuração deixava seletores sem escolha quando a taxa vinha
  fora da lista padrão (12,5 MS/s do USRP) e não trocava a base de `settings`
  usada pelo destino da gravação.
- Cartões de status do painel mostravam sempre o estado anterior: a mensagem de
  início e o nome do arquivo eram sobrescritos pelo *poll*.
- Um destino de observação inacessível (ex.: `/data/observations` sem permissão)
  derrubava o painel na construção; agora cai para a pasta padrão com aviso.

## [0.3.0] - 2026-10-25

Primeira release com o console integrado ao `rfstream`/`bingo_sdhdf` (SDHDF
v4.0) e com calibração HOT/COLD no mesmo arquivo da observação.

### Adicionado

- Console SDR: detecção de fontes RF (simulação, USRP e RTL-SDR), waterfall
  com eixo temporal em segundos e espectro integrado por banda/janela.
- Calibração por troca de posições (`Calibracao`, `calibracao_de_arquivos`,
  `calibracao_do_arquivo`) com HOT/COLD gravados em um ou dois HDFs.
- Baseline espectral: arPLS local, captura automática (5 min mais quietos) e
  manual (área visível do waterfall), com subtração opcional.
- Waterfall alterna entre raw e calibrado (`Waterfall calibrado`).
- Medidas calibradas exibidas em dB (T_A convertida), não em kelvin.
- Espectro integrado com escala vertical adaptativa, legenda, baseline
  contínua azul, métrica suavizada por Savitzky-Golay e linhas de mínimo
  (azul intenso) e máximo (laranja) com contraste.
- Planejamento: polar Alt/Az 1:1 com grade completa, Mollweide RA/Dec com o
  apontamento ao longo do tempo, mapa OSM do sítio e logotipo no cabeçalho.
- Histórico navegável (timestamp, duração, fonte, frequência, NFFT e modos)
  com filtros, paginação e recarga da observação.
- `scripts/exemplo_sintetico.py` e `radioastro.application.synthetic` para
  validar calibração e baseline sem hardware.
- Relatório técnico de release em
  `content/02_main/03_Coding/02_Release_Report_v0.3.0.md` (qualidade,
  segurança, desempenho, UML e roadmap).

### Alterado

- Build e ambiente migrados para `uv` (workspace com `rfstream` e
  `bingo_sdhdf` como fontes de caminho).
- Uma única caixa de importação TOML, com switch para travar os parâmetros.
- Seletor de arquivo HDF da observação: novo ou existente (`resume`) para
  gravar calibração e astronomy no mesmo arquivo.
- Aba "Tempo Real" desabilitada enquanto o fluxo ao vivo é reavaliado.

### Corrigido

- `axiswise` e kdims exclusivos em todos os gráficos, evitando que o
  HoloViews compartilhasse escalas entre plots.
- `ZeroDivisionError` no waterfall antes da primeira integração (eixos
  degenerados).
- Estado `streaming` em verde esmeralda durante a aquisição.
- `metadata/software_versions` grava a versão real do pacote (antes o valor era
  fixo em `0.2.0`).

### Testes

- Suíte offline cobrindo app, histórico, calibração sintética, append
  multi-modo, waterfall raw/calibrado e espectro calibrado em dB.
