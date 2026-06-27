const CATEGORY_EMOJI: Record<string, string> = {
  coffee: '☕️',
  food: '🍜',
  study: '📚',
  sports: '🏀',
  outdoors: '🌲',
  games: '🎲',
  music: '🎧',
  arts: '🎨',
  wellness: '🧘',
  other: '✨',
};

export function categoryEmoji(c: string): string {
  return CATEGORY_EMOJI[c] ?? '✨';
}

export function whenLabel(iso: string): string {
  const d = new Date(iso);
  const now = new Date();
  const diffMs = d.getTime() - now.getTime();
  const mins = Math.round(diffMs / 60000);
  if (mins < 0) return 'ended';
  if (mins < 60) return `in ${mins}m`;
  const hours = Math.round(mins / 60);
  if (hours < 24) return `in ${hours}h`;
  const days = Math.round(hours / 24);
  return `in ${days}d`;
}

export function clockLabel(iso: string): string {
  return new Date(iso).toLocaleString(undefined, {
    weekday: 'short',
    hour: 'numeric',
    minute: '2-digit',
  });
}

export function timeAgo(iso: string): string {
  const mins = Math.round((Date.now() - new Date(iso).getTime()) / 60000);
  if (mins < 1) return 'now';
  if (mins < 60) return `${mins}m`;
  const h = Math.round(mins / 60);
  if (h < 24) return `${h}h`;
  return `${Math.round(h / 24)}d`;
}
