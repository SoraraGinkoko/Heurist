import sys

sys.path.insert(0, ".")

from app.services.prompt import build_resynthesize_user_prompt  # noqa: E402

for n in (1, 2, 5, 20, 100):
    prompt = build_resynthesize_user_prompt("（策略内容）", "（案例）", n)
    print(f"N={n}: {prompt.splitlines()[0]}")
