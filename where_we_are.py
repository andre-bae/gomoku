"""Где мы: последние коммиты, хвост журнала и хвост HANDOFF. Ничего не меняет."""
import subprocess


def git(*a):
    r = subprocess.run(["git"] + list(a), capture_output=True,
                       encoding="utf-8", errors="replace")
    return r.stdout.strip()


print("=== git log ===")
print(git("log", "--oneline", "-10"))
print("=== git status ===")
print(git("status", "--short") or "(чисто)")
print("=== status.md: последние 14 строк ===")
print("\n".join(open("status.md", encoding="utf-8").read().split("\n")[-14:]))
print("=== HANDOFF.md: последние 30 строк ===")
print("\n".join(open("HANDOFF.md", encoding="utf-8").read().split("\n")[-30:]))