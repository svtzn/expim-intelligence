import {
  ArrowUpRight,
  Boxes,
  ChartNoAxesCombined,
  ChevronRight,
  Coins,
  Percent,
  Box,
} from "lucide-react";
import {
  ResponsiveContainer,
  BarChart,
  CartesianGrid,
  XAxis,
  YAxis,
  Bar,
  Tooltip,
  Pie,
  PieChart,
  Cell,
} from "recharts";
import {
  fmt,
  pct,
  date,
  fields,
  labels,
  markets,
  type Overview,
  type Sale,
  type Metrics,
} from "./api";
import { MarketBadge } from "./operations";

export type Drill = (
  title: string,
  sales: Sale[],
  metrics?: Metrics,
  stock?: boolean,
  productId?: number,
) => void;
type Props = { d: Overview; drill: Drill };
export function Kpis({ d, drill }: Props) {
  const s = d.summary;
  const kpis = [
    {
      title: "Выручка",
      icon: ChartNoAxesCombined,
      value: fmt(s.revenue),
      caption: "Продаж: " + d.sales.length,
    },
    {
      title: "Прибыль",
      icon: Coins,
      value: fmt(s.profit),
      caption: "До налогов и общих расходов",
    },
    {
      title: "Маржинальность",
      icon: Percent,
      value: pct(s.margin),
      caption: "Прибыль / выручка",
    },
    {
      title: "Стоимость остатков",
      icon: Boxes,
      value: fmt(s.stock_value),
      caption: "Общий склад · " + s.stock_qty + " шт.",
    },
  ];
  return (
    <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
      {kpis.map(({ title, icon: Icon, value, caption }, i) => (
        <button
          className="card kpi"
          key={title}
          onClick={() => drill(title, d.sales, s, i === 3)}
        >
          <span className="flex items-center gap-2">
            <span
              className={"square " + ["blue", "green", "purple", "orange"][i]}
            >
              <Icon />
            </span>
            {title}
            <ArrowUpRight className="ml-auto arrow" />
          </span>
          <strong
            className={
              i === 1 ? (Number(s.profit) < 0 ? "negative" : "positive") : ""
            }
          >
            {value}
          </strong>
          <small>{caption}</small>
        </button>
      ))}
    </div>
  );
}

