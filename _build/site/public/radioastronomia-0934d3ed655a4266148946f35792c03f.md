---
title: Introdução à Radioastronomia
subtitle: Da emissão astrofísica ao sinal observado
subject: Fundamentos Instrumentais
---

# Introdução à Radioastronomia

## Radiação de Fontes Astronômicas

Fontes astronômicas emitem radiação eletromagnética em um amplo espectro de frequências.
No regime de rádio — tipicamente entre alguns MHz e centenas de GHz — os mecanismos de
emissão mais relevantes incluem a **emissão térmica** (radiação de corpo negro), a
**radiação bremsstrahlung** (elétrons freados em plasma ionizado) e a
**radiação sincrotron** (elétrons relativísticos em campos magnéticos).

A intensidade da radiação de um corpo negro em equilíbrio térmico à temperatura $T$ é
descrita pela **função de Planck**:

```{math}
:label: planck
B_\nu(T) = \frac{2h\nu^3}{c^2} \frac{1}{e^{h\nu/k_B T} - 1}
\qquad \left[\mathrm{W\,m^{-2}\,Hz^{-1}\,sr^{-1}}\right]
```

No regime de rádio, onde tipicamente $h\nu \ll k_B T$, a exponencial pode ser expandida
em série de Taylor, levando à **aproximação de Rayleigh–Jeans**:

```{math}
:label: rayleigh-jeans
B_\nu(T) \approx \frac{2\nu^2 k_B T}{c^2} = \frac{2k_B T}{\lambda^2}
```

Essa linearidade entre $B_\nu$ e $T$ é fundamental em radioastronomia: simplifica a
cadeia de calibração e permite expressar a intensidade diretamente como uma temperatura
equivalente.

## Densidade de Fluxo Espectral

A **densidade de fluxo espectral** $S_\nu$ quantifica a potência recebida por unidade de
área e por unidade de frequência, integrada sobre o ângulo sólido $\Omega_s$ da fonte:

```{math}
:label: fluxo-espectral
S_\nu = \int_{\Omega_s} I_\nu(\hat{n})\,\cos\theta\;d\Omega
\qquad \left[\mathrm{W\,m^{-2}\,Hz^{-1}}\right]
```

A unidade do SI é $\mathrm{W\,m^{-2}\,Hz^{-1}}$, mas em radioastronomia é consagrado o
uso do **jansky** (Jy):

```{math}
:label: jansky
1\,\mathrm{Jy} = 10^{-26}\;\mathrm{W\,m^{-2}\,Hz^{-1}}
```

Para fontes compactas — tamanho angular muito menor que o feixe do radiotelescópio — o
fluxo espectral é a grandeza observacional primária. Para fontes extensas, utiliza-se
diretamente a intensidade específica $I_\nu$.

## Temperatura de Brilho

Na aproximação de Rayleigh–Jeans, é conveniente reescrever a intensidade como uma
temperatura equivalente. A **temperatura de brilho** $T_b$ é a temperatura que um corpo
negro precisaria ter para emitir a mesma intensidade $I_\nu$ à frequência $\nu$:

```{math}
:label: temp-brilho
T_b(\nu,\hat{n}) = \frac{c^2}{2\nu^2 k_B}\,I_\nu(\hat{n})
                 = \frac{\lambda^2}{2k_B}\,I_\nu(\hat{n})
```

:::{note}
$T_b$ não representa, necessariamente, a temperatura física da fonte — é apenas uma
forma alternativa de expressar a intensidade. Para fontes não-térmicas (pulsares,
remanescentes de supernova), $T_b$ pode exceder $10^{12}$ K sem qualquer contradição
física.
:::

## Antena e Temperatura de Antena

A **área efetiva** $A_e(\hat{n})$ da antena quantifica a potência captada em cada direção.
Para uma antena com padrão de feixe normalizado $P_n(\hat{n})$ e área efetiva máxima
$A_e^{\max}$:

```{math}
:label: area-efetiva
A_e(\hat{n}) = A_e^{\max}\,P_n(\hat{n})
```

A **temperatura de antena** $T_A$ é definida de modo que a potência recebida por
polarização em $d\nu$ seja $dP = k_B\,T_A\,d\nu$. Para um campo de brilho
$I_\nu(\hat{n})$ distribuído sobre todo o céu, obtém-se:

```{math}
:label: temp-antena
T_A = \frac{A_e^{\max}}{2k_B}
      \int_{4\pi} P_n(\hat{n})\,I_\nu(\hat{n})\;d\Omega
```

O fator $\tfrac{1}{2}$ reflete o fato de que uma antena linear recebe apenas uma
polarização de uma onda não-polarizada.

## Fluxo Observado

Para uma fonte puntual de densidade de fluxo $S_\nu$, a convolução com o feixe se
simplifica e a relação fundamental entre $T_A$ e $S_\nu$ é:

```{math}
:label: fluxo-observado
S_\nu = \frac{2k_B\,T_A}{A_e^{\max}}
\qquad \Longleftrightarrow \qquad
T_A = \frac{A_e^{\max}\,S_\nu}{2k_B}
```

A **eficiência de feixe** $\eta_B$ relaciona a área efetiva à área física da antena via
$A_e^{\max} = \eta_B\,A_\mathrm{geo}$, absorvendo perdas instrumentais e aberrações do
feixe. Na prática, $T_A$ inclui ainda contribuições do ruído do receptor, da atmosfera e
da radiação de fundo cósmica — que precisam ser subtraídas para isolar a contribuição
exclusiva da fonte.

A cadeia completa — da emissão astrofísica até o sinal processado — é ilustrada no
diagrama a seguir.

---

## Cadeia Instrumental de um Radiotelescópio

```{mermaid}
flowchart TD
    A["🔭 Antena / Prato Parabólico\n(Coleta ondas de rádio do espaço)"]
    B["Feed / Iluminador\n(Foco da antena — capta o sinal)"]
    C["LNA — Amplificador de Baixo Ruído\n(Amplifica o sinal fraquíssimo)"]
    D["Down-Converter / Mixer\n(Converte a frequência de RF → IF)"]
    E["Oscilador Local (LO)\n(Referência de frequência)"]
    F["Filtro de Banda\n(Remove interferências fora da faixa)"]
    G["ADC — Conversor Analógico-Digital\n(Digitaliza o sinal)"]
    H["Backend Digital\n(Espectrômetro / Correlacionador)"]
    I["Controle de Apontamento\n(Motores + encoders)"]
    J["Sistema de Controle\n(Computador de controle da antena)"]
    K["Armazenamento & Processamento\n(Análise dos dados astronômicos)"]
    L["🌌 Fonte Astronômica\n(Estrelas, galáxias, pulsares...)"]
    L -->|"Ondas de rádio"| A
    A --> B
    B --> C
    C --> D
    E -->|"Frequência de referência"| D
    D --> F
    F --> G
    G --> H
    H --> K
    J -->|"Comandos de posição"| I
    I -->|"Move a antena"| A
    K -->|"Telemetria / status"| J
    style A fill:#1a3a5c,color:#fff,stroke:#4a90d9
    style L fill:#0d1b2a,color:#aad4f5,stroke:#4a90d9
    style H fill:#1e4d2b,color:#fff,stroke:#5cb85c
    style K fill:#1e4d2b,color:#fff,stroke:#5cb85c
    style J fill:#4d2b00,color:#fff,stroke:#f0a500
    style I fill:#4d2b00,color:#fff,stroke:#f0a500
    style E fill:#3b1f4e,color:#fff,stroke:#9b59b6
```

---

# Características da Antena Real

## Contribuições ao Sinal Observado

Na prática, o sinal entregue pelo receptor não é apenas o da fonte de interesse: a
temperatura de antena $T_A$ agrega contribuições de **todas** as direções ponderadas
pelo padrão de feixe. A **temperatura de sistema** $T_\mathrm{sys}$ reúne esses termos
e representa o ruído total referido à entrada do receptor:

```{math}
:label: tsys
T_\mathrm{sys} = T_\mathrm{fonte} + T_\mathrm{atm} + T_\mathrm{CMB}
               + T_\mathrm{spill} + T_\mathrm{rec}
```

onde cada parcela tem origem distinta:

