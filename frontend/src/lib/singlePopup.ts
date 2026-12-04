interface Removable {
  remove: () => void;
}

/** Holds at most one open popup. */
export function singlePopup() {
  let open: Removable | null = null;
  return {
    show(next: Removable) {
      open?.remove();
      open = next;
    },
    clear() {
      open?.remove();
      open = null;
    },
  };
}
