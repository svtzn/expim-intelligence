import { ConnectionPanel, type ConnectionStatus } from "./connection";
import { lazy, Suspense, useState } from "react";
import { useQuery, useMutation } from "@tanstack/react-query";
import { ChevronRight, Lightbulb, Send, Sparkles } from "lucide-react";
import {
  api,
  labels,
  markets,
  query,
  pct,
  fmt,
  type Overview,
  type Filters,
  type Metrics,
} from "./api";
import type { Drill } from "./reports";

type Insight = {
  title: string;
  reason: string;
  evidence: string;
  action: string;
  product_id: number | null;
  marketplace: string | null;
};
export function Insights({
  filters,
  d,
  drill,
}: {
  filters: Filters;
  d: Overview;
  drill: Drill;
}) {
  const { data, error } = useQuery({
    queryKey: ["insights", filters],
    queryFn: () => api<Insight[]>("/analytics/insights" + query(filters)),
    retry: false,
  });
  return (
    <section>
      <h2 className="flex items-center gap-2">
        <Lightbulb className="text-blue-600" />
        Центр внимания
      </h2>
      {!data?.length && (
        <p className="muted mt-2">
          {error?.message ??
            (data
              ? "За этот период нет сигналов по заданным правилам."
              : "Проверяем показатели…")}
        </p>
      )}
      {data?.map((row, i) => (
        <button
          key={i}
          className="row"
          onClick={() =>
            drill(
              row.title,
              d.sales.filter(
                (s) =>
                  (!row.product_id || s.product_id === row.product_id) &&
                  (!row.marketplace || s.marketplace === row.marketplace),
              ),
              undefined,
              /остат|запас|склад/i.test(row.title),
              row.product_id ?? undefined,
            )
          }
        >
          <span className="text-left grow">
            <b>{row.title}</b>
            <span className="block my-1">
              {row.reason} {row.evidence}
            </span>
            <small>{row.action}</small>
          </span>
          <ChevronRight />
        </button>
      ))}
    </section>
  );
}

const parameters = {
  unit_price: "Цена продажи, ₽",
  unit_cost: "Закупочная цена, ₽",
  commission_rate: "Комиссия, %",
  logistics: "Логистика за шт., ₽",
  advertising: "Бюджет рекламы, ₽",
  quantity: "Объём продаж, шт.",
  target_margin: "Целевая маржа, %",
};
type Inputs = Record<keyof typeof parameters, string>;
type Scenario = {
  inputs: Inputs;
  baseline: Metrics;
  scenario: Metrics;
  delta: Metrics;
  percent: Metrics;
  target_price: string | null;
  assumptions: string[];
};
const calculate = (body: unknown) =>
  api<Scenario>("/simulation/calculate", body);
const metrics = ["revenue", "cogs", "expenses", "profit", "margin"] as const;
function ScenarioForm({
  initial,
  product_id,
  marketplace,
}: {
  initial: Scenario;
  product_id: number;
  marketplace: string;
}) {
  const [dirty, setDirty] = useState(false);
  const mutation = useMutation({
    mutationFn: calculate,
    onSuccess: () => setDirty(false),
  });
  const r = mutation.data ?? initial;
  return (
    <div className="grid gap-4 xl:grid-cols-[350px_minmax(0,1fr)]">
      <section>
        <h2 className="mb-5">Параметры сценария</h2>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            const values = Object.fromEntries(new FormData(e.currentTarget));
            mutation.mutate({
              ...values,
              quantity: Number(values.quantity),
              product_id,
              marketplace,
            });
          }}
          onReset={() => {
            mutation.reset();
            setDirty(false);
          }}
          onChange={() => setDirty(true)}
        >
          <fieldset
            className="grid grid-cols-2 gap-4"
            disabled={mutation.isPending}
          >
            {(Object.keys(parameters) as Array<keyof Inputs>).map((k) => (
              <label
                key={k}
                className={k === "target_margin" ? "col-span-2" : ""}
              >
                {parameters[k]}
                <input
                  type="number"
                  min={k === "quantity" ? 1 : 0}
                  required
                  name={k}
                  step={k === "quantity" ? 1 : "any"}
                  defaultValue={
                    initial.inputs[k] ?? (k === "target_margin" ? "25" : "")
                  }
                />
              </label>
            ))}
            <div className="col-span-2 flex gap-2">
              <button className="primary grow">Рассчитать</button>
              <button type="reset" className="control">
                Сбросить
              </button>
            </div>
          </fieldset>
        </form>
        {mutation.error && (
          <p className="mt-4" role="alert">
            {mutation.error.message}
          </p>
        )}
      </section>
      <div className="space-y-4">
        <section>
          <h2>Финансовый результат</h2>
          <p className="muted my-3">
            {dirty
              ? "Параметры изменены. Нажмите «Рассчитать», чтобы обновить результат."
              : "Сценарий не меняет операции и складские остатки."}
          </p>
          <div className={dirty ? "opacity-50" : ""}>
            {metrics.map((k, i) => (
              <div key={k}>
                {i === 0 && (
                  <div className="sim muted">
                    <span>Показатель</span>
                    <span>Факт</span>
                    <span>Сценарий</span>
                    <span>Разница</span>
                    <span>Изм., %</span>
                  </div>
                )}
                <div className="sim">
                  <span>{k === "margin" ? "Маржа" : labels[k]}</span>
                  <span>
                    {k === "margin" ? pct(r.baseline[k]) : fmt(r.baseline[k])}
                  </span>
                  <b>
                    {k === "margin" ? pct(r.scenario[k]) : fmt(r.scenario[k])}
                  </b>
                  <span>
                    {fmt(r.delta[k], k === "margin" ? " п. п." : " ₽")}
                  </span>
                  <span>{pct(r.percent[k])}</span>
                </div>
              </div>
            ))}
            <div className="blue p-4 mt-4 rounded-lg">
              Цена для маржи {pct(r.inputs.target_margin)}{" "}
              <b className="block text-lg">
                {r.target_price == null
                  ? "Недостижима при этих условиях"
                  : fmt(r.target_price)}
              </b>
            </div>
          </div>
        </section>
        <section>
          <h3>Допущения модели</h3>
          <ul className="list-disc ml-5 mt-3 space-y-2 muted">
            {r.assumptions.map((x) => (
              <li key={x}>{x}</li>
            ))}
          </ul>
        </section>
      </div>
    </div>
  );
}
export function Simulator({ d }: { d: Overview }) {
  const [product_id, setProduct] = useState(d.catalog[0]?.id);
  const [marketplace, setMarket] = useState("ozon");
  const { data, error } = useQuery({
    queryKey: ["baseline", product_id, marketplace],
    queryFn: () => calculate({ product_id, marketplace }),
    retry: false,
  });
  return (
    <>
      <div className="filters">
        <select
          aria-label="Товар"
          value={product_id}
          onChange={(e) => setProduct(Number(e.target.value))}
        >
          {d.catalog.map((p) => (
            <option key={p.id} value={p.id}>
              {p.name}
            </option>
          ))}
        </select>
        <select
          aria-label="Площадка"
          value={marketplace}
          onChange={(e) => setMarket(e.target.value)}
        >
          {Object.entries(markets).map(([v, n]) => (
            <option key={v} value={v}>
              {n}
            </option>
          ))}
        </select>
        <p className="muted">База сравнения — продажи за всё время.</p>
      </div>
      {data ? (
        <ScenarioForm
          key={product_id + marketplace}
          initial={data}
          product_id={product_id}
          marketplace={marketplace}
        />
      ) : (
        <section>{error?.message ?? "Загрузка данных…"}</section>
      )}
    </>
  );
}

