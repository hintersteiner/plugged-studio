# Design

Visuelles System von Plugged Studio. Register: **product** (Werkzeug, Design
dient der Aufgabe). Richtung: **Studio-Hardware** — Teenage Engineering /
Ableton: warmes Mineral-Schwarz, Hairlines, Mono-Ziffern, LED-Indikatoren,
ein einziger Volt-Akzent. Leise Präzision, kein Statement-Design.

## Farben (OKLCH, Tokens in `static/style.css`)

| Token | Wert | Verwendung |
|---|---|---|
| `--bg` | `oklch(15% 0.005 95)` | Seitengrund (warm, nie reines Schwarz) |
| `--bg-deep` | `oklch(12.5% 0.004 95)` | Sidebar, Inputs, Einsätze |
| `--surface` / `-2` / `-3` | 18% / 22% / 26% | Panels, Hover, Meter-Segmente aus |
| `--ink` | `oklch(93% 0.004 95)` | Text |
| `--muted` | `oklch(75% 0.006 95)` | Sekundärtext (≥ 4.5:1 auf Surface) |
| `--faint` | `oklch(62% 0.006 95)` | Mikro-Labels, nie Fließtext |
| `--hairline` / `-strong` | Weiß 11% / 22% Alpha | Alle Trennlinien und Rahmen, 1px |
| `--volt` | `oklch(88% 0.20 125)` | DER Akzent: Aktion, Auswahl, Live, Meter |
| `--ok` / `--warn` / `--err` | 155° / 80° / 28° | Confidence & Semantik, LED-artig |

Regeln: Volt markiert nur Aktion/Auswahl/Live-Zustand, nie Dekoration.
Confidence nie nur über Farbe (immer LED + Text-Label). Keine Gradients,
kein Glas, keine Schatten außer Drawer/LED-Glow.

## Typografie

- **UI:** Archivo (400–700), Fallback system-ui. Feste rem-Skala, kein clamp.
- **Daten/Mono:** IBM Plex Mono für Zahlen, Scores, Handles, KPI-Werte,
  Tabellen-Header, Mikro-Labels (`tabular-nums`).
- Seitentitel 21px/650/-0.015em · Panel-Titel 13.5px/600 · Body 14px ·
  Tabellen-Header 9.5px Mono uppercase +0.09em (nur als Systembeschriftung).

## Signatur-Komponenten

- **LED-Meter** (`.meter`): Reachout-Score als 8 Segmente (3×12px, 2px Lücke)
  + Mono-Zahl. Ersetzt Score-Pillen.
- **LED** (`.led`): 6×6px, radius 1.5px (eckig!). Status- und Confidence-
  Anzeige mit dezentem Glow; `.led-run` blinkt bei laufenden Scans
  (steps(2), 1s).
- **Quellen-Kennung** (`.src`): Mono-Micro-Tag im Panel-Titel (GENIUS,
  YOUTUBE …) — Gerätebeschriftung, kein Eyebrow-Muster über Sektionen.
- **KPI-Leiste** (`.kpi-strip`): EIN Panel, Zellen durch Hairlines geteilt —
  kein Grid identischer Karten.
- **Segmented Control** (`.tabs`): eingesenkte Leiste, aktiver Tab
  Surface-2 + Volt-Text.
- **Chips** (`.chip`): eckig (2px radius), nie Pillenform.

## Geometrie & Material

Radii 2/4/6px, mehr nie. 1px-Hairlines statt Schatten. Korn-Overlay
(SVG-Noise, 3–4% Alpha) gegen digitale Flachheit. Nav-Aktiv = Surface +
Hairline + Volt-LED rechts (kein gefüllter Pill-Hintergrund).

## Motion

150–250 ms, `cubic-bezier(0.22,1,0.36,1)`, nur Zustandswechsel: Hover-
Background, Drawer-Slide (220ms), Toast-Entry, Press `scale(0.98)`.
Lauf-LED als einziger Loop. Vollständiger `prefers-reduced-motion`-Block.

## Verbote (aus Redesign gelernt)

Emoji als Icons · Purple/Blau-Gradient · Pillen-Badges · identische
KPI-Karten-Grids · Schatten als Standard · mehr als ein Akzent ·
runde Avatare-Ästhetik/weiche Radii · Ausrufezeichen in Meldungen.
