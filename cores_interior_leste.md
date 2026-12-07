# Padrão de cores: Interior e Leste

Cores do relatório da Prévia (`faturamento/assets/relatorio.css`). A paleta **Interior** é a padrão e também vale para TODAS.
A paleta **Leste** entra só quando a Superintendência selecionada é LESTE (`html.sup-leste`).

## Comparação rápida

| Elemento | Interior (padrão) | Leste |
|---|---|---|
| Faixa do topo (degradê 135°) | `#0B2447` → `#14375E` → `#1B4A76` | `#0E7482` → `#16A5B8` |
| Cabeçalho das tabelas (1ª linha) | `#102840` (marinho) | `#16A5B8` (ciano) |
| 2ª linha do cabeçalho | `#176B9C` (azul) | `#118A9B` (ciano intermediário) |
| Linha Total / Média / acumulado | `#102840` | `#0E7482` (ciano escuro) |
| Títulos dos cards (h2) | `#102840` | `#0E7482` |
| Borda superior dos KPIs | `#102840` | `#16A5B8` |
| Botões ativos, badges e chips | `#102840` | `#0E7482` |
| Texto sobre cor | `#FFFFFF` | `#FFFFFF` |

## Cores comuns (iguais nos dois)

| Uso | Cor |
|---|---|
| Texto principal | `#1F2D3D` |
| Texto secundário | `#64748B` |
| Fundo da página | `#F3F6F9` |
| Linhas separadoras | `#DBE4EC` |
| Fundo claro (tint) | `#E7F0F6` |
| Zebra das tabelas | `#F7FAFC` |
| Laranja (alerta, KPI negativo) | `#E8710A` |
| Laranja para texto (recorrentes) | `#C2560C` |
| Negativo: fundo / texto | `#FFC7CE` / `#9C0006` |

## Ícone da aba do navegador

| Painel | Ícone |
|---|---|
| Original (Interior) | PI na gota azul sobre fundo azul-marinho |
| Prévia Leste | L branco sobre fundo `#16A5B8` |

## Variáveis CSS

```css
/* Interior (padrão) */
:root {
  --preto:#1f2d3d; --marinho:#102840; --azul:#176b9c; --azul-claro:#64748b; --cinza:#f3f6f9;
  --linha:#dbe4ec; --tint:#e7f0f6; --zebra:#f7fafc; --laranja:#E8710A; --laranja-texto:#C2560C;
}

/* Leste: troca as variáveis dentro das tabelas */
html.sup-leste .header-exec { background:linear-gradient(135deg, #0E7482 0%, #16A5B8 100%); }
html.sup-leste table { --marinho:#16A5B8; --azul:#118A9B; }
html.sup-leste tr.linha-total, html.sup-leste tr.linha-media { --marinho:#0E7482; }
```
