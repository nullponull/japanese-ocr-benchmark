# Japanese OCR benchmark — 縦書き・横書き・スキャン風の 36 枚

[English summary below](#english)

無料で使える OCR 12 種に同じ日本語の画像 36 枚を読ませて、文字の誤り率を測ったデータ一式です。画像、正解の文章、各ツールの出力、採点の台本が入っています。自分の OCR を同じ画像で測り、同じ物差しで比べられます。

結果の読み方、崩れた出力の例、処理時間の図は記事にあります: **[無料OCRのおすすめは？日本語の縦書き・スキャンで12種を実測](https://ai-media.co.jp/ocr-benchmark/)**（AIコンパス、2026年11月）

作成: 株式会社ALLFORCES（AIコンパス編集部）。測定した OCR の開発元から、提供や依頼は受けていません。

## 結果（文字誤り率。低いほど良い）

| ツール | 種類 | 横書き | 縦書き | スキャン風 |
|---|---|---:|---:|---:|
| NDLOCR-Lite | OCR | 1.04% | 0.56% | 0.35% |
| Qwen3-VL 8B（instruct 版） | 画像対応の言語モデル | 0.53% | 0.60%（エラー 4枚） | 1.78% |
| GLM-OCR | 画像対応の言語モデル | 0.74% | 0.80／0.83%（エラー 1／2枚） | 1.41% |
| Qwen3-VL 30B-A3B（instruct 版） | 画像対応の言語モデル | 0.88% | 1.00%（エラー 4枚） | 1.99% |
| Tesseract 5.5 | OCR | 5.80% | 2.60% | 2.74% |
| Gemma 3 12B | 画像対応の言語モデル | 6.21% | 9.57% | 57.8% |
| Gemma 4 12B | 画像対応の言語モデル | 5.40% | 45.8%（エラー 5枚） | 113.5%（エラー 3枚） |
| PaddleOCR（PP-OCRv5） | OCR | 0.76% | 85.0% | 84.5% |
| Mistral Small 3.2 24B（1回目のみ） | 画像対応の言語モデル | 5.98% | 89.1%（エラー 3枚） | 90.2% |
| EasyOCR | OCR | 8.04% | 98.8% | 98.8% |
| Qwen2.5-VL 7B | 画像対応の言語モデル | 0.88／0.83% | 284.2／269.3% | 5.96／6.35% |
| DeepSeek-OCR | 画像対応の言語モデル | 1.00% | 392.7／461.5% | 330.9% |

- 1 条件につき画像 12 枚、正解は 4,314 字。2 回測り、値が違う時は「1 回目／2 回目」で書いています。Mistral Small 3.2 24B は 1 回目の値です。
- 「エラー N枚」は、Ollama がエラーを返したか 15 分で打ち切った画像の数です。その画像を除いて計算しました。
- PaddleOCR は縦書きの行を左から並べて出力します。行の位置で右から並べ直すと、縦書きは 11.5%、スキャン風は 4.22% になります（`out/run*/paddleocr_rtl`）。
- 100% を超える値は、同じ文を繰り返して正解より長い文章を出力したものです。
- 表の 12 種のほかに、`out/` には条件を変えた 4 つの出力も入っています。`paddleocr_rtl`（行を右から並べ直した版）、`tesseract_psm5`（縦書きのまとまりとして読む設定）、`vlm_qwen3-vl_8b` と `vlm_qwen3-vl_30b`（考える過程を書いてから答える版）です。

## 中身

| 場所 | 中身 |
|---|---|
| `data/*_h.png` / `*_v.png` / `*_s.jpg` | 横書き / 縦書き / スキャン風の画像（各 12 枚） |
| `data/gt.json` | 正解の文章 |
| `out/run1/`, `out/run2/` | 各ツールの出力（1 画像 1 ファイル） |
| `results/summary.json` | 条件と回ごとの置換・脱落・挿入の数と誤り率 |
| `results/failures.json`, `results/meta*.json` | 空の出力の数、版、処理時間 |
| `results/recheck_2026-12-29.json` | `data/` の画像で読ませ直した結果と、画像のハッシュ |
| `scripts/` | 画像の作成、OCR の実行、採点、画像をずらす確認 |

文章は青空文庫の 6 作品（山月記・高瀬舟・走れメロス・どんぐりと山猫・こころ・羅生門）から 2 か所ずつ取りました。字は Noto Sans JP（横書き）と Noto Serif JP（縦書き）の 24px です。スキャン風は、縦書きの画像を 0.8 度傾け、ぼかしとざらつきを加え、紙の色を重ねて JPEG にしました。

`data/` の画像は、2026-12-27 に `scripts/make_images.py` で作り直した物です。文章・組み方・乱数の種は 2026年11月の測定と同じで、`out/` は 11 月の測定の出力です。11 月の画像ファイルは残していなかったので、2026-12-29 に、CPU で動く 4 種（Tesseract・EasyOCR・PaddleOCR・NDLOCR-Lite）に `data/` の画像を読ませ直しました。PaddleOCR の並べ直し版を含む出力 360 件は、すべて 11 月と同じでした。

この比べ方で画像の違いに気づけるかも確かめました。縦書きの列を 1〜2 px ずつ動かした画像（`scripts/shift_test.py`）では、12 枚のうち EasyOCR は 12 枚、Tesseract は 6 枚で出力が変わります。画像対応の言語モデルの出力は 11 月の物です。版と件数は `results/recheck_2026-12-29.json` にあります。

## 自分の OCR を測る

1. `data/` の 36 枚を OCR に読ませ、`out/run1/<名前>/<画像の名前>.txt` に保存する（例: `out/run1/myocr/kokoro_a_v.txt`）。2 回目は `out/run2/` に置く。
2. `python3 scripts/score.py .` を実行する。標準ライブラリだけで動き、数分かかります。
3. 誤り率の表が表示され、`summary.json` に同じ値が書き出される。

採点は、正解と出力の両方を NFKC で正規化し、空白と改行を除いてから、文字の編集距離を数えます。誤り率は（置換＋脱落＋挿入）÷ 正解の字数を、12 枚分まとめて計算した値です。

## 引用とライセンス

| 対象 | ライセンス |
|---|---|
| `scripts/` | MIT（[LICENSE](LICENSE)） |
| `data/`（画像と正解。文章は著作権の保護期間が終わった作品） | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/deed.ja) |
| `results/` と、この README の表 | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/deed.ja) |

