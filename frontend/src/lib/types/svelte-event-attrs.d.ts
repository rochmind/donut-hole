declare namespace svelteHTML {
  interface HTMLAttributes<T> {
    onClick?: (event: MouseEvent) => void;
    onChange?: (event: Event) => void;
  }
}
