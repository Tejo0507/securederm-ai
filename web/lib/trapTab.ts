/**
 * Keeps Tab and Shift+Tab on the buttons of a modal dialog, wrapping at either
 * end and pulling focus back in if it has strayed outside.
 */
export function trapTab(
  e: { key: string; shiftKey: boolean; preventDefault: () => void },
  dialog: HTMLElement | null,
): void {
  if (e.key !== "Tab" || !dialog) return;
  const buttons = dialog.querySelectorAll<HTMLElement>("button:not([disabled])");
  if (buttons.length === 0) return;
  const first = buttons[0];
  const last = buttons[buttons.length - 1];
  const outside = !dialog.contains(document.activeElement);
  if (e.shiftKey && (outside || document.activeElement === first)) {
    e.preventDefault();
    last.focus();
  } else if (!e.shiftKey && (outside || document.activeElement === last)) {
    e.preventDefault();
    first.focus();
  }
}
