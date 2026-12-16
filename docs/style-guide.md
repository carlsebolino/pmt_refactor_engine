# Interface style guide

> **For:** designers, frontend contributors, reviewers, and AI coding agents changing the interface.
>
> **Source file:** make visual changes in `frontend/src/styles/main.scss`; do not edit generated
> files under `app/static/dist`.

This application uses a restrained, engineering-focused interface inspired by public Grundfos
visual characteristics. It is not an official Grundfos design system. Use the rules below when
adding pages or components so the application stays consistent and does not drift into a generic
marketing-site style.

## Typography and the Grundfos font

The repository does not load, bundle, or redistribute proprietary font files. Until an approved
font stylesheet is supplied, the interface uses Arial and Helvetica fallbacks.

Use one of these two methods to load a licensed Grundfos font from your approved CDN. Do not use
both, because that downloads the same stylesheet twice.

### Option 1: HTML link

1. Add the CDN's stylesheet `<link>` inside the `<head>` of `app/templates/base.html`, before the
   application stylesheet. Use the real URL supplied by your organization; do not commit tokens or
   private credentials in the URL.

An HTML link is preferred when possible because the browser can discover the font stylesheet before
it downloads the application CSS.

### Option 2: SCSS import

At the very top of `frontend/src/styles/main.scss`, replace the example URL in the commented font
CDN line and uncomment it:

```scss
@import url("https://your-approved-font-cdn.example/grundfos-font.css");
```

Keep this CSS import before every other rule. A CSS `@import` is convenient because the CDN location
and font-family selection live in one file, but it may start downloading slightly later than an
HTML link.

### Apply the family

With either loading method:

1. In `frontend/src/styles/main.scss`, change `--app-font-family` to the exact family name declared
   by the CDN stylesheet, followed by the existing fallbacks. For example:

   ```scss
   --app-font-family: "Your Approved Grundfos Font Family", arial, "Helvetica Neue", sans-serif;
   ```

2. Run `npm run check`, then inspect headings, navigation, buttons, and body text in both themes and
   at desktop and mobile widths.

The `--bs-body-font-family` Bootstrap variable points to `--app-font-family`, so the selected family
is inherited across Bootstrap components without repeating the font declaration.

## Approved PMT typography

The PMT application uses the supplied Grundfos TheSans files from `Grundfos_Design_Manual`:

- Regular: `GrundfosTheSans-Regular.woff2`, weight 400.
- Bold: `GrundfosTheSans-Bold.woff2`, weight 700.
- Italic: `GrundfosTheSans-Italic.ttf`, weight 400 italic.
- Extra Light: `GrundfosTheSans-ExtraLight.ttf`, weight 200.

Copies are maintained at `app/static/fonts/` for the Flask/Vite application. The CSS family name is
`GrundfosTheSans` and Arial/Helvetica are fallbacks only.

## Color

- Use dark navy for the application header and primary structural surfaces.
- Use Grundfos blue for links, text emphasis, and meaningful interactive states.
- Use green, yellow, and red only when they communicate status or feedback.
- Preserve sufficient contrast in both light and dark themes.
- Do not use gradients, glowing effects, or decorative color bands.

## Borders and separators

Borders are structural, not decorative.

- Use a thin neutral border to separate rows, sections, fields, or controls when spacing alone is
  insufficient.
- Do not add bright blue, cyan, or other accent-colored borders to headers, navigation, cards,
  sidebars, or content panels.
- Do not use a colored border as a page highlight or branding stripe.
- Functional control borders are allowed, but their hover and focus states must remain accessible
  and restrained.
- Prefer spacing, typography, and background contrast before adding another border.

## Layout and components

- Start with Bootstrap layout utilities and accessible components.
- Keep a clear information hierarchy, generous white space, compact type, and nearly square corners.
- Prefer flat sections and simple lists over floating cards or dashboard tiles.
- Avoid oversized marketing headlines, fake logos, decorative numbering, and unnecessary animation.
- Style state-changing navigation actions, such as sign out, as compact forms that match adjacent
  links. Keep the semantic POST form and CSRF token; visual consistency must not turn the action
  back into a GET link.
- Keep route-specific CSS small. Promote reusable patterns into a component module only when more
  than one page needs them.

## Accessibility and themes

- Preserve semantic headings, landmarks, labels, keyboard access, and visible focus indicators.
- Treat focus styling as functional feedback, not decorative border highlighting.
- Verify every new component in Bootstrap `light` and `dark` modes.
- Check the mobile layout before considering a visual change complete.

## PMT application shell

The PMT area uses a 244-pixel left sidebar, compact 72-pixel top bar, Dark Blue/Navy surfaces,
restrained panels, and neutral structural borders. The sidebar uses the approved blue logo in light
mode and white logo in dark mode. Theme control is icon-only and uses the approved moon and sun
assets. Development role switching and the portfolio, prioritization, and activity form filter
panels appear in the top bar, which remains visible while scrolling on all pages; temporary data is
disclosed beneath it.

Activity form section legends sit inside the padded section borders, aligned with the fields below.
Required-field asterisks use the Grundfos signal-red token in both themes.
Functions and divisions use checkbox multiselects with the same trigger styling as other form selects.
Portfolio and prioritization filters reuse these multiselects and the create form's linked purpose selectors.
The search filter combines its field selector and text input into one compact control, with a neutral selector segment.

The sidebar identity area shows the authenticated Entra user's name and available email or preferred
username, and otherwise shows the signed-out state. Long identity values wrap within the sidebar.

At narrow widths, navigation moves above the workspace and wraps to remain accessible. Portfolio
status text uses theme-specific green, orange, and red shades for on-track, challenged, and decision
required, while not-started text uses the default color.

Portfolio rows use a white surface in light mode, highlight in Ice Grey on hover or keyboard focus,
and link across the full row. Dark mode retains dark surfaces with a Dark Blue hover and focus state.
The Phase column uses a compact Mist Blue badge.
The portfolio activity overlay uses a compact, scrollable detail list and text-based lifecycle
stages, with a neutral border and a close control visible while scrolling.

The portfolio dashboard places a dual-handle month slider directly below the page banner, with a
centered label for its selected month range and a continuous step for every calendar month. Its
configurable charts use the application surface, theme-aware text, responsive sizing, and visible
data-table alternatives. Each chart can show activity counts or a financial measure. Financial
reporting uses stacked monthly or yearly bars, with division and initiating-function breakdowns;
values assigned to multiple divisions remain grouped as unallocated rather than being visually
apportioned. The slider is isolated beneath the sticky top bar so the open filter panel fully covers
both handles. Active record filters appear in a high-contrast amber summary inside the page banner
on the portfolio table, Dashboard, and Prioritization views. Create/edit and Mature Activity banners
use the same treatment to summarize visible-field filters without implying an activity count.
Summaries use complete relationship wording instead of generic “matching filters” text, and show
date bounds as “from [start] to [end].”

Mature Activity shows labelled lifecycle stages and groups the existing form sections in a compact
responsive grid. Its top-bar field filters match Create Activity, and missing or invalid fields use
functional red control borders alongside a textual readiness summary.

## Related guides

- [Project files in plain language](project-files.md)
- [Development and quality](development.md)
- [Architecture and scaling](architecture.md)