| Termo | Origem física | Magnitude típica |
|---|---|---|
| $T_\mathrm{fonte}$ | Emissão da fonte astronômica | $\ll 1$ K a vários 100 K |
| $T_\mathrm{atm}$ | Emissão e absorção atmosférica | 5–50 K (depende de $\nu$ e elevação) |
| $T_\mathrm{CMB}$ | Radiação cósmica de fundo | 2,725 K (isotrópico) |
| $T_\mathrm{spill}$ | Lóbulos laterais apontando para o solo | 5–20 K |
| $T_\mathrm{rec}$ | Ruído interno do receptor (LNA + cadeia) | 5–100 K |

A sensibilidade mínima detectável de fluxo (equação radiométrica) escala como:

```{math}
:label: radiometrica
\Delta S_\mathrm{min} = \frac{2k_B\,T_\mathrm{sys}}{A_e\,\sqrt{\Delta\nu\,\tau}}
```

onde $\Delta\nu$ é a largura de banda e $\tau$ o tempo de integração. Reduzir
$T_\mathrm{sys}$ ou aumentar $A_e\,\sqrt{\Delta\nu\,\tau}$ são as duas alavancas
para atingir maior sensibilidade.

## Padrão de Feixe

O **padrão de feixe** (ou diagrama de radiação) $P_n(\theta,\phi)$ descreve a
sensibilidade direcional da antena, normalizado ao máximo. Sua estrutura angular
compreende três regiões distintas:

- O **lóbulo principal** (*main beam*), centrado na direção de apontamento, onde
  a sensibilidade é máxima e onde tipicamente se deseja observar a fonte.
- Os **lóbulos laterais** (*sidelobes*), que se repetem em ângulos maiores e
  introduzem contaminação por emissão fora da direção nominal.
- O **lóbulo traseiro** (*back lobe*), na direção oposta à abertura, responsável
  pelo *spillover* do solo.

O **ângulo sólido de antena** integra o padrão sobre toda a esfera:

```{math}
:label: omega-antena
\Omega_A = \int_{4\pi} P_n(\theta,\phi)\;d\Omega
```

e o **ângulo sólido do lóbulo principal** é a integral restrita ao cone central:

```{math}
:label: omega-mb
\Omega_{MB} = \int_{\mathrm{lóbulo\,principal}} P_n(\theta,\phi)\;d\Omega
```

A **eficiência de feixe** (ou *beam efficiency*) quantifica a fração de potência
coletada dentro do lóbulo principal:

```{math}
:label: beam-eff
\eta_B = \frac{\Omega_{MB}}{\Omega_A}
```

Para uma antena parabólica ideal com iluminação uniforme, $\eta_B \approx 0{,}75$;
antenas reais com iluminação cônica (*taper*) atingem $\eta_B \approx 0{,}85$–$0{,}90$.

A **largura a meia potência** (*half-power beamwidth*, HPBW) do lóbulo principal
é a medida angular mais comum de resolução:

```{math}
:label: hpbw
\theta_\mathrm{HPBW} \approx 1{,}02\,\frac{\lambda}{D}
\qquad \text{(radianos, antena circular com iluminação uniforme)}
```

onde $D$ é o diâmetro da abertura. O coeficiente numérico varia com o perfil de
iluminação (tipicamente entre 1,0 e 1,2).

:::{note}
A relação de reciprocidade de Friis garante que $A_e^{\max}\,\Omega_A = \lambda^2$
para qualquer antena passiva. Combinada com {eq}`beam-eff`, isso fornece
$A_e^{\max} = \eta_B\,\lambda^2 / \Omega_{MB}$.
:::

## Polarização da Antena

Uma antena real é sensível a **uma componente linear** do campo elétrico incidente.
Para recuperar toda a informação polarimétrica da fonte, os receptores modernos
utilizam **alimentadores de dupla polarização** (*dual-feed*), que capturam
simultaneamente duas componentes ortogonais do campo:

$$
e_X(t) = E_X\,e^{i(\omega t + \phi_X)}, \qquad
e_Y(t) = E_Y\,e^{i(\omega t + \phi_Y)}
$$

As duas saídas complexas do alimentador, $e_X$ e $e_Y$, contêm toda a informação
de polarização da onda incidente. Os **parâmetros de Stokes** fornecem a descrição
completa do estado de polarização em termos de produtos de correlação dos campos:

```{math}
:label: stokes-def
\begin{aligned}
I &= \langle e_X e_X^* \rangle + \langle e_Y e_Y^* \rangle \\
Q &= \langle e_X e_X^* \rangle - \langle e_Y e_Y^* \rangle \\
U &= 2\,\mathrm{Re}\langle e_X e_Y^* \rangle \\
V &= 2\,\mathrm{Im}\langle e_X e_Y^* \rangle
\end{aligned}
```

onde $\langle\,\cdot\,\rangle$ denota média temporal. O parâmetro $I$ é a intensidade
total; $Q$ e $U$ descrevem polarização linear em dois referenciais rotacionados de
45° entre si; $V$ descreve polarização circular.

O **grau de polarização linear** e o **ângulo de posição** da polarização são:

```{math}
:label: pol-linear
p_L = \frac{\sqrt{Q^2 + U^2}}{I}, \qquad
\chi = \frac{1}{2}\arctan\!\left(\frac{U}{Q}\right)
```

e o **grau de polarização circular**:

```{math}
:label: pol-circ
p_C = \frac{V}{I}
```

A identidade $I^2 \geq Q^2 + U^2 + V^2$ vale sempre, com igualdade apenas para
radiação totalmente polarizada.

## Observação de Fontes Polarizadas

O **backend correlacionador** de dupla polarização calcula os quatro produtos de
correlação — as **visibilidades de polarização** — que mapeiam diretamente nos
parâmetros de Stokes:

```{math}
:label: corr-stokes
\begin{pmatrix} \langle XX^* \rangle \\ \langle YY^* \rangle \\
\langle XY^* \rangle \\ \langle YX^* \rangle \end{pmatrix}
=
\frac{A_e}{2}
\begin{pmatrix} I + Q \\ I - Q \\ U + iV \\ U - iV \end{pmatrix}
```

Na prática, o sistema introduz distorções que acoplam as polarizações entre si —
os chamados **termos de vazamento** (*leakage terms*) $D_X$ e $D_Y$. A matriz de
resposta do receptor (equação de medida de Jones) relaciona os campos medidos
$\mathbf{m}$ aos campos verdadeiros $\mathbf{e}$ por:

```{math}
:label: jones
\begin{pmatrix} m_X \\ m_Y \end{pmatrix}
= \mathbf{J}
\begin{pmatrix} e_X \\ e_Y \end{pmatrix},
\qquad
\mathbf{J} =
\begin{pmatrix} g_X & g_X D_X \\ g_Y D_Y & g_Y \end{pmatrix}
```

onde $g_X, g_Y$ são os ganhos complexos de cada cadeia. A calibração polarimétrica
consiste em estimar $\mathbf{J}$ a partir de fontes de referência conhecidas e
invertir sua ação sobre os dados observados, recuperando os parâmetros de Stokes
verdadeiros da fonte.

:::{important}
Para fontes de rádio difusas com polarização linear (e.g., radiação sincrotron
da Galáxia), a rotação do plano de polarização ao longo da linha de visada pelo
meio interestelar ionizado — a **rotação de Faraday** — modifica $\chi$ como
função da frequência:

```{math}
:label: faraday
\Delta\chi(\nu) = \mathrm{RM} \cdot \lambda^2,
\qquad
\mathrm{RM} = 0{,}812 \int_0^L n_e\,B_\parallel\;dl
\quad \left[\mathrm{rad\,m^{-2}}\right]
```

onde $n_e$ é a densidade eletrônica, $B_\parallel$ a componente do campo magnético
ao longo da linha de visada e $L$ a distância à fonte. A medida da **medida de
rotação** (RM) é uma ferramenta poderosa para sondar o campo magnético interestelar.
:::

---

# O Backend Digital: Espectrômetro

O backend digital recebe a corrente de amostras proveniente do ADC e tem como objetivo
estimar a **densidade espectral de potência** (DEP) do sinal em banda. Em radioastronomia
essa estimativa é o espectro de frequências que revela linhas espectrais, perfis de
emissão contínua e estrutura de velocidade radial via efeito Doppler. Para compreender
as limitações e as escolhas de projeto do espectrômetro, é necessário revisitar a cadeia
de processamento desde a amostragem até a acumulação final.

## Amostragem e Aliasing

