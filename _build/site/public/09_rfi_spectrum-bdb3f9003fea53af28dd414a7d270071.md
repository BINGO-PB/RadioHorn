---
subject: Radioastronomia
topic: Mapeamento de RFI e Mitigação
duration: 30 min
level: ⭐⭐
prerequisite: Processamento de sinais, espectroscopia
---

# Interferência Radioelétrica (RFI): O Inimigo Silencioso

## Contexto

HI 21cm é lindamente observável — exceto que **transmissores humanos inundam a frequência**!

Entender **onde está o RFI**, **como detectar** e **quando flagging é viável** é essencial.

→ **Detecção:** [07_digital_processing.md](./07_digital_processing.md)  
→ **Observações:** [03_Science_Targets_Constraints.ipynb](../../../notebooks/03_Science_Targets_Constraints.ipynb#RFI-Landscape)

---

## Espectro de RFI no Brasil

### Bandas Protegidas para Radioastronomia

A **ITU (International Telecommunication Union)** protege certas frequências:

```
1400-1427 MHz (HI 21cm) — PROTEGIDO primário
1611-1613 MHz (Pulsar) — PROTEGIDO
1660-1664 MHz (OH) — COMPARTILHADO
```

### Realidade: Brasil é "Selvagem"

| Frequência | Serviço | Nível | Leakage |
|-----------|---------|-------|---------|
| **1400-1420** | Satélite meteorológico (NOAA) | Alto | Radiação controlada |
| **1420-1430** | Celular 4G (ilegalmente!) | EXTREMO | +50 a +80 dB! |
| **1550-1600** | WiFi 5GHz (fora-faixa) | Médio | Harmonics |
| **700 MHz** | TV digital, rádio móvel | ALTO | Harmônico fundamental |

### Exemplo: Celular 4G

```
Potência transmissor celular: ~23 dBm (200 mW)
Distância: 10 km
Freespace loss: ~110 dB

Potência recebida: 23 - 110 = -87 dBm

Potência HI esperada: ~-170 dBm (faint!)

RFI/HI ratio: -87 - (-170) = 83 dB !!!
```

**Conclusão:** Uma **única torre de celular** a 10 km **mata completamente** qualquer observação.

---

## Mapa de RFI no Brasil (Estimativa)

| Região | RFI Level | Observabilidade |
|--------|-----------|---|
| **Grande São Paulo** | Extremo | NÃO |
| **Litoral RJ/SP** | Alt | DIFÍCIL |
| **Interior São Paulo** | Médio | Marginal |
| **Mato Grosso** | Médio-baixo | Bom |
| **Paraíba** ⭐ | Baixo | Excelente |
| **Interior Bahia** | Muito baixo | Perfeito |

**Por que Paraíba?**
- ✓ Longe de São Paulo (1000 km)
- ✓ Área rural (pouca densidade populacional)
- ✓ Poucos transmissores de longa-distância

---

## Detecção de RFI: Spectral Kurtosis

Além do **MAD** simples, uma ferramenta sofisticada é a **Spectral Kurtosis (SK)**:

$$\text{SK} = \frac{M \sum_i x_i^4 - 3(\sum_i x_i^2)^2}{(\sum_i x_i^2)^2}$$

onde $M$ é número de canais usados.

### Interpretação

| SK | Distribuição | Significado |
|---|---|---|
| **~1** | Gaussiana | Ruído branco limpo ✓ |
| **1.5-5** | Variação leve | Ruído colorido (OK) |
| **> 5** | Muito ápica | RFI presente! |

**Vantagem:** Detecta RFI **não-estacionário** e **intermitente**.

---

## Técnicas de Mitigação

### 1. Flagging Simples (MAD)

```python
mask = np.abs(spec - np.median(spec)) > 6*MAD(spec)
spectrum[mask] = np.nan
```

**Pro:** Rápido, entra em hardware  
**Con:** Pierde canais (reduz resolução)

### 2. Excisão de Frequência

Se RFI está em frequência conhecida e estreita (**linha**):

```
Detecte frequência exata (GPS, satélite, etc.)
Remova aquele canal completamente
Vantagem: Preserva resolução em outros canais
```

**Exemplo:** RFI 1420.00 MHz → Remove aquele canal único

### 3. Inpainting (Preenchimento Inteligente)

Se apenas alguns **pixels no tempo/frequência** tem RFI:

Usar algoritmo iterativo (e.g., **Candes-Tao**) para reconstruir:

$$\min \|M \odot (X - X_{\text{corrupted}})\|_F$$

s.a. $\text{rank}(X) \text{ baixo}$

Trata problema como **matrix completion**.

**Pro:** Recupera informação "atrás" do RFI  
**Con:** Computacionalmente custoso

---

## Estratégia BR-BINGO

BINGO foi planejado considerando RFI brasileiro:

### Localização Estratégica
- ✓ Interior da Paraíba
- ✓ ~100 km do litoral
- ✓ ~1000 km de São Paulo

### Especificações de Hardware
- ✓ Blindagem eletromagnética do receptor
- ✓ Filtros passa-banda agudos (banda 1400-1427 MHz)
- ✓ ADC com dinâmica alta (> 80 dB) para suportar RFI próximo

### Algoritmos Tempo-Real
- ✓ Spectral kurtosis on-the-fly
- ✓ MAD flagging em paralelo
- ✓ Flagging de linha (satélites, radar)

---

## RFI vs Sensibilidade

Como o **RFI não-flagged degradaintegração**?

Se uma **banda inteira** tem RFI contaminado:

$$T_{\text{eff}} = T_{\text{sistema}} + \frac{\text{RFI Power}}{k_B \Delta\nu}$$

**Exemplo:**
- $T_{\text{sys}} = 70$ K
- RFI celular: +30 dBm fora-banda
- Injeta: ~10,000 K equiv. temperatura
- Resultado: $T_{\text{eff}} \approx 10,070$ K
- **Degradação:** $\sqrt{10070/70} = 12 \times$ pior sensibilidade!

---

## Legislação de Proteção

### Bandas Protegidas (ITU RR5.149)

1400-1427 MHz — **Proteção Primária** para radioastronomia

**Significado:** Nenhum transmissor é "legal" nessa banda (em teoria).

### Realidade no Brasil

```
ANATEL regulation permite:
- Satélites (meteorológico NOAA) — OK
- Celular 4G (fora-faixa leakage) — "tolerated"
- WiFi direto (rara) — Punível

Enforcement: Baixo (ANATEL tem poucos recursos)
```

---

## Ferramenta Prática: RFI Mapper

BINGO mantém **mapa de RFI em tempo real**:

```
Hardware: Full-bandwidth detetor + FFT
Saída: Heatmap (frequency vs time)

Cada observação constrói:
- Mapa de "ocupação" de RFI
- Estatísticas por frequency
- Tendência temporal

Produto: "RFI Atlas of Brazilian Sky"
```

---

## Para Aprofundar

→ **Notebook:** [03_Science_Targets_Constraints.ipynb](../../../notebooks/03_Science_Targets_Constraints.ipynb#RFI-Landscape)  
→ **Técnica SK:** Nita & Gary (2010), https://arxiv.org/abs/1006.4932  
→ **RFI Handbook:** NRAO documento (google "RFI Handbook Perley")  
→ **BINGO RFI strategy:** Mermelstein et al. (papers em prep)

---

## Resumo

- **RFI no Brasil** é extremo perto de centros urbanos (>80 dB acima do céu)
- **Paraíba** estrategicamente localizada para mínimo RFI
- **Detecção:** MAD (simple) ou Spectral Kurtosis (sofisticado)
- **Mitigação:** Flagging, excisão, ou inpainting
- **BINGO design:** Levou RFI em conta desde o começo

**Próximo:** Vá para [10_observational_constraints.md](./10_observational_constraints.md) — Outros limites prá ticos
