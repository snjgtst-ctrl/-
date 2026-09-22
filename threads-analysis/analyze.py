#!/usr/bin/env python3
"""Threads 高エンゲージメント投稿の集計スクリプト。

手動収集した data/accounts.csv と data/posts.csv を読み、
ジャンル別に以下を出力する:

  1. 高エンゲージメント投稿数（いいね300+ または リポスト50+）
  2. フォロワー5000人以上のアカウント数
  3. 投稿文の型（体験談 / 断言 / 共感）の出現率
  4. 冒頭の切り口タイプの分布

使い方:
    python3 threads-analysis/analyze.py
    python3 threads-analysis/analyze.py --likes 500 --reposts 100 --months 3
"""

import argparse
import csv
import sys
import unicodedata
from collections import defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path

DEFAULT_DATA_DIR = Path(__file__).parent / "data"


def parse_date(value):
    """YYYY-MM-DD を date にする。空や不正な値は None。"""
    value = (value or "").strip()
    if not value:
        return None
    try:
        return datetime.strptime(value, "%Y-%m-%d").date()
    except ValueError:
        return None


def to_int(value):
    """数値セルを int にする。カンマ・空白・空欄を許容。"""
    value = (value or "").strip().replace(",", "")
    if not value:
        return 0
    try:
        return int(float(value))
    except ValueError:
        return 0


def read_csv(path):
    if not path.exists():
        sys.exit(
            f"エラー: {path} がありません。\n"
            f"README.md の 6章「実測するための手順」に従ってデータを用意してください。"
        )
    with path.open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    if not rows:
        sys.exit(f"エラー: {path} にデータ行がありません。")
    return rows


def width(text):
    """端末上の表示幅。全角文字を2カラムとして数える。"""
    return sum(2 if unicodedata.east_asian_width(c) in "WF" else 1 for c in str(text))


def lj(text, n):
    """表示幅ベースの左寄せ。"""
    text = str(text)
    return text + " " * max(0, n - width(text))


def rj(text, n):
    """表示幅ベースの右寄せ。"""
    text = str(text)
    return " " * max(0, n - width(text)) + text


def pct(part, whole):
    return f"{(100.0 * part / whole):.1f}%" if whole else "—"


