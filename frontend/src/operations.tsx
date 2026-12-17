import { useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import {
  Pencil,
  ArrowDownLeft,
  ArrowUpRight,
  ChevronRight,
} from "lucide-react";
import {
  api,
  labels,
  fmt,
  fields,
  markets,
  date,
  pct,
  type Sale,
  type Receipt,
  type Product,
  type Overview,
  type Metrics,
} from "./api";

export function MarketBadge({ code }: { code: keyof typeof markets }) {
  return (
    <span className="inline-flex items-center gap-2">
      <b className={"badge " + code}>{code === "wb" ? "WB" : "O"}</b>
      {markets[code]}
    </span>
  );
}

export type Operation = Receipt | Sale;
export function OperationForm({
  catalog,
  onSave,
  initial,
}: {
  catalog: Product[];
  onSave: () => void;
  initial?: Operation;
}) {
  const [sale, setSale] = useState(initial ? "unit_price" in initial : true);
  const client = useQueryClient();
  const save = useMutation({
    mutationFn: (body: unknown) =>
      api(
        (sale ? "/sales" : "/receipts") + (initial ? "/" + initial.id : ""),
        body,
        initial ? "PATCH" : "POST",
      ),
    onSuccess: async () => {
      await client.invalidateQueries();
      onSave();
    },
  });
  const old = initial && "unit_price" in initial ? initial : undefined;
  const today = new Date().toLocaleDateString("sv-SE", {
    timeZone: "Europe/Moscow",
  });
  return (
    <form
      onSubmit={(e) => {
        e.preventDefault();
        const body = Object.fromEntries(new FormData(e.currentTarget));
        save.mutate({
          ...body,
          quantity: Number(body.quantity),
          product_id: Number(body.product_id),
        });
      }}
    >
      {!initial && (
        <div className="switch mb-6">
          {["Продажа", "Поступление"].map((item, i) => (
            <button
              type="button"
              key={item}
              disabled={save.isPending}
              className={sale === !i ? "on" : ""}
              onClick={() => {
                save.reset();
                setSale(!i);
              }}
            >
              {item}
            </button>
          ))}
        </div>
      )}
      <fieldset disabled={save.isPending} className="grid grid-cols-2 gap-4">
        <label className="col-span-2">
          Товар
          <select required name="product_id" defaultValue={initial?.product_id}>
            {catalog
              .filter((p) => !initial || p.id === initial.product_id)
              .map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name} · {p.sku}
                </option>
              ))}
          </select>
        </label>
        <label className={sale ? "" : "col-span-2"}>
          Дата
          <input
            type="date"
            name="date"
            required
            defaultValue={initial?.date || today}
          />
        </label>
        {sale && (
          <label>
            Площадка
            <select name="marketplace" defaultValue={old?.marketplace}>
              {Object.entries(markets).map(([v, n]) => (
                <option key={v} value={v}>
                  {n}
                </option>
              ))}
            </select>
          </label>
        )}
        <label>
          Количество, шт.
          <input
            required
            type="number"
            min={1}
            name="quantity"
            defaultValue={initial?.quantity ?? 1}
          />
        </label>
        <label>
          Цена за единицу, ₽
          <input
            key={String(sale)}
            required
            type="number"
            min={0}
            step="0.01"
            name={sale ? "unit_price" : "unit_cost"}
            defaultValue={
              old?.unit_price ??
              (initial && "unit_cost" in initial
                ? initial.unit_cost
                : undefined)
            }
          />
        </label>
        {sale && (
          <>
            <h3 className="col-span-2 mt-4">Расходы на всю продажу</h3>
            {fields.map((k) => (
              <label key={k}>
                {labels[k]}, ₽
                <input
                  name={k}
                  type="number"
                  required
                  min={0}
                  step="0.01"
                  defaultValue={old?.[k] ?? 0}
                />
              </label>
            ))}
          </>
        )}
      </fieldset>
      <p className="muted my-6">
        После сохранения система пересчитает себестоимость и остатки с учётом
        даты операции.
      </p>
      {save.error && <p role="alert">{save.error.message}</p>}
      <button disabled={save.isPending} className="primary w-full">
        {save.isPending
          ? "Сохранение…"
          : initial
            ? "Сохранить изменения"
            : "Добавить операцию"}
      </button>
    </form>
  );
}

