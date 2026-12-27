## 1. 受け入れ条件と設計

- [x] 1.1 KRR と HTML 以外の分離先 10 件について、既定ブランチのコミット、依存方向、実際の公開元、行数検査の入口を照合する。
- [x] 1.2 公開済み KAL 0.7.0 と共有行数検査を変更前に実行し、Rust の指摘と他言語を含む結果を分けて把握する。
- [x] 1.3 外部 Actions のリリースとコミットを照合し、共通 Action への参照、ローカルの検査と利用元を確認する。

## 2. 所有元の更新

- [x] 2.1 Actions と検査側の固定先を揃え、公開、検証、通常 CI の実行条件を比較する。
- [x] 2.2 Rust、JS、検証ツールの直接依存と推移的依存を調べ、各所有元で更新しロックを検証する。
- [x] 2.3 KRR の CLI、構文検査、計測ハーネスを責務ごとに分け、KAL の厳格な検査を通す。
- [ ] 2.4 各モジュールの実装、テスト、スクリプトの超過を解消し、行数検査の負例と CI 経路を確認する。
- [ ] 2.5 KRR の複数言語の検証コードを入出力と所有する状態で分け、全件検査と個別テストで確認する。
- [/] 2.6 KRR と分離先10件、および HTML の通常検査に共通の `bun run macos-proof` を登録する。各所有元で `--check` を実行し、計23ワークフローを確認する。
- [ ] 2.7 各 Draft で新しい証跡を生成し、最新の PR とベース、コミット、検証器を照合する。Ready 後に GitHub の割り当てと実際の検査結果を確認する。
- [/] 2.8 分離先に移した実装の重複テストを特定する。KRR では単体テストの呼び出し確認、実際の公開パッケージとの結合、利用側の受け入れを分ける。

## 3. 統合

- [ ] 3.1 公開契約、テストの実行範囲、カバレッジ、描画比較と性能検査を照合する。
- [ ] 3.2 既存のレビュー、必須 CI と公開の順序を守り、取り込み済みの版と利用側での取得を確認する。
- [ ] 3.3 先行する KRR 公開では HTML を公開版 0.4.27 に維持し、分離先の API 移行と呼び出し元の追従を確認する。KRR の公開 API、再公開型、CLI、利用側の挙動を維持する。
- [ ] 3.4 作業に使った生成物と作業ツリーを点検し、参照の終わったものだけを回収する。
- [ ] 3.5 HTML 所有側の性能検証と新版の取り込みは先行公開後の別工程とする。未実施の検査を合格に含めない。

## 4. 公開依存の切り替え前に確認した範囲

- [x] KAL 0.7.0 を組み込んだ `just ast-lint` で 120 件が成功。CLI の単体 110 件と結合 12 件、KRR の実行経路と公開型の限定 19 件が成功。依存切り替え後は改めて実行する。
- [/] 描画形式の取り違えは各所有元のテストに集約。KRR では公開経路の `UnsupportedKind`、明示パス、環境変数、同梱資源の選択を確認する。無効な UTF-8 と空の環境変数を再検査していた重複を取り除いた。
- [x] 計測ツールは baseline と candidate の両構成で Clippy が成功。HTML の性能測定と全件の画質判定は含まない。
- [x] `b154dde6` で公開名15個と SVG 関数の呼び出し、型と動作を含む KRR の 42 件が成功。スキップは 0 件。新たな描画比較は各所有元に置く。
- [x] `owned-validation-contract_test.ts` を Mac で実行した。変更前の `af716b2a` は 748 件中 745 件成功で 3,001.21 秒、`b154dde6` は 738 件すべて成功で 608.85 秒。Mermaid の検査を公開パッケージとの接続確認に整理したため、件数とマシンの負荷が揃った性能比較には使わない。
- [x] Moon の実行順に関する同じ 33 件を Mac で確認した。全域の解析を呼ぶ場合は 36.16 秒、専用の検査を呼ぶ場合は 13.10 秒。どちらも失敗 0 件。変更後は設定の変更と具体的な拒否理由も検査する。
- [x] 依存切り替え後、`origin/master` からの変更対象は自作170件、`805d1992` からは自作1,244件で、どちらも200行超過は0件。外部ファイルは各9件。
- [ ] 全域検査では自作2,159件中238件に既存超過が残る。外部ファイル323件と区別している。