`out/` は各ツールの出力をそのまま保存した物で、ALLFORCES の権利は主張しません。ツールの利用条件は、それぞれの配布元で確認してください。

結果を引用する時は、次のように書いてください。

> AIコンパス編集部「無料OCRのおすすめは？日本語の縦書き・スキャンで12種を実測」2026年11月 https://ai-media.co.jp/ocr-benchmark/

間違いを見つけた時は、Issue で知らせてください。

## English

Character error rates of 12 free OCR tools and vision-language models on the same 36 images of Japanese text: 12 horizontal, 12 vertical and 12 scan-like pages (4,314 reference characters per condition; two runs, one for Mistral Small 3.2). The repository contains the images, the reference text, the raw output of every tool and the scoring script, so you can score your own OCR on the same pages.

- The three conditions share the same text, so a gap between the columns shows the effect of layout and degradation.
- NDLOCR-Lite (National Diet Library, runs on CPU) was the only tool below 2% in all three conditions without processing errors.
- Several tools that were below 2% on horizontal text exceeded 80% on vertical text. PaddleOCR reads each vertical line but lists the lines from left to right; sorting them right to left brings it from 85.0% to 11.5%.
- "エラー N枚" in the table is the number of images excluded because the server returned an error or timed out.

To score your own tool, save its output as `out/run1/<name>/<image id>.txt` (and `out/run2/...`) and run `python3 scripts/score.py .`. Both sides are NFKC-normalised and stripped of whitespace before the edit distance is counted.

Text: six public-domain works from Aozora Bunko. The images in `data/` were rendered again on 2026-12-27 with `scripts/make_images.py` (same text, layout and random seed); `out/` holds the output of the November 2026 measurement.

The November image files were not kept, so on 2026-12-29 we ran the four CPU tools (Tesseract, EasyOCR, PaddleOCR, NDLOCR-Lite) again on the images in `data/`. All 360 output files, including the re-sorted PaddleOCR variant, are byte-identical to the November ones. The comparison does react to small differences: moving each text column of the 12 vertical pages by 1–2 px (`scripts/shift_test.py`) changes the EasyOCR output on 12 pages and the Tesseract output on 6. The vision-language models were not run again. Versions, counts and image hashes are in `results/recheck_2026-12-29.json`.

Full write-up (Japanese): <https://ai-media.co.jp/ocr-benchmark/>. Made by ALLFORCES Inc., which publishes that article; none of the measured tools' developers sponsored or requested this work.

Code: MIT. Images and reference text: CC0 1.0. Results: CC BY 4.0.
