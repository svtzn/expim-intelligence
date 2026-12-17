import { useState } from "react";
import { Settings2, KeyRound, CheckCircle2 } from "lucide-react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "./api";

const names: Record<string, string> = {
  lmstudio: "LM Studio · локально",
  ollama: "Ollama · локально",
  openai: "OpenAI",
  openrouter: "OpenRouter",
  deepseek: "DeepSeek",
  custom: "Другой OpenAI-совместимый API",
};
export type ConnectionStatus = {
  provider: string;
  enabled: boolean;
  source: "ui" | "env" | null;
  model: string | null;
  base_url: string | null;
};

export function ConnectionPanel({
  profile,
  reset,
}: {
  profile: ConnectionStatus;
  reset: () => void;
}) {
  const cache = useQueryClient();
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [confirm, setConfirm] = useState(false);
  const local = profile.source === "ui";
  const { data: urls } = useQuery({
    queryKey: ["providers"],
    queryFn: () => api<Record<string, string>>("/assistant/providers"),
  });
  const [provider, setProvider] = useState(
    local ? profile.provider : "lmstudio",
  );
  const [models, setModels] = useState<string[]>([]);
  const [model, setModel] = useState(local ? profile.model || "" : "");
  const [loading, setLoading] = useState(false);
  const onDevice = provider === "lmstudio" || provider === "ollama";
  async function discover(form: HTMLFormElement) {
    const body = new FormData(form);
    body.delete("model");
    setLoading(true);
    setError("");
    setConfirm(false);
    try {
      const data = await api<{ models: string[] }>(
        "/assistant/models",
        Object.fromEntries(body),
      );
      setModels(data.models);
      if (!data.models.length)
        setError("Список пуст. Установите чат-модель или введите ID вручную.");
      if (!data.models.includes(model))
        setModel(data.models.length === 1 ? data.models[0] : "");
    } catch (e) {
      setError(
        e instanceof Error ? e.message : "Не удалось загрузить список моделей",
      );
    } finally {
      setLoading(false);
    }
  }
  async function update(form?: HTMLFormElement) {
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const next = await api<ConnectionStatus>(
        "/assistant/connection",
        form ? Object.fromEntries(new FormData(form)) : undefined,
        form ? "PUT" : "DELETE",
      );
      cache.setQueryData(["assistant"], next);
      reset();
      setOpen(false);
      setConfirm(false);
      setNotice(
        form
          ? "Подключение проверено и сохранено."
          : next.enabled
            ? "Профиль удалён. Активны настройки сервера."
            : "Профиль удалён.",
      );
    } catch (e) {
      setError(
        e instanceof Error ? e.message : "Не удалось обновить настройки",
      );
    } finally {
      setBusy(false);
    }
  }
  return (
    <div className="connection">
      <div className="connection-bar">
        <span className="inline-flex items-center gap-2">
          {profile.enabled ? (
            <CheckCircle2 className="positive" />
          ) : (
            <KeyRound />
          )}
          {profile.enabled
            ? profile.model +
              " · " +
              (local ? names[profile.provider] : "настройки сервера")
            : "ИИ-аналитик не подключён"}
        </span>
        <button
          className={profile.enabled ? "control" : "primary"}
          disabled={busy || loading}
          onClick={() => {
            setOpen(!open);
            setModels([]);
            setModel(local ? profile.model || "" : "");
            setProvider(local ? profile.provider : "lmstudio");
            setConfirm(false);
            setNotice("");
            setError("");
          }}
        >
          <Settings2 />
          {open ? "Закрыть" : profile.enabled ? "Настроить" : "Подключить ИИ"}
        </button>
      </div>
      {notice && (
        <p className="positive mt-3" aria-live="polite">
          {notice}
        </p>
      )}
      {open && (
        <form
          autoComplete="off"
          className="mt-4"
          onSubmit={(e) => {
            e.preventDefault();
            void update(e.currentTarget);
          }}
        >
          <fieldset disabled={busy || loading} className="connection-fields">
            <label>
              Провайдер
              <select
                name="provider"
                value={provider}
                onChange={(event) => {
                  setProvider(event.target.value);
                  setModels([]);
                  setModel("");
                  setError("");
                  setConfirm(false);
                }}
              >
                {Object.entries(names).map(([id, label]) => (
                  <option key={id} value={id}>
                    {label}
                  </option>
                ))}
              </select>
            </label>
            <label>
              Адрес API
              {provider === "custom" ? (
                <input
                  required
                  type="url"
                  name="base_url"
                  defaultValue={
                    profile.provider === "custom" ? profile.base_url || "" : ""
                  }
                  placeholder="https://example.com/v1"
                  onChange={() => setModels([])}
                />
              ) : (
                <input readOnly value={urls?.[provider] || ""} />
              )}
            </label>
            <label>
              API-ключ{onDevice ? " (необязательно)" : ""}
              <input
                key={provider}
                required={!onDevice}
                name="api_key"
                type="password"
                autoComplete="new-password"
                maxLength={4096}
                placeholder={
                  onDevice ? "Если включена авторизация" : "Ключ провайдера"
                }
              />
            </label>
            <label>
              Модель
              {models.length > 0 ? (
                <select
                  name="model"
                  required
                  value={model}
                  onChange={(e) => setModel(e.target.value)}
                >
                  <option value="">Выберите модель</option>
                  {models.map((m) => (
                    <option key={m} value={m}>
                      {m}
                    </option>
                  ))}
                </select>
              ) : (
                <input
                  name="model"
                  required
                  maxLength={250}
                  value={model}
                  onChange={(e) => setModel(e.target.value)}
                  placeholder="ID модели или загрузите список"
                />
              )}
            </label>
            <div className="flex items-end">
              <button
                type="button"
                className="control"
                onClick={(e) => {
                  if (models.length) {
                    setModels([]);
                    return;
                  }
                  void discover(e.currentTarget.form!);
                }}
              >
                {models.length
                  ? "Ввести ID вручную"
                  : loading
                    ? "Загрузка…"
                    : "Загрузить модели"}
              </button>
            </div>
          </fieldset>
          <p className="muted mt-3">
            {provider === "lmstudio"
              ? "В LM Studio запустите сервер в разделе Developer. Загрузите список и выберите чат-модель с поддержкой инструментов."
              : provider === "ollama"
                ? "Запустите Ollama и выберите установленную модель с поддержкой инструментов."
                : "Используйте доверенный API. Провайдер может списать плату за проверку."}{" "}
            Проверка отправит тестовый запрос без отчёта.{" "}
            {onDevice
              ? "Первый запуск модели может занять несколько минут. "
              : ""}
            Профиль общий для пользователей этого сервера.
          </p>
          {error && (
            <p role="alert" className="mt-3">
              {error}
            </p>
          )}
          <div className="flex flex-wrap gap-3 mt-4">
            <button className="primary" disabled={busy || loading}>
              {busy ? "Подождите…" : "Проверить и сохранить"}
            </button>
            {local && (
              <button
                type="button"
                className="control negative"
                disabled={busy || loading}
                onClick={() => (confirm ? void update() : setConfirm(true))}
              >
                {confirm ? "Подтвердить удаление" : "Удалить профиль"}
              </button>
            )}
          </div>
        </form>
      )}
    </div>
  );
}
