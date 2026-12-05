"use client";

import { createContext, useCallback, useContext, useEffect, useRef, useState } from "react";

const API = process.env.NEXT_PUBLIC_API_BASE ?? "http://localhost:8000/api";

/** 全局后台任务：一个进度色板 + 一个 Promise 结果，全站唯一轮询实现 */
export interface GlobalTask {
  key: string;
  label: string;
  url: string;
  progress: number;
  stage: string;
  status: "running" | "done" | "error";
  error?: string | null;
  doneAt?: number;
}

/** 进度接口的通用形状 */
export interface TaskProgress {
  status: string;
  progress?: number;
  stage?: string;
  error?: string | null;
}

interface Resolver {
  resolve: (data: unknown) => void;
  reject: (e: Error) => void;
}

interface TaskContextValue {
  tasks: GlobalTask[];
  /**
   * 跟踪一个后台任务直到结束，返回最终数据（进度同时显示在左下角面板）。
   * @param fetcher 进度查询函数，如 `() => api.documents.problemsProgress(taskId)`
   */
  run: <T extends TaskProgress>(fetcher: () => Promise<T>, label: string) => Promise<T>;
  dismiss: (key: string) => void;
}

const TaskContext = createContext<TaskContextValue>({
  tasks: [],
  run: async () => ({}) as never,
  dismiss: () => {},
});

export function useTasks() {
  return useContext(TaskContext);
}

const POLL_MS = 1500;

export function TaskProvider({ children }: { children: React.ReactNode }) {
  const [tasks, setTasks] = useState<GlobalTask[]>([]);
  const tasksRef = useRef(tasks);
  tasksRef.current = tasks;
  const resolvers = useRef(new Map<string, Resolver>());
  const fetchers = useRef(new Map<string, () => Promise<TaskProgress>>());
  const seq = useRef(0);

  const run = useCallback(
    <T extends TaskProgress>(fetcher: () => Promise<T>, label: string): Promise<T> => {
      const key = `${label}#${++seq.current}`;
      fetchers.current.set(key, fetcher as () => Promise<TaskProgress>);
      setTasks((prev) => [
        ...prev,
        { key, label, url: "", progress: 0, stage: "已启动…", status: "running" },
      ]);
      return new Promise<T>((resolve, reject) => {
        resolvers.current.set(key, {
          resolve: resolve as (d: unknown) => void,
          reject,
        });
      });
    },
    [],
  );

  const dismiss = useCallback((key: string) => {
    resolvers.current.delete(key);
    fetchers.current.delete(key);
    setTasks((prev) => prev.filter((t) => t.key !== key));
  }, []);

  // 唯一轮询实现：所有后台任务都走这里
  useEffect(() => {
    const timer = setInterval(async () => {
      const running = tasksRef.current.filter((t) => t.status === "running");
      for (const t of running) {
        const f = fetchers.current.get(t.key);
        if (!f) continue;
        try {
          const data = await f();
          const done = data.status === "done";
          const failed = data.status === "error";
          setTasks((prev) =>
            prev.map((x) =>
              x.key === t.key
                ? {
                    ...x,
                    progress: data.progress ?? x.progress,
                    stage: data.stage ?? x.stage,
                    status: done ? "done" : failed ? "error" : "running",
                    error: data.error ?? null,
                    doneAt: done || failed ? Date.now() : x.doneAt,
                  }
                : x,
            ),
          );
          const r = resolvers.current.get(t.key);
          if (done && r) {
            r.resolve(data);
            resolvers.current.delete(t.key);
            fetchers.current.delete(t.key);
          } else if (failed && r) {
            r.reject(new Error(data.error ?? "任务失败"));
            resolvers.current.delete(t.key);
            fetchers.current.delete(t.key);
          }
        } catch {
          // 单次网络失败忽略，下个周期重试
        }
      }
    }, POLL_MS);
    return () => clearInterval(timer);
  }, []);

  // 结束的任务保留 8 秒再移除
  useEffect(() => {
    const timer = setInterval(() => {
      setTasks((prev) =>
        prev.filter((t) => !(t.status !== "running" && t.doneAt && Date.now() - t.doneAt > 8000)),
      );
    }, 2000);
    return () => clearInterval(timer);
  }, []);

  return (
    <TaskContext.Provider value={{ tasks, run, dismiss }}>{children}</TaskContext.Provider>
  );
}
