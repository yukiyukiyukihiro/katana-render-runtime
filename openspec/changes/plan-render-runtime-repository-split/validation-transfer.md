# 検査の移管と所要時間をどう判定したか

[Issue #185](https://github.com/yukiyukiyukihiro/katana-render-runtime/issues/185) の基準は公開済みの KRR v0.4.32（`87518771`）。[変更前の試験一覧](validation-baseline.json)と[公開契約](release-contract-baseline.json)は作成時の版を維持する。機能別の分担と採用した局所改善は[検証コスト](validation-cost.md)に記載した。

## 判定条件と観測範囲

最初の変更から利用側の受入終了までを比較する。同一の入力差分、API・CLI、テスト集合、OS・CPU・ツール、並列度、キャッシュ、負荷と試行数を前提とする。順序を交替し、対ごとの差がばらつきを超え、品質・ピーク RSS・容量が悪化しない場合に限り短縮として採用する。RSS は同時点の親子の和で共有ページを重複計上し得る。容量は同じ inode を一度だけ数える。端末単独の検査には CI の割当待ちも配布待ちも発生しない。取得できない値は未測定として扱う。

| 構成 | 機能単独の小変更 | 共有層の変更 | 統合公開 |
|---|---|---|---|
| A 分離前 | `805d1992` の Draw.io 入力を固定 | 旧版の同一差分なし | v0.4.26 の実績のみ |
| B 同じリポジトリで crate と CI を分割 | 未比較 | 未比較 | 未比較 |
| C 公開パッケージを組み合わせる構成 | v0.4.32 の同一入力を照合。分離後どうしの局所計測は別掲 | 同じ差分を全所有元で測った記録なし | v0.4.31 と v0.4.32 の実績のみ |

`608ed23e`、`c40d7e58` は直下の4 crate を維持して検査を分担した。B の実行履歴は確認できない。B を実験で補う場合、固定ソースの内部 crate と公開依存の解決結果を照合し、独立したジョブを同じ入力から実行する必要がある。ローカルで同じファイルを並べても、PR・公開間の待ちや CI の実行構成は復元できない。既存版の再公開は行わない。

### A と C の小さな対照試験

2027年1月1日に M2 Max、macOS 27.2.1、同一の Bun 1.4.5 で `scripts/drawio` の `resource-common.ts`、`resource-image-validation.ts`、`resource_image_validation_test.ts` を Git から独立して取得し、3ファイルの SHA-256 が版間で一致した。各版で HTML 応答を PNG として拒否し、正しい PNG を受理する1件を実行した。負荷の1分値が12以下、空き25 GiB超を要求した。初回は負荷条件を満たさず測定を見送り、実測時の負荷は9.56～9.79。各版1回の準備後、毎回新規プロセス・1並列、OS のキャッシュを温めたまま C→A、A→C の順を3回繰り返した。全試行が成功、各2検証・スキップ0。PR・公開・CI は各0件。

| 指標 | A | C |
|---|---|---|
| 起動から終了までの実時間（ms） | 30.309 / 29.067 / 32.747 / 29.547 / 31.141 / 31.347 | 30.754 / 31.224 / 31.555 / 31.520 / 30.989 / 30.746 |
| 中央値（ms） | 30.725 | 31.107 |
| wait4 の最大 RSS の中央値（バイト） | 25,018,368 | 25,001,984 |
| 物理割当量の開始 / 観測最大 / 終了（KiB） | 12 / 16 / 12 | 12 / 16 / 12 |

対ごとの C−A は +0.445、+2.157、−1.192、+1.973、−0.152、−0.601 ms。増減は各3組。容量は作業ディレクトリを約1 ms の待ちを挟んで標本化した。wait4 の最大値は同時点の親子合算 RSS と異なる。機能に変更を加えない対照試験であり、短縮・メモリ非劣化および分離の効果は認定しない。

## GitHub Actions の実績

単位は秒。開始待ちは最初のジョブまで、待ち合計は各ジョブの作成から開始、実行は各ジョブの実行区間の和集合、延べは各実行時間の和、経過は run 作成から最終更新。各行は再試行なしの採用 run のみ。並行する待ちと実行を加算しない。

| KRR | 開始待ち | 待ち合計 | 実行 | 延べ | 経過 | 成功 / スキップ |
|---|---:|---:|---:|---:|---:|---:|
| [0.4.26 CI](https://github.com/yukiyukiyukihiro/katana-render-runtime/actions/runs/48099457055) | 3 | 16 | 6962 | 10218 | 6976 | 7 / 3 |
| [0.4.26 公開](https://github.com/yukiyukiyukihiro/katana-render-runtime/actions/runs/48125622204) | 3 | 4 | 185 | 185 | 191 | 2 / 0 |
| [0.4.31 CI](https://github.com/yukiyukiyukihiro/katana-render-runtime/actions/runs/52923405540) | 7 | 39 | 4016 | 6121 | 4046 | 7 / 3 |
| [0.4.31 公開](https://github.com/yukiyukiyukihiro/katana-render-runtime/actions/runs/52932698430) | 6 | 19 | 475 | 653 | 490 | 5 / 0 |
| [0.4.32 CI](https://github.com/yukiyukiyukihiro/katana-render-runtime/actions/runs/53081696747) | 6 | 37 | 2983 | 5322 | 3002 | 7 / 3 |
| [0.4.32 公開](https://github.com/yukiyukiyukihiro/katana-render-runtime/actions/runs/53087169016) | 2 | 10 | 400 | 645 | 408 | 5 / 0 |

v0.4.32 は変更範囲の判定、ソース検査、macOS・Linux・Windows、HTML の時間・RSS、公開前検査が成功した。完全検査のため自動化変更専用のソース検査・ビルド・公開前検査の3ジョブは対象外。公開は版の確定、配布、3 OS の独立インストール。KRR 1 repo、[統合 PR 1件](https://github.com/yukiyukiyukihiro/katana-render-runtime/pull/199)、[リリース1回](https://github.com/yukiyukiyukihiro/katana-render-runtime/releases/tag/v0.4.32)、3 crate。11個の上流パッケージは既存の公開物。各所有元の変更着手からの経過・PR 数・公開回数・ジョブ・待ち・ピーク RSS・容量の合計は未測定。各版の検査範囲、依存、実行環境が異なる。

v0.4.31 の採用前には CI が[失敗](https://github.com/yukiyukiyukihiro/katana-render-runtime/actions/runs/52853273130)、[再度失敗](https://github.com/yukiyukiyukihiro/katana-render-runtime/actions/runs/52879828427)、[修正後に成功](https://github.com/yukiyukiyukihiro/katana-render-runtime/actions/runs/52914980568)した。これらの経過は各4004、3827、3335秒。統合後にも所有元の公開待ちや差し戻しがあり得るため、採用 run だけで全体の短縮率を出せない。公開前の依存鮮度と最後の再照合を維持する。

## 分離計画の未完欄と対応する実物

[基準時点の tasks.md](https://github.com/yukiyukiyukihiro/katana-render-runtime/blob/87518771/openspec/changes/plan-render-runtime-repository-split/tasks.md) の未チェック393項目を行範囲で分類した。過去に失敗した試行記録を後日の合格に書き換えない。

| 行 | 件数 | 確認できたこと | 残る制約 |
|---|---:|---|---|
| 1–23 | 4 | 2.1 の公開契約、最初の親をたどった変更履歴、検査一覧を固定 | 現行の公開宣言・全呼び出しの意味的一致は一覧だけでは分からない |
| 24–42 | 3 | SVG・Bridge の個別公開と KRR の依存を照合 | 同一条件の実験用構成は未確立 |
| 43 | 1 | 3.3 の採用条件と実測対象を上記に固定 | 3構成の優劣は未判定 |
| 44–79 | 16 | 3.4–3.6 の公開先、[Draw.io 採用版](drawio-publication-current.md)と移管資料を照合 | 全 CI・調整費の再現なし |
| 80–98 | 5 | [Mermaid 採用版](mermaid-publication-current.md)と公式画像・ネイティブ検査は所有元で実施 | 旧 Mac の同条件照合は別途必要 |
| 99–120 | 8 | PlantUML・SVG・Bridge の公開ソースと fixture を照合 | 旧テスト全件の実行等価性は未確認 |
| 121–151 | 4 | 公開契約・支援・JS・MathJax と共有検証の参照先を確認 | 所有元の超過は下表に分離 |
| 152–201 | 10 | 4.1 の依存順、レジストリ解決と証跡の対応は[統合記録](integration.md)を参照 | 過去の個々の試行は当時の判定を維持 |
| 202–307 | 21 | HTML 0.4.28 の採用と KRR の診断境界を確認 | HTML 全量の新しい測定ではない |
| 308–326 | 12 | 4.2–4.3 の CLI、配布資産、3 OS の導入を確認 | KatanA・KDV・Zed 本体の受入は今回未実施 |
| 327–1425 | 309 | HTML・SVG などの個別試行と再開条件は元記録に保持 | 現在のソースに対する合格証跡に転用しない |

### 何を残し、何を所有元へ移したか

- KRR の単体試験は振り分け、変換、引数、エラー伝播、公開名を扱う。公開資産選択は `non_env_integration` に集約した。実パッケージ結合、CLI の引数と出力、ライブラリ境界、資産の収録とサイズ、3 OS の導入は実物を使う。
- [公開元の一覧](../../../docs/release/module-proofs.json)にある11 crate はレジストリのアーカイブを SHA-256 で照合した。所有元の欠落エラーと HTML バッジの試験を KRR で再実行しない根拠は[対応する4件](validation-cost.md)を参照。製品の実行と検証時の入出力を照合する検査は維持する。
- `805d1992` の1,143パスを `87518771` と Git オブジェクト単位で照合した。同じパスで不変266、変更97、旧パスなし780。780のうち公開アーカイブに同じ内容が369（SVG 202、HTML 108、Mermaid 24、Draw.io 23、Bridge 8、PlantUML 2、MathJax 1、Support 1）。Draw.io の公開元 Git にさらに19。388は同じファイル名の候補のみ（単一370、複数18）、4は同名候補なし。名前の一致だけで移管済みに数えない。
- 旧 fixture・関連ソース18点のうち16点は KRR で不変。変更2点は CLI の `cli_commands.rs`、`cli_render_regression_tests.rs`。所有元に同じ内容があるファイルは Draw.io 1,899/1,899、Mermaid 588/588、PlantUML 22/22、SVG 3,662/3,662、HTML のハーネス 1/1、ブラウザ 5/5、一般 14/15。一般 HTML の残る1件は要件文書。今回の KRR では14部分を順番に読み、旧入力の SHA-256 `75a2a855c10c368b6aa6b5ba8f82259d882e9797cda345acc394ee3405474f61` と照合する。

旧パスと同名の候補がない4件は、`c1da9fc8` の削除箇所と検査内容を照合した。

| 旧検査の対象 | 移管・維持の確認 |
|---|---|
| Mermaid → PlantUML → Mermaid | [KRR の結合試験](../../../crates/katana-render-runtime/tests/mixed_renderer.rs)で前後の出力を比較（`49d92351`）。所有元の単独試験では検出できないため維持 |
| マスク合成の独立した Skia 対照 | [HTML 0.4.28 の `composite_mask_boundary_tests.rs`](https://github.com/yukiyukiyukihiro/katana-render-html/blob/b7c13841d1c080ca4715593bdad571489c79ed59/src/renderer/backends/html_browser/composite_mask_boundary_tests.rs#L42-L127) に移管。SVG 0.4.55 の全被覆値・寸法・境界の検査とは別に、実際の HTML フレームを Skia の対照と比較する |
| HTML の最終グリフ | HTML 0.4.28 の `html_browser/font_frame_css_equivalence_tests.rs` で `actual_html_session_records_final_glyph_fonts` を確認 |
| html5ever と markup5ever の同時更新 | 依存と更新ツールの KRR 所有を終了。HTML 0.4.28 が両依存を所有する。パーサー回帰と旧更新ツールの5件は別の責務 |

`fractional_aa_only_matches_independent_skia_src_over_control` は、[旧対照](https://github.com/yukiyukiyukihiro/katana-render-runtime/blob/805d199265c015b515af11f3e5db640a59203d04/crates/katana-render-runtime/src/markdown/svg_rasterize_composite_mask_aa_control_tests.rs) と親モジュールの計7関数・4定数を、HTML 配布物の対応箇所と比較した。配布物の SHA-256 は `Cargo.lock` と一致した。型名の修飾と1か所の改行を除き一致する。48×48、背景 `#1e1e1e`、原点 4.296875、辺長32の矩形で、アンチエイリアスを有効にした `SrcOver` の全 RGBA 9,216 バイトを比較する。配布元の [Linux](https://github.com/yukiyukiyukihiro/katana-render-html/actions/runs/52515251541/job/162470898869) と [Windows](https://github.com/yukiyukiyukihiro/katana-render-html/actions/runs/52515251541/job/162470898915) の実行ログで当該テストの成功を確認した。Skia の版は 0.158.0 から 0.159.0 に変わっており、旧版と現在の画像を同じ Mac で採点した結果は含まない。

### 200行検査の分母

KRR の v0.4.32 の全域検査は自作2,180ファイル中233件が超過し、第三者由来323件を別に照合した。過去の全域2,159件中238件や、旧変更対象208件中0件とは集計範囲が異なる。内訳は公開61、Mermaid 55、HTML 29、crate 内24、ビルド20、フック15、実行バンドル14、品質検査8、Draw.io 2、実行資産2、Moon・計時・入力文書各1。今回の分割後は `scripts/quality/implementation_length.py --root . --mode full` を内部依存の確認にも組み込み、201行の負例を維持する。

v0.4.33 候補の全域検査で自作3,371ファイル中の超過は0件。外部323件の区分は変えていない。Biome は1,491件を検査し、分割に伴う警告308件を結合後の参照・代入と照合した。HTML の変数5件は24ファイルを復元したコードと旧版の SHA-256 が一致し、同じ設定で全体を再検査して診断0件、他の断片への代入の実在を確認した。再代入の削除と別変数への代入を拒否する回帰も追加した。

他のリポジトリについては各 Issue 記載の旧パスだけを2027年1月1日の公開ソースで再集計した。移動・削除は解消件数に含めない。各所有元での全域検査とは対象が異なる。

| 担当・Issue | 確認した HEAD | 記載数 | 同じパスで超過 | 同じパスで200行以内 | 旧パスなし | 状態 |
|---|---|---:|---:|---:|---:|---|
| [共有検証 #97](https://github.com/yukiyukiyukihiro/katana-render-validation/issues/97) | `fa49e0d3f` | 109 | 56 | 53 | 0 | 未完 |
| [JS Runtime #20](https://github.com/yukiyukiyukihiro/katana-js-runtime/issues/20) | `010c09a5a` | 4 | 3 | 1 | 0 | 未完 |
| [Mermaid #16](https://github.com/yukiyukiyukihiro/katana-render-mermaid/issues/16) | `0b4d8e2ba` | 105 | 17 | 76 | 12 | 未完 |
| [Draw.io #12](https://github.com/yukiyukiyukihiro/katana-render-drawio/issues/12) | `4469a8754` | 71 | 39 | 32 | 0 | 未完 |
| [HTML #22](https://github.com/yukiyukiyukihiro/katana-render-html/issues/22) | `b7c13841d` | 249 | 0 | 247 | 2 | 完了 |

Mermaid の旧12パスはブラウザ・DOM 処理、HTML の旧2パスは DOM 起動コードと要件文書。JS Runtime の一覧は vendor 配下を含む。ここで所有元の例外を認定しない。

## 画像の個別判定

[旧 Linux](https://github.com/yukiyukiyukihiro/katana-render-runtime/actions/runs/48099457055/job/147595902636)の一般 HTML 214件と図22件から、[0.4.31 の Linux](https://github.com/yukiyukiyukihiro/katana-render-runtime/actions/runs/52923405540)でも同名の図22件だけを掲載する。閾値は95から99に変わった。両列は各版の判定で、同一 Mac 上の入力・参照画像・フォント・採点器・分母を固定した比較はできない。[所有元の Mac 採点117件](https://github.com/yukiyukiyukihiro/katana-render-mermaid/actions/runs/52796558692)と[3 OS 各119件](https://github.com/yukiyukiyukihiro/katana-render-mermaid/actions/runs/52796558779)も別の検査である。

| 同名のケース | 0.4.26 / 95 | 0.4.31 / 99 |
|---|---:|---:|
| mermaid-class-diagram-1280x900-scroll-0 | 97.38 合格 | 99.56 合格 |
| mermaid-class-diagram-1280x900-scroll-330 | 96.95 合格 | 99.61 合格 |
| mermaid-class-diagram-1280x900-scroll-bottom | 96.95 合格 | 99.61 合格 |
| mermaid-class-diagram-960x720-scroll-0 | 97.3 合格 | 99.43 合格 |
| mermaid-class-diagram-960x720-scroll-576 | 96.27 合格 | 100 合格 |
| mermaid-class-diagram-960x720-scroll-bottom | 96.27 合格 | 100 合格 |
| mermaid-class-diagram-620x900-scroll-0 | 96.87 合格 | 99.12 合格 |
| mermaid-class-diagram-620x900-scroll-600 | 96.5 合格 | 100 合格 |
| mermaid-class-diagram-620x900-scroll-720 | 96.5 合格 | 100 合格 |
| mermaid-class-diagram-620x900-scroll-956 | 96.48 合格 | 100 合格 |
| mermaid-class-diagram-620x900-scroll-bottom | 96.48 合格 | 100 合格 |
| drawio-class-diagram-1280x900-scroll-0 | 95.65 合格 | 99.35 合格 |
| drawio-class-diagram-1280x900-scroll-346 | 95.8 合格 | 99.49 合格 |
| drawio-class-diagram-1280x900-scroll-bottom | 95.8 合格 | 99.49 合格 |
| drawio-class-diagram-960x720-scroll-0 | 96.15 合格 | 99.24 合格 |
| drawio-class-diagram-960x720-scroll-518 | 96.6 合格 | 100 合格 |
| drawio-class-diagram-960x720-scroll-bottom | 96.6 合格 | 100 合格 |
| drawio-class-diagram-620x900-scroll-0 | 96.77 合格 | 99.5 合格 |
| drawio-class-diagram-620x900-scroll-600 | 96.76 合格 | 100 合格 |
| drawio-class-diagram-620x900-scroll-720 | 96.73 合格 | 100 合格 |
| drawio-class-diagram-620x900-scroll-768 | 96.79 合格 | 100 合格 |
| drawio-class-diagram-620x900-scroll-bottom | 96.79 合格 | 100 合格 |