A digitalização do sinal analógico pelo ADC obedece ao **teorema de Nyquist–Shannon**:
para reconstruir sem ambiguidade um sinal de banda limitada a $B$ Hz, a taxa de
amostragem $f_s$ deve satisfazer

```{math}
:label: nyquist
f_s \geq 2B
```

O intervalo $[0, f_s/2]$ é chamado de **banda de Nyquist**. Qualquer componente de
frequência $f > f_s/2$ presente na entrada não é atribuída à sua frequência verdadeira
— ela é **dobrada** (*folded*) de volta para a banda de Nyquist, aparecendo como um
sinal espúrio na frequência

```{math}
:label: alias
f_\mathrm{alias} = \left| f - n f_s \right|, \qquad n \in \mathbb{Z}
```

escolhendo $n$ tal que $f_\mathrm{alias} \in [0, f_s/2]$. Esse fenômeno é chamado de
**aliasing** (ou dobramento espectral). Na prática, um **filtro antialiasing** analógico
de corte abrupto em $f_s/2$ é inserido antes do ADC para atenuar as componentes fora da
banda de Nyquist e prevenir a contaminação do espectro. A qualidade desse filtro — sua
inclinação de rejeição e ondulação na faixa de passagem — é um parâmetro crítico de projeto.

:::{note}
Em receptores de rádio de banda larga é comum amostrar deliberadamente em
*subsampling* ($f_s < 2f_\mathrm{RF}$), aproveitando o aliasing para realizar a
mistura digital de uma banda de IF para a banda base. Nesse caso, o aliasing é
intencional e controlado.
:::

## Transformada de Fourier Discreta e Leakage Espectral

A estimativa do espectro a partir de um bloco finito de $N$ amostras é feita pela
**Transformada de Fourier Discreta** (DFT), implementada eficientemente pelo algoritmo
FFT. Dado o vetor de amostras $x[n]$, $n = 0, \ldots, N-1$, a DFT fornece

```{math}
:label: dft
X[k] = \sum_{n=0}^{N-1} x[n]\,e^{-i 2\pi kn/N},
\qquad k = 0, \ldots, N-1
```

mapeando para $N$ canais de frequência igualmente espaçados de $\Delta\nu = f_s / N$.
A estimativa de potência em cada canal é $|X[k]|^2$.

O problema fundamental é que a DFT trata implicitamente o bloco de $N$ amostras como
um **sinal periódico**. Se o sinal não for periodicamente compatível com a janela —
caso geral para sinais de banda contínua — a descontinuidade artificial nas bordas do
bloco distribui energia de cada componente espectral para canais vizinhos. Esse
fenômeno é chamado de **vazamento espectral** (*spectral leakage*).

Formalmente, o espectro estimado $\hat{S}[k]$ é a **convolução circular** do espectro
verdadeiro $S[k]$ com a resposta espectral da janela retangular implícita:

```{math}
:label: leakage
\hat{S}[k] = S[k] \circledast W[k],
\qquad
W[k] = \frac{\sin(\pi k)}{\sin(\pi k / N)}\,e^{-i\pi k(N-1)/N}
```

cuja magnitude é o **kernel de Dirichlet** — uma função que decai lentamente,
com lóbulos laterais apenas $\sim 13$ dB abaixo do lóbulo principal. O resultado
prático é que uma linha espectral estreita "vaza" potência para os canais vizinhos,
dificultando a detecção de linhas fracas próximas a linhas fortes.

## Janelamento (*Windowing*)

A solução para o leakage é multiplicar o bloco de amostras por uma **função de janela**
$w[n]$ antes de aplicar a DFT:

```{math}
:label: windowing
X_w[k] = \sum_{n=0}^{N-1} x[n]\,w[n]\,e^{-i 2\pi kn/N}
```

A janela modula suavemente o sinal a zero nas extremidades do bloco, eliminando a
descontinuidade. O compromisso fundamental é entre a **largura do lóbulo principal**
(resolução espectral) e o **nível dos lóbulos laterais** (supressão do leakage):
janelas mais agressivas reduzem os lóbulos laterais à custa de alargar o lóbulo principal.

| Janela | Lóbulos laterais | Alargamento do lóbulo principal | Uso típico |
|---|---|---|---|
| Retangular | $-13$ dB | $1{,}0\times$ | Resolução máxima, sem supressão |
| Hann | $-31$ dB | $1{,}5\times$ | Uso geral em espectroscopia |
| Hamming | $-41$ dB | $1{,}5\times$ | Compromisso resolução/supressão |
| Blackman | $-58$ dB | $1{,}7\times$ | Alta supressão, baixa resolução |
| Kaiser–Bessel | ajustável | ajustável | Projeto ótimo parametrizado por $\beta$ |

A resolução espectral efetiva após janelamento é aproximadamente

```{math}
:label: resolucao
\Delta\nu_\mathrm{eff} \approx \alpha_w \frac{f_s}{N}
```

onde $\alpha_w \geq 1$ é o **fator de alargamento** (*broadening factor*) da janela
escolhida.

:::{important}
Em radioastronomia, a janela de Hann é o padrão mais comum: oferece boa supressão
de leakage ($-31$ dB) com alargamento moderado ($\times 1{,}5$) e tem implementação
simples — equivale a somar espectros de três FFTs deslocadas de $\pm 1$ canal.
:::

## Integração Espectral

A DEP estimada a partir de um único bloco de $N$ amostras é um estimador **ruidoso**:
sua variância é comparável à própria média. Para reduzir o ruído estatístico, acumulam-se
$M$ estimativas independentes sucessivas — cada uma calculada a partir de um bloco distinto
de $N$ amostras — e calcula-se a média:

```{math}
:label: integracao
\hat{S}_\mathrm{acc}[k] = \frac{1}{M} \sum_{m=1}^{M} |X_m[k]|^2
```

Pelo teorema central do limite, o ruído relativo (desvio padrão normalizado pela média)
cai como $1/\sqrt{M}$. Como cada bloco corresponde ao intervalo de tempo $\tau_0 = N/f_s$,
o tempo total de integração é $\tau = M \cdot \tau_0$, e a equação radiométrica para
um espectrômetro de canal $\Delta\nu_\mathrm{eff}$ torna-se:

```{math}
:label: radiometrica-spec
\frac{\sigma_S}{\bar{S}} = \frac{1}{\sqrt{\Delta\nu_\mathrm{eff}\,\tau}}
```

Essa relação estabelece o compromisso de projeto: para uma sensibilidade alvo em tempo
fixo $\tau$, é necessário ter canais suficientemente largos; para resolução espectral
fina, é necessário integrar por mais tempo.

:::{note}
Blocos sobrepostos (*overlapping*) podem ser usados para aumentar a eficiência
de integração sem reduzir a resolução temporal — técnica comum em monitoramento
de RFI —, mas os blocos sobrepostos não são estatisticamente independentes,
de modo que o ganho em $\sigma$ é menor do que $1/\sqrt{M}$.
:::

## Banco de Filtros Polifásico (PFB)

A FFT com janelamento, apesar de eficaz, ainda apresenta uma limitação estrutural:
a janela $w[n]$ é aplicada a um bloco único de $N$ amostras, de modo que a resposta
de canal não pode ser arbitrariamente estreita sem aumentar $N$. O **banco de filtros
polifásico** (*polyphase filter bank*, PFB) generaliza essa arquitetura e é hoje o
padrão de facto em backends de radioastronomia.

A ideia central é fatorar um filtro protótipo de comprimento $KN$ — obtido por
janelamento de uma sinc ideal — em $N$ subfiltos de comprimento $K$, um por canal.
As amostras são desdobradas em $N$ ramos (*polyphase branches*), cada ramo filtra
com o subfiltro correspondente e o banco é completado por uma única FFT de $N$ pontos:

```{math}
:label: pfb-branch
y_p[m] = \sum_{k=0}^{K-1} h[p + kN]\,x[mN - p - kN],
\qquad p = 0, \ldots, N-1
```

```{math}
:label: pfb-fft
Y[k] = \mathrm{DFT}_N\!\left\{y_p[m]\right\}
```

O resultado é uma resposta de canal com **lóbulos laterais muito mais baixos** do que
uma FFT janelada equivalente, mantendo o mesmo número de canais $N$ e a mesma
complexidade computacional — $\mathcal{O}(KN \log N)$ operações por bloco de saída.

