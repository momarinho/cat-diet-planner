# Design Tokens — CatDiet Planner (Mobile-First Cozy)

Tokens extraídos do protótipo gerado no Google Stitch (`Comida & Segurança` e `Gatos`), prontos para virar o `tailwind.config` na Sprint 5.

## 1. Direção visual
- **Formato:** Mobile-First (`max-w-[390px]` no celular, adaptável para web app/PWA responsivo em telas maiores).
- **Estilo:** Acolhedor, fofo e confiável — cantos arredondados generosos (`14px`–`24px` e `9999px` em pills), sombras quentes suaves e hierarquia clara para alertas clínicos e cálculos determinísticos.
- **Navegação:** Top bar leve (`Olá, Milo!`, toggle `PT | EN`, ícone `info`) + **barra inferior flutuante** em pill com 4 abas (`Gatos`, `Comida`, `Planos`, `Assistente`).

## 2. Paleta de cores

| Token | Hex | Uso |
| --- | --- | --- |
| `background` | `#FFF9F3` | Fundo creme leitinho do app |
| `surface` | `#FFFFFF` | Cards e modais |
| `surface-variant` | `#FFF4EA` | Áreas internas suaves (ex.: card verificador) |
| `outline` | `#F2E6DA` | Bordas delicadas |
| `outline-variant` | `#E4D3C3` | Bordas de inputs |
| `primary` | `#E07A5F` | Terracota/pêssego principal (ações e aba/chip ativo) |
| `on-primary` | `#2D2420` | Texto escuro sobre `primary` (bom contraste AA) |
| `primary-container` | `#FDECE7` | Fundo suave terracota |
| `on-primary-container` | `#7C2E19` | Texto/ícone sobre `primary-container` |
| `secondary` | `#2F7D63` | Verde matcha-sálvia |
| `secondary-container` | `#E3F4EC` | Fundo suave sálvia |
| `on-secondary-container` | `#176B52` | Texto/ícone sobre `secondary-container` |
| `buttercream` / `on-buttercream` | `#FFF2CC` / `#6F3800` | Destaques/tags suaves e avisos moderados |
| `lavender-milk` / `on-lavender-milk` | `#F3EEFA` / `#4A3A63` | Tags secundárias (ex.: terapêutica, outro gato) |
| `blush` / `on-blush` | `#FCE6E8` / `#7A2730` | Tags fofas (ex.: restrições alimentares) |
| `safe` / `safe-container` / `on-safe-container` | `#28805A` / `#E3F5EC` / `#005235` | Completa, fósforo OK, citações válidas |
| `caution` / `caution-container` / `on-caution-container` | `#B86207` / `#FFF2CC` / `#6F3800` | Atenção, acompanhamento, jejum |
| `critical` / `critical-container` / `on-critical-container` | `#C93838` / `#FDE8E8` / `#910916` | Tóxico crítico, escalonamento veterinário |

## 3. Tipografia

- **Display / Títulos / Headings:** `Fredoka` (`500`, `600`)
- **Corpo / Labels:** `Nunito` (`500`, `600`, `700`) com `tabular-nums` para kcal, gramas, pesos e percentuais
- **Fórmulas / tool calls / JSON:** `Spline Sans Mono` (`500`)
- **Ícones:** `Material Symbols Outlined` (ou equivalente arredondado como `lucide-react` na implementação React)

## 4. Raios, espaçamentos e movimento

- **Raios:** `sm: 8px`, `DEFAULT: 14px`, `md: 20px`, `lg: 24px`, `full: 9999px`
- **Sombras:** quentes e sutis (`0 6px 20px rgba(92, 61, 46, 0.06)` nos cards; `0 6px 20px rgba(92, 61, 46, 0.10)` na barra inferior flutuante)
- **Transições:** estado `140ms ease-out`, entrada de superfície/sheet `220ms cubic-bezier(0.2, 0, 0, 1)`

## 5. Notas de implementação (para Sprint 5)

- Substituir imagens `base64` inline do protótipo (`gatos_mobile_cozy/code.html` e `planos_calculadora_mobile_cozy/code.html`, ~1,5 MB cada) por arquivos otimizados (`webp`/`png`/`svg`) em `frontend/public/assets/`.
- Manter `on-primary: #2D2420` sobre `#E07A5F` (evitar texto branco puro em `#E07A5F` por baixo contraste).
- Revisar contraste do indicador ativo `BCS 7` (`bg-caution #B86207` com `#0A0A0A` fica limítrofe para texto 12px).
- Remover o `+` textual duplicado no CTA `"Registrar peso e humor de hoje"` (já possui ícone `add_circle`).
- Transformar o slider estático da `"Tigelinha do dia"` em `<input type="range">` acessível e sincronizado com o cálculo determinístico.
- Incluir o toggle `PT | EN` no shell global (presente em `Gatos`, `Comida` e `Planos`, mas ausente no header de `Assistente`) e implementar o *bottom sheet* de evidências ao tocar em `[WSAVA-2011]` / `[FEDIAF-2024]` + estado de recusa segura (`abstain`).
- Trocar links relativos `.html` do export do Stitch por rotas SPA (`react-router-dom`) mantendo o estado do gato selecionado e idioma (`pt-BR` / `en`).
- Em desktop (`>= 768px`), decidir na Sprint 5 entre container centralizado mobile-first ou adaptação responsiva suave (preservando os mesmos cards, cores e tipografia fofa).
