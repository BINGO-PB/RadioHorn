---
subject: Radioastronomia
topic: HI 21cm - Física da Linha de Hidrogênio
duration: 35 min
level: ⭐⭐
prerequisite: Mecânica quântica básica, estrutura atômica
---

# A Linha de Hidrogênio 21cm: A Sonda Principal da Galáxia

## Contexto

A **linha de 21 cm** do HI (hidrogênio neutro) é a **ferramenta mais importante em radioastronomia**. Permite mapear:
- Distribuição de gás na Galáxia
- Campos magnéticos (via rotação de Faraday)
- Dinâmica galática (via deslocamento Doppler)

→ **Física básica:** [03_planck_brightness.md](./03_planck_brightness.md)  
→ **Observações:** [04_Observations_Simulations.ipynb](../../../notebooks/04_Observations_Simulations.ipynb)  
→ **Alvo científico:** [03_Science_Targets_Constraints.ipynb](../../../notebooks/03_Science_Targets_Constraints.ipynb)

---

## Origem da Linha 21cm

O hidrogênio neutro no nível fundamental tem o **elétron** e **próton com spins**:

- **Estado paralelo** (ambos spin-up): $E_1$ (estado excitado)
- **Estado antiparalelo** (spin-up ↔ spin-down): $E_0$ (estado fundamental)

A **diferença de energia** é:

$$\Delta E = \frac{8}{3} \frac{\mu_B \mu_p}{m_e a_0^3} \approx 5.87 \times 10^{-6} \text{ eV}$$

onde $\mu_B, \mu_p$ são magnetons.

### Frequência da Transição

A **frequência resultante** é:

$$\nu = \frac{\Delta E}{h} = 1420.40575177 \text{ MHz}$$

Correspondendo a:

$$\lambda = \frac{c}{\nu} = 21.1061 \text{ cm}$$

### Por que "21cm"?

Não é exatamente 21 cm — é uma **coincidência histórica**  que ficou no nome!

---

## Tempo de Vida do Estado Excitado

A transição 21cm é **extremamente proibida** (dipolo magnético, não elétrico):

$$A_{10} = 2.85 \times 10^{-15} \text{ s}^{-1}$$

Tempo de vida médio:

$$\tau = \frac{1}{A_{10}} = 1.1 \times 10^{7} \text{ s} \approx 110 \text{ dias!}$$

**Implicação:** Mesmo em gás **muito diluído**, a emissão é detectável porque há tempo para transições espontâneas.

---

## Temperatura de Excitação

Em **equilíbrio térmico**, a razão de populações segue Boltzmann:

$$\frac{N_1}{N_0} = \frac{g_1}{g_0} e^{-\Delta E / (k_B T_{ex})}$$

onde:
- $g_1 = 3$, $g_0 = 1$ (multiplicidades de spin)
- $T_{ex}$ = temperatura de excitação

Para **HI at ~100 K** (típico):

$$\frac{N_1}{N_0} = 3 e^{-5.87 \times 10^{-6} / 1.38 \times 10^{-23} \times 100} = 3 e^{-0.0426} \approx 2.88$$

Praticamente **equipopulado**! Por isso HI emite eficientemente mesmo em gás frio.

---

## Profundidade Óptica

A **profundidade óptica** é relacionada à coluna de densidade:

$$\tau_\nu = \sigma_\nu \times N_{\text{HI}}$$

onde:
- $\sigma_\nu$ = seção de choque de absorção
- $N_{\text{HI}}$ = coluna de densidade [cm⁻²]

**Medida típica:**
$$N_{\text{HI}} \sim 10^{20} \text{ a } 10^{21} \text{ cm}^{-2}$$

Para HI:
$$\tau \ll 1 \quad \text{(gás pouco opaco em 21cm)}$$

---

## A Equação Radiativa para HI

Combinando emissão + absorção:

$$T_b = (T_{ex} - T_{CMB})(1 - e^{-\tau})$$

Para $\tau \ll 1$ (válido para 21cm):

$$T_b \approx (T_{ex} - T_{CMB}) \tau$$

### Interpretação

- **HI quente** → Maior $T_b$
- **HI distante** → Menor $T_b$ (mais atenuado)
- **Emissor bom** → $\tau$ alto → $T_b$ alto

---

## Observação de Velocidades (Efeito Doppler)

A transição 21cm é **muito estreita**:

$$\Delta \nu_{\text{natural}} < 1 \text{ Hz}$$

Mas o **movimento Doppler** desloca a frequência:

$$\nu_{\text{obs}} = \nu_0 \left(1 + \frac{v}{c}\right)$$

Equivalente em **velocidade LSR** (Local Standard of Rest):

$$v_{\text{LSR}} = \frac{c(\nu_0 - \nu_{\text{obs}})}{\nu_0}$$

### Exemplo

```
Movimento de aproximação: v = +50 km/s
Δν = ν₀ × (50 km/s) / (3×10⁵ km/s) = 1420 MHz × 1.67×10⁻⁴
    = 237 Hz

Com resolução de 2 kHz → FACILMENTE DETECTÁVEL
```

---

## Distribuição de HI na Galáxia

### Modelo Simples (Disco Exponencial)

$$\rho(r) = \rho_0 e^{-r/h_r}$$

com **scale-radius** $h_r \approx 3$ kpc (para nossa Galáxia).

### Observações Práticas

| Região | $T_b$ [K] | Densidade | Dinâmica |
|--------|---|---|---|
| **Plano** ($|b| < 10°$) | 100-500 | Alta | Cinemática complexa |
| **Intermediário** | 20-100 | Média | Base estruturada |
| **Alto galáctico** ($|b| > 30°$) | 5-20 | Baixa | Movimento quase nulo |

---

## Aplicação: BINGO-PB HI Science

BINGO-PB vai mapear HI em **z > 0.4** (desvio-para-vermelho cosmológico):

### Cosmologia com HI

A **aceleração de expansão** deixa "impressão baryon acoustic" (BAO) nos espectros:

$$d_A(z) \times v(z) \text{ constante comoving}$$

Medindo BAO → Constrains em $\Omega_m$, $\Lambda$, equação de estado de energia escura.

### Observação Prática

Ao observar galaxies com HI em diferentes $z$:
- Integra HI por tempo $\sim 300$s
- Mede perfil de linha completo
- Detecta estrutura de BAO estatisticamente

---

## Para Aprofundar

→ **Notebook:** [03_Science_Targets_Constraints.ipynb](../../../notebooks/03_Science_Targets_Constraints.ipynb#HI-Physics)  
→ **Observações:** [04_Observations_Simulations.ipynb](../../../notebooks/04_Observations_Simulations.ipynb)  
→ **Referência:** Condon & Ransom (2016), Sec. 4.2  
→ **Review cosmology:** Battye et al. (2013), https://arxiv.org/abs/1209.2466

---

## Resumo

- **21cm** origina de **transição hiperfina** do hidrogênio
- **Nunca desaparece:** Tempo de vida ~110 dias permite detecção em gás diluído
- **Equipopulado:** Praticamente iguais populações dos dois estados
- **Sonda dinâmica:** Efeito Doppler revela movimento/cinemática
- **Alvo científico:** HI cósmico → Cosmologia via BAO

**Próximo:** Vá para [09_rfi_spectrum.md](./09_rfi_spectrum.md) — O inimigo: RFI que nos impede de vero HI