const colors = ["#315de3", "#23b79c", "#99afff"];
export function Charts({ d, drill }: Props) {
  const data = d.daily.map((r) => ({
    ...r,
    revenue: Number(r.revenue),
    profit: Number(r.profit),
  }));
  const costs = fields.map((k, i) => ({
    name: labels[k],
    value: Number(d.summary[k]),
    fill: colors[i],
  }));
  return (
    <div className="split">
      <section>
        <h2>Финансовая динамика</h2>
        <div className="flex gap-5 mt-3 pb-5 text-xs">
          {["Выручка", "Прибыль"].map((x, i) => (
            <span key={x}>
              <i style={{ background: colors[i] }} />
              {x}
            </span>
          ))}
        </div>
        <div className="h-[188px]">
          {data.length ? (
            <ResponsiveContainer width="100%" height="100%">
              <BarChart
                data={data}
                barGap={5}
                margin={{ top: 5, right: 3, bottom: 0, left: 0 }}
                onClick={(state) => {
                  const day = data.find((x) => x.date === state.activeLabel);
                  if (day)
                    drill(
                      date(day.date),
                      d.sales.filter((x) => x.date === day.date),
                      d.daily.find((x) => x.date === day.date),
                    );
                }}
              >
                <CartesianGrid
                  vertical={false}
                  stroke="#e4e9f1"
                  strokeDasharray="4 4"
                />
                <XAxis
                  dataKey="date"
                  tickFormatter={(v) => date(v).slice(0, 5)}
                  tickLine={false}
                  axisLine={false}
                  tickMargin={10}
                />
                <YAxis
                  width="auto"
                  tickFormatter={(v) => fmt(v)}
                  tickLine={false}
                  axisLine={false}
                  tickMargin={10}
                />
                <Tooltip
                  cursor={{ fill: "#f4f7fc" }}
                  content={({ active, payload }) => {
                    const day = payload?.[0]?.payload?.date;
                    const row = active && d.daily.find((r) => r.date === day);
                    if (!row) return null;
                    return (
                      <div className="chart-tip">
                        <strong>{date(row.date)}</strong>
                        <span>
                          <i style={{ background: colors[0] }} />
                          Выручка
                        </span>
                        <b>{fmt(row.revenue)}</b>
                        <span>
                          <i style={{ background: colors[1] }} />
                          Прибыль
                        </span>
                        <b>{fmt(row.profit)}</b>
                      </div>
                    );
                  }}
                />
                <Bar
                  dataKey="revenue"
                  name="Выручка"
                  fill={colors[0]}
                  maxBarSize={38}
                  radius={[4, 4, 0, 0]}
                  cursor="pointer"
                />
                <Bar
                  dataKey="profit"
                  name="Прибыль"
                  fill={colors[1]}
                  maxBarSize={38}
                  radius={[4, 4, 0, 0]}
                  cursor="pointer"
                />
              </BarChart>
            </ResponsiveContainer>
          ) : (
            <p className="empty">Нет продаж</p>
          )}
        </div>
      </section>
      <section>
        <h2>Структура расходов</h2>
        <div className="relative my-2">
          <PieChart width={160} height={138} className="mx-auto">
            <Pie
              data={costs}
              dataKey="value"
              innerRadius={49}
              outerRadius={66}
              startAngle={90}
              endAngle={-270}
              paddingAngle={1}
              stroke="none"
            >
              {costs.map((c) => (
                <Cell key={c.name} fill={c.fill} />
              ))}
            </Pie>
          </PieChart>
          <button
            className="absolute inset-0 w-full font-bold text-base"
            onClick={() => drill("Расходы", d.sales, d.summary)}
          >
            {fmt(d.summary.expenses)}
            <small>всего</small>
          </button>
        </div>
        {fields.map((k, i) => (
          <button
            className="expense"
            key={k}
            onClick={() =>
              drill(
                labels[k],
                d.sales.filter((s) => Number(s[k]) > 0),
              )
            }
          >
            <span>
              <i style={{ background: colors[i] }} />
              {labels[k]}
            </span>
            <b>{fmt(d.summary[k])}</b>
          </button>
        ))}
      </section>
    </div>
  );
}
export function Comparison({
  d,
  drill,
  byMarket = false,
}: { byMarket?: boolean } & Props) {
  const rows = byMarket ? d.marketplaces : d.products;
  return (
    <section>
      <h2>{byMarket ? "Маркетплейсы" : "Прибыльность товаров"}</h2>
      {rows.length ? (
        <div className="comparison">
          <div className="columns muted">
            <span>{byMarket ? "Площадка" : "Товар"}</span>
            <span>Выручка</span>
            <span>Прибыль</span>
            <span>Маржа</span>
            <span />
          </div>
          {rows.map((r) => {
            const market = "marketplace" in r;
            const title = market ? markets[r.marketplace] : r.name;
            return (
              <button
                className="columns"
                key={market ? r.marketplace : r.product_id}
                onClick={() =>
                  drill(
                    title,
                    d.sales.filter((s) =>
                      market
                        ? s.marketplace === r.marketplace
                        : s.product_id === r.product_id,
                    ),
                    r,
                  )
                }
              >
                {market ? (
                  <MarketBadge code={r.marketplace} />
                ) : (
                  <span className="flex items-center gap-2">
                    <span className="square">
                      <Box />
                    </span>
                    {title}
                  </span>
                )}
                <span>{fmt(r.revenue)}</span>
                <b className={Number(r.profit) < 0 ? "negative" : "positive"}>
                  {fmt(r.profit)}
                </b>
                <span>{pct(r.margin)}</span>
                <ChevronRight />
              </button>
            );
          })}
        </div>
      ) : (
        <p className="empty">Нет продаж за этот период</p>
      )}
    </section>
  );
}