export function Breakdown({ m }: { m: Metrics }) {
  return (
    <dl>
      {(Object.keys(labels) as Array<keyof Metrics>).map((k) => (
        <div
          key={k}
          className={
            "line " +
            (fields.some((f) => f === k) ? "pl-4 muted" : "font-semibold")
          }
        >
          <dt>{labels[k]}</dt>
          <dd>{k === "margin" ? pct(m[k]) : fmt(m[k])}</dd>
        </div>
      ))}
    </dl>
  );
}

export function Detail({ item, edit }: { item: Operation; edit: () => void }) {
  return (
    <>
      <div className="flex items-center justify-between">
        <h3>{item.name}</h3>
        {date(item.date)}
      </div>
      {"unit_price" in item ? (
        <>
          <div className="line">
            <MarketBadge code={item.marketplace} />
            {item.quantity} шт. × {fmt(item.unit_price)}
          </div>
          <Breakdown m={item} />
          <h3 className="mt-7 mb-2">Списание партий по FIFO</h3>
          {item.allocations.map((a) => (
            <div key={a.batch_id} className="line">
              <span>
                Партия №{a.batch_id} от {date(a.date)}
              </span>
              {a.quantity} шт. × {fmt(a.unit_cost)}
            </div>
          ))}
        </>
      ) : (
        <div className="line">
          Закупка
          <span>
            {item.quantity} шт. × {fmt(item.unit_cost)}
          </span>
        </div>
      )}
      <button className="control w-full mt-6" onClick={edit}>
        <Pencil /> Изменить операцию
      </button>
    </>
  );
}
export function Operations({
  rows,
  open,
}: {
  rows: Operation[];
  open: (row: Operation) => void;
}) {
  return rows.length ? (
    <div>
      {rows.map((row) => {
        const sale = "unit_price" in row;
        return (
          <button
            key={String(sale) + row.id}
            className="row"
            onClick={() => open(row)}
          >
            <span className={"square " + (sale ? "blue" : "green")}>
              {sale ? <ArrowUpRight /> : <ArrowDownLeft />}
            </span>
            <span className="grow text-left">
              {row.name}
              <small>
                {sale ? "Продажа · " + markets[row.marketplace] : "Поступление"}{" "}
                · {date(row.date)}
              </small>
            </span>
            <span className="text-right">
              {row.quantity} шт.
              <small>по {fmt(sale ? row.unit_price : row.unit_cost)}</small>
            </span>
            <ChevronRight />
          </button>
        );
      })}
    </div>
  ) : (
    <p className="empty">Нет операций за этот период</p>
  );
}
export function Journal({
  d,
  open,
}: {
  d: Overview;
  open: (row: Operation) => void;
}) {
  const [tab, setTab] = useState(0);
  return (
    <section>
      <div className="switch">
        {["Все операции", "Продажи", "Поступления"].map((item, i) => (
          <button
            key={i}
            className={tab === i ? "on" : ""}
            onClick={() => setTab(i)}
          >
            {item}
          </button>
        ))}
      </div>
      {tab !== 1 && (
        <p className="muted mt-4">
          Поступления относятся к общему складу обеих площадок.
        </p>
      )}
      <Operations
        rows={[
          ...(tab === 2 ? [] : d.sales),
          ...(tab === 1 ? [] : d.receipts),
        ].sort((a, b) => b.date.localeCompare(a.date) || b.id - a.id)}
        open={open}
      />
    </section>
  );
}

export function StockTable({
  d,
  open,
  productId,
}: {
  d: Overview;
  open: (row: Operation) => void;
  productId?: number;
}) {
  const rows = d.inventory.filter(
    (b) => !productId || productId === b.product_id,
  );
  return (
    <>
      <h3>Остатки по партиям</h3>
      <p className="muted my-3">
        Общий склад на конец периода, независимо от площадки и начала периода.
        Выберите партию для просмотра поступления.
      </p>
      {rows.length ? (
        rows.map((r) => (
          <button className="row" key={r.id} onClick={() => open(r)}>
            <span className="grow text-left">
              {r.name} · №{r.id}
              <small>от {date(r.date)}</small>
            </span>
            <span className="text-right">
              {fmt(r.value)}
              <small>
                {r.remaining} шт. по {fmt(r.unit_cost)}
              </small>
            </span>
            <ChevronRight />
          </button>
        ))
      ) : (
        <p className="empty">Нет партий</p>
      )}
    </>
  );
}
