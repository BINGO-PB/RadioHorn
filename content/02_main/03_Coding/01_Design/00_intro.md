# RadioHorn

## Descrição

Este repositório tem por objetivos:

1. apresentar os princípios de radioastronomia
2. Abrigar o código para o funcionamento da minicorneta
    1. Frontend: interface acessível via web com funcionalidades para
        - planejar observação
        - controlar o hardware e software para observação
        - visualizar dados offline
        - visualizar dados em real-time
    2. Backend: rodando em máquina local com deploy de payload para raspberry, controla os sistemas de aquisição de dados:
        - controle dos dispositivos (raspberry + computador auxiliar, caso disponível)
        - controle de gnuradio flow para aquisição de dados, com salvamento, streaming e calibração.

## Frontend

1. Conexão com backend fornece posição, data e hora local e altitude e azimute. Na ausência de sensor acelerometro, aceita entrada manual de apontamento.
2. Entradas de datas inicial e final permite planejar experiencia, como em [planning](notebooks/01_Planning.ipynb)
3. Aba "Observação" solicita ao backend informações disponíveis para rodar o sistema, presença do raspberry, conectividade, sensores e lista possibilidades de arquivos gnuradio para serem usados em widget selecionável.
4. É possível determinar tempo para aquisição de dados ou deixar rodando non-stop.
5. Aba "Visualização de Dados" permite selecionar uma origem e um caminho (com IP) onde serão buscados os arquivos hdf5.
6. Caixa de seleção múltipla permite selecionar os arquivos ou utilizar filtros para a seleção (tempo inicial, final, banda de frequencia, modo "SKY" ou "CALIBRATION")
7. Painel com visualização do waterfall obtido, permitindo zoom, pan.
8. Opçoes de manipulação:
    - subtract baseline
    - subtract calibration
    - resample temporal
    - resample de frequencia
9. Modo "Real Time" faz a mesma coisa, mas automaticamente plot os arquivos hdf5 que aparecerem no modo "SKY" e exibe lista dos modos "CALIBRATION" para serem utilizados no substract. Se mais de um arquivo de calibration for selecionado, toma a média deles antes de aplicar a subtraction.
10. Na aba "Real Time", pode consumir o stream de dados do raspberry para visualizar

## Backend

1. Controla a execução de um flow gnuradio em outra thread
2. Carrega configuração dos parâmetros da observação via toml
3. Configura os parametros necessários
4. Permite testar o rtlsdr
5. Recebe os dados do stream ZMQ do raspberry
6. Salva os dados em hdf5
7. Envia os dados hdf5 pra google drive configurado
8. Responde ao frontend



### TECHSTACK

- Persistencia de dados com POsGreSQL via SQLMODEL
- Modelagem com SQLModel e Pydantic
- Formato de dados com HDF5 em modelo semelhante ao SDHDF da CSIRO
- GNURADIO controla rtlsdr e envia stream ZMQ

## Convencoes
- Use nomes em `snake_case` para modulos, funcoes e arquivos.
- Arquivos com primeira linha indicando caminho
- Documentação de modulo com docstric no nível de modulo, informando caminho do arquivo, breve descrição, copyright BINGO Collaboration, last modified
- codigo com classe e funções públicas documentadas e com anotação de tipos primitivos
- comentários inline onde justificável e, principalmente, em qualquer função privada não trivial (curto)
multidimensionais e metadatos com XARRAY + DASK
- Visualização com Holoviews + Panel

