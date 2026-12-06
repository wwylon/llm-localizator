// Attribute-selector lists are developer wiring, not UI copy (dogfood a11y.js).
const ERR_SEL = '[class*="-err"], [class*="-msg"]';
document.querySelectorAll(ERR_SEL);
