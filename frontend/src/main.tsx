import { Insights, Simulator, Assistant } from "./intelligence";
import { ImportDemo } from "./import-demo";
import { useState, useEffect } from "react";
import { createRoot } from "react-dom/client";
import {
  useQuery,
  QueryClientProvider,
  QueryClient,
} from "@tanstack/react-query";
import * as Dialog from "@radix-ui/react-dialog";
import {
  Calculator,
  Sparkles,
  LayoutDashboard,
  Package,
  ArrowLeftRight,
  Wallet,
  Plus,
  X,
  CalendarDays,
  ChevronLeft,
  ChevronRight,
  RotateCcw,
} from "lucide-react";
import {
  query,
  api,
  date,
  markets,
  type Filters,
  type Overview,
  type Metrics,
  type Sale,
} from "./api";
import {
  Journal,
  StockTable,
  Detail,
  OperationForm,
  Operations,
  Breakdown,
  type Operation,
} from "./operations";
import { Comparison, Charts, Kpis, type Drill } from "./reports";
import "@fontsource-variable/inter";
import "./style.css";

const pages = [
  "Обзор",
  "Товары",
  "Операции",
  "Финансы",
  "Симулятор",
  "ИИ-аналитик",
];
const icons = [
  LayoutDashboard,
  Package,
  ArrowLeftRight,
  Wallet,
  Calculator,
  Sparkles,
];
type Panel =
  | { title: string; view: "form" | "detail"; item?: Operation }
  | {
      title: string;
      view: "report";
      sales: Sale[];
      metrics?: Metrics;
      stock?: boolean;
      productId?: number;
    };
