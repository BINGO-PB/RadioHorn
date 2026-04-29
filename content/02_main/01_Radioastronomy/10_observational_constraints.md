---
subject: Radioastronomia
topic: Limitações Práticas de Observação
duration: 25 min
level: ⭐⭐
prerequisite: Astronomia básica, meteorologia elementar
---

# Limitações Observacionais: Atmosfera, Ionosfera e Hardware

## Contexto

Mesmo com antena perfeita, **múltiplos efeitos** limitam qualidade das observações.

→ **Atmosfera:** [03_Science_Targets_Constraints.ipynb](../../../notebooks/03_Science_Targets_Constraints.ipynb#Atmospheric-Opacity)  
→ **Observações:** [04_Observations_Simulations.ipynb](../../../notebooks/04_Observations_Simulations.ipynb)

---

## Efeito 1: Opacidade Atmosférica

A **atmosfera** absorve radiação em certos comprimentos de onda.

### Principais Absorvedores

| Molécula | Linhas Príncipais | Impacto em 1.4 GHz |
|----------|---|---|
| **O₂** | 60, 118 GHz | Fraco (~0.05 - 0.1) |
| **H₂O (vapor)** | 22, 183 GHz | Depende de umidade |
| **H₂O (líquida)** | Contínuo | Muito alto (1+ dB) |

### Fórmula de Opacidade

Para uma **coluna zenital** de vapor d'água:

$$\tau_{\text{water}} = W \times 0.004$$

onde:
- $\tau$ = profundidade óptica
- $W$ = água precipitável [mm]

**Valores típicos**:

| Clima | $W$ [mm] | $\tau$ | Atenuação [dB] |
|-------|---|---|---|
| **Desértico** | 1 | 0.004 | 0.02 |
| **Seco (Paraíba inverno)** | 5 | 0.02 | 0.1 |
| **Úmido (litoral)** | 20 | 0.08 | 0.35 |
| **Tropical (chuva)** | 50+ | 0.2+ | 0.9+ |

### Fator Airmass

Para observação fora do **zênite**, multiplicamos por **airmass**:

$$X = \sec(z) \approx 1 + 0.0052 z^2$$

onde $z$ é **ângulo zenital** [graus].

**Exemplo:** 45° de altitude → $z = 45°$ → $X = 1.4$ → 40% mais atenuação

---

## Efeito 2: Emissão Atmosférica

A atmosfera também **emite** radiação térmica:

$$T_A^{\text{sky}} = T_{\text{phys}} (1 - e^{-\tau}) \approx \tau T_{\text{phys}}$$

para pequeno $\tau$.

### Pior Cenário

Na **zona onde há absorção:**
- Atmosfera absorve sinal astronômico ($\sim -0.3$ dB)
- Atmosfera emite ruído (T_atm ~20 K, aumenta $T_{sys}$)

**Resultado:** Perda dupla (absorção + ruído)

---

## Efeito 3: Refração Ionosférica

A **ionosfera** curva raios e **desloca fontes aparentes**:

### Desvio de Posição Angular

$$\Delta \theta \approx \prod ec^2 \times TEC$$

onde:
- $\prod ec$ = constate (~40 rad⋅m/Hz²)
- $TEC$ = Total Electron Content [el/m²]

Para HI 21cm:
$$\Delta \theta \sim 1 \text{ arcmin para } TEC = 10^{16} \text{ el/m}^2$$

### Efeito Diurno

- **Dia:** Ionosfera ionizada → TEC alto → $\Delta \theta$ grande (~1-2')
- **Noite:** Ionosfera quiescente → TEC baixo → $\Delta \theta$ pequeno (~0.1')

**Implicação:** **Observar à noite** é melhor para astrometria precisa!

---

## Efeito 4: Rotação de Faraday

Já mencionado, mas crítico: **campos magnéticos** rotacionam polarização.

$$\Delta \phi = \text{RM} \lambda^2$$

Para mapeamento de magneto-esfera:

| Objeto | RM típico [rad⋅m²] | $\Delta \phi$ @ 21cm |
|--------|---|---|
| **Galáxia local** | 50-100 | 0.5-1.0 rad |
| **Superaglomerado** | 1000+ | 10+ rad |

Pulsares distantes sofrem **rotação total** de múltiplos turnos!

---

## Efeito 5: Cintilação Interplanetária

Flutuações **aleatórias** na densidade de plasma solar causam:

$$T_b^{\text{obs}} = T_b^{\text{true}} \times (1 + \delta T)$$

onde $\delta T$ varia no tempo (minutos-horas).

**Impacto:**
- Degrad flutuações (piora SNR em ~10-30%)
- Maior integração necessária para superar
- Afeta mais na direção do Sol

---

## Efeito 6: Dinâmica do Receptor

### Instabilidade de Ganho

Receptor pode ser instável em temperatura/frequência:

$$G(t) = G_0 \times (1 + \alpha (T - T_0) + \beta t)$$

Causas:
- ✗ Variação térmica do ambiente
- ✗ Aquecimento progressivo da eletrônica
- ✗ Variação de pressão atm. (afeta capacitância)

### Mitigação

- Calibração de ganho regular (a cada 15-30 min)
- Controladores de temperatura
- Design mecânico robusto

---

## Efeito 7: Limites de Dinâmica

Um receptor tem **range finito de amplitudes**:

$$\text{Dynamic Range} = \frac{P_{\text{max}}}{P_{\text{min}}} \dB = 20 \log_{10}(\text{DR})$$

Valores típicos:
- 12-bit ADC: ~72 dB
- 14-bit ADC: ~84 dB
- Muito limitante!

**Problema:** RFI forte satura ADC, **mata dados inteiros**.

**Solução:** Digital AGC (Automatic Gain Control) em hardware.

---

## Efeito 8: Curvatura da Órbita Terrestre

Para obs. ultra-longa duração, **paralaxe anual** é mensurável:

$$\Delta \alpha = \frac{1 \text{ AU}}{d} \times 206265 \text{ arcsec}$$

**Efeito:**
- ✓ Permite medir paralaxe & distâncias (astrometria)
- ✗ Precisa de calibração precisa
- ✗ Efeito de 6 meses torna distâncias ambíguas

---

## Cronograma de Observações: Otimizando

Para observação de **fonte específica**:

1. **Verificar elevação mínima** (airmass < 3, ideal < 2)
2. **Conferir previsão atmosférica** (vapor mínimo)
3. **Considerar condição ionosférica** (noite é melhor)
4. **Evitar sol** (cintilação solar)
5. **Verificar RFI** (satélites, horários de pico)

Exemplo: Observar **HI Galaxy**:
- **Paraíba**, de outubro(inverno, ar seco)
- **Entre 20h-4h local** (noite, ionosfera baixa)
- **Fora de chuva** (vapor mínimo)
- **Elevação 30-60°** (airmass 1.3-2.0)

---

## Para Aprofundar

→ **Notebook:** [03_Science_Targets_Constraints.ipynb](../../../notebooks/03_Science_Targets_Constraints.ipynb#Atmospheric-Opacity)  
→ **Referência K.Strom Observing Guide:** https://public.nrao.edu/observing/observer-guide/  
→ **BINGO Observing Strategy:** (papers em prep)

---

## Resumo

- **Opacidade** varia com umidade (desértico vs tropical)
- **Refração ionosférica** afeta astrometria (noite melhor)
- **Cintilação solar** piora SNR próximo ao Sol
- **Dinâmica de receptor** requer calibração regular
- **Observar à noite, em clima seco, longe do Sol:** Best!

**Próximo:** Vá para [11_scanning_patterns.md](./11_scanning_patterns.md) — Como mapear sistematicamente
