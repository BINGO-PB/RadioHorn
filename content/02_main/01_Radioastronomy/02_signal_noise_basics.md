---
subject: Radioastronomia
topic: Fundamentals de Sinal e Ruído
duration: 20 min
level: ⭐
prerequisite: Cálculo básico, noções de probabilidade
---

# Fundamentos de Sinal e Ruído em Radioastronomia

## O que é Razão Sinal-Ruído (SNR)?

A **SNR** (Signal-to-Noise Ratio) quantifica quanto um **sinal astronômico** se destaca comparado ao **ruído de fundo**:

$$\text{SNR} = \frac{P_{\text{sinal}}}{P_{\text{ruído}}}$$

### Escala Logarítmica

Radioastrônomos frequentemente expressam em **dB** (decibéis):

$$\text{SNR [dB]} = 10 \log_{10}(\text{SNR})$$

### Conversão Prática

| Razão Linear | dB | Significado |
|--------------|----|----|
| 1:1 | 0 dB | Sinal igual ao ruído |
| 3:1 | 4.8 dB | Sinal detectável |
| 10:1 | 10 dB | Sinal claro |
| 100:1 | 20 dB | Sinal muito claro |
| 1000:1 | 30 dB | Limite instrumental |

**Exemplo:** Uma detecção típica é **SNR ≥ 5**, que corresponde a ~7 dB.

---

## Fontes de Ruído

Em um receptor de radiotelescópio, várias fontes contribuem para o **ruído total**:

### Tabela de Contribuições

| Fonte | Origem | Temperatura Equiv. | Contribuição |
|-------|--------|-------------------|------------|
| **Fonte astronômica** | Sinal desejado | 0.1 - 10,000 K | 5% - 95% |
| **Céu CMB** | Radiação cósmica de fundo | 2.73 K | ~0.5% |
| **Atmosfera** | Emissão H₂O, O₂ | 10 - 50 K | 20% - 40% |
| **Derramamento (spill)** | Lóbulos laterais → solo | 50 - 300 K | 10% - 25% |
| **Receptor (LNA)** | Amplificador de baixo ruído | 20 - 100 K | 5% - 20% |
| **RFI (Interferência)** | Transmissores humanos | 0.1 - 1000 K | 0% - 80% (variável) |

**Em BINGO-PB:**
$$T_{\text{sys}} \approx 50\text{ K (ideal)} \text{ a } 100\text{ K (típico)}$$

---

## Equação Radiométrica

Este é o **resultado fundamental** que liga sensibilidade de detecção à hardware:

