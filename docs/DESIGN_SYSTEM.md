# Sistema de diseño y accesibilidad (1.0.0-rc12)

Centralizado en `optimizer_jhk/design.py` y conectado a `appearance.py`, `widgets.py`, `navigation.py`, `ui.py`, `premium_ui.py`, `extra_ui.py`, `home_review.py`, `maintenance.py`, `health_view.py` y `action_help.py`.

## Tokens estructurales

- **Escala de espaciado (4 px)**: `xs=4`, `sm=8`, `md=12`, `lg=16`, `xl=20`, `2xl=24`, `3xl=32`.
- **Radios de esquina**: `sm=4` (botones y controles), `md=8` (tarjetas y contenedores), `lg=12`, `pill=999`.
- **Tipografía**: `Segoe UI Variable Text` / `Segoe UI Variable` si está disponible en Windows; respaldo automático en `Segoe UI` (monoespaciado: `Cascadia Mono` / `Consolas`).
- **Tamaño mínimo de texto**: `11 pt` en toda la aplicación (`caption=11`, `body=11`, `subtitle=14`, `title=18`, `display=22`, `metric=24`).

## Pares de color y contraste WCAG 2.1

Todos los pares de texto cumplen un contraste mínimo de **4,5:1** y los bordes/anillos de foco cumplen **3,0:1** tanto en tema oscuro como en tema claro (y para los acentos predefinidos `teal`, `blue`, `indigo` o cualquier `#rrggbb` personalizado, ajustado automáticamente si es necesario).

| Uso | Oscuro (`fg` / `bg`) | Claro (`fg` / `bg`) | Mínimo |
| --- | --- | --- | --- |
| Texto principal sobre fondo | `#f0f4f8` / `#14181b` | `#141d22` / `#f3f5f7` | ≥ 4,5:1 |
| Texto principal sobre tarjeta | `#f0f4f8` / `#1c2226` | `#141d22` / `#ffffff` | ≥ 4,5:1 |
| Texto secundario (`muted`) | `#b0bec5` / `#1c2226` | `#45545d` / `#ffffff` | ≥ 4,5:1 |
| Botón primario (`accent_fg` / `accent` `teal`) | `#0b1917` / `#5eead4` | `#ffffff` / `#0f6b58` | ≥ 4,5:1 |
| Botón de peligro (`danger_fg` / `danger`) | `#ffffff` / `#d13438` | `#ffffff` / `#b91c1c` | ≥ 4,5:1 |
| Aviso `✓ Seguro` | `#86efac` / `#173a2a` | `#125c32` / `#dcf4e5` | ≥ 4,5:1 |
| Aviso `▲ Precaución` | `#fde047` / `#3f3012` | `#674600` / `#fff0bd` | ≥ 4,5:1 |
| Aviso `✕ Solo expertos` | `#fca5a5` / `#471a1d` | `#882323` / `#ffe0e0` | ≥ 4,5:1 |
| Borde de tarjeta/control sobre tarjeta | `#62717a` / `#1c2226` | `#7a868e` / `#ffffff` | ≥ 3,0:1 |
| Anillo de foco (`focus_ring`) sobre tarjeta | `#5eead4` / `#1c2226` | `#0f6b58` / `#ffffff` | ≥ 3,0:1 |

## Accesibilidad y atajos

- **Indicadores no dependientes del color**: semáforo (`✓ Disponible`, `▲ Limitado`, `✕ Muy bajo`, `○ Sin lectura`), avisos (`✓ Seguro`, `▲ Precaución`, `✕ Solo expertos`) y sensores térmicos (`✓ [Normal]`, `▲ [Moderado]`, `✕ [Alto]`).
- **Atajos de teclado**: `Ctrl+1..7` / `Alt+1..7` para cambiar de sección, `F1` para abrir la Guía (donde se muestra la lista) y `Esc` para cerrar diálogos.
- **Escalado DPI**: `SetProcessDpiAwareness(1)` en Windows, validado al 100 %, 125 % y 150 % en `tests/ui_smoke.py`.
