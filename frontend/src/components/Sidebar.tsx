"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

const nav = [
  { href: "/", label: "Dashboard" },
  { href: "/problems", label: "题库" },
  { href: "/problems/new", label: "新建题目" },
  { href: "/documents", label: "资料导入" },
  { href: "/answer-books", label: "答案册" },
  { href: "/wrong", label: "错题集" },
  { href: "/strategies", label: "策略库" },
  { href: "/knowledge", label: "知识体系" },
  { href: "/taxonomy", label: "知识管理" },
  { href: "/settings", label: "设置" },
];

export function Sidebar() {
  const pathname = usePathname();
  return (
    <aside className="w-56 shrink-0 border-r border-gray-200 bg-white">
      <div className="border-b border-gray-100 px-5 py-4">
        <div className="text-lg font-bold text-gray-900">MathPilot</div>
        <div className="text-xs text-gray-500">考研数学 · 数学二</div>
      </div>
      <nav className="flex flex-col gap-1 p-2">
        {nav.map((item) => {
          const active =
            pathname === item.href || (item.href !== "/" && pathname.startsWith(item.href));
          return (
            <Link
              key={item.href}
              href={item.href}
              className={`rounded-md px-3 py-2 text-sm ${
                active
                  ? "bg-blue-50 font-medium text-blue-700"
                  : "text-gray-600 hover:bg-gray-100"
              }`}
            >
              {item.label}
            </Link>
          );
        })}
      </nav>
    </aside>
  );
}
