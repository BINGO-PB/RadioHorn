---
subject: Radioastronomia
topic: Função de Planck e Brilho
duration: 25 min
level: ⭐
prerequisite: Cálculo básico, mecânica estatística
---

# Emissão Térmica: Função de Planck e Temperatura de Brilho

## Contexto

Toda matéria aquecida **emite radiação eletromagnética**. Entender essa emissão é fundamental em radioastronomia.

→ **Foundation:** [02_signal_noise_basics.md](./02_signal_noise_basics.md)  
→ **Notebook:** [01_Radioastronomy.ipynb](../../../notebooks/01_Radioastronomy.ipynb#Planck-Function)

---

## A Lei de Planck

Max Planck mostrou que a **intensidade espectral** de um corpo negro em temperatura $T$ é:

$$B_\nu(T) = \frac{2 h \nu^3}{c^2} \frac{1}{e^{h\nu/(k_B T)} - 1} \quad [\text{W}⋅\text{m}^{-3}\text{⋅sr}^{-1}]$$

### Componentes

| Símbolo | Significado | Valor |
|---------|-------------|-------|
| $h$ | Constante de Planck | $6.626 \times 10^{-34}$ J⋅s |
| $\nu$ | Frequência | [Hz] |
| $c$ | Velocidade da luz | $3 \times 10^8$ m/s |
| $k_B$ | Constante de Boltzmann | $1.38 \times 10^{-23}$ J/K |
| $T$ | Temperatura | [K] |

---

## Aproximações Úteis

### 1. Rayleigh-Jeans (Regime de Rádio)

Para **frequências baixas** onde $h\nu \ll k_B T$:

$$B_\nu(T) \approx \frac{2 \nu^2 k_B T}{c^2}$$

**Quando é válida?**
- Em **rádio** (< 1 THz): Sempre!
- Exemplo: 1.42 GHz, 100 K → $h\nu = 5.9 \times 10^{-6}$ K, $k_B T = 1.38 \times 10^{-21}$ J
- Razão: $\ll 1$ ✓

**Implicação:** No regime de rádio, podemos usar **aproximação linear**!

### 2. Wien (Regime Óptico/UV)

Para $h\nu \gg k_B T$:

$$B_\nu(T) \approx \frac{2 h \nu^3}{c^2} e^{-h\nu/(k_B T)}$$

**Quando:** Óptica, UV, raios-X

---

## Temperature de Brilho

Em radioastronomia, é mais conveniente expressar **intensidade em temperatura equivalente**:

$$T_b = \frac{B_\nu c^2}{2 \nu^2 k_B} \quad [\text{K}]$$

Esta é a **temperatura que um corpo negro teria para produzir aquela intensidade**.

### Vantagem

Podemos trabalhar **inteiramente em Kelvin** — tudo fica intuitivo biologicamente!

**Exemplo:**
- Céu CMB: $T_b = 2.73$ K
- Galáxia em 1.4 GHz: $T_b \sim 100$ K
- Sol em rádio: $T_b \sim 10,000$ K

---

## Comparação: Planck vs Rayleigh-Jeans

Para **1.42 GHz, variando temperatura**:

| T [K] | Planck (exato) | Rayleigh-Jeans | Erro |
|-------|---|---|---|
| 10 K | $1.98 \times 10^{-21}$ | $1.98 \times 10^{-21}$ | < 0.1% |
| 100 K | $1.98 \times 10^{-20}$ | $1.98 \times 10^{-20}$ | < 0.1% |
| 1000 K | $1.98 \times 10^{-19}$ | $1.98 \times 10^{-19}$ | < 0.1% |
| 10000 K | $1.98 \times 10^{-18}$ | $1.98 \times 10^{-18}$ | < 0.1% |

✓ **Conclusão:** Rayleigh-Jeans é exato para rádio!

---

## Lei de Deslocamento de Wien

A **frequência de pico** de emissão varia com temperatura:

$$\nu_{\text{peak}} = \frac{2.82 k_B T}{h} \quad [\text{Hz}]$$

ou em comprimento de onda:

$$\lambda_{\text{peak}} = \frac{2.898}{T[\text{K}]} \text{ mm}$$

### Exemplos

| Objeto | T | $\lambda_{\text{peak}}$ | Regime |
|--------|---|---|---|
| CMB | 2.7 K | 1.1 mm | Microonda |
| HI nebulosa | 100 K | 30 μm | Infravermelho |
| Superfície solar | 5800 K | 500 nm | Óptico (verde) |
| RFI (700 MHz) | — | — | Eletrônico |

---

## Aplicação: Emissão da Galáxia

A Galáxia não é um corpo negro único, mas uma **mistura** de temperaturas:

### Componentes

1. **HI neutro** (~100-1000 K)
   - Radadiação de 21 cm
   - Contribuição dominante em rádio

2. **Poeira quente** (~20-30 K)
   - Emissão submilimétrica/FIR

3. **Elétrons relativísticos** (síncrotron)
   - Não-térmico, $T_b \gg T_{\text{phys}}$

### Brilho Observado

BINGO-PB observará principalmente **emissão HI** com $T_b$ bastante variável:

| Região | $T_b$ [K] |
|--------|--|
| Plano galáctico | 100-500 |
| Fora do plano | 10-50 |
| Ângulos grandes (RFI) | 1000+ |

---

## Para Aprofundar

→ **Notebook:** [01_Radioastronomy.ipynb](../../../notebooks/01_Radioastronomy.ipynb#Planck-Function-and-Wien)  
→ **Próximo:** [04_antenna_theory.md](./04_antenna_theory.md) — Como captar essa emissão  
→ **Referência:** Condon & Ransom (2016), Sec. 2.1

---

## Resumo

- **Função de Planck** descreve emissão de corpos negros
- **Rayleigh-Jeans** é exata no regime de rádio (simplifica tudo)
- **Temperatura de brilho** é a forma natural de expressar intensidade em rádio
- **Wien** nos diz onde está o pico de emissão vs temperatura

**Próximo:** Vá para [04_antenna_theory.md](./04_antenna_theory.md) — Como detectar essa radiação
