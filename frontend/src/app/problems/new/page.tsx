import { ProblemForm } from "@/components/ProblemForm";

export default function NewProblemPage() {
  return (
    <div>
      <h1 className="text-2xl font-bold">新建题目</h1>
      <p className="mt-1 text-sm text-gray-500">填写题干并关联知识点、题型与解法；LaTeX 用 $...$（行内）与 $$...$$（独立行）。</p>
      <div className="mt-6">
        <ProblemForm />
      </div>
    </div>
  );
}