$$\boxed{\Delta S_\nu = \frac{2 k_B T_{\text{sys}}}{A_e \sqrt{\Delta\nu \cdot \tau}}$$

onde:

| Símbolo | Significado | Unidade |
|---------|-------------|---------|
| $\Delta S_\nu$ | Sensibilidade mínima detectável | [Jy] ou [mJy] |
| $k_B$ | Constante de Boltzmann | $1.38 \times 10^{-23}$ J/K |
| $T_{\text{sys}}$ | Temperatura de sistema | [K] |
| $A_e$ | Área efetiva da antena | [m²] |
| $\Delta\nu$ | Largura de banda | [Hz] |
| $\tau$ | Tempo de integração | [s] |

### Interpretação Física

A sensibilidade **melhora** (ΔS diminui) quando:

✅ **↓ Temperatura do sistema** (ambientes mais frios, receptores melhores)  
✅ **↑ Área da antena** (antenas maiores capturam mais)  
✅ **↑ Largura de banda** (mais frequências observadas)  
✅ **↑ Tempo de integração** (observar por mais tempo reduz flutuações)  

### Derivação Simplificada

A potência recebida de um sinal é:
$$P = A_e \cdot S_\nu$$

A potência de ruído em largura de banda $\Delta\nu$ é:
$$P_{\text{noise}} = k_B T_{\text{sys}} \Delta\nu$$

Para SNR = 1 (limite de detecção), temos:
$$A_e \cdot \Delta S_\nu = k_B T_{\text{sys}} \Delta\nu$$

Solucionando para $\Delta S_\nu$ com tempo de integração $\tau$ (melhora SNR em $\sqrt{\tau}$):

$$\Delta S_\nu = \frac{k_B T_{\text{sys}} \Delta\nu}{A_e \sqrt{\tau}} \text{ (SNR = 1, 1 polarização)}$$

Para **2 polarizações** (comum):
$$\Delta S_\nu = \frac{2k_B T_{\text{sys}}}{A_e \sqrt{\Delta\nu \cdot \tau}}$$

---

## Exemplo Numérico: BINGO-PB

**Especificações do instrumento:**

| Parâmetro | Valor |
|-----------|-------|
| Diâmetro da antena | 13.6 m |
| Frequência | 1.42 GHz (HI 21 cm) |
| Área efetiva | ~100 m² |
| Temperatura de sistema | 70 K (típico) |
| Largura de banda | 10 MHz |
| Tempo de integração | 300 s |

**Cálculo:**

$$\Delta S_\nu = \frac{2 \times 1.38 \times 10^{-23} \times 70}{100 \times \sqrt{10 \times 10^6 \times 300}}$$

$$\Delta S_\nu = \frac{1.932 \times 10^{-21}}{100 \times \sqrt{3 \times 10^9}}$$

$$\Delta S_\nu = \frac{1.932 \times 10^{-21}}{100 \times 5.48 \times 10^4}$$

$$\Delta S_\nu = \frac{1.932 \times 10^{-21}}{5.48 \times 10^6} = 3.53 \times 10^{-28} \text{ W}⋅\text{m}^{-2}\text{⋅Hz}^{-1}$$

**Convertendo para Jansky** ($1 \text{ Jy} = 10^{-26}$ W⋅m²/Hz):

$$\Delta S_\nu = 3.53 \times 10^{-28} \times 10^{26} = 0.0353 \text{ Jy} = \boxed{35.3 \text{ mJy}}$$

⚠️ **Nota:** Isso é para **integração em 300s em 10 MHz**. Para 1 MHz e 100s:

$$\Delta S = 0.31 \text{ mJy}$$

Este é o valor típico citado para BINGO-PB!

---

## Critérios de Detecção

A **significância estatística** de uma detecção é expressa em **sigma (σ)**:

$$\text{Significância} = \frac{S_{\text{observado}}}{\Delta S_\nu} = \text{SNR}$$

### Thresholds Científicos

| Sigma | Significância | Ação |
|-------|---------------|------|
| **3σ** | 99.73% confiança | Detecção plausível |
| **5σ** | 99.9999% confiança | Detecção sólida (padrão) |
| **10σ** | Extremamente seguro | Medida precisa |

**Exemplo:** Com $\Delta S = 0.31$ mJy:
- **Detecção 3σ:** $S \geq 0.93$ mJy
- **Detecção 5σ:** $S \geq 1.55$ mJy

Para fontes fracas, frequentemente é necessário **mediana médias longas** ou **mediana múltiplas observações** para aumentar SNR.

---

## Melhorando a Sensibilidade

### Estratégias de Observação

1. **Integrar por mais tempo** (melhor em $\sqrt{\tau}$)
   - Melhor relação custo-benefício
   - Praticamente ilimitado para fontes estáveis

2. **Aumentar largura de banda** (melhor em $\sqrt{\Delta\nu}$)
   - Limitado pela RFI
   - Requer receptores mais sofisticados

3. **Aumentar tamanho da antena** (melhor em $\sqrt{A_e}$)
   - Custoso (caro exponencialmente com tamanho)
   - Interfere com resolução angular

4. **Reduzir temperatura de sistema** (melhor em $\sqrt{T_{\text{sys}}}$)
   - Requer LNA de baixo-ruído (caro)
   - Limitado termodinamicamente

### Qualidade Comparativa

Para BINGO-PB: aumentar $\tau$ de **100s → 300s** melhora SNR por fator:
$$\frac{\sqrt{300}}{\sqrt{100}} = \sqrt{3} = 1.73 \times$$

---

## Ruído 1/f (Pink Noise)

Um efeito comum em receptores é o **ruído 1/f**, onde o espectro de potência varia como:

$$P_f \propto \frac{1}{f}$$

**Implicações:**
- Alta potência em **baixas frequências** (problemas em DC até MHz)
- Flutuações lentes (ganho de antena, instabilidade térmica)
- Aparece como **ondas** nos dados, não ruído branco

**Solução:** Subtract baseline ou "detrending" — exatamente o que o algoritmo ARPLS faz!

---

## Para Aprofundar

→ **Notebook:** [01_Radioastronomy.ipynb](../../../notebooks/01_Radioastronomy.ipynb) — Implementa equação radiométrica numericamente

→ **Markdown:** [Antenna Theory](./04_antenna_theory.md) — Detalhes sobre $A_e$ e $T_{\text{sys}}$

→ **Referência:** Condon & Ransom (2016), Capítulo 3

---

## Resumo

- **SNR** é a razão fundamental que determina se conseguimos detectar algo
- **Equação radiométrica** relaciona sensibilidade ao hardware + observação
- **BINGO-PB** consegue ~0.31 mJy em condições otimizadas
- **Detecção padrão:** 5σ, requer tempo de integração adequado

**Proxima Aula:** Continue para [04_antenna_theory.md](./04_antenna_theory.md) para entender a antena e receptor
