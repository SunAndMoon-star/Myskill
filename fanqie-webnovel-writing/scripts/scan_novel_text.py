#!/usr/bin/env python3
"""Scan plain-text or Markdown manuscript files for objective review signals.

This helper deliberately reports signals instead of judging quality. Semantic
review still requires the model to read the surrounding chapter and apply the
skill references.
"""

from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from pathlib import Path


TEXT_EXTENSIONS = {".txt", ".md", ".markdown"}
CHAPTER_RE = re.compile(
    r"^\s*(?:#{1,6}\s*)?(?:第\s*[0-9零一二三四五六七八九十百千万两]+\s*[章节回卷篇]|Chapter\s+\d+)",
    re.IGNORECASE,
)
SENTENCE_RE = re.compile(r"[^。！？!?；;\n]+[。！？!?；;]?")
CONNECTOR_RE = re.compile(
    r"(?:不是.{0,12}而是|不是.{0,12}是|因此|于是|然后|接着|后来|最后|却|然而|不过)"
)
SPECIAL_RE = re.compile(r"[△★♥♛√◆◇※●○]|—{2,}")
EM_DASH_RE = re.compile(r"——")


def read_files(target: Path) -> list[tuple[str, str]]:
    if target.is_file():
        paths = [target]
    elif target.is_dir():
        paths = sorted(p for p in target.rglob("*") if p.suffix.lower() in TEXT_EXTENSIONS)
    else:
        raise FileNotFoundError(target)

    files: list[tuple[str, str]] = []
    for path in paths:
        text = path.read_text(encoding="utf-8-sig", errors="replace")
        files.append((str(path), text))
    return files


def analyse(name: str, text: str) -> dict[str, object]:
    lines = text.splitlines()
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    sentences = [s.strip() for s in SENTENCE_RE.findall(text) if s.strip()]
    dialogue_lines = [line.strip() for line in lines if re.search(r"[“\"]", line)]
    chapter_lines = [i + 1 for i, line in enumerate(lines) if CHAPTER_RE.match(line)]
    connector_counts = Counter(CONNECTOR_RE.findall(text))
    paragraph_lengths = [len(p) for p in paragraphs]
    sentence_lengths = [len(s) for s in sentences]
    short_para_runs = []
    run = 0
    for length in paragraph_lengths:
        if length <= 8:
            run += 1
        else:
            if run >= 3:
                short_para_runs.append(run)
            run = 0
    if run >= 3:
        short_para_runs.append(run)

    return {
        "file": name,
        "characters": len(text),
        "lines": len(lines),
        "paragraphs": len(paragraphs),
        "sentences": len(sentences),
        "chapters_detected": len(chapter_lines),
        "chapter_header_lines": chapter_lines,
        "dialogue_lines": len(dialogue_lines),
        "paragraphs_over_500_chars": sum(length > 500 for length in paragraph_lengths),
        "paragraphs_under_8_chars": sum(length <= 8 for length in paragraph_lengths),
        "runs_of_3plus_short_paragraphs": short_para_runs,
        "sentences_over_60_chars": sum(length > 60 for length in sentence_lengths),
        "em_dash_count": len(EM_DASH_RE.findall(text)),
        "special_symbol_count": len(SPECIAL_RE.findall(text)),
        "connector_counts": dict(connector_counts),
        "signals": [
            "文本中存在较长段落，需结合手机阅读和叙事功能判断是否应拆分。"
            if sum(length > 500 for length in paragraph_lengths)
            else None,
            "文本中存在连续短段，需排除系统面板、弹幕或刻意强调后再判断是否为阶梯式排版。"
            if short_para_runs
            else None,
            "破折号或特殊符号出现较多，需检查是否成片滥用。"
            if len(EM_DASH_RE.findall(text)) >= 8 or len(SPECIAL_RE.findall(text)) >= 5
            else None,
            "存在较长句，需检查主语、成分和动作归属。"
            if sum(length > 60 for length in sentence_lengths)
            else None,
            "连接词重复出现，需结合章节上下文判断是否形成模板化节拍。"
            if sum(connector_counts.values()) >= 8
            else None,
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Scan a novel text for review signals")
    parser.add_argument("path", type=Path, help="A UTF-8 text/Markdown file or directory")
    parser.add_argument("--output", type=Path, help="Write JSON output to this path")
    args = parser.parse_args()

    results = [analyse(name, text) for name, text in read_files(args.path)]
    for result in results:
        result["signals"] = [signal for signal in result["signals"] if signal]
    payload = {"files": results, "note": "Signals require contextual review and are not automatic findings."}
    serialized = json.dumps(payload, ensure_ascii=False, indent=2)
    if args.output:
        args.output.write_text(serialized + "\n", encoding="utf-8")
    else:
        print(serialized)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
