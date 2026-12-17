import { useState } from "react";
import { useQuery, useQueryClient, useMutation } from "@tanstack/react-query";
import { RefreshCw, ChevronDown, Undo2 } from "lucide-react";
import { api, fmt } from "./api";

type Values = { logistics: string; profit: string };
type Change = {
  sale_id: number;
  reason: string;
  before: Values;
  after: Values;
};
type Preview = Change & {
  changed: boolean;
  external_id: string;
  history: (Change & { created_at: string })[];
};
const path = "/integrations/demo";

function Difference({ record }: { record: Change }) {
  return (
    <div className="flex flex-wrap gap-x-6 gap-y-1 py-2">
      <span>
        Логистика{" "}
        <b>
          {fmt(record.before.logistics)} → {fmt(record.after.logistics)}
        </b>
      </span>
      <span>
        Прибыль{" "}
        <b>
          {fmt(record.before.profit)} → {fmt(record.after.profit)}
        </b>
      </span>
    </div>
  );
}
function PreviewForm() {
  const [restore, setRestore] = useState(false);
  const client = useQueryClient();
  const { data, error, refetch } = useQuery({
    queryKey: ["demo", restore],
    queryFn: () => api<Preview>(path + (restore ? "?restore=true" : "")),
    retry: false,
  });
  const run = useMutation({
    mutationFn: () => api<Preview>(path, restore ? { restore: true } : {}),
    onSuccess: async () => {
      await client.invalidateQueries();
    },
  });
  return (
    <>
      <p className="muted mt-3">
        Корректировка одной демонстрационной продажи за прошлый период. Фильтры
        отчёта здесь не применяются. Изменения попадут в реальные показатели
        прототипа.
      </p>
      <div className="switch my-4">
        {["Импорт из Ozon", "Возврат к исходному тарифу"].map((item, i) => (
          <button
            key={i}
            className={restore === !!i ? "on" : ""}
            disabled={run.isPending}
            onClick={() => {
              run.reset();
              setRestore(!!i);
            }}
          >
            {item}
          </button>
        ))}
      </div>
      {error ? (
        <p role="alert">
          {error.message}
          <button className="control" onClick={() => refetch()}>
            Повторить запрос
          </button>
        </p>
      ) : data ? (
        <>
          <div className="blue p-4 rounded-lg mb-4">
            <h3>
              Предпросмотр · Продажа №{data.sale_id} · {data.external_id}
            </h3>
            <p className="mt-1">{data.reason}</p>
            <Difference record={data} />
            {!data.changed && (
              <p>Значения совпадают. Повторный импорт не создаст дубликат.</p>
            )}
          </div>
          <button
            className="primary"
            disabled={run.isPending}
            onClick={() => run.mutate()}
          >
            {restore ? <Undo2 /> : <RefreshCw />}
            {run.isPending
              ? "Обработка…"
              : restore
                ? "Подтвердить восстановление"
                : data.changed
                  ? "Подтвердить импорт"
                  : "Повторить импорт"}
          </button>
          {run.error && <p role="alert">{run.error.message}</p>}
          {run.isSuccess && (
            <div aria-live="polite" className="mt-4 positive">
              {run.data.changed ? (
                <>
                  <b>Данные обновлены</b>
                  <Difference record={run.data} />
                </>
              ) : (
                "Изменений нет. Дубликат не создан."
              )}
            </div>
          )}
          <h3 className="mt-6">История синхронизации</h3>
          {!data.history.length && (
            <p className="muted mt-2">Изменений пока не было.</p>
          )}
          {data.history.map((item, i) => (
            <div key={i} className="border-t border-slate-200 mt-3 pt-3">
              <small>{new Date(item.created_at).toLocaleString("ru-RU")}</small>
              {item.reason}
              <Difference record={item} />
            </div>
          ))}
        </>
      ) : (
        <p>Загрузка предпросмотра…</p>
      )}
    </>
  );
}

export function ImportDemo() {
  const [open, setOpen] = useState(false);
  return (
    <section>
      <button
        className="flex items-center w-full text-left gap-2 font-semibold"
        aria-expanded={open}
        onClick={() => setOpen(!open)}
      >
        <RefreshCw /> Демо-синхронизация Ozon{" "}
        <ChevronDown className={"ml-auto " + (open ? "rotate-180" : "")} />
      </button>
      {open && <PreviewForm />}
    </section>
  );
}
