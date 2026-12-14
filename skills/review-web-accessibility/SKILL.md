---
name: review-web-accessibility
description: Use when you write or review HTML, CSS or a front-end component and must check that people using a keyboard or a screen reader can use it.
---

# Reviewing a web page for accessibility

Go through the page without a mouse first; most problems show up there.

1. Keyboard: every control can be reached with Tab, in an order that follows the page, and the
   focused control is visibly marked. Nothing traps the focus except an open dialog, and Escape
   closes that.
2. Names: every button, link and form field has a text name. An icon-only button needs an
   aria-label. A field needs a label element that points to it, not only a placeholder.
3. Structure: one h1, headings that do not skip levels, lists marked up as lists, and landmark
   elements (header, nav, main, footer) instead of bare div elements.
4. Images: informative images have alt text that says what they show; decorative ones have an
   empty alt attribute.
5. Colour: text contrast of at least 4.5 to 1, and no information carried by colour alone.
6. Motion: animations stop when the user asks for reduced motion.
7. Errors: a form error is written as text next to its field and announced to screen readers.

Use a native element (button, a, input) before adding roles to a div.
