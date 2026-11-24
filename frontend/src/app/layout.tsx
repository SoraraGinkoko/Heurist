import type { Metadata } from "next";
import "katex/dist/katex.min.css";
import "./globals.css";
import { Sidebar } from "@/components/Sidebar";
import { TaskProvider } from "@/components/TaskProvider";
import { FloatingTasks } from "@/components/FloatingTasks";

export const metadata: Metadata = {
  title: "MathPilot",
  description: "个人考研数学 AI 学习系统",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="zh-CN">
      <body className="min-h-screen bg-gray-50 text-gray-900">
        <TaskProvider>
          <div className="flex min-h-screen">
            <Sidebar />
            <main className="min-w-0 flex-1 p-6">{children}</main>
          </div>
          <FloatingTasks />
        </TaskProvider>
      </body>
    </html>
  );
}