## 5. 先行公開での確認

- [x] HTML 以外の10リポジトリで、変更対象の自作ファイルを200行以内にする [#166 の子 Issue](https://github.com/yukiyukiyukihiro/katana-render-runtime/issues/166) がすべて完了した。Support、JS Runtime、Bridge、MathJax、PlantUML のマージ後のソースでも 200 行の合格と 201 行の拒否を含む境界テストを各16件確認した。
- [ ] 既存超過は [共有検証 #97](https://github.com/yukiyukiyukihiro/katana-render-validation/issues/97)、[Mermaid #16](https://github.com/yukiyukiyukihiro/katana-render-mermaid/issues/16)、[Draw.io #12](https://github.com/yukiyukiyukihiro/katana-render-drawio/issues/12)、[JS Runtime #20](https://github.com/yukiyukiyukihiro/katana-js-runtime/issues/20) で追跡する。Draw.io の39件は既存の図形38件と同梱ライブラリ1件で、配布元のハッシュと一致した。JS Runtime の3件は既存の V8 同梱ソース。全域検査には超過として残している。
- [x] [Mermaid の Mac 採点](https://github.com/yukiyukiyukihiro/katana-render-mermaid/pull/26#issuecomment-8111124535) は英語59件で最低99.085711、日本語58件で最低99.108010。全117件が99点以上だった。[main の検査](https://github.com/yukiyukiyukihiro/katana-render-mermaid/actions/runs/52054321355) は元の測定コミットを維持して結果を保存した。
- [x] [Draw.io の PR 検査](https://github.com/yukiyukiyukihiro/katana-render-drawio/actions/runs/52052230988) は GitHub の Mac で通常実行した。全25分類610件で最低99.027875、別枠の代表例20件で最低99.523111。[マージ後の検査](https://github.com/yukiyukiyukihiro/katana-render-drawio/actions/runs/52058151498) と同じ630件でスコア、閾値、判定が一致した。
- [x] [MathJax 0.4.29](https://github.com/yukiyukiyukihiro/katana-render-mathjax/actions/runs/52057155196) は監査60件と Rust 35件が成功した。別に隔離起動専用の2件があり、親テストが実行結果を確認した。
- [x] 共有検証の開発依存 `object` は 0.41.1 で固定基準の検査226件中5件が失敗したため 0.41.0 を維持した。[共有検証 #128](https://github.com/yukiyukiyukihiro/katana-render-validation/issues/128) で追跡する。KRR 本体の開発依存とは別に解決する。
- [x] SVG の公開版では文字組みを `harfrust 0.16.2` に統一した。KRR は旧版の併用、ローカルへの差し替え、依存の欠落を拒否する。公開依存の回帰12件、依存が最新かを調べる検査91件が成功した。
- [x] HTML 以外の9パッケージを公開した。SVG と Bridge は同じリリースで配布した。KRR の解決結果と [配布物の記録](../../../docs/release/module-proofs.json) を、据え置いた HTML 0.4.27 と Draw.io 資産を含む11件で照合した。
- [x] `d8fd1752` で KRR の公開 API、描画、同梱資産、利用例を含む42件が成功し、スキップは0件。公開済み KRR 0.4.28 と比較した `cargo semver-checks` は223件成功、31件スキップで、破壊的変更の指摘はなかった。依存と資産508件は両方の Cargo.lock を含めて更新状況を確認した。
- [x] 公開版 Mermaid から読み込んだ Rust の入口を作業コピーで変更し、読み込まれた内容のハッシュが変わり、登録した参照値と一致しなくなることを確認した。関連テスト11件と Biome、型検査が成功した。
