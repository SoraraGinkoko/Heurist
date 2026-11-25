"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useRef,
  useState,
} from "react";

const API = process.env.NEXT_PUBLIC_API_BASE ?? "http://localhost:8000/api";

export type TaskType =
  | "import"
  | "strategy"
  | "review"
  | "doc-problems"
  | "doc-pdf"
  | "doc-lecture"
  | "doc-answer";

export interface GlobalTask {
  key: string;
  type: TaskType;
  taskId: string;
  label: string;
  progress: number;
  stage: string;
  status: "running" | "done" | "error";
  error?: string | null;
  doneAt?: number;
}

interface TaskContextValue {
  tasks: GlobalTask[];
  track: (type: TaskType, taskId: string, label: string) => void;
  dismiss: (key: string) => void;
}

const TaskContext = createContext<TaskContextValue>({
  tasks: [],
  track: () => {},
  dismiss: () => {},
});

export function useTasks() {
  return useContext(TaskContext);
}

const ENDPOINT: Record<TaskType, string> = {
  import: "/import/progress/",
  strategy: "/techniques/extract-batch/progress/",
  review: "/techniques/ai-review/progress/",
  "doc-problems": "/documents/extract-problems/progress/",
  "doc-pdf": "/documents/import-pdf/progress/",
  "doc-lecture": "/documents/extract-lecture/progress/",
  "doc-answer": "/documents/answer-book/progress/",
};

export function TaskProvider({ children }: { children: React.ReactNode }) {
  const [tasks, setTasks] = useState<GlobalTask[]>([]);
  const tasksRef = useRef(tasks);
  tasksRef.current = tasks;

  const track = useCallback((type: TaskType, taskId: string, label: string) => {
    const key = `${type}:${taskId}`;
    setTasks((prev) => {
      if (prev.some((t) => t.key === key)) return prev;
      return [
        ...prev,
        {
          key,
          type,
          taskId,
          label,
          progress: 0,
          stage: "已启动…",
          status: "running",
          createdAt: Date.now(),
        } as GlobalTask,
      ];
    });
  }, []);

  const dismiss = useCallback((key: string) => {
    setTasks((prev) => prev.filter((t) => t.key !== key));
  }, []);

  // 轮询所有进行中的任务
  useEffect(() => {
    const timer = setInterval(async () => {
      const running = tasksRef.current.filter((t) => t.status === "running");
      if (running.length === 0) return;
      for (const t of running) {
        try {
          const res = await fetch(`${API}${ENDPOINT[t.type]}${t.taskId}`);
          if (!res.ok) continue;
          const data = await res.json();
          setTasks((prev) =>
            prev.map((x) =>
              x.key === t.key
                ? {
                    ...x,
                    progress: data.progress ?? x.progress,
                    stage: data.stage ?? x.stage,
                    status:
                      data.status === "done"
                        ? "done"
                        : data.status === "error"
                          ? "error"
                          : "running",
                    error: data.error ?? null,
                    doneAt: data.status === "done" ? Date.now() : x.doneAt,
                  }
                : x,
            ),
          );
        } catch {
          // 忽略单次失败
        }
      }
    }, 1500);
    return () => clearInterval(timer);
  }, []);

  // 完成后的任务保留 8 秒再移除
  useEffect(() => {
    const timer = setInterval(() => {
      setTasks((prev) =>
        prev.filter(
          (t) => !(t.status !== "running" && t.doneAt && Date.now() - t.doneAt > 8000),
        ),
      );
    }, 2000);
    return () => clearInterval(timer);
  }, []);

  return (
    <TaskContext.Provider value={{ tasks, track, dismiss }}>{children}</TaskContext.Provider>
  );
}
