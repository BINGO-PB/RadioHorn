# Product

## Register

product

## Users
Estudantes de radioastronomia, pesquisadores e professores (como o Prof. Luciano Barosi). Operadores do radiotelescópio.

## Product Purpose
Controlar um radiotelescópio SDR (Software Defined Radio) Minihorn e visualizar mapas celestes galácticos e espectros de frequência em tempo real.

## Brand Personality
Ficção científica realista, console científico moderno, high-tech, imersivo, preciso, profissional.

## Anti-references
- NÃO usar emojis em labels, botões ou títulos.
- NÃO usar layouts de Bootstrap ou painéis genéricos.
- NÃO interferir no backend de renderização (HoloViews/Bokeh do Skymap).
- Sem visual de "trabalho acadêmico inacabado" (slop).

## Design Principles
- Dados em Primeiro Lugar: A visualização científica é o herói; a interface emoldura os dados, não compete com eles.
- Alta Fidelidade Interativa: Feedback visual e de estado constante para reforçar a imersão de um console de hardware.
- Impecável e Premium: Deve parecer um software de controle operando equipamentos valiosos.

## Accessibility & Inclusion
Alto contraste para leitura de dados numéricos (dark mode nativo). Redução de motion em controles críticos para não distrair da leitura espectral.
---
name: Minihorn SDR Viewer
description: Console científico em tempo real para rádio-astronomia.
colors:
  primary: "#06b6d4"
  success: "#10b981"
  danger: "#ef4444"
  neutral-bg: "#0f172a"
  neutral-surface: "rgba(15, 23, 42, 0.4)"
  neutral-text: "#f8fafc"
  neutral-muted: "#cbd5e1"
typography:
  display:
    fontFamily: "'Plus Jakarta Sans', sans-serif"
    fontWeight: 700
    fontSize: "16px"
  title:
    fontFamily: "'Plus Jakarta Sans', sans-serif"
    fontWeight: 600
    fontSize: "14px"
  body:
    fontFamily: "'Plus Jakarta Sans', sans-serif"
    fontWeight: 400
    fontSize: "13px"
rounded:
  sm: "8px"
  md: "16px"
spacing:
  sm: "8px"
  md: "12px"
  lg: "16px"
components:
  button-primary:
    backgroundColor: "{colors.primary}"
    textColor: "{colors.neutral-text}"
    rounded: "{rounded.sm}"
    padding: "8px 16px"
  button-success:
    backgroundColor: "{colors.success}"
    textColor: "{colors.neutral-text}"
    rounded: "{rounded.sm}"
    padding: "8px 16px"
  card:
    backgroundColor: "{colors.neutral-surface}"
    rounded: "{rounded.md}"
---

# Design System: Minihorn SDR Viewer

## 1. Overview

**Creative North Star: "Console Científico Imersivo"**

O Minihorn SDR Viewer não é um aplicativo web genérico; é uma interface de operador de hardware. Ele bebe da fonte da instrumentação de ponta, adotando estética de ficção científica realista. A densidade de dados é alta, o contraste é priorizado para leitura noturna, e o fundo é um *Slate* escuro e translúcido que simula um visor de vidro (glassmorphism). Este sistema explicitly rejects painéis Bootstrap genéricos, interfaces claras "SaaS" convencionais e tipografias desleixadas.

**Key Characteristics:**
- Foco absoluto nos dados científicos e gráficos.
- *Glassmorphism* estrutural (Blur + bordas sutis).
- Respostas táteis através de sombras dinâmicas e transições suaves.
- Temática *Dark Mode* Nativa e Imutável.

## 2. Colors

A paleta prioriza o conforto visual em ambientes de observatório escuros, utilizando tons profundos de azul/ardósia (Slate) com sotaques iluminados (Cyan/Emerald) que lembram telas de LED.

