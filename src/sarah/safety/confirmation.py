from __future__ import annotations


def ask_yes_no(question: str, default_no: bool = True) -> bool:
  suffix = " [y/N]: " if default_no else " [Y/n]: "
  answer = input(question + suffix).strip().lower()
  if not answer:
    return not default_no
  return answer in {"y", "yes"}
