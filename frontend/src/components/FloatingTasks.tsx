"use client";

import { useState } from "react";
import { useTasks } from "./TaskProvider";

export function FloatingTasks() {
  const { tasks, dismiss } = useTasks();
  const [open, setOpen] = useState(true);

  if (tasks.length === 0) return null;

  const running = tasks.filter((t) => t.status === "running");
  const avg = Math.round(tasks.reduce((s, t) => s + t.progress, 0) / tasks.length);

  return (
    <div className="fixed bottom-5 right-5 z-50 w-80">
      <div className="overflow-hidden rounded-xl border border-gray-200 bg-white/95 shadow-2xl backdrop-blur">
        <button
          className="flex w-full items-center gap-2 px-4 py-3 text-left transition hover:bg-gray-50"
          onClick={() => setOpen((v) => !v)}
        >
          <span className="relative flex h-2.5 w-2.5">
            {running.length > 0 && (
              <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-blue-400 opacity-75" />
            )}
            <span
              className={`relative inline-flex h-2.5 w-2.5 rounded-full ${
                running.length > 0 ? "bg-blue-500" : "bg-green-500"
              }`}
            />
          </span>
          <span className="flex-1 text-sm font-medium">
            {running.length > 0 ? `${running.length} 个任务进行中` : "任务已完成"}
            {running.length > 0 && (
              <span className="ml-2 font-normal text-gray-500">{avg}%</span>
            )}
          </span>
          <span className="text-xs text-gray-400">{open ? "收起" : "展开"}</span>
        </button>

        {open && (
          <div className="max-h-80 space-y-3 overflow-y-auto border-t border-gray-100 px-4 py-3">
            {tasks.map((t) => (
              <div key={t.key}>
                <div className="mb-1 flex items-center justify-between text-xs">
                  <span className="font-medium text-gray-700">{t.label}</span>
                  <span
                    className={
                      t.status === "running"
                        ? "text-gray-500"
                        : t.status === "done"
                          ? "text-green-600"
                          : "text-red-600"
                    }
                  >
                    {t.status === "running"
                      ? `${t.progress}%`
                      : t.status === "done"
                        ? "完成"
                        : "失败"}
                  </span>
                </div>
                <div className="h-1.5 w-full overflow-hidden rounded-full bg-gray-100">
                  <div
                    className={`h-full rounded-full transition-all duration-500 ${
                      t.status === "error"
                        ? "bg-red-500"
                        : t.status === "done"
                          ? "bg-green-500"
                          : "bg-blue-500"
                    }`}
                    style={{ width: `${Math.max(2, t.progress)}%` }}
                  />
                </div>
                <div className="mt-1 flex items-center justify-between">
                  <span className="truncate text-xs text-gray-400">
                    {t.status === "error" ? t.error : t.stage}
                  </span>
                  {t.status !== "running" && (
                    <button
                      className="ml-2 shrink-0 text-xs text-gray-300 hover:text-gray-500"
                      onClick={() => dismiss(t.key)}
                    >
                      ✕
                    </button>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
