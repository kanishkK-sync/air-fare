# GlassyUI Design Patterns Reference

Adapted from `https://github.com/alexburlis/glassyui` (`DESIGN.md` & `src/styles/liquid.css`) for **VayuIndex — India Airfare CPI** (bright, light-themed executive analytics UI).

## 1. Core Principles
- **Restraint & legibility**: Light ivory page canvas (`#faf9f7`) with crisp white cards (`#ffffff`) and subtle frosted translucent surfaces over soft ambient tints.
- **High-contrast ink**: Primary text `#222224`, secondary/tertiary text `#66666a`, links `#005ec6`, primary action blue `#0067d9`.
- **WCAG AA contrast**: All text and badges maintain >= 4.5:1 contrast over white/light surfaces.
- **Typography**: Clean sans-serif stack (`Inter`, `SF Pro Display` / `SF Pro Text`, system sans) with tight headline tracking (`-0.015em`) and tabular numerals (`tabular-nums`) for index values, fares (INR), and timestamps.

## 2. Light-Theme Palette Tokens
| Role | Hex | Usage |
|---|---|---|
| Page background | `#faf9f7` | Warm ivory canvas |
| Card surface | `#ffffff` / `rgba(255,255,255,0.78)` | Frosted glass panels with `backdrop-filter: blur(16px)` |
| Rim border | `rgba(34, 34, 36, 0.08)` | Hairline crisp card border + subtle top specular highlight |
| Primary text | `#222224` | KPIs, headings, table primary values |
| Secondary text | `#66666a` | Subtitles, axis labels, metadata |
| Primary action | `#0067d9` | Prominent buttons (`Run Scrape`, active filters) |
| Jade (Success/Live) | `#0f8a5f` / `#14a874` | `LIVE` data badge, positive/stable status |
| Gold (Warning/Cached) | `#b86e00` / `#e8960c` | `CACHED SNAPSHOT` badge, moderate surge |
| Rose (Danger/Surge) | `#c4153f` / `#e8345a` | Anomaly >2σ alerts, high fare spike |

## 3. Card & Control Behaviour
- **Frosted glass cards**: `background: rgba(255, 255, 255, 0.78)`, `backdrop-filter: blur(16px) saturate(160%)`, `1px solid rgba(255, 255, 255, 0.85)` outer rim + subtle `0 4px 24px rgba(15, 23, 42, 0.05)` shadow over a soft radial sky/warm-ivory mesh background.
- **Slabs, not bouncy toys**: Buttons rest cleanly and depress slightly on active click; neutral focus rings on keyboard-focused buttons (`#66666a`), avoiding distracting focus rings on text inputs.
- **Badges**: Pill-shaped (`rounded-full`), high-contrast semantic pills for `LIVE` vs `CACHED SNAPSHOT` and surge severity.
