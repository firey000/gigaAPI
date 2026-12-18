#!/usr/bin/env python3
"""Обновляет README на собственный URL репозитория и краткое имя датасета."""
from pathlib import Path
import re

p = Path("README.md")
s = p.read_text(encoding="utf-8")
s = re.sub(
    r"^\*\*Источник XML:\*\*.*$",
    "**Датасет:** Warhammer 40,000, XML (`data/source_dataset.xml`)",
    s,
    flags=re.MULTILINE,
)
# Keep the exact source-file path for reproducibility but remove prior repository attribution.
s = s.replace("data/source_dataset.xml       исходный XML из репозитория",
              "data/source_dataset.xml       входной XML-датасет")
repo_line = "**Репозиторий проекта:** [github.com/firey000/gigaAPI](https://github.com/firey000/gigaAPI)  \n"
if "github.com/firey000/gigaAPI" not in s:
    marker = "**СУБД:** DuckDB 2.0.1 + расширение `spatial`  \n"
    if marker not in s:
        raise SystemExit("Не найдено место для строки с репозиторием в начале README")
    s = s.replace(marker, marker + repo_line, 1)
# Add concise provenance/license note; keep the supplied XML in the project for reproducibility.
license_note = "- В метаданных XML указана лицензия CC BY-NC-SA 4.0; набор нормализован и расширен скриптами проекта.\n"
anchor = "- Два значения ID повторяются (`WH-VH-002`, `WH-VH-003`)."
if license_note.strip() not in s and anchor in s:
    s = s.replace(anchor, license_note + anchor, 1)
p.write_text(s, encoding="utf-8")
print("README updated for github.com/firey000/gigaAPI")
