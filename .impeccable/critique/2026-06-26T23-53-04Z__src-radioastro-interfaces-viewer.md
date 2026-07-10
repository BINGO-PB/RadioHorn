---
target: src/radioastro/interfaces/viewer
total_score: 26
p0_count: 0
p1_count: 0
timestamp: 2026-06-26T23-53-04Z
slug: src-radioastro-interfaces-viewer
---
#### Frontend Design Health Score (Backend Excluído)

| # | Heuristic | Score | Key Issue |
|---|-----------|-------|-----------|
| 1 | Visual Hierarchy | 4 | Painel estruturado, mas a área central (Gráficos) está vazia (Empty State fraco). |
| 2 | Micro-Interactions | 3 | Faltam transições suaves ao passar o mouse sobre os inputs e botões (Hover/Focus). |
| 3 | Responsividade | 2 | Se abrir em uma tela menor (Tablet), a Sidebar (w-72) pode esmagar a área central. |
| 4 | Consistency and Standards | 4 | Estética Âmbar/Grafite perfeitamente implementada. |
| 5 | Accessibility (A11y) | 3 | Faltam estados de 'Focus' (Borda ao navegar usando a tecla TAB). |
| 6 | Feedback Visual (Loading) | 2 | Ao clicar em "Iniciar", falta um spinner de carregamento na própria UI. |
| 7 | Flexibility and Efficiency | 4 | Atalhos globais de teclado (Espaço / Cmd+S) perfeitos. |
| 8 | Aesthetic and Minimalist Design | 4 | Monocromático, sem ruído. ZERO infrações de AI Slop. |
| **Total** | | **26/32** | **Muito Bom, com margem para polimento** |

#### Onde o Frontend ainda pode melhorar?

Esquecendo completamente o backend e a lógica do hardware, aqui estão as coisas puramente de **UI/UX** que ainda podemos polir:

**1. O "Empty State" da Área Principal (P2)**
Atualmente, o espaço onde ficará a Cachoeira de Dados exibe apenas um texto simples `> Aguardando stream...`. Em aplicações premium, "Empty States" (Telas Vazias) possuem ilustrações sutis, um grid de fundo simulado, ou uma animação de "Standby" para não deixar a tela parecendo que está quebrada antes dos dados chegarem.

**2. Responsividade (P2)**
O layout está travado num esquema `pn.Row(sidebar, main_content)`. Se o operador abrir isso num monitor menor ou tentar dividir a tela com outro software, a interface vai quebrar ou criar uma barra de rolagem horizontal horrível. Precisamos garantir que a Sidebar possa colapsar ou usar um layout de Grid Responsivo.

**3. Micro-interações e Focus (P3)**
Os campos de texto e seletores (Dropdowns) do Panel são funcionais, mas o CSS deles não tem uma animação de "Focus" (quando você clica no campo, ele deveria brilhar em Âmbar sutilmente). Falta aquele polimento final de transição CSS (`transition-all duration-200`).

**4. Spinners e Feedback de Ação (P3)**
Quando o usuário aperta a `Barra de Espaço`, a UI apenas muda o botão para `disabled`. Adicionar um ícone de carregamento rodando (Spinner) ao lado do botão "Iniciar" daria um feedback visual muito mais gratificante.
