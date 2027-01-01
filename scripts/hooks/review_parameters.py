from __future__ import annotations

import argparse
import os
from pathlib import Path
from local_review_contract import PROMPT


SCHEMA = Path(__file__).with_name("local_review.schema.json")


REVIEW_TIMEOUT_SECONDS = 1800


REVIEW_ANALYSIS_SECONDS = 1500


REVIEW_POLICY = """
レビュー時間はruntimeの性能基準とは別です。runtime 60秒/close 5秒等の既存基準を変更しません。
最初にchangesと要求を6観点へ対応付け、変更ファイルを関心事ごとに一度読み、必要な直接依存だけ調べてください。
同じ内容のworking/staged diffや以前に読んだソースの全文を重ねて表示せず、相違部分・引用行に絞ってください。
過去レビューの再利用は同じ内容と要求の対応を照合してから行い、旧PASSを今回のinputへ転記しないでください。
原本測定のwhole-source hashが違う場合は同一と扱わず、対象実装のhash一致と変更範囲を調べ、
提案修正の効果の根拠と正式公開版の後工程を区別してください。要求に必要な正式再測定はpendingへ残します。
analysis_deadline_utcまでに必要な観点を調査し、その後は新たな探索を開始せず構造化結論を完成してください。
未確認・不一致を発見したら具体的証拠を保存し、解決に必要な直接箇所だけ調べてください。
期限までに全観点を確認できなければblocked/FAILです。探索を延々続けたり、未確認をPASSにしてはいけません。
残りの時間は引用・input_sha256・全6観点・各Issue・findings・pendingのschema確認に使ってください。
"""


def review_prompt() -> str:
    return (PROMPT + REVIEW_POLICY + f"\nreview process budget: {REVIEW_TIMEOUT_SECONDS}s; "
            f"analysis budget: {REVIEW_ANALYSIS_SECONDS}s.\n")


def arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Review exact local changes before the full quality gate.")
    parser.add_argument("--issue", type=int, action="append", default=[])
    parser.add_argument("--base")
    parser.add_argument("--remote", default=os.environ.get("REVIEW_REMOTE"))
    parser.add_argument("--remote-url", default=os.environ.get("REVIEW_REMOTE_URL"))
    parser.add_argument("--requirements")
    parser.add_argument("--receipt", default="tmp/local-review/receipt.json")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check-receipt", action="store_true")
    mode.add_argument("--print-input", action="store_true")
    return parser.parse_args()