```{figure} #pfb-diagram
:name: fig-pfb
:align: center

Arquitetura do banco de filtros polifásico: as $N$ saídas do desdobrador alimentam
$N$ subfiltos do protótipo $h[n]$, seguidos de uma FFT de $N$ pontos.
```

A comparação entre os dois métodos resume o ganho do PFB:

| Propriedade | FFT + janela | PFB |
|---|---|---|
| Resposta de canal | Lóbulos $\sim -30$ a $-60$ dB | Lóbulos $< -80$ dB (típico) |
| Comprimento do filtro | $N$ | $KN$ ($K = 4$–$16$) |
| Complexidade | $\mathcal{O}(N \log N)$ | $\mathcal{O}(KN \log N)$ |
| Uso de memória | $N$ | $KN$ |
| Vazamento espectral (leakage) | Moderado | Muito baixo |
| Adotado em | Implementações simples | CASPER ROACH, MeerKAT, ALMA |

:::{important}
O PFB **não elimina** a necessidade de integração: cada bloco de saída do PFB ainda
é um único estimador ruidoso de $|Y[k]|^2$. A integração descrita em {eq}`integracao`
aplica-se igualmente às saídas do PFB para reduzir o ruído estatístico.
:::

A escolha entre FFT simples, FFT janelada e PFB depende dos requisitos científicos:
linhas espectrais estreitas próximas a RFI intensa exigem a alta supressão de leakage
do PFB; observações de contínuo de banda larga com resolução espectral baixa podem
se satisfazer com uma FFT janelada convencional.

---

# Calibração em ~1 GHz

A calibração tem por objetivo remover todas as distorções introduzidas pelo instrumento
e pelo meio de propagação, de modo que os dados reflitam apenas a emissão astrofísica
da fonte. Em torno de 1 GHz — a faixa L do receptor, que engloba a linha de HI em
1420,405 MHz e a emissão de pulsares, galáxias e remanescentes de supernova — o
ambiente observacional apresenta desafios específicos que tornam a calibração
simultaneamente mais crítica e mais rica em informação.

## Ambiente em 1 GHz: RFI e Ionosfera

Antes de discutir procedimentos de calibração, é fundamental caracterizar as duas
principais perturbações externas nessa faixa.

### Interferência de Radiofrequência (RFI)

Em torno de 1 GHz, o espectro é intensamente utilizado por serviços terrestres e
espaciais. As principais fontes de RFI relevantes para o radioastrônomo são:

| Faixa (MHz) | Serviço | Impacto |
|---|---|---|
| 890–960 | GSM-900 / LTE-900 | Saturação do ADC, intermodulação |
| 1164–1300 | GNSS (GPS L2, Galileo, GLONASS) | RFI de banda larga pulsada |
| 1525–1559 | Satélites Inmarsat / Iridium | Emissão contínua, difícil de mascarar |
| 1559–1610 | GNSS L1 (GPS, Galileo E1) | Ubíquo, afeta linha de HI próxima |
| 1610–1626 | Satélites móveis (MSS) | Próximo ao OH (1612–1720 MHz) |

A janela de proteção da **linha de HI em 1420,405 MHz** é alocada pela ITU como
faixa de uso passivo no intervalo 1400–1427 MHz, mas o isolamento real depende da
atenuação dos lóbulos laterais da antena e do ambiente local do sítio de observação.
A detecção e o mascaramento (*flagging*) de amostras contaminadas por RFI antecedem
obrigatoriamente qualquer etapa de calibração.

### Efeitos Ionosféricos

A ionosfera afeta de forma significativa a propagação de ondas em 1 GHz. Os efeitos
relevantes são:

**Atraso de grupo e dispersão.** O índice de refração ionosférico é

```{math}
:label: iono-n
n(\nu) \approx 1 - \frac{\nu_p^2}{2\nu^2},
\qquad \nu_p = \sqrt{\frac{n_e e^2}{\pi m_e}} \approx 9\sqrt{n_e}\;\mathrm{MHz}
```

produzindo um atraso de grupo proporcional ao **conteúdo total de elétrons** (TEC):

```{math}
:label: iono-delay
\Delta t = \frac{e^2}{8\pi^2 m_e \epsilon_0}\frac{\mathrm{TEC}}{\nu^2}
         \approx \frac{40{,}3\;\mathrm{TEC}}{\nu^2}
\quad \left[\text{s},\; \nu\;\text{em Hz},\; \mathrm{TEC}\;\text{em TECU}\right]
```

onde 1 TECU $= 10^{16}$ e⁻/m². Para TEC típico de dia ($\sim 10$ TECU) em 1,4 GHz,
o atraso é da ordem de 200 ns — relevante para interferometria de linha de base longa.

**Rotação de Faraday ionosférica.** O TEC em presença do campo magnético terrestre
$B_\oplus$ causa rotação do plano de polarização. A medida de rotação ionosférica é

```{math}
:label: iono-rm
\mathrm{RM}_\mathrm{iono} \approx 2{,}6 \times 10^{-13}
\int_0^\infty n_e\,B_\parallel\;dl
\quad \left[\mathrm{rad\,m^{-2}}\right]
```

Em 1,4 GHz ($\lambda \approx 21$ cm), $|\mathrm{RM}_\mathrm{iono}| \sim 1$–10 rad m⁻²
corresponde a rotações de polarização de vários graus — não desprezíveis para polarimetria
de precisão. A correção requer modelos de TEC de satélites GNSS (e.g. IONEX) ou
calibradores de polarização observados simultaneamente.

**Cintilação.** Irregularidades de plasma causam flutuações de amplitude e fase do
sinal — especialmente prejudiciais em latitudes equatoriais e aurorais — com escalas
de tempo de segundos a minutos, menores que os ciclos de calibração típicos.

## Cadeia de Calibração

A calibração de um espectrômetro em 1 GHz segue uma hierarquia de três níveis,
do mais local (receptor) ao mais global (escala absoluta de fluxo):

```{math}
:label: cal-chain
\underbrace{T_\mathrm{cal}}_{\text{1. Diodo}} \longrightarrow
\underbrace{G(\nu)}_{\text{2. Bandpass}} \longrightarrow
\underbrace{S_\nu^\mathrm{abs}}_{\text{3. Fluxo absoluto}}
```

### 1. Calibração pelo Diodo de Ruído

A primeira etapa elimina variações de ganho do receptor no domínio do tempo.
Injetando periodicamente um sinal de ruído de temperatura conhecida $T_\mathrm{cal}$
diretamente na entrada do LNA (via acoplador direcional), mede-se a resposta diferencial
do sistema:

```{math}
:label: diodo
G_\mathrm{sys}(\nu, t) = \frac{P_\mathrm{on}(\nu,t) - P_\mathrm{off}(\nu,t)}{T_\mathrm{cal}(\nu)}
```

onde $P_\mathrm{on}$ e $P_\mathrm{off}$ são as potências com e sem injeção do diodo.
O fator $G_\mathrm{sys}$ absorve ganho, temperatura de ruído do receptor e
variações de temperatura física do LNA. A injeção é tipicamente ciclos de 1–10 Hz
(*switched calibration*), rápida o suficiente para rastrear flutuações térmicas.

O sinal da fonte em unidades de $T_A$ é então:

```{math}
:label: ta-cal
T_A(\nu, t) = T_\mathrm{cal}(\nu)\,
\frac{P_\mathrm{fonte}(\nu, t) - P_\mathrm{off}(\nu, t)}
     {P_\mathrm{on}(\nu, t) - P_\mathrm{off}(\nu, t)}
```

:::{note}
O valor de $T_\mathrm{cal}(\nu)$ é determinado em laboratório com câmara anecoica,
usando cargas de ruído a temperaturas físicas conhecidas (tipicamente 77 K e 300 K),
e rastreado à escala de temperatura de ruído do NIST. Em 1,4 GHz, valores típicos são
$T_\mathrm{cal} \sim 5$–20 K, com incerteza de 1–3%.
:::

### 2. Calibração de Bandpass

O ganho do receptor varia com a frequência — pela resposta do filtro de banda, ganho
do LNA, misturador e cabos — produzindo um perfil espectral não plano mesmo para uma
fonte de espectro suave. A **calibração de bandpass** estima e remove essa modulação.

Observa-se uma fonte **espectralmente lisa** — idealmente um quasar de índice espectral
bem conhecido ou uma carga de ruído de temperatura plana — e obtém-se o perfil de
ganho relativo:

```{math}
:label: bandpass
G(\nu) = \frac{P_\mathrm{cal\_source}(\nu)}{\bar{S}_\mathrm{cal\_source}}
```

onde $\bar{S}_\mathrm{cal\_source}$ é o fluxo médio esperado da fonte de referência.
O espectro corrigido é então:

```{math}
:label: bandpass-corr
S_\nu^\mathrm{corr} = \frac{S_\nu^\mathrm{obs}}{G(\nu)}
```

Em 1 GHz, o bandpass apresenta tipicamente variações de 10–30% em escala de MHz,
com estrutura mais fina causada por reflexões em conectores e cabos (*standing waves*).
Observações de bandpass são repetidas a cada 30–60 minutos para rastrear deriva
térmica do receptor.

:::{important}
**Standing waves** em 1 GHz são uma contaminação recorrente: reflexões entre o feed
e a superfície do prato parabólico criam um padrão de interferência periódico no
espectro com período

```{math}
:label: standing-wave
\Delta\nu_\mathrm{sw} = \frac{c}{2d}
```

onde $d$ é a distância focal. Para um telescópio de foco primário com $d = 10$ m,
$\Delta\nu_\mathrm{sw} \approx 15$ MHz — bem dentro da banda do espectrômetro.
A remoção exige ajuste e subtração de uma sinusoide no domínio espectral ou
observação em múltiplas posições de feed para diversidade de fase.
:::

### 3. Calibração de Fluxo Absoluto

Para converter $T_A$ (ou unidades arbitrárias) em janskys, é necessário observar
uma **fonte de fluxo padrão** cujo fluxo $S_\nu$ seja determinado na escala absoluta.
Em 1 GHz, os calibradores primários mais utilizados são:

| Fonte | $S_{1.4\,\mathrm{GHz}}$ (Jy) | Índice espectral $\alpha$ | Notas |
|---|---|---|---|
| Cassiopeia A (Cas A) | $\sim 1980$ | $-0{,}77$ | Decai $\sim 0{,}5\%$/ano |
| Cygnus A (3C 405) | $\sim 1580$ | $-1{,}01$ | Estável, fonte estendida |
| 3C 286 | $\sim 14{,}6$ | $-0{,}49$ | Compacto, polarizado ($\sim 11\%$) |
| 3C 48 | $\sim 15{,}8$ | $-0{,}70$ | Compacto, variável em rádio |
| 3C 147 | $\sim 21{,}4$ | $-0{,}59$ | Compacto, pouco polarizado |

O fluxo de referência segue a escala de **Perley & Butler (2017)**, que parametriza
o espectro dos calibradores primários como polinômio em $\log\nu$:

```{math}
:label: perley-butler
\log_{10} S_\nu = a_0 + a_1\,\log_{10}\nu + a_2\,(\log_{10}\nu)^2
                + a_3\,(\log_{10}\nu)^3
```

A partir da observação do calibrador, determina-se o fator de conversão entre
$T_A$ e $S_\nu$:

```{math}
:label: jy-per-K
\eta = \frac{S_\nu^\mathrm{Perley}}{T_A^\mathrm{obs}} = \frac{2k_B}{A_e}
\quad \left[\mathrm{Jy\,K^{-1}}\right]
```

Valores típicos de $\eta$ para antenas de 25–100 m de diâmetro em 1,4 GHz ficam
na faixa de 0,5–10 Jy K⁻¹.

## Calibração de Polarização em 1 GHz

Em 1 GHz, a rotação de Faraday (tanto ionosférica quanto interestelar) é substancial —
$\lambda^2 \approx 0{,}046$ m² em 1,4 GHz —, tornando a calibração polarimétrica
mais exigente do que em bandas milimétricas.

A equação de medida completa em notação de Jones ({eq}`jones`) expande-se incluindo
a rotação de Faraday:

```{math}
:label: jones-faraday
\mathbf{m} = \mathbf{J}\,\mathbf{R}(\chi_F)\,\mathbf{e},
\qquad
\mathbf{R}(\chi_F) =
\begin{pmatrix} \cos\chi_F & -\sin\chi_F \\ \sin\chi_F & \cos\chi_F \end{pmatrix}
```

onde $\chi_F = \mathrm{RM}\cdot\lambda^2$ é o ângulo de rotação de Faraday.
A calibração polarimétrica em 1 GHz geralmente segue os passos:

1. **Calibração de leakage instrumental** ($D$-terms): observar um calibrador não
   polarizado (e.g. 3C 147, grau de polarização $< 0{,}05\%$) para estimar os
   termos $D_X$ e $D_Y$.
2. **Calibração do ângulo de posição absoluto**: observar um calibrador com
   ângulo de polarização bem determinado (e.g. 3C 286, $\chi = 33°$ em 1,4 GHz)
   para fixar o referencial de posição.
3. **Correção de Faraday ionosférica**: aplicar modelos de TEC (IONEX) ou ajustar
   $\mathrm{RM}_\mathrm{iono}$ diretamente nos dados de banda larga por rotação
   espectral de $Q + iU$.

:::{note}
A técnica de **síntese de rotação de Faraday** (*RM synthesis*, Brentjens & de Bruyn 2005)
explora a banda larga do espectrômetro para deconvolver múltiplas componentes de RM
sobrepostas na linha de visada, transformando $P(\lambda^2) = Q(\lambda^2) + iU(\lambda^2)$
para o espaço de profundidade de Faraday $F(\phi)$ via transformada de Fourier:

```{math}
:label: rm-synthesis
F(\phi) = \int_{-\infty}^{+\infty} P(\lambda^2)\,e^{-2i\phi\lambda^2}\,d\lambda^2
```

Em 1,4 GHz com $\Delta\nu = 300$ MHz, a resolução em $\phi$ é
$\delta\phi \approx 2\sqrt{3}/\Delta\lambda^2 \sim 100$ rad m⁻², suficiente para
separar componentes de RM em campos magnéticos galácticos típicos.
:::

## Estratégia de Observação e Sequência de Calibração

Uma sessão observacional típica em 1 GHz com espectrômetro de dupla polarização
segue a seguinte sequência:

```{mermaid}
flowchart LR
    A["Carga fria\n(77 K / céu)"] --> B["Diodo de ruído\n(T_cal)"]
    B --> C["Calibrador de bandpass\n(fonte lisa)"]
    C --> D["Calibrador de fluxo\n(3C 286 / Cas A)"]
    D --> E["Calibrador de polarização\n(leakage + ângulo)"]
    E --> F["Fonte científica"]
    F --> G["Calibrador de ganho\n(repetição ~30 min)"]
    G --> F
    style A fill:#1a3a5c,color:#fff,stroke:#4a90d9
    style F fill:#1e4d2b,color:#fff,stroke:#5cb85c
    style D fill:#4d2b00,color:#fff,stroke:#f0a500
    style E fill:#3b1f4e,color:#fff,stroke:#9b59b6
```

A ordem é crítica: cada etapa depende da anterior para operar no regime linear
correto. Em particular, o **flagging de RFI** — não representado explicitamente
no diagrama — deve preceder todas as etapas de calibração, pois amostras
contaminadas por sinais de telecomunicação em 1 GHz podem desviar os ajustes
de bandpass e fluxo de forma sistemática e difícil de detectar a posteriori.

---

# Mapmaking: da Álgebra Linear ao Mapa do Céu

O problema de *mapmaking* consiste em reconstruir a distribuição de brilho do céu
$\mathbf{s}$ a partir do vetor de dados calibrados $\mathbf{d}$. Em um espectrômetro
de prato único varrendo o céu (*single-dish scanning*), cada amostra temporal registra
a temperatura de antena integrada pelo feixe sobre uma região do céu, acrescida de
ruído e de flutuações instrumentais de baixa frequência. O formalismo de álgebra linear
torna explícitas as hipóteses de cada método e seus compromissos computacionais.

## O Modelo de Dados

Seja $\mathbf{d} \in \mathbb{R}^{N_t}$ o vetor de $N_t$ amostras temporais calibradas
e $\mathbf{s} \in \mathbb{R}^{N_p}$ o vetor de $N_p$ pixels do mapa a reconstruir.
O modelo de dados é:

```{math}
:label: data-model
\mathbf{d} = \mathbf{A}\,\mathbf{s} + \mathbf{n}
```

