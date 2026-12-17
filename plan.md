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

- [x] Na aba controleSDR deve haver uma caixa de seleção para arquivo HDF, para registrar calibração e astronomy no mesmo arquivo. Atualmente as caixas fazem a mesma coisa.
- [x] O gráfico espectro ingtegrado não está exibindo dados em tempo real
- [x] Vamos desabilitar a aba tempo real (vamos avaliar depois e sua necessidade)
- [x] quando em aquisição, utilizar a cor verde esmeralda em `streaming`
- [x] Na área de gráficos incluir switches:
  - raw - calibrate, habilitado se existem dados de calibração e a medida esta sendo realizada em modo SKY
  - baseline subtract - yes/no
  - capture baseline - auto/manual
    Capture baseline a partir de seleção de retangulo em área do waterfall no modo manual
    Modo auto obtem a baseline arpls nos 5 min mais quietos
- [x] Gráfico de espectro integrado exibe baseline, min, mediana e max (seletor Média/Mediana + switch de baseline arPLS)
- [x] Capture baseline (auto 5 min mais quietos / manual por retângulo no waterfall)
- [x] raw - calibrate (habilitado com dados de calibração HOT/COLD e modo SKY)
- [x] gráficos com tooltip indicando coordenadas
- [x] gráficos permitem exportação para png

- [x] Histórico: exibir lista de observações com timestamp, duração, fonte, frequencia central, nfft, modos, selecionável, exibindo 5 observações, com carregar mais e filtros de busca

- [x] Logo BINGO (content/00_assets/images/logo_bingo_01.png) no cabeçalho, redimensionado
- [x] Ajustes de UI: logo único no cabeçalho; histórico com fundo escuro, fonte Inter e sem sobreposição
- [x] Exemplo sintético de observação (HOT/COLD/SKY) para validar calibração e baseline: `scripts/exemplo_sintetico.py`

- [x] SDHDFrecorder deve ser capaz de salvar sky a calibrações no mesmo HDF, o que impacta minihorn, sdhdf, rfstream e uirapuru_record.
- [x] Waterfall com swith raw calibrated
- [x] Espectro integrado com escala sensata e adaptativa
- [x] linhas de minimo com coloração azul mais intensa
- [x] linha de máximo coloração avermelhada ou laraja intensa com bom contraste
- [x] trace da baseline, contínua, azul e métrica com a cor atual, e métrica suavizada savitsky em tom mais escuro
- [x] legenda
- [x] medidas calibradas em dB, não em T

Preparar relatório em `content/02_main/03_Coding` para release — publicado em
`content/02_main/03_Coding/02_Release_Report_v0.3.0.md`:
- [x] code quality
- [x] resumo de features
- [x] não implementado ou limitações
- [x] vulnerabilidades
- [x] eficiencia
- [x] thread safety, uso de memoria, cpu
- [x] possíveis proximos passos/issues
- [x] roadmap para release
- [x] diagramas uml e casos de uso


# Hardware Integration tests and some extra notes

1. Coluna Parâmetros de Aquisição:
  - [x] Delimitar áreas com caixas discretas - Identificação | Observação | Registro | Fonte RF | Backend Digital | Registro
  - [x] Implementar guards de parâmetros ensíveis para cada backend para frequencia central e taxa de amostragem
  - [x] Carregamento de toml de rfstream com programa automatizado de medida deve ficar posicionado antes de fonte e nomeado como Observação avançada (toml), junto com a definição de modo de observcação e calibração que não deve ser caixa independente
  - [x] incluir linhas de frequencia para frequencias conhecidas de alguns objetos, com labels: frequencias GNSS, ADS-B e hidrogenio neutro. Neste último caso, indicar Hidrogênio Galatico mínimo  máximo tendo por base um range de +-300km/s, linhas finas maroon, com toggle abaixo do gráfico de Espectro integrado
  - [x] Salvar configuração deve ser nomeada e versionada (timestamp) e deve permitir também carregar configuração. A configuração aqui é do RadioHorn Suite, a configuração da observação (toml) é um programa automatizado de medidas para ser passado para rfstream.
  - [x] Vamos posicional o salvamento ou leitura de configurações de radiohorn em um icon tipo cogwheel posicionado na barra lateral, na área fixa inferior.
  - [x] Remover o slider de banda integrada que não tem utilidade prática
  - [x] vamos posicionar os blocos acima em linha e deslocar a área de gráficos para a linha inferior, ganhando mais espaço de visualização
  - [x] Aumentar a altura do Waterfall (dobro), posicional botão Waterfall Calibrado aacima do waterfall, incluir slider para limites da colobar
  - [x] Aumentar altura de espectro integrado (dobro)
  - [x] Não entendi bem como esta funcionando Baseline da área visível
        (esclarecido: o botão usa o retângulo *visível* do waterfall, ou seja, o
        zoom/pan; sem zoom ele pede para aproximar. Dica fixa abaixo dos botões.)
  - [x] Baseline Automatica le de settings o tempo (e exibe no botão o valor)
  - [x] Incluir botão para ligar ou desligar marcação de frequencias, botão de subtração de baselibe (eliminar o texto arpls)
  - [x] Indicar baseline subtraido no título em cor verde esmeralda
  - [x] Legenda em 1 linha, abaixo da área do gráfico
  - [x] Deve haver espectro, espectro suavizado, min, max, metrica. E métrica deve conter o texto da métrica (mediana média) 
  - [x] dobrar cache temporal para waterfall


