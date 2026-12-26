# HopMail landing page — images

Every visual needed to build the landing page designed in Figma
(**Email Classifier and Routing System → page "Landing Page 2"**), in dark and light.
Text, buttons, cards and the routing-log window are **not** images: build them in HTML/CSS
(see `previews/` for how they look).

```
images/
├─ brand/         logo, mark, wordmark (SVG)
├─ hero/          bunny ears, envelope, envelope pocket (SVG)
├─ icons/         "Built for" icons, fact-card icons, social placeholder (SVG, currentColor)
├─ backgrounds/   globes, security rings (transparent PNG) + noise tiles (PNG)
└─ previews/      full-page and per-section screenshots, dark and light (reference only)
```

## Naming

| Suffix | Use on |
|---|---|
| `-dark` | the dark page (`#000` background) |
| `-light` | the light page (`#FFF` background) |
| `-ink` / `-paper` | mark with a black tile / a white tile — pick whichever contrasts with what's behind it |
| *(none)* | icons drawn in `currentColor`: one file for both themes, coloured by the CSS `color` |

Pink `#FF7A9A` is the only accent (inner ears, logo). Everything else is black/white/grey.

## Where each file goes

| Section | Files |
|---|---|
| **Nav** | `brand/hopmail-logo-{dark,light}.svg` (122 × 35) |
| **Hero** | `backgrounds/hero-globe-{dark,light}.png` (1440 × 940, full-bleed, includes the bottom fade) · `hero/ears-*.svg` (300 × 200 at x 570, y 262, behind the card) · `hero/envelope-pocket-*.svg` (480 × 60 at 480, 420) · `hero/envelope-*.svg` (480 × 330 at 480, 450). The "HOPMAIL · ROUTED" label, incoming-mail card, routed sheets and address dots are HTML. |
| **Built for** | `icons/built-for/*.svg` (20 × 20): gmail, google-workspace, llama, encrypted, role-based-access, never-forwards-twice |
| **Facts** | `backgrounds/facts-wire-globe-{dark,light}.png` (1440 × 760, behind the cards) · `icons/facts/*.svg` (36 × 36): polling-15s, confidence-070, attachments-18mb, retries-5x |
| **Why HopMail banner** | `brand/hopmail-mark-ink.svg` on the white (dark-theme) banner · `brand/hopmail-mark-paper.svg` on the black (light-theme) banner (77 × 77) |
| **Routing log** | `backgrounds/noise-tile-{dark,light}.png` (96 × 96) tiled over `#1F1F1F` (dark) / `#F4F4F5` (light) |
| **Security** | `backgrounds/security-rings-{dark,light}.png` (1440 × 860, right side, the "@" rings) |
| **Footer** | `brand/hopmail-mark-*.svg` (53 × 53) + `brand/hopmail-wordmark-{dark,light}.svg` (156 × 62) · `icons/social-placeholder.svg` (18 × 18, swap for real icons later) |

## Using them

```css
/* Routing-log section background */
.routing-log { background: #1f1f1f url("/images/backgrounds/noise-tile-dark.png") repeat; }
.light .routing-log { background: #f4f4f5 url("/images/backgrounds/noise-tile-light.png") repeat; }
```

```jsx
// Theme-aware icon: colour comes from CSS
<img src="/images/icons/built-for/gmail.svg" alt="" />            // as an image (stays grey)
// or inline the SVG / use it as a CSS mask to inherit `color`
```

- Decorative images get `alt=""` / `aria-hidden="true"`.
- The PNG backgrounds are 1× (1440 px wide). For very large screens, scale them with `background-size: cover`.
- To serve them from the React app, copy (or symlink) this folder to `frontend/public/images/`.

## Source

Exported from Figma on 5 Dec 2026 (SVG vectors, original image fills and transparent renders).
The landing page spec is in the claude.ai project doc **hopmail-landing-page-spec.md**.
If the design changes, re-export from the same frames rather than editing these files by hand.
