export function formatMoney(value: unknown): string {
  const amount = typeof value === "number" ? value : Number(value);
  return new Intl.NumberFormat("en-BD", {
    style: "currency",
    currency: "BDT",
    minimumFractionDigits: 2,
  }).format(Number.isFinite(amount) ? amount : 0);
}
