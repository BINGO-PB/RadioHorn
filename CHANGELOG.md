# Changelog

Todas as mudanças relevantes do Minihorn são registradas aqui.

O formato segue [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/)
e o projeto adota [Versionamento Semântico](https://semver.org/lang/pt-BR/).

## [Não publicado]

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