const empty = { date_from: "", date_to: "", product_id: "", marketplace: "" };
function App() {
  const [page, setPage] = useState(0);
  const [filters, setFilters] = useState<Filters>(empty);
  const [stack, setStack] = useState<Panel[]>([]);
  const [saved, setSaved] = useState(false);
  useEffect(() => {
    if (saved) {
      const timer = setTimeout(() => setSaved(false), 5000);
      return () => clearTimeout(timer);
    }
  }, [saved]);
  const panel = stack.at(-1);
  function show(p: Panel) {
    setStack((old) => [...old, p]);
  }
  const drill: Drill = (title, sales, metrics, stock, productId) =>
    show({ title, view: "report", sales, metrics, stock, productId });
  const open = (item: Operation) =>
    show({
      title:
        ("unit_price" in item ? "Продажа" : "Поступление") + " №" + item.id,
      view: "detail",
      item,
    });
  const {
    data: d,
    error,
    refetch,
    isFetching,
  } = useQuery({
    queryKey: ["overview", page === 4 ? empty : filters],
    queryFn: () =>
      api<Overview>(
        "/analytics/overview" + query(page === 4 ? empty : filters),
      ),
    retry: false,
  });
  const keyboardDate = {
    onKeyDown: (event: React.KeyboardEvent<HTMLInputElement>) => {
      if (/^(\d|Arrow\w+|Backspace|Delete)$/.test(event.key))
        event.currentTarget.parentElement?.classList.add("date-editing");
    },
    onPointerDown: (event: React.PointerEvent<HTMLInputElement>) =>
      event.currentTarget.parentElement?.classList.remove("date-editing"),
    onBlur: (event: React.FocusEvent<HTMLInputElement>) =>
      event.currentTarget.parentElement?.classList.remove("date-editing"),
  };
  const filter =
    (key: keyof Filters) =>
    (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) =>
      setFilters({ ...filters, [key]: e.target.value });
  return (
    <>
      <aside>
        <div className="logo">
          <svg viewBox="0 0 34 34" width="34">
            <rect width="34" height="34" rx="8" fill="#315de3" />
            <path
              d="M7 25l4-6h6l-4 6zm8 0 8-12h6l-8 12zm-8-9 5-7h11l-4 6h-6l-1 1z"
              fill="#fff"
            />
          </svg>
          <div>
            EXPIM<small>Intelligence</small>
          </div>
        </div>
        <nav>
          {pages.map((name, i) => {
            const Icon = icons[i];
            return (
              <button
                key={i}
                className={page === i ? "active" : ""}
                onClick={() => {
                  setPage(i);
                  window.scrollTo(0, 0);
                }}
              >
                <Icon />
                {name}
              </button>
            );
          })}
        </nav>
        <div className="mt-auto account">
          <span className="square blue">Э</span>{" "}
          <div>
            EXPIM<small>Рабочее пространство</small>
          </div>
        </div>
      </aside>
      <main>
        <header>
          <h1>{pages[page]}</h1>
          <button
            className="primary"
            disabled={!d}
            onClick={() => show({ title: "Новая операция", view: "form" })}
          >
            <Plus />
            Добавить операцию
          </button>
        </header>
        {page !== 4 && (
          <div className="filters">
            <div className="control">
              <CalendarDays />
              <label className="date-input">
                <span>
                  {filters.date_from
                    ? date(filters.date_from)
                    : "С начала учёта"}
                </span>
                <input
                  {...keyboardDate}
                  type="date"
                  aria-label="Начало периода"
                  value={filters.date_from}
                  onChange={filter("date_from")}
                />
              </label>
              —
              <label className="date-input">
                <span>
                  {filters.date_to ? date(filters.date_to) : "До конца учёта"}
                </span>
                <input
                  {...keyboardDate}
                  type="date"
                  aria-label="Конец периода"
                  value={filters.date_to}
                  onChange={filter("date_to")}
                />
              </label>
            </div>
            <select
              aria-label="Товар"
              value={filters.product_id}
              onChange={filter("product_id")}
            >
              <option value="">Все товары</option>
              {d?.catalog.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name}
                </option>
              ))}
            </select>
            <select
              aria-label="Площадка"
              value={filters.marketplace}
              onChange={filter("marketplace")}
            >
              <option value="">Все площадки</option>
              {Object.entries(markets).map(([v, n]) => (
                <option key={v} value={v}>
                  {n}
                </option>
              ))}
            </select>
            {query(filters) !== "?" && (
              <button className="control" onClick={() => setFilters(empty)}>
                <RotateCcw />
                Сбросить
              </button>
            )}
          </div>
        )}
        {error ? (
          <section role="alert">
            {error.message}
            <button className="control mt-2" onClick={() => refetch()}>
              Повторить запрос
            </button>
          </section>
        ) : !d ? (
          <section>Загрузка данных…</section>
        ) : (
          <>
            {isFetching && <progress className="fixed top-0 right-0" />}
            {page === 0 && (
              <>
                <Kpis d={d} drill={drill} />
                <Charts d={d} drill={drill} />
                <div className="grid gap-4 xl:grid-cols-2">
                  <Comparison d={d} drill={drill} />
                  <Comparison d={d} drill={drill} byMarket />
                </div>
                <Insights d={d} filters={filters} drill={drill} />
              </>
            )}
            {page === 4 && <Simulator d={d} />}
            {page === 5 && <Assistant filters={filters} key={query(filters)} />}
            {page === 1 && (
              <>
                <Comparison d={d} drill={drill} />
                <section>
                  <StockTable d={d} open={open} />
                </section>
              </>
            )}
            {page === 2 && (
              <>
                <Journal d={d} open={open} />
                <ImportDemo />
              </>
            )}
            {page === 3 && (
              <>
                <div className="split">
                  <section>
                    <h2 className="mb-3">Финансовый результат</h2>
                    <Breakdown m={d.summary} />
                    <p className="muted mt-4">
                      Прибыль = выручка − себестоимость по FIFO − расходы.
                      Налоги и общехозяйственные расходы не учитываются.
                    </p>
                  </section>
                  <Comparison d={d} drill={drill} byMarket />
                </div>
                <section>
                  <h2>Продажи за период</h2>
                  <Operations rows={d.sales} open={open} />
                </section>
              </>
            )}
          </>
        )}
      </main>
      {saved && <div role="status">Операция сохранена. Данные обновлены.</div>}
      <Dialog.Root open={!!panel} onOpenChange={(v) => !v && setStack([])}>
        <Dialog.Portal>
          <Dialog.Overlay className="overlay" />
          <Dialog.Content className="panel" aria-describedby={undefined}>
            <header>
              {stack.length > 1 && (
                <button
                  aria-label="Назад"
                  onClick={() => setStack(stack.slice(0, -1))}
                >
                  <ChevronLeft />
                </button>
              )}
              <Dialog.Title className="grow">{panel?.title}</Dialog.Title>
              <Dialog.Close aria-label="Закрыть">
                <X />
              </Dialog.Close>
            </header>
            {panel?.view === "form" && d && (
              <OperationForm
                catalog={d.catalog}
                initial={panel.item}
                onSave={() => {
                  setStack([]);
                  setSaved(true);
                  setFilters(empty);
                }}
              />
            )}
            {panel?.view === "detail" && panel.item && (
              <Detail
                item={panel.item}
                edit={() =>
                  show({
                    title: "Изменить операцию",
                    view: "form",
                    item: panel.item,
                  })
                }
              />
            )}
            {panel?.view === "report" &&
              (panel.stock && d ? (
                <StockTable d={d} open={open} productId={panel.productId} />
              ) : (
                <>
                  {panel.metrics && <Breakdown m={panel.metrics} />}
                  <h3 className="mt-6">Продажи</h3>
                  <Operations rows={panel.sales} open={open} />
                </>
              ))}
          </Dialog.Content>
        </Dialog.Portal>
      </Dialog.Root>
    </>
  );
}
createRoot(document.getElementById("root")!).render(
  <QueryClientProvider client={new QueryClient()}>
    <App />
  </QueryClientProvider>,
);