- [x] Incluir comando CLI para parar o serviço (`radioastro-stop`, ou
      `radioastro-viewer --stop`, lendo o PID em `data/run/viewer.pid`).
- [x] Seção Observações (era Histórico)
  - [x] Renomear para Observações
  - [x] Corrigir sobreposição dos textos
  - [x] melhor formatação da lista e botões para seleção
  - [x] Exibição do waterfall:
    - [x] área de texto com metadados
    - [x] Waterfall com botão raw <-> calibrate
    - [x] Opções para decimação e acumulação
    - [x] Spectrum View toggle para seleção de área no waterfall ou todo o gráfico
    - [x] Baseline -> capture (seleção no waterfall) auto
    - [x] Visão do espectro com e sem subtração e com e sem calibração (o que
          pode ser feito sempre respondendo aos dados efetivamente plotados no
          waterfall)

- [x] Observações não está funcionando.
      (causa: o DynamicMap devolvia `hv.Overlay()` vazio no estado inicial, o
      que derrubava a aba com `SkipRendering`; agora o estado vazio desenha uma
      curva vazia e há teste de regressão)
- [x] Vamos também criar uma aba Console
  - [x] informações do sistema
  - [x] informações da aquisição
  - [x] metadados
  - [x] log
  - [x] telemetria
  - [x] logs de bingosdhdf e de rfstream
- [x] Vamos manipular os overflows de USRP permitindo que a medida prossiga.
      (erro de aquisição por overflow/timeout reconfigura e retoma o rfstream no
      mesmo arquivo, com contador de overflows/retomadas no status)
- [x] Carregar um conjunto curado de parametros para cada backend, com as opções
      de frequencia, bandwidth (seletor *Conjunto curado* no Frontend RF)
- [x] Permitir até 8096 fft (seletor vai até 8192; valores fora da lista, como
      8096, continuam aceitos quando vêm de configuração/TOML)

    - [x] Nome Conjunto curado --> preset
    - [x] Para USRP utilizar apenas as larguras de banda pares 25, 12.5..
          (escada própria do USRP: 25, 12,5, 20, 10, 5, 2,5 e 1,25 MS/s; uma
          taxa vinda de configuração continua aceita e entra na lista)
    - [x] Quando a configuração é carregada os valores não estão populando os esquemas.
          (o guard do backend refazia as opções de taxa sem o valor carregado e
          o seletor ficava sem escolha; ao carregar uma configuração da suíte a
          base `settings` também não era trocada, então destino e seções não
          editáveis continuavam os antigos)
    - [x] A informação escrita no painel de controle esta sempre atrasada.
          (os cartões eram reescritos a cada *poll* só com o estado e a mensagem
          de início/arquivo desaparecia; agora há um único ponto de escrita,
          disparado no clique do comando e no *poll*, com marca de hora da
          última atualização)
    - [x] Console não esta trazendo informações do sdhdf tem do rfstream
          (`radioastro.sdhdf`: criação/retomada, progresso a cada 60 integrações
          e fechamento, além do cartão *Gravação SDHDF* com arquivo, tamanho,
          integrações, canais, modo e compressão)
    - [x] Vamos particionar controle sdr
      - [x] renomear para Painel de Controle, centralizar todos os ajustes nesta janela
      - [x] retornamos a janela Tempo Real com o waterfall e espectro e comandos
            relacionados apenas. Botão Baseline Automática muda de nome para
            capturar baseline, e, quando clicado, obtem a baseline de, no
            máximo, 15 minutos, obtendo a mediana de 1 minuto mais baixo.
            (`baseline_do_minuto_mais_baixo`: recorte de 15 min em segmentos de
            1 min, escolhido o de menor nível mediano)
      - [x] default de métrica é mediana
      - [x] opção de clipping (waterfall e espectro), que determina bandpass no
            primeiro minuto de observação. O clipping afeta os dois gráficos e a
            determinação de baseline.
            (`processing.clip_enabled` / `processing.clip_db`: o bandpass é a
            mediana dos primeiros 60 s e os canais fora de ±limite dB viram NaN
            no waterfall, no espectro e na baseline)
      - 
    
- Observação:
      - Mostrar a lista de observações com parametros, a partir da pasta padrão (com opção para carregar de outra pasta em botão)

- tempo real: incluir botão para parar a observação nesta janela
- eliminar o botão baseline da área visível.
- baseline arpls não esta boa. Vamos usar savitsky golay. E a baseline é calculada no momento em que aperta o botão e não muda, a não ser que o botão seja apertado de novo.
- incluir parametros para todos os campos para leitura pela configuração também.