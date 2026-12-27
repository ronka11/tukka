export const RANGES = ['1y', '3y', '5y', 'max'] as const;
export type Range = (typeof RANGES)[number];

export interface SeriesInfo {
  id: string;
  name: string;
  label: string;
  unit: string;
  source: string;
  source_url: string;
  last_month: string;
}

export interface Point {
  month: string; // YYYY-MM
  a: number | null;
  b: number | null;
}

export interface Comparison {
  a: SeriesInfo;
  b: SeriesInfo;
  range: Range;
  points: Point[];
  level_correlation: number | null;
  change_correlation: number | null;
  verdict: { kind: string; joke: string; fact: string };
}

export async function fetchSeries(): Promise<SeriesInfo[]> {
  const response = await fetch('/api/series');
  return response.ok ? response.json() : [];
}

export async function fetchComparison(b: string, range: Range, signal: AbortSignal): Promise<Comparison> {
  const query = new URLSearchParams({ b, range });
  const response = await fetch(`/api/compare?${query}`, { signal });
  if (response.ok) return response.json();
  const body = await response.json().catch(() => null);
  throw new Error(typeof body?.detail === 'string' ? body.detail : 'The server could not load this comparison.');
}
