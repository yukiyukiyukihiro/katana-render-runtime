## Why

描画モジュールの分離後も KRR の利用者は同じ API と CLI を使う。所有元により依存更新と品質検査の範囲が異なり、テストの肥大化や失敗時の情報欠落が統合まで見えないため、KAL 0.7 系を基準に検査と責務を揃える。

## What Changes

- KRR と分離先の依存方向、公開元、行数検査と CI の入口を調べ、失敗の扱いとテストの責務を設計し直す。
- 依存、ロックファイル、GitHub Actions の固定先を照合し、安定版へ移行する。
- 自作コードはテストと検証用コードも含めて 1 ファイル 200 行以内に収める。KAL のエラー伝播とネストの検査を維持する。
- 既存の描画結果、公開契約、検証の入力と閾値を維持する。HTML 所有側の作業は他のモジュールの後に進める。

## Capabilities

### New Capabilities

### Modified Capabilities

- `runtime-code-quality-gates` — 各所有元の構造検査と依存解決、統合時の受け入れを定める。

## Impact

KRR、契約、共通処理、JS 実行基盤、SVG と Bridge、Mermaid、Draw.io、MathJax、PlantUML、共有検証の各リポジトリが対象。HTML は後続。既存の利用者に追加設定や直接依存を求めない。