onde $\mathbf{A} \in \mathbb{R}^{N_t \times N_p}$ é a **matriz de apontamento**
(*pointing matrix*) e $\mathbf{n} \in \mathbb{R}^{N_t}$ é o vetor de ruído total.
O elemento $A_{ti}$ vale 1 se a amostra $t$ aponta para o pixel $i$ (ou contém
o peso de contribuição do feixe para esse pixel no caso de covolução explícita)
e 0 caso contrário. Em geral $N_t \gg N_p$, de modo que o sistema é
sobredeterminado.

O ruído $\mathbf{n}$ é modelado como gaussiano com covariância

```{math}
:label: noise-cov
\langle \mathbf{n}\,\mathbf{n}^T \rangle = \mathbf{N}
```

Para ruído branco, $\mathbf{N} = \sigma^2 \mathbf{I}$. Na prática, o ruído de
radiotelescópios contém uma componente de **baixa frequência** (*1/f noise* ou
*drift*) — flutuações de ganho, de temperatura do receptor e de emissão atmosférica
que se correlacionam em escalas de tempo de segundos a minutos. Nesse caso
$\mathbf{N}$ é densa e de posto completo, com estrutura de Toeplitz no domínio
temporal.

## Estimador de Mínimos Quadrados Simples (Binning)

O estimador mais simples ignora correlações temporais do ruído e assume
$\mathbf{N} = \sigma^2 \mathbf{I}$. O estimador de mínimos quadrados ordinários é:

```{math}
:label: naive
\hat{\mathbf{s}}_\mathrm{naive}
= \left(\mathbf{A}^T \mathbf{A}\right)^{-1} \mathbf{A}^T \mathbf{d}
```

A matrix $\mathbf{A}^T\mathbf{A}$ é diagonal — seu elemento $i$-ésimo é o número
de amostras que atingem o pixel $i$ (*hits map*) — e $\mathbf{A}^T\mathbf{d}$ é
a soma das amostras em cada pixel. O estimador reduz-se, portanto, à
**média simples por pixel**:

```{math}
:label: binning
\hat{s}_i = \frac{\sum_{t:\,A_{ti}=1} d_t}{\sum_{t:\,A_{ti}=1} 1}
```

**Custo computacional:** $\mathcal{O}(N_t)$ — apenas uma passagem pelos dados.
**Memória:** $\mathcal{O}(N_p)$.

:::{important}
O estimador de binning é **não-viesado** para ruído branco, mas é **ineficiente**
na presença de ruído $1/f$: as flutuações de longa escala de tempo produzem
listras (*stripes*) no mapa ao longo da direção de varredura, que não são suprimidas
pela média simples. Em 1 GHz, drifts de receptor e de emissão atmosférica tornam
esse efeito particularmente severo.
:::

## Estimador de Máxima Verossimilhança (GLS)

O estimador de máxima verossimilhança para ruído gaussiano colorido é o
**estimador de mínimos quadrados generalizados** (GLS) ou *optimal map-maker*:

```{math}
:label: gls
\hat{\mathbf{s}}_\mathrm{GLS}
= \left(\mathbf{A}^T \mathbf{N}^{-1} \mathbf{A}\right)^{-1}
  \mathbf{A}^T \mathbf{N}^{-1} \mathbf{d}
```

Este estimador é **BLUE** (*Best Linear Unbiased Estimator*) pelo teorema de
Gauss–Markov: entre todos os estimadores lineares não-viesados, minimiza a
variância pixel a pixel. A matrix de covariância do mapa resultante é:

```{math}
:label: gls-cov
\mathbf{C}_{\hat{s}} = \left(\mathbf{A}^T \mathbf{N}^{-1} \mathbf{A}\right)^{-1}
```

O desafio é que a inversão direta de $\mathbf{N}$ e a formação de
$\mathbf{A}^T\mathbf{N}^{-1}\mathbf{A}$ têm custo $\mathcal{O}(N_t^2 N_p)$ —
completamente impraticável para varreduras modernas com $N_t \sim 10^8$ amostras.

### Exploração da estrutura de $\mathbf{N}$

Para ruído estacionário, $\mathbf{N}$ é Toeplitz e sua inversa pode ser aplicada
eficientemente no domínio de Fourier:

```{math}
:label: noise-inv-fourier
\left[\mathbf{N}^{-1}\mathbf{v}\right]_t
= \mathcal{F}^{-1}\!\left\{\frac{\mathcal{F}\{v\}(\omega)}{P_n(\omega)}\right\}_t
```

onde $P_n(\omega)$ é a DEP do ruído, estimada a partir dos dados ou de modelos
do receptor. Isso reduz a aplicação de $\mathbf{N}^{-1}$ a $\mathcal{O}(N_t \log N_t)$.

### Solução por Gradiente Conjugado (CG)

Com $\mathbf{N}^{-1}$ aplicável em $\mathcal{O}(N_t \log N_t)$, o sistema linear
{eq}`gls` é resolvido iterativamente pelo método do **gradiente conjugado** (CG).
Definindo o operador simétrico positivo definido

```{math}
:label: lhs-operator
\mathbf{L} \equiv \mathbf{A}^T \mathbf{N}^{-1} \mathbf{A}
```

o CG gera iterados $\hat{\mathbf{s}}^{(k)}$ a partir do resíduo
$\mathbf{r}^{(k)} = \mathbf{A}^T\mathbf{N}^{-1}\mathbf{d} - \mathbf{L}\hat{\mathbf{s}}^{(k)}$,
com convergência em $\mathcal{O}(\sqrt{\kappa(\mathbf{L})})$ iterações, onde
$\kappa$ é o número de condição de $\mathbf{L}$.

**Custo por iteração CG:** $\mathcal{O}(N_t \log N_t + N_p)$.
**Iterações típicas:** 20–200, dependendo do pré-condicionador.

## Modelo de Ruído com Componente $1/f$: Destriping

Uma alternativa ao GLS completo é o **destriping**, que modela o ruído como a
soma de ruído branco $\mathbf{w}$ e de uma componente de baixa frequência
parametrizada como peças constantes (*baselines*) $\mathbf{b}$ de duração
$\Delta t$:

```{math}
:label: noise-model-destripe
\mathbf{n} = \mathbf{Z}\,\mathbf{b} + \mathbf{w}
```

onde $\mathbf{Z} \in \mathbb{R}^{N_t \times N_b}$ é a matriz de projeção das
$N_b = N_t / \Delta t$ baselines nos dados. Substituindo em {eq}`data-model`:

```{math}
:label: destripe-model
\mathbf{d} = \mathbf{A}\,\mathbf{s} + \mathbf{Z}\,\mathbf{b} + \mathbf{w}
```

O sistema conjunto $(\mathbf{s}, \mathbf{b})$ é resolvido por mínimos quadrados
ponderados pelo ruído branco $\mathbf{W} = \sigma_w^{-2}\mathbf{I}$:

```{math}
:label: destripe-system
\begin{pmatrix}
\mathbf{A}^T\mathbf{W}\mathbf{A} & \mathbf{A}^T\mathbf{W}\mathbf{Z} \\
\mathbf{Z}^T\mathbf{W}\mathbf{A} & \mathbf{Z}^T\mathbf{W}\mathbf{Z} + \mathbf{C}_b^{-1}
\end{pmatrix}
\begin{pmatrix} \hat{\mathbf{s}} \\ \hat{\mathbf{b}} \end{pmatrix}
=
\begin{pmatrix}
\mathbf{A}^T\mathbf{W}\mathbf{d} \\
\mathbf{Z}^T\mathbf{W}\mathbf{d}
\end{pmatrix}
```

onde $\mathbf{C}_b^{-1}$ é a regularização bayesiana das baselines (prior gaussiano
sobre $\mathbf{b}$). O bloco diagonal superior é o hits map; o bloco inferior é
$N_b \times N_b$ esparso. O sistema é resolvido por CG com o prior como
pré-condicionador.

**Custo:** $\mathcal{O}(N_t + N_b \log N_b)$ por iteração — muito mais barato
que o GLS completo quando $N_b \ll N_t$.

## Comparação dos Métodos

