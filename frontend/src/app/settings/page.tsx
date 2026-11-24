"use client";

import { useCallback, useEffect, useState } from "react";
import { api } from "@/lib/api";
import type { LlmSettings, UsageStats } from "@/lib/types";

const inputCls = "mt-0.5 w-full rounded border border-gray-300 px-2 py-1.5 text-sm";

export default function SettingsPage() {
  const [settings, setSettings] = useState<LlmSettings | null>(null);
  const [usage, setUsage] = useState<UsageStats | null>(null);
  const [app, setApp] = useState<{ ai_review_auto: boolean; ai_review_threshold: number } | null>(
    null,
  );
  const [apiKey, setApiKey] = useState("");
  const [saving, setSaving] = useState(false);
  const [testing, setTesting] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(() => {
    api.settings.getLlm().then(setSettings).catch((e) => setError(e.message));
    api.settings.usage().then(setUsage).catch(() => {});
    api.settings.getApp().then(setApp).catch(() => {});
  }, []);

  useEffect(() => load(), [load]);

  const save = async () => {
    if (!settings) return;
    setSaving(true);
    setMsg(null);
    setError(null);
    try {
      const s = await api.settings.updateLlm({
        base_url: settings.base_url,
        model: settings.model,
        temperature: settings.temperature,
        price_input_per_1m: settings.price_input_per_1m,
        price_output_per_1m: settings.price_output_per_1m,
        api_key: apiKey || undefined,
      });
      setSettings(s);
      setApiKey("");
      setMsg("已保存");
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setSaving(false);
    }
  };

  const test = async () => {
    setTesting(true);
    setMsg(null);
    setError(null);
    try {
      const r = await api.settings.testLlm();
      setMsg(r.ok ? `✓ ${r.message}` : `✗ ${r.message}`);
      load();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setTesting(false);
    }
  };

  const clearUsage = async () => {
    if (!confirm("清空所有用量记录？")) return;
    await api.settings.clearUsage();
    load();
  };

  const updateApp = async (patch: Record<string, unknown>) => {
    try {
      const r = await api.settings.updateApp(patch);
      setApp(r);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  };

  if (!settings) return <p className="text-sm text-gray-400">加载中…</p>;

  return (
    <div className="max-w-3xl">
      <h1 className="text-2xl font-bold">设置</h1>
      <p className="mt-1 text-sm text-gray-500">配置模型 API，查看 token 用量与花费。</p>

      {error && <p className="mt-3 rounded bg-red-50 p-2 text-sm text-red-600">{error}</p>}
      {msg && <p className="mt-3 rounded bg-blue-50 p-2 text-sm text-blue-700">{msg}</p>}

      {/* API 配置 */}
      <section className="mt-5 rounded-lg border border-gray-200 bg-white p-5">
        <h2 className="font-semibold">模型 API</h2>
        <div className="mt-3 grid grid-cols-1 gap-3 sm:grid-cols-2">
          <label className="text-sm">
            <span className="text-gray-500">Base URL</span>
            <input
              className={inputCls}
              value={settings.base_url}
              onChange={(e) => setSettings({ ...settings, base_url: e.target.value })}
            />
          </label>
          <label className="text-sm">
            <span className="text-gray-500">模型</span>
            <input
              className={inputCls}
              value={settings.model}
              onChange={(e) => setSettings({ ...settings, model: e.target.value })}
            />
          </label>
          <label className="text-sm sm:col-span-2">
            <span className="text-gray-500">
              API Key（留空则不修改；当前：{settings.has_key ? settings.api_key_masked : "未配置"}）
            </span>
            <input
              className={inputCls}
              type="password"
              placeholder="sk-..."
              value={apiKey}
              onChange={(e) => setApiKey(e.target.value)}
            />
          </label>
          <label className="text-sm">
            <span className="text-gray-500">temperature</span>
            <input
              className={inputCls}
              type="number"
              step="0.1"
              value={settings.temperature}
              onChange={(e) => setSettings({ ...settings, temperature: Number(e.target.value) })}
            />
          </label>
          <div className="grid grid-cols-2 gap-2">
            <label className="text-sm">
              <span className="text-gray-500">输入价 ¥/1M</span>
              <input
                className={inputCls}
                type="number"
                step="0.1"
                value={settings.price_input_per_1m}
                onChange={(e) =>
                  setSettings({ ...settings, price_input_per_1m: Number(e.target.value) })
                }
              />
            </label>
            <label className="text-sm">
              <span className="text-gray-500">输出价 ¥/1M</span>
              <input
                className={inputCls}
                type="number"
                step="0.1"
                value={settings.price_output_per_1m}
                onChange={(e) =>
                  setSettings({ ...settings, price_output_per_1m: Number(e.target.value) })
                }
              />
            </label>
          </div>
        </div>
        <div className="mt-4 flex gap-2">
          <button
            className="rounded-md bg-blue-600 px-4 py-2 text-sm text-white hover:bg-blue-700 disabled:opacity-50"
            disabled={saving}
            onClick={save}
          >
            {saving ? "保存中…" : "保存"}
          </button>
          <button
            className="rounded-md border border-gray-300 px-4 py-2 text-sm hover:bg-gray-50 disabled:opacity-50"
            disabled={testing}
            onClick={test}
          >
            {testing ? "测试中…" : "测试连接"}
          </button>
        </div>
      </section>

      {/* AI 自动审核 */}
      <section className="mt-4 rounded-lg border border-gray-200 bg-white p-5">
        <h2 className="font-semibold">AI 自动审核</h2>
        <label className="mt-3 flex cursor-pointer items-start gap-2 text-sm">
          <input
            type="checkbox"
            className="mt-0.5"
            checked={!!app?.ai_review_auto}
            onChange={(e) => updateApp({ ai_review_auto: e.target.checked })}
          />
          <span>
            提取策略后自动让 AI 审核
            <span className="mt-0.5 block text-xs text-gray-400">
              高置信度（≥{app?.ai_review_threshold ?? 0.7}）直接批准/拒绝；证据不足或边界模糊的仍留给人工。
              关闭后所有策略都进「待审核」。
            </span>
          </span>
        </label>
        <p className="mt-2 text-xs text-gray-400">
          无论开关如何，策略库页始终可以手动「AI 审核待审核」或逐条 → 通过/拒绝/删除。
        </p>
      </section>

      {/* 用量 */}
      <section className="mt-4 rounded-lg border border-gray-200 bg-white p-5">
        <div className="flex items-center justify-between">
          <h2 className="font-semibold">用量与花费</h2>
          <button className="text-xs text-gray-400 hover:underline" onClick={clearUsage}>
            清空记录
          </button>
        </div>
        {usage ? (
          <>
            <div className="mt-3 grid grid-cols-2 gap-3 sm:grid-cols-4">
              <Stat label="调用次数" value={String(usage.total.calls)} />
              <Stat label="输入 tokens" value={usage.total.prompt_tokens.toLocaleString()} />
              <Stat label="输出 tokens" value={usage.total.completion_tokens.toLocaleString()} />
              <Stat label="累计花费" value={`¥${usage.total.cost.toFixed(4)}`} />
            </div>
            {usage.by_purpose.length > 0 && (
              <table className="mt-4 w-full text-sm">
                <thead className="border-b text-left text-xs text-gray-500">
                  <tr>
                    <th className="py-1">用途</th>
                    <th>调用</th>
                    <th>输入</th>
                    <th>输出</th>
                    <th>花费</th>
                  </tr>
                </thead>
                <tbody>
                  {usage.by_purpose.map((r) => (
                    <tr key={r.purpose} className="border-b border-gray-100">
                      <td className="py-1">{r.purpose}</td>
                      <td>{r.calls}</td>
                      <td>{r.prompt_tokens.toLocaleString()}</td>
                      <td>{r.completion_tokens.toLocaleString()}</td>
                      <td>¥{r.cost.toFixed(4)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
            {usage.by_day.length > 0 && (
              <div className="mt-3 text-xs text-gray-500">
                按天：{usage.by_day.map((d) => `${d.date} ¥${d.cost.toFixed(3)}`).join(" · ")}
              </div>
            )}
          </>
        ) : (
          <p className="mt-2 text-sm text-gray-400">暂无用量</p>
        )}
      </section>
    </div>
  );
}

function Stat({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded bg-gray-50 p-2">
      <div className="text-xs text-gray-500">{label}</div>
      <div className="mt-0.5 font-semibold">{value}</div>
    </div>
  );
}
