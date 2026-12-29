/** "out_of_memory" becomes "Out of memory". */
export function words(name: string): string {
  const text = name.replaceAll("_", " ");
  return text.charAt(0).toUpperCase() + text.slice(1);
}

export function ago(time: string, now = Date.now()): string {
  const minutes = Math.floor((now - Date.parse(time)) / 60_000);
  if (minutes < 1) return "just now";
  if (minutes < 60) return `${minutes} min ago`;
  if (minutes < 48 * 60) return `${Math.floor(minutes / 60)} h ago`;
  return `${Math.floor(minutes / 60 / 24)} days ago`;
}

export function minutesLeft(time: string, now = Date.now()): number {
  return Math.max(0, Math.ceil((Date.parse(time) - now) / 60_000));
}

export function percent(share: number): string {
  return `${Math.round(share * 100)}%`;
}