def main():
    ap = argparse.ArgumentParser(description="Threads 高エンゲージメント投稿の集計")
    ap.add_argument("--likes", type=int, default=300, help="いいねのしきい値 (既定: 300)")
    ap.add_argument("--reposts", type=int, default=50, help="リポストのしきい値 (既定: 50)")
    ap.add_argument("--followers", type=int, default=5000, help="フォロワーのしきい値 (既定: 5000)")
    ap.add_argument("--months", type=int, default=6, help="対象期間の月数 (既定: 6)")
    ap.add_argument("--top", type=int, default=5, help="表示するジャンル数 (既定: 5)")
    ap.add_argument("--data-dir", type=Path, default=DEFAULT_DATA_DIR,
                    help="CSV の置き場所 (既定: threads-analysis/data)")
    args = ap.parse_args()
    data_dir = args.data_dir

    cutoff = date.today() - timedelta(days=30 * args.months)

    # --- 投稿の集計 -----------------------------------------------------
    posts = read_csv(data_dir / "posts.csv")

    total = defaultdict(int)       # ジャンル別 期間内の全投稿数
    high = defaultdict(int)        # ジャンル別 高エンゲージメント投稿数
    experience = defaultdict(int)
    assertion = defaultdict(int)
    empathy = defaultdict(int)
    hooks = defaultdict(lambda: defaultdict(int))
    skipped_dates = 0
    out_of_range = 0

    for row in posts:
        genre = (row.get("genre") or "").strip() or "(未分類)"
        posted = parse_date(row.get("posted_at"))
        if posted is None:
            skipped_dates += 1
            continue
        if posted < cutoff:
            out_of_range += 1
            continue

        total[genre] += 1

        if to_int(row.get("likes")) >= args.likes or to_int(row.get("reposts")) >= args.reposts:
            high[genre] += 1
            # 型の出現率は「高エンゲージメント投稿だけ」を母数にする
            experience[genre] += to_int(row.get("uses_experience"))
            assertion[genre] += to_int(row.get("uses_assertion"))
            empathy[genre] += to_int(row.get("uses_empathy"))
            hook = (row.get("hook_type") or "").strip()
            if hook:
                hooks[genre][hook] += 1

    if not total:
        sys.exit(
            f"対象期間（{cutoff} 以降）に該当する投稿がありません。"
            f"--months で期間を広げてください。"
        )

    # --- アカウントの集計 -----------------------------------------------
    accounts = read_csv(data_dir / "accounts.csv")
    acc_total = defaultdict(set)
    acc_big = defaultdict(set)
    for row in accounts:
        genre = (row.get("genre") or "").strip() or "(未分類)"
        handle = (row.get("handle") or "").strip()
        if not handle:
            continue
        acc_total[genre].add(handle)
        if to_int(row.get("followers")) >= args.followers:
            acc_big[genre].add(handle)

    # --- 出力 -----------------------------------------------------------
    ranked = sorted(high.items(), key=lambda kv: (-kv[1], kv[0]))

    print("=" * 74)
    print("Threads 高エンゲージメント投稿 集計結果")
    print("=" * 74)
    print(f"対象期間      : {cutoff} 〜 {date.today()}（直近{args.months}ヶ月）")
    print(f"高エンゲージ条件: いいね{args.likes}以上 または リポスト{args.reposts}以上")
    print(f"標本          : 投稿 {sum(total.values())}件 / アカウント "
          f"{sum(len(v) for v in acc_total.values())}件")
    if skipped_dates:
        print(f"※ posted_at が不正で除外: {skipped_dates}件")
    if out_of_range:
        print(f"※ 期間外で除外: {out_of_range}件")

    print()
    print(f"■ ジャンル別 高エンゲージメント投稿数 上位{args.top}")
    print("-" * 74)
    print(lj("順位", 6) + lj("ジャンル", 22) + rj("高エンゲ", 10)
          + rj("全投稿", 9) + rj("該当率", 9) + rj(f"{args.followers}人以上", 13))
    print("-" * 74)
    for i, (genre, count) in enumerate(ranked[: args.top], 1):
        print(lj(i, 6) + lj(genre, 22) + rj(count, 10) + rj(total[genre], 9)
              + rj(pct(count, total[genre]), 9) + rj(len(acc_big.get(genre, ())), 13))

    if len(ranked) > args.top:
        rest = sum(c for _, c in ranked[args.top:])
        print(lj("—", 6) + lj("その他", 22) + rj(rest, 10))

    print()
    print("■ ジャンル別 投稿文の型の出現率（母数=高エンゲージメント投稿）")
    print("-" * 74)
    print(lj("ジャンル", 22) + rj("母数", 8) + rj("体験談", 11) + rj("断言", 10)
          + rj("共感", 10))
    print("-" * 74)
    for genre, count in ranked[: args.top]:
        print(lj(genre, 22) + rj(count, 8) + rj(pct(experience[genre], count), 11)
              + rj(pct(assertion[genre], count), 10) + rj(pct(empathy[genre], count), 10))

    print()
    print("■ ジャンル別 冒頭の切り口タイプ")
    print("-" * 74)
    for genre, _ in ranked[: args.top]:
        dist = sorted(hooks.get(genre, {}).items(), key=lambda kv: -kv[1])
        if not dist:
            print(f"{genre}: （hook_type 未記録）")
            continue
        summary = " / ".join(f"{name} {n}件" for name, n in dist[:5])
        print(f"{genre}: {summary}")

    print()
    print("■ ジャンル別 アカウント内訳")
    print("-" * 74)
    print(lj("ジャンル", 22) + rj("収集数", 9) + rj(f"{args.followers}人以上", 15)
          + rj("比率", 9))
    print("-" * 74)
    for genre in sorted(acc_total, key=lambda g: -len(acc_big.get(g, ()))):
        n_all = len(acc_total[genre])
        n_big = len(acc_big.get(genre, ()))
        print(lj(genre, 22) + rj(n_all, 9) + rj(n_big, 15) + rj(pct(n_big, n_all), 9))

    print()
    print("注: 本集計は手動収集した標本に基づく。Threads 全体の悉皆調査ではない。")
    print("=" * 74)


if __name__ == "__main__":
    main()
