---
name: figma-to-component
description: >-
  Workflow for turning a Figma design into an accessible, tested component: inspect the design, extract tokens, map to existing components, build semantically, check visually and for accessibility, and get independent review. Invoke when a Figma link or frame is provided. Requires the official Figma MCP/plugin.
---

# Figma to Component

Prerequisite: the official Figma MCP or plugin is connected (authentication is manual: tell the user if it is missing).
1. **Inspect** the frame (design context, screenshot, metadata). Confirm scope with the user.
2. **Extract tokens** (variables): colors, type, spacing; map to the project's existing tokens/theme. **Reuse existing components**; do not duplicate.
3. **Plan** the component API and states (hover, focus, disabled, responsive) with `planner` if non-trivial.
4. **Build** semantic HTML first, then styles from tokens; match the project's stack (React/Next.js or Razor/ViewComponent).
5. **Responsive:** verify the breakpoints the design defines.
6. **Visual check:** Playwright screenshot vs the design export with a threshold; fix up to 3 iterations, then report remaining diffs. Pixel-perfect is not claimed.
7. **Accessibility:** axe checks, keyboard navigation, focus visibility, contrast, labels.
8. **Tests and independent review** (`typescript-reviewer`, `a11y-architect`).
Playwright/axe are project-local dependencies; do not install them globally. Commit, push and deploy as the git rule says: without asking, but {{MAK_ASK_WHERE}} commit, push and pull requests need the owner's yes.
