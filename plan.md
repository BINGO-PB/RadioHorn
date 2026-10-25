# Viewer

## Planejamento 

- [x] Incluir pointing Alt Az FWHM como parametros de entrada
- [x] Apresentar gráfico Alt Az polar. Pontos devem indicar horario hh:mm (espaçados)
- [x] Trocar painel Elev x tempo por mollweide RA DEC, usando geoviews
- [x] Tornar a barra de menu lateral collapsible
- [x] Tornat a barra de parâmetros de entrada collapsible


/* Projeto Hermathena — esquema cromático
   fundo: escuro
   Gerado pelo Visual Lab. Ciano, roxo e ouro não são cores primárias. */

:root {
  --fundo: #2B3147;
  --texto: #F7F1E8;
  --primaria: #2B3147;
  --secundaria: #C75A2E;
  --acento-1: #3F6CCF;
  --acento-2: #5A3FB2;

  --fonte-titulo: "Outfit", sans-serif;
  --fonte-corpo: "Inter", sans-serif;
}

body {
  background: var(--fundo);
  color: var(--texto);
  font-family: var(--fonte-corpo);
}

.cabecalho { background: var(--primaria); color: var(--texto); }
.cartao { background: var(--secundaria); border-left: 5px solid var(--acento-1); }
.botao { background: var(--acento-1); border: 0; }
h1, h2, h3, .display { font-family: var(--fonte-titulo); }

/* Projeto Hermathena — esquema cromático
   fundo: claro
   Gerado pelo Visual Lab. Ciano, roxo e ouro não são cores primárias. */

:root {
  --fundo: #F7F1E8;
  --texto: #2B3147;
  --primaria: #3F6CCF;
  --secundaria: #08268F;
  --acento-1: #F28A34;
  --acento-2: #22D3EE;

  --fonte-titulo: "Outfit", sans-serif;
  --fonte-corpo: "Inter", sans-serif;
}

body {
  background: var(--fundo);
  color: var(--texto);
  font-family: var(--fonte-corpo);
}

.cabecalho { background: var(--primaria); color: var(--texto); }
.cartao { background: var(--secundaria); border-left: 5px solid var(--acento-1); }
.botao { background: var(--acento-1); border: 0; }
h1, h2, h3, .display { font-family: var(--fonte-titulo); }

## Revisão

- [x] Novo css não funcionou, vamos reverter.
- [x] Mollweide esta bom, mas não esta mostrando o apontamento para os diversos tempos
- [x] Vamos fazer um primeiro gráfico com um OSM da localização do radiotelescópio
- [x] O gráfico Alt/Az polar não está bom. Vamos garantir que ele tenha aspect ratio 1:1 e todo o grid do horizonta Alt de 0 a 90 e Az de 0 360.
- [x] Vamos incluir o logotipo no cabeçalho
- 

**controleSDR**


- [x] Fontes: caixa de seleção detecta fontes disponíveis incluindo usrp e rtlsdr
- [x] elimina texto abaixo da caixa
- [x] elimina texto Ponto de sintonia no espectro de RF.
- [x] Eliina txto Amplificação analógica na antena.
- [x] texto Canais FFT --> Número de Canais Espectrais
- [x] eliminar Canais (bins) do espectro
- [x] Acúmulo de tempo para mitigar ruído térmico. aparece apenas como tooltip em cima do icone ? ao lado de tempo de integração
- [x] Remover JanelaFFT dos parametros
- [x] Modo de Calibração --> Modo de Observação
- [x] Remover Espectroe Cachoeira como título
- [x] Gráfico com título Waterfall, eixo temporal em segundos
- [x] Antes de espectro integrado inserir uma barra com sliders de intervalo com f_min e f_max, o espectro integrado é mostrado em tempo real integrando a banda de frequencia selecionada em todo o tempo da observação definido pelo segundo slider referente ao tempo.


- [x] Definição do modo sky é repassada para geração do sdhdf.
- [x] Em controle SDR deve ter opção carregar observação que lê os parametros, preenche, trava todos menos modo de observação, de forma a poder gerar um sdhdf com dados sky e calibration

- [x] Carregar configuração permite selecionar um toml com a sequencia completa de observação passada para rfstream
