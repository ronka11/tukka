export const $ = (id: string) => document.getElementById(id)!;

/** Build an element from text only, so names from data sources can never inject HTML. */
export function el(tag: string, content: (Node | string)[] = [], attributes: Record<string, string> = {}): HTMLElement {
  const node = document.createElement(tag);
  for (const [name, value] of Object.entries(attributes)) node.setAttribute(name, value);
  node.append(...content);
  return node;
}

export const capital = (text: string) => text.charAt(0).toUpperCase() + text.slice(1);
