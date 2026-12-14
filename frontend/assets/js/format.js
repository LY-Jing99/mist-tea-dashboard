export function formatCNY(yuan, { compact = true } = {}) {
  const n = Number(yuan);
  if (!Number.isFinite(n)) return "—";
  if (Math.abs(n) >= 10000 && compact) {
    return `${(n / 10000).toFixed(1)} 万`;
  }
  return n.toLocaleString("zh-CN", { minimumFractionDigits: 0, maximumFractionDigits: 2 });
}

export function formatInt(n) {
  const v = Number(n);
  if (!Number.isFinite(v)) return "—";
  return v.toLocaleString("zh-CN");
}

export function formatPct(ratio) {
  const v = Number(ratio);
  if (!Number.isFinite(v)) return "—";
  return `${(v * 100).toFixed(1)}%`;
}