| Método | Custo por iteração | Iterações | Memória | Trata $1/f$ | Cobertura de céu ideal |
|---|---|---|---|---|---|
| Binning (naive) | $\mathcal{O}(N_t)$ | 1 | $\mathcal{O}(N_p)$ | ✗ | Varreduras rápidas |
| Destriping | $\mathcal{O}(N_t + N_b \log N_b)$ | 10–50 | $\mathcal{O}(N_p + N_b)$ | Parcial | Varreduras cruzadas |
| GLS + CG | $\mathcal{O}(N_t \log N_t + N_p)$ | 20–200 | $\mathcal{O}(N_t + N_p)$ | ✓ (ótimo) | Qualquer estratégia |
| GLS direto | $\mathcal{O}(N_t^2 N_p)$ | 1 | $\mathcal{O}(N_t^2)$ | ✓ (ótimo) | Impraticável ($N_t > 10^4$) |

A escolha prática depende de três fatores:

- **Frequência de cruzamento** $f_\mathrm{knee}$ do ruído $1/f$: se $f_\mathrm{knee}$
  for muito abaixo da frequência de varredura do pixel, o binning é suficiente;
  caso contrário, destriping ou GLS são necessários.
- **Estratégia de varredura**: varreduras com múltiplos ângulos de cruzamento
  (*cross-linked scans*) aumentam a capacidade do destriping de separar sinal
  de baselines, tornando-o quase tão eficiente quanto o GLS.
- **Recursos computacionais disponíveis**: para levantamentos de grande área
  em 1 GHz com $N_t \sim 10^9$, o GLS iterativo com CG e pré-condicionador de
  destriping é o estado da arte (e.g. implementações como ROMA, MADAM, e o código
  TOAST do CMB-S4).

## Regularização e Pré-Condicionamento

Na ausência de cobertura uniforme do céu, o operador $\mathbf{L}$ pode ser
mal-condicionado — pixels pouco visitados têm $(\mathbf{A}^T\mathbf{N}^{-1}\mathbf{A})_{ii}$
pequeno, e a inversão amplifica ruído. Duas estratégias de regularização são
comuns:

**Regularização de Tikhonov:** adiciona um prior de suavidade ao mapa,

```{math}
:label: tikhonov
\hat{\mathbf{s}}_\lambda
= \left(\mathbf{A}^T\mathbf{N}^{-1}\mathbf{A} + \lambda\,\mathbf{D}^T\mathbf{D}\right)^{-1}
  \mathbf{A}^T\mathbf{N}^{-1}\mathbf{d}
```

onde $\mathbf{D}$ é um operador de diferença (gradiente ou laplaciano discreto) e
$\lambda > 0$ controla o peso do prior. Introduz viés suavizante em troca de redução
de variância.

**Pré-condicionador de hits-map:** o pré-condicionador mais simples e eficaz para
o CG é a diagonal de $\mathbf{L}$, o mapa de hits $\mathbf{H} = \mathrm{diag}(\mathbf{A}^T\mathbf{N}^{-1}\mathbf{A})$:

```{math}
:label: precond
\mathbf{M}^{-1} = \mathbf{H}^{-1}
```

Isso reduz $\kappa(\mathbf{M}^{-1}\mathbf{L})$ de $\sim N_t/N_p$ para $\mathcal{O}(1)$
em varreduras uniformes, acelerando a convergência do CG de centenas para dezenas
de iterações.

:::{note}
Para levantamentos de linha espectral (e.g. HI em 1420 MHz) com $N_\nu$ canais
de frequência, o problema de mapmaking é aplicado independentemente a cada canal,
pois o sinal e o ruído são descorrelacionados entre frequências (após calibração
de bandpass). O custo total escala linearmente com $N_\nu$, e implementações
modernas paralelizam trivialmente o loop de frequência em GPUs ou clusters,
com o vetor de dados por canal cabendo inteiramente em memória.
:::

## Estimativa da DEP do Ruído $P_n(\omega)$

O GLS e o destriping dependem criticamente de um modelo preciso para a DEP do ruído
$P_n(\omega)$. Na prática, $P_n(\omega)$ não é conhecida a priori e deve ser
estimada iterativamente a partir dos próprios dados.

O modelo paramétrico padrão para receptores de rádio é o **ruído $1/f$ com
frequência de joelho** (*knee frequency*) $f_k$:

```{math}
:label: psd-model
P_n(\omega) = \sigma_w^2\left[1 + \left(\frac{f_k}{|\omega|/2\pi}\right)^\alpha\right]
```

onde $\sigma_w^2$ é a potência de ruído branco em alta frequência, $\alpha$ é o
índice espectral do drift (tipicamente $\alpha \approx 1$–$2$) e $f_k$ é a
frequência abaixo da qual o ruído colorido domina. Em receptores de 1 GHz,
valores típicos são $f_k \sim 0{,}01$–$1$ Hz e $\alpha \approx 1{,}5$.

### Estimativa por Periodograma Iterativo

O procedimento padrão alterna entre estimativa do mapa e estimativa de $P_n$:

1. **Inicialização:** estimar $\hat{\mathbf{s}}^{(0)}$ por binning.
2. **Resíduo de dados:** calcular $\mathbf{r} = \mathbf{d} - \mathbf{A}\hat{\mathbf{s}}^{(k)}$;
   o resíduo contém predominantemente ruído se o mapa atual for uma boa estimativa do sinal.
3. **Periodograma de Welch:** estimar $P_n(\omega)$ como média de periodogramas
   de segmentos sobrepostos do resíduo $\mathbf{r}$:

```{math}
:label: welch
\hat{P}_n(\omega) = \frac{1}{K} \sum_{j=1}^{K}
\left|\mathcal{F}\{w[n]\,r[n + j\Delta]\}(\omega)\right|^2
```

onde $w[n]$ é uma janela de Hann e $\Delta$ é o passo de sobreposição.

4. **Ajuste paramétrico:** ajustar $(\sigma_w^2, f_k, \alpha)$ ao periodograma
   estimado por mínimos quadrados não-lineares.
5. **Novo mapa:** resolver {eq}`gls` com $\mathbf{N}^{-1}$ construído a partir
   de $\hat{P}_n^{(k)}(\omega)$ e obter $\hat{\mathbf{s}}^{(k+1)}$.
6. **Repetir** até convergência de $\|\hat{P}_n^{(k+1)} - \hat{P}_n^{(k)}\| / \|\hat{P}_n^{(k)}\| < \epsilon$.

:::{important}
A convergência do loop externo (estimativa de $P_n$) é geralmente rápida — 3 a 5
iterações externas bastam — pois pequenos erros em $P_n(\omega)$ afetam o mapa
de forma sub-linear. O loop interno de CG (por iteração externa) é o gargalo
computacional dominante.
:::

### Estimativa de Máxima Verossimilhança de $P_n$

Uma alternativa mais rigorosa é a estimativa conjunta de $(\mathbf{s}, P_n)$
por máxima verossimilhança. A log-verossimilhança marginalizada sobre $\mathbf{s}$ é:

```{math}
:label: ml-pn
-2\ln \mathcal{L}(P_n) =
\ln\det\mathbf{N}(P_n)
+ \mathbf{d}^T \mathbf{P}_\perp^T \mathbf{N}^{-1}(P_n)\,\mathbf{P}_\perp\,\mathbf{d}
```

onde $\mathbf{P}_\perp = \mathbf{I} - \mathbf{A}(\mathbf{A}^T\mathbf{A})^{-1}\mathbf{A}^T$
é o projetor ortogonal ao espaço do sinal. A maximização é feita por descida de
gradiente ou algoritmo EM — mais custosa, mas garante consistência assintótica.

## Estratégias de Varredura e Condicionamento

A estrutura da matriz de apontamento $\mathbf{A}$ — e portanto o condicionamento
de $\mathbf{L} = \mathbf{A}^T\mathbf{N}^{-1}\mathbf{A}$ — depende diretamente
da estratégia de varredura do telescópio. A análise do condicionamento orienta
a escolha da estratégia observacional.

### Varredura Unidirecional

Na varredura unidirecional (*raster scan*), o telescópio percorre linhas paralelas
em azimute a elevação fixa. O padrão de apontamento resulta em $\mathbf{A}^T\mathbf{A}$
quase diagonal em blocos de linhas, com excelente condicionamento dentro de cada linha
mas degenerescência entre linhas diferentes no mesmo pixel.

O ruído $1/f$ na direção de varredura produz listras (*stripes*) sistemáticas no
mapa — a energia do drift na escala de tempo da linha inteira contamina diretamente
os gradientes de larga escala angular. O número de condição de $\mathbf{L}$ cresce
como