### Primary
- **Cyan Activo** (#06b6d4): Elementos de foco, cursores, sliders e ações primárias. Ele pulsa contra o fundo escuro para indicar controle.

### Secondary
- **Verde Operacional** (#10b981): Usado estritamente para indicar sucesso e estados ativos (como iniciar a observação ou simulação).

### Tertiary
- **Alerta Vermelho** (#ef4444): Ações destrutivas (parar observação). 

### Neutral
- **Visor Profundo** (#0f172a): O fundo escuro principal.
- **Vidro Fumê** (rgba(15, 23, 42, 0.4)): Cor base de todos os cards e painéis translúcidos.
- **Texto Puro** (#f8fafc): Texto de alto contraste para leitura rápida (títulos).
- **Texto Mudo** (#cbd5e1): Texto secundário (rótulos, eixos de gráficos).

**The Escuridão Absoluta Rule.** Nunca utilize fundos brancos puros. Qualquer elemento que precise de contraste no painel de controle escuro usará opacidade ou iluminação ao invés de inverter para branco.

## 3. Typography

**Display Font:** Plus Jakarta Sans (with sans-serif)
**Body Font:** Plus Jakarta Sans (with sans-serif)

**Character:** Limpa, geométrica, extremamente legível para exibir números grandes e matrizes de dados complexos com uniformidade espacial.

### Hierarchy
- **Display** (700, 16px, normal): Títulos das seções principais do console.
- **Headline** (600, 14px, normal): Títulos de Cards de instrumentação.
- **Title** (600, 13px, normal): Sub-abas de navegação.
- **Body** (400, 13px, normal): Inputs de controle numérico e coordenadas.
- **Label** (500, 9px, uppercase): Micro-textos em abas e identificadores de módulo (Tracking, SDR Hardware).

**The Dados Primeiro Rule.** Sem fontes display ornamentais. A tipografia está ali para renderizar Ascensão Reta e Declinação em milissegundos.

## 4. Elevation

O sistema utiliza a combinação de *Backdrop Filter* (blur) e Sombras difusas intensas para estabelecer flutuabilidade. 

### Shadow Vocabulary
- **Card Base** (`box-shadow: 0 20px 40px rgba(0, 0, 0, 0.2)`): Sombra estrutural que desgruda o visor de vidro do mapa celeste renderizado embaixo.
- **Card Hover** (`box-shadow: 0 30px 60px rgba(0, 0, 0, 0.3)`): Elevação focal no componente ativo.
- **Glow Ativo** (`box-shadow: 0 0 0 4px rgba(6, 182, 212, 0.4)`): Feedback imediato do teclado (A11y) focado em interações.

**The Glass-Console Rule.** A profundidade não é feita por cor sólida sobre cor sólida, mas sim por desfoque ótico sobre o cenário.

## 5. Components

### Buttons
- **Shape:** Arredondamento suave (8px).
- **Primary:** Fundo Cyan com padding reduzido (`8px 16px`) para densidade tática.
- **Hover / Focus:** Transição de `0.2s ease-in-out` adicionando elevação negativa (afundando -1px ou -2px) simulando botões mecânicos. 

### Cards / Containers
- **Corner Style:** 16px de arredondamento.
- **Background:** Vidro Fumê com 16px de blur.
- **Shadow Strategy:** Card Base e Hover flutuante.
- **Border:** 1px sólido de branco em 8% de opacidade (`rgba(255, 255, 255, 0.08)`).
- **Internal Padding:** Nenhum na caixa raiz (`overflow: hidden`), o padding é aplicado no header e nos inputs internos.

### Inputs / Fields
- **Style:** Fundo translúcido (Slate 900 com 60% opacidade), 8px de radius, texto de alto contraste.
- **Focus:** Borda salta para a cor Primary com um halo (Glow Ativo) ao redor, indicando foco imediato.

## 6. Do's and Don'ts

### Do:
- **Do** manter as animações e transições curtas e objetivas (100-250ms máximo).
- **Do** tratar os dados do radiotelescópio como a peça principal do layout.
- **Do** assegurar o foco nativo (focus-visible) para o operador que navega rapidamente via teclado (hotkeys, abas).

### Don't:
- **Don't** usar emojis em labels, botões ou títulos. 
- **Don't** usar layouts de Bootstrap ou painéis genéricos.
- **Don't** criar o visual de "trabalho acadêmico inacabado" (slop); tudo tem que ter bordas pensadas, transições prontas.
- **Don't** usar border-left maior que 1px como marca decorativa.
- **Don't** empregar o clássico template SaaS. 
