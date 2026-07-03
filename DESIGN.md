# Design

Visuelles System von Plugged Studio (v2). Register: **product** — Design dient
der Aufgabe. Richtung: **Modern App** wie Linear/Raycast: kühles, weiches
Dunkelblau-Grau mit subtiler Tiefe, moderne Sans, Mono nur für Daten,
heller Primär-Button, Eis-Blau als Akzent. Ruhig und präzise, kein
Terminal-Look, kein AI-Template.

## Farben (OKLCH, Tokens in `static/style.css`)

| Token | Wert | Verwendung |
|---|---|---|
| `--bg` | `oklch(17% 0.012 268)` | Seitengrund (kühles Blau-Grau) |
| `--bg-deep` | `oklch(14.5% 0.011 268)` | Sidebar, Inputs, Einsätze |
| `--surface` / `-2` / `-3` | 20.5% / 24% / 28.5% | Panels, Hover, Meter-Track |
| `--ink` | `oklch(94% 0.005 268)` | Text |
| `--muted` | `oklch(77% 0.012 268)` | Sekundärtext (≥ 4.5:1) |
| `--faint` | `oklch(63% 0.014 268)` | Mikro-Labels, nie Fließtext |
| `--hairline` / `-strong` | Weiß 8% / 16% Alpha | Trennlinien, 1px |
| `--accent` | `oklch(80% 0.085 240)` | Eis-Blau: Links, Auswahl, Aktiv, Meter |
| `--action` | `oklch(95% 0.004 268)` | Primär-Buttons (hell, dunkle Schrift) |
| `--ok` / `--warn` / `--err` | 160° / 85° / 25° | Confidence & Status-Punkte |

Regeln: Primär-Aktion ist HELL (nicht bunt) — Akzent-Blau nur für Auswahl,
Links, Aktiv-Zustände und Datenvisualisierung. Confidence nie nur über Farbe
(immer Punkt + Text-Label). Keine Gradients auf Flächen, kein Glas.

## Typografie

- **UI:** Geist (400–700), Fallback system-ui. Feste rem-Skala.
- **Daten:** Geist Mono NUR für Zahlen, Scores, Handles, KPI-Werte
  (`tabular-nums`) — sonst nirgends.
- Seitentitel 20px/600/-0.015em · Panel-Titel 13.5px/600 · Body 14px ·
  Tabellen-Header 11px/550 sentence-case (kein Uppercase-Tracking).

## Tiefe & Geometrie

Radii 5/7/10px (Controls/Buttons/Panels), Drawer 14px. Panels tragen
`--shadow-panel` (weich, zweistufig, blau getönt); Popover/Drawer/Toasts
`--shadow-pop`. Hover auf Karten: -1px translateY + Schatten wächst.
Fokus: 3px `--accent-tint`-Ring auf Inputs, 2px Outline auf Buttons.

## Komponenten

- **Score-Meter** (`.meter`): schlanker 46×4px-Balken (Accent-Füllung) +
  Mono-Zahl. Keine Pillen, keine Segmente.
- **Status/Confidence**: runder 7px-Punkt + Text (`.status-*`, `.conf-*`).
- **KPI-Leiste** (`.kpi-strip`): EIN Panel, Zellen hairline-geteilt.
- **Kontext-Tag** (`.src`): kleines Sans-Tag im Panel-Titel (GENIUS, YOUTUBE).
- **Segmented Control** (`.tabs`): eingesenkt, aktiver Tab erhaben mit Schatten.
- **Update-Banner** (`.update-banner`): fixed top-center, Accent-Rahmen.
- Nav aktiv: weiche helle Fläche (8% Weiß) + Accent-Icon, kein LED/Pill.

## Motion

130–200 ms, `cubic-bezier(0.22,1,0.36,1)`, nur Zustandswechsel. Drawer
gleitet 20px ein, Toasts 8px hoch, Press `scale(0.98)`, Lauf-Puls bei Scans.
Vollständiger `prefers-reduced-motion`-Block.

## Verbote

Emoji als Icons · Purple-Gradients · Neon-/Lime-Akzente · Mono als UI-Schrift ·
Uppercase-Tracking-Labels · Pillen-Badges · identische Karten-Grids ·
Glassmorphism als Deko · Ausrufezeichen in Meldungen.