```{math}
:label: kappa-raster
\kappa_\mathrm{raster} \sim \frac{P_n(f_\mathrm{scan})}{P_n(f_k)}\,
\frac{N_\mathrm{lines}}{1}
```

tornando o CG lento para levantamentos com muitas linhas.

### Varreduras Cruzadas (*Cross-Linked Scans*)

Adicionando varreduras em uma segunda direção (e.g. declinação após a varredura
em ascensão reta), os pixels são observados de ângulos distintos. A sobreposição
de linhas cruzadas cria **vínculos entre pixels** que permitem ao destriping separar
drifts de sinal com muito maior eficiência.

Formalmente, a condição de *cross-linking* é que o ângulo $\psi$ entre as direções
de varredura satisfaça

```{math}
:label: crosslink
\sin(2\psi) \neq 0 \qquad \Leftrightarrow \qquad \psi \neq 0°, 90°, 180°
```

O número de condição com varreduras cruzadas em ângulos $\psi_1, \psi_2$ é

```{math}
:label: kappa-cross
\kappa_\mathrm{cross} \sim \frac{1}{\sin^2(\psi_2 - \psi_1)}
```

minimizado em $\psi_2 - \psi_1 = 45°$, onde $\kappa_\mathrm{cross} = 1$ (condicionamento
perfeito para ruído branco). Na prática, $|\psi_2 - \psi_1| \geq 30°$ já oferece
ganho substancial.

### Varredura em Zig-Zag e Lissajous

Varreduras de Lissajous — superposição de movimentos senoidais em dois eixos —
produzem cobertura quase uniforme e *cross-linking* contínuo, mas com tempo de
revisita variável que complica a estimativa de $P_n$. São preferidas em
levantamentos totais de pequenas regiões ($< 1°$) como os usados em ALMA
(*on-the-fly mapping* em modo de feixe único).

## Mascaramento e Pixels Ausentes

Pixels contaminados por RFI ou por emissão galática brilhante podem ser excluídos
da solução. Isso é implementado por uma **máscara** $\mathbf{m} \in \{0,1\}^{N_t}$
que zera as amostras correspondentes antes de acumular:

```{math}
:label: masked-gls
\hat{\mathbf{s}} =
\left(\mathbf{A}^T \mathbf{M} \mathbf{N}^{-1} \mathbf{M} \mathbf{A}\right)^{-1}
\mathbf{A}^T \mathbf{M} \mathbf{N}^{-1} \mathbf{M}\,\mathbf{d}
```

onde $\mathbf{M} = \mathrm{diag}(\mathbf{m})$. O mascaramento reduz o número
efetivo de amostras e degrada o condicionamento de $\mathbf{L}$: pixels
vizinhos às amostras mascaradas passam a depender mais fortemente de amostras
distantes, aumentando a variância local.

Um efeito sutil é o **leakage de sinal**: se a máscara for correlacionada com o
sinal (e.g. mascara-se um planeta brilhante), o estimador pode ficar viesado
nas bordas da máscara. A solução é usar um prior espacial mais forte (Tikhonov
ou onduleta) nessas regiões, ou aplicar uma janela de apodização nas bordas da
máscara.

## A Equação Normal em Bloco e o Algoritmo MADAM

O algoritmo **MADAM** (*Minimum Average Distortion Algorithm for Mapmaking*),
amplamente utilizado em CMB e levantamentos de rádio, resolve simultaneamente
o mapa $\mathbf{s}$ e as baselines de destriping $\mathbf{b}$ por eliminação
de blocos. Partindo do sistema {eq}`destripe-system` e denotando

```{math}
:label: madam-blocks
\mathbf{F} \equiv \mathbf{A}^T\mathbf{W}\mathbf{A}, \quad
\mathbf{G} \equiv \mathbf{A}^T\mathbf{W}\mathbf{Z}, \quad
\mathbf{H}_b \equiv \mathbf{Z}^T\mathbf{W}\mathbf{Z} + \mathbf{C}_b^{-1}
```

o mapa é obtido por eliminação de $\hat{\mathbf{b}}$:

```{math}
:label: madam-map
\left(\mathbf{F} - \mathbf{G}\,\mathbf{H}_b^{-1}\,\mathbf{G}^T\right)\hat{\mathbf{s}}
= \mathbf{A}^T\mathbf{W}\mathbf{d}
  - \mathbf{G}\,\mathbf{H}_b^{-1}\,\mathbf{Z}^T\mathbf{W}\mathbf{d}
```

O operador efetivo $\mathbf{F} - \mathbf{G}\mathbf{H}_b^{-1}\mathbf{G}^T$ é o
**complemento de Schur** do bloco de baselines e herda o bom condicionamento das
varreduras cruzadas. O CG aplicado a {eq}`madam-map` converge em 10–30 iterações
para estratégias de varredura razoáveis, com cada iteração custando
$\mathcal{O}(N_t + N_b \log N_b + N_p)$.

## Propagação de Ruído e Pseudo-Espectros de Potência

O produto final do mapmaking não é apenas o mapa $\hat{\mathbf{s}}$, mas também
sua **matriz de covariância** $\mathbf{C}_{\hat{s}}$, necessária para análise
científica subsequente (estimativa de espectros de potência, comparação com modelos).

Para o GLS, $\mathbf{C}_{\hat{s}} = \mathbf{L}^{-1}$ ({eq}`gls-cov`).
A diagonal $[\mathbf{L}^{-1}]_{ii}$ é o mapa de variância pixel a pixel.
A inversão direta de $\mathbf{L}$ é impraticável para $N_p > 10^4$; em vez
disso utiliza-se uma de duas estratégias:

**Monte Carlo de ruído:** gerar $K$ realizações de ruído
$\mathbf{n}^{(k)} \sim \mathcal{N}(\mathbf{0}, \mathbf{N})$, fazer o mapmaking
de cada uma e estimar

```{math}
:label: mc-cov
\hat{\mathbf{C}}_{\hat{s}} \approx \frac{1}{K-1}
\sum_{k=1}^{K} \hat{\mathbf{s}}^{(k)}\left(\hat{\mathbf{s}}^{(k)}\right)^T
```

Custo: $K$ rodadas completas de CG. Para $K = 100$–$500$ e convergência em 20
iterações, o custo é 2000–10000 aplicações de $\mathbf{L}$ — viável em clusters.

**Aproximação diagonal por hits map:** para ruído aproximadamente branco e
cobertura uniforme, a variância no pixel $i$ é aproximada por

```{math}
:label: hitmap-var
\sigma_i^2 \approx \frac{\sigma_w^2}{h_i}
```

onde $h_i = \sum_t A_{ti}$ é o número de hits. Custo: $\mathcal{O}(N_t)$.
Precisa, mas ignora correlações espaciais induzidas pelo feixe e pelo ruído colorido.

A covariância do mapa alimenta diretamente o estimador de **pseudo-espectro de potência**
(*pseudo-$C_\ell$*, Hivon et al. 2002), que computa a transformada esférica do mapa
mascarado e corrige o viés da máscara via matriz de acoplamento de modos
$\mathbf{M}_{\ell\ell'}$:

```{math}
:label: pseudocl
\hat{C}_\ell = \sum_{\ell'} M_{\ell\ell'}^{-1}\,\tilde{C}_{\ell'}
```

completando a cadeia desde os dados brutos até a ciência de potência angular.

## Implementações de Referência

| Código | Método | Linguagem | Uso principal |
|---|---|---|---|
| MADAM | Destriping + GLS | Fortran / MPI | Planck, levantamentos de rádio |
| TOAST | GLS + CG genérico | Python / C++ | CMB-S4, LSPE |
| SPRINGTIDE | Destriping iterativo | Python | Prato único, HI |
| MAPPER | Binning + destriping | C | Parkes, GBT |
| SCANAMORPHOS | Sem modelo de ruído | IDL / Python | Herschel, contínuo IR |

:::{note}
Para levantamentos de HI em 1420 MHz com espectrômetro de $N_\nu \sim 10^3$–$10^4$
canais, o mapmaking é executado independentemente por canal de frequência.
O paralelismo é trivial (*embarrassingly parallel*) e implementações em GPU
(CUDA/OpenCL) atingem aceleração de $10$–$100\times$ sobre CPU para o loop
de CG, com o gargalo deslocando-se para a leitura dos dados do disco.
:::