const MarkdownAnswer = lazy(() => import("./MarkdownAnswer"));

type Answer = { answer: string; tools: { name: string; result: unknown }[] };
export function Assistant({ filters }: { filters: Filters }) {
  const [message, setMessage] = useState("");
  const { data, error } = useQuery({
    queryKey: ["assistant"],
    queryFn: () => api<ConnectionStatus>("/assistant/status"),
    retry: false,
  });
  const chat = useMutation({
    mutationFn: (message: string) =>
      api<Answer>("/assistant/chat", {
        message,
        ...Object.fromEntries(new URLSearchParams(query(filters))),
        product_id: filters.product_id ? Number(filters.product_id) : undefined,
      }),
  });
  return (
    <section>
      <h2 className="flex items-center gap-2">
        <Sparkles className="text-blue-600" />
        Анализ показателей
      </h2>
      {data && <ConnectionPanel profile={data} reset={() => chat.reset()} />}
      {!data?.enabled ? (
        <p className="mt-4">
          {error?.message ??
            (data
              ? "Подключите модель с поддержкой вызова инструментов. Отчёты и симулятор доступны без ключа."
              : "Проверка подключения…")}
        </p>
      ) : (
        <>
          <p className="muted mt-3">
            {data.model} · Каждый вопрос обрабатывается отдельно. Модель
            получает данные через инструменты. Сверяйте ответы с отчётами.
          </p>
          <div className="flex flex-wrap gap-2 my-5">
            {[
              "Из чего сложилась прибыль?",
              "Сравни маркетплейсы",
              "Какие товары менее прибыльны?",
            ].map((q) => (
              <button key={q} className="control" onClick={() => setMessage(q)}>
                {q}
              </button>
            ))}
          </div>
          <form
            className="flex gap-2"
            onSubmit={(e) => {
              e.preventDefault();
              chat.mutate(message.trim());
            }}
          >
            <input
              aria-label="Вопрос"
              className="grow"
              placeholder="Задайте вопрос о бизнесе"
              value={message}
              onChange={(e) => setMessage(e.target.value)}
            />
            <button
              className="primary"
              disabled={!message.trim() || chat.isPending}
            >
              <Send />
              Спросить
            </button>
          </form>
          {chat.error && (
            <p role="alert" className="mt-4">
              {chat.error.message}
            </p>
          )}
          {chat.isPending && <p className="muted my-4">Анализирую данные…</p>}
          {chat.data && (
            <div className="mt-6">
              <h3>{chat.variables}</h3>
              <Suspense
                fallback={<p className="muted my-4">Оформляем ответ…</p>}
              >
                <MarkdownAnswer answer={chat.data.answer} />
              </Suspense>
              {chat.data.tools.map((t, i) => (
                <details key={i}>
                  <summary className="cursor-pointer">
                    Источник · {t.name}
                  </summary>
                  <pre className="text-xs whitespace-pre-wrap break-all">
                    {JSON.stringify(t.result, null, 2)}
                  </pre>
                </details>
              ))}
            </div>
          )}
        </>
      )}
    </section>
  );
}
