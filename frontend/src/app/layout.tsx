import type { Metadata } from "next";
import "katex/dist/katex.min.css";
import "./globals.css";
import { Sidebar } from "@/components/Sidebar";
import { TaskProvider } from "@/components/TaskProvider";
import { FloatingTasks } from "@/components/FloatingTasks";

export const metadata: Metadata = {
  title: "Heurist",
  description: "个人考研数学 AI 学习系统",
};

const themeScript = `
(function () {
  try {
    var t = localStorage.getItem("theme");
    if (t === "dark" || (!t && window.matchMedia("(prefers-color-scheme: dark)").matches)) {
      document.documentElement.classList.add("dark");
    }
  } catch (e) {}
})();
`;

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="zh-CN" suppressHydrationWarning>
      <head>
        <script dangerouslySetInnerHTML={{ __html: themeScript }} />
      </head>
      <body className="min-h-screen bg-canvas text-ink">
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
