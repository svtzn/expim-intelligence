export const markets = { ozon: "Ozon", wb: "Wildberries" };
export type Market = keyof typeof markets;
export const labels = {
  revenue: "Выручка",
  cogs: "Себестоимость",
  commission: "Комиссии",
  logistics: "Логистика",
  advertising: "Реклама",
  expenses: "Расходы",
  profit: "Прибыль",
  margin: "Маржинальность",
};
export type Metric = keyof typeof labels;
export type Money = string;
export type Metrics = Record<Exclude<Metric, "margin">, Money> & {
  margin: Money | null;
};
export type Product = { id: number; name: string; sku: string };
type Movement = {
  id: number;
  date: string;
  product_id: number;
  name: string;
  quantity: number;
};
export type Receipt = Movement & { unit_cost: Money };
export type Sale = Movement &
  Metrics & {
    unit_price: Money;
    marketplace: Market;
    allocations: {
      batch_id: number;
      date: string;
      quantity: number;
      unit_cost: Money;
    }[];
  };
export type Stock = Receipt & { remaining: number; value: Money };
export type Overview = {
  summary: Metrics & { stock_qty: number; stock_value: Money };
  products: (Metrics & { name: string; product_id: number })[];
  marketplaces: (Metrics & { marketplace: Market })[];
  daily: (Metrics & { date: string })[];
  catalog: Product[];
  receipts: Receipt[];
  sales: Sale[];
  inventory: Stock[];
};
export type Filters = {
  date_from: string;
  date_to: string;
  product_id: string;
  marketplace: string;
};
export const query = (f: Filters) =>
  "?" + new URLSearchParams(Object.entries(f).filter(([, v]) => v));
export async function api<T>(
  url: string,
  body?: unknown,
  method = body ? "POST" : "GET",
): Promise<T> {
  const res = await fetch("/api/v1" + url, {
    method,
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(
      typeof err.detail === "string"
        ? err.detail
        : res.status === 422
          ? "Проверьте значения полей."
          : "Не удалось получить данные. Проверьте подключение к API.",
    );
  }
  return res.status === 204 ? (undefined as T) : res.json();
}
export function fmt(value: unknown, unit = " ₽") {
  if (value == null) return "—";
  return (
    new Intl.NumberFormat("ru-RU", { maximumFractionDigits: 2 })
      .format(String(value) as unknown as number)
      .replace(/^(\-?\d)(\d{3})(?=,|$)/, "$1 $2") + unit
  );
}
export const pct = (value: unknown) => fmt(value, " %");
export const date = (value: string) => value.split("-").reverse().join(".");
export const fields = ["commission", "logistics", "advertising"] as const;
