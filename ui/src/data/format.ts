export const eur = (x: number) => {
  const a = Math.abs(x);
  const s = a >= 1000 ? `€${(a / 1000).toFixed(1)}k` : `€${a.toFixed(0)}`;
  return x < 0 ? `−${s}` : s;
};
export const signedEur = (x: number) => (x >= 0 ? `+${eur(x)}` : eur(x));
export const pct = (x: number, d = 1) => `${(x * 100).toFixed(d)}%`;
export const usd = (x: number) => `$${Math.round(x).toLocaleString("en-US")}`;
