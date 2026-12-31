# KRR の統合試験と分離先の分担

[Issue #185](https://github.com/yukiyukiyukihiro/katana-render-runtime/issues/185) のうち、KRR v0.4.31 (`2d238579`) を基に、同じ失敗を二度検査する箇所と結合テストのリンクを見直した。描画製品のコード、依存バージョン、カバレッジ判定、画像の入力・参照画像・採点器・合格点は変えていない。

## どこで失敗を検出するか

| 検出する失敗 | 分離先で実行する回帰 | KRR で検出する境界 |
|---|---|---|
| Mermaid の外部 JS がない | [0.4.29 の欠落時のエラー](https://github.com/yukiyukiyukihiro/katana-render-mermaid/blob/0b4d8e2ba5b6cf460eec43e23281e5eada961b1f/tests/mermaid_katana_transfer.rs#L34) | 指定したパスを渡し、Mermaid の名前とインストール先を確認する |
| Draw.io の外部 JS がない | [0.4.28 の欠落時のエラー](https://github.com/yukiyukiyukihiro/katana-render-drawio/blob/4469a8754f015ce3757e808ee7563dcd2dbb6348/tests/drawio_katana_transfer.rs#L20) | パスと種別を照合する。旧公開 API の種別変換も残す |
| Mermaid に異なる種別を渡す | [読み込みより先に種別を拒否する回帰](https://github.com/yukiyukiyukihiro/katana-render-mermaid/blob/0b4d8e2ba5b6cf460eec43e23281e5eada961b1f/src/renderer/backends/mermaid.rs#L119) | 利用側のコンストラクターと公開型、Renderer の契約をコンパイル時に照合する |

[Mermaid #32 の検査](https://github.com/yukiyukiyukihiro/katana-render-mermaid/actions/runs/52788093261) と [Draw.io #26 の検査](https://github.com/yukiyukiyukihiro/katana-render-drawio/actions/runs/52052230988) で macOS、Linux、Windows の各ログから該当するテストの成功を確認した。種別拒否は分離先が PlantUML、従来 KRR が Draw.io を入力していた。公開実装は Mermaid 以外を同じ条件で拒否し、KRR はこの型をそのまま再公開する。異種別を判定するロジックは KRR にない。

[HTML 0.4.28 の Chrome 試験](https://github.com/yukiyukiyukihiro/katana-render-html/blob/b7c13841d1c080ca4715593bdad571489c79ed59/scripts/html/chrome_badge_metrics_test.ts) は、静的な予約画面のバッジ2個について Chrome のテキスト幅と余白を測る。KRR を呼び出さない。テスト、入力 HTML、ブラウザー設定の共通部分が同じ内容であることと、[HTML #38 の Chrome 検査14件](https://github.com/yukiyukiyukihiro/katana-render-html/actions/runs/52511067255/job/162456728348)の成功を確認した。KRR からこの1件とその登録を取り除いた。入力 HTML は残している。

- `renderer_transfer.rs` から分離先のコンストラクターを直接呼び、上の条件を再検査する3件を外した。代わりに公開経路と元の具体型の一致を1件で検査する。
- `runtime_path_owner_tests.rs` では引き続き外部パスと同梱資産の両方を実際の描画モジュールへ渡す。環境を変える JVM と V8 の混在テストは独立プロセスに残す。
- `assets_compat.rs` の5件は同じ `embedded-v8` 条件で `non_env_integration` から実行する。アーカイブの範囲や元資産と生成物の対応は KRR が管理している。個別に呼ぶ場合は `just --command cargo test --locked -p katana-render-runtime --test non_env_integration -- assets_compat::` を使う。
- Mermaid と Draw.io を埋め込んだ HTML を Chrome と比較する22件は統合側の検査として維持する。分離先の HTML 単体試験や性能計測とは分ける。
- 同じテストファイルでも別々の作業ツリーのスクリプトを読んでいる場合は、片方が成功しても他方の変更を検出できない。KRR の配布、検査登録、実行時の空き容量、開始時と公開直前の依存確認は残す。

## 分離の効果を判定する条件

第一指標は、変更に着手してから分離先の作業と調整を含めて利用側の受け入れが終わるまでの実時間。品質、ピークメモリ、容量を悪化させず、短縮が測定のばらつきを超えることを採用条件とする。並列のジョブ時間を足した値を実時間に使わない。

機能単独、共有機能、統合公開の各変更を、分離前、同じリポジトリ内で crate と CI を分けた構成、現在の分離構成で比べる。変更内容と期待結果、ソース、依存、検査範囲、OS・CPU・ツール・並列度・負荷を合わせる。キャッシュ有無ごとに試行順を交替し、再試行、CI 待ち・実行時間、延べ runner 時間、検査名・実行件数とスキップ理由、関与したリポジトリ・PR・公開回数を保存する。ピーク RSS は同時点の親子プロセスの合計を使い、共有ページの重複を明記する。容量は同じ inode を一度だけ数え、開始時、最大、終了時を分ける。HTML の既存の CPU 使用率判定と 84 条件各25回の正式測定はこの予備計測とは別に維持する。

取得済みの履歴では、検査を分けた `608ed23e` と `c40d7e58` はともに従来の4つの直下 crate のままだった。中間構成の同一ソースと独立 CI の組を特定できなかった。分離前後の公開 CI は検査範囲も異なる。v0.4.26 と v0.4.31 では `non_env_integration` の直下モジュールが8個と2個で、Cargo.lock も違う。Chrome の5つの試験ファイルと共通設定は同一だが、固定された Playwright が 1.65.2 と 1.66.1 で異なる。[旧版](https://github.com/yukiyukiyukihiro/katana-render-runtime/actions/runs/48099457055)と[現行版](https://github.com/yukiyukiyukihiro/katana-render-runtime/actions/runs/52923405540)の経過差48分50秒を分離の効果には数えない。**3構成×3ケースの正式な比較は未完了**。

## 同じ分離構成での局所測定

2026年12月31日、Apple M2 Max、macOS 27.2.1、Cargo.lock は v0.4.31 と同じ。依存をビルド済みにし、KRR と KRR assets の dev 出力だけを保護付き clean で毎回回収した。2並列で `cargo test --locked --all-features -p katana-render-runtime` に変更前は2つ、変更後は1つの結合テスト対象を指定し、テストスレッドは2。全試行でテスト名と成否を照合した。古い実行ファイルが残っていた初回の観測は破棄し、旧ターゲット名を認識する構成で回収してから測り直した。

| 観測項目 | 変更前 | 変更後 |
|---|---:|---:|
| 結合テストの実行数 | 17 | 15 |
| リンクした実行ファイル | 2 | 1 |
| 実行ファイルの合計割当量 | 239.70 MiB | 168.42 MiB |
| target の開始時から終了時までの増分の中央値 | 289.96 MiB | 217.20 MiB |
| 再ビルドからテスト終了までの秒数 | 7.73 / 5.06 / 5.27 | 3.77 / 3.83 / 3.88 |
| 観測した親子合計 RSS 最大値の中央値 | 1999.86 MiB | 1230.50 MiB |
| 同時実行中の他プロセスの CPU 使用率の平均範囲 | 43–53% | 35–37% |

各3回の予備測定。RSS は約80 ms の待機を挟んだ標本であり瞬間最大の保証はない。一方、3回のビルドと準備工程を囲むプロセスから取得した `getrusage(RUSAGE_CHILDREN).ru_maxrss` は 954.23 MiB から 974.81 MiB へ増加した。これは同時点の親子合計と異なる指標であり、メモリ非劣化の判定は保留する。変更後は他の作業の負荷が軽く、検査ツールのビルドで既存の target 容量も異なる。実行ファイルの減少量は3回とも同じだった。時間と RSS は参考値で、全工程の改善率を示さない。

### 検査ツール

`inspectSources` が各 JavaScript・TypeScript ファイルを読み取るとき、実行環境と Bun、Playwright の登録判定で1回の構文解析を共有する。両方に登録されるテストも別々に数える。Python の検査では、同じ検査内で読み取った Justfile の内容が同一なら定義を再解析しない。入力の変更や別の検査へ前回の判定を持ち越さない。

v0.4.31 の `owned-scan.ts`、`owned-javascript.ts`、`owned-python.ts` と変更後の3ファイルを同じ入力と共通の依存で比較した。各版を1回ずつ準備実行し、両版に読み込み済みの同じソースを渡した。呼び出す順を組ごとに入れ替え、6組ともソースのハッシュ、言語別件数、試験一覧、型検査の対象、警告・エラーを含む結果全体の一致を確認した。時間は走査関数のみを対象とし、Git の列挙や検査ツール起動は含めていない。

| 入力 | 変更前の中央値 | 変更後の中央値 |
|---|---:|---:|
| バッジ試験の移管前 2,170ファイル | 867 ms | 343 ms |
| 移管後 2,169ファイル | 946 ms | 369 ms |

移管後の入力は Rust 537、TypeScript 778、JavaScript 101、Python 753 ファイル。変更前後とも Bun 対象は269、Playwright 対象は5ファイル、検出した問題は0件だった。

### ブラウザー

正規化した検査コマンド14行の元のハッシュを照合し、移管するファイル名の1引数だけを除いたハッシュを事前に算出した。変更後の正規化結果と一致した。実行登録から外す前に、古い登録を検出する2件のテストが失敗し、修正後に両方とも成功した。

`just browser-contract-test` は変更前41件すべて成功（43.0秒）、変更後40件すべて成功（43.7秒）。Playwright の列挙と成功ログを照合し、削除した1件を除いた名前・順序が同一だった。各1回の実測ではブラウザー検査全体の時短は確認できなかった。タイムアウト、再試行回数、ワーカー数は変更していない。

## 変更の確認

- KRR の `--all-features --tests` は28件成功。結合テストの全3試行で、資産5件はモジュール名が付いたことを除き試験名と結果が一致した。資産を独立して再リンクする設定は AST 検査で検出する。
- HTML ハーネスの契約試験は848件成功。検査対象の走査変更後に登録検査742件を実行し、Chrome 1件の移管後に影響する157件を再実行した。移管前と同じ条件で抽出した158件との差は、削除したファイルの欠落を拒否するテストのみ。移管後の全件再実行や全 OS の CI をこの結果に含めていない。
- `just biome` は移管後も16項目成功。変更した実装の最大は186行で、201行を拒否する負例も成功した。リポジトリ全体では自作2,174件中235件が上限を超えている。超過したパスと行数は変更前から変わっていない。
- 既存の超過は公開処理61件、Mermaid 56件、HTML 29件、ランタイム本体24件、ビルド20件、フック15件、バンドル14件、検査ツール8件、資産3件、Draw.io 2件、Moon 設定・時間計測・fixture 各1件。全域の超過解消は #185 に残る。
