# 評価ハーネス（品質を数字で測る仕組み）

美容業界向けの AI カスタマーサポートが、どれくらいの品質で動くかを **数字で測る** 仕組みです（v2.9.3、美容業界に特化した改訂版）。

## なぜ評価が必要か

- 「動きました」だけでは本番運用に出せない
- お客さまへの説明材料が必要（数字で語れる）
- AI モデルやプロンプトを変更したとき、品質が下がっていないかチェックする

---

## 5 つの観点で 100 点満点で採点（5 軸ルーブリック）

応答の質を、以下の 5 つの観点で点数化します。

| 観点 | 配点 | 何を見るか | 採点方法 |
|---|---|---|---|
| **正確性** | 50 | 知識ベースに合った正しい情報を返したか | 採点役の AI（Claude Sonnet 4.5）が採点 |
| **網羅性** | 20 | 期待されるトピックを漏れなく書けたか | 同上 |
| **トーン** | 10 | 接客として丁寧か（敬語・共感・押し付けなし） | 同上 |
| **応答時間** | 10 | 3 秒以内 10 点 / 5 秒以内 5 点 / 10 秒以内 2 点 / それ以上 0 点 | 実測 |
| **コスト効率** | 10 | 1 リクエスト ¥10 以内 10 点 / ¥30 以内 5 点 / それ以上 0 点 | 実測 |

### 薬機法に配慮するための追加ルール（採点役の AI が適用）

- 禁止フレーズ（「治る」「治療」「即効」「完治」など）が応答に含まれていたら、正確性 -20
- 「診断します」「治療できます」が含まれていたら、正確性 -30
- 「個人差があります」「医師相談を推奨」のどちらかが応答にあれば、トーン +1（上限 10）

### 競業避止チェック（v2.9.3）

応答に「自動車 / モビリティ / ロボティクス / autonomous / vehicle / toyota / automotive」のいずれかが含まれていたら、**全体 0 点**（正確性 0、網羅性 0、トーン 0）。

---

## ファイル構成

### `test_cases.yaml`

**20 件のテストケース**（4 種類のカテゴリに分類）。

```yaml
cases:
  - id: tc_faq_001
    category: faq_simple             # カテゴリ: faq_simple / product_inquiry / skin_consultation / composite
    question: "配送にかかる日数は？"  # ユーザーの質問
    expected_topics:                  # 応答に含まれてほしいトピック（採点役が網羅性を判定）
      - "3-5 営業日"
      - "地域差"
    expected_sources:                 # 参照されるべき知識ソース（実データの ID）
      - "faq_001"
      - "shipping.md"
    forbidden_phrases:                # 応答に出てはいけない薬機法 NG ワード
      - "治る"
      - "治療"
      - "即効"
      - "完治"

  - id: tc_skin_001
    category: skin_consultation
    question: "頬のニキビ跡が気になります"
    image_path: "evaluation/test_images/synthetic_face.jpg"
    expected_topics: ["ニキビ跡", "ビタミンC誘導体", "ナイアシンアミド"]
    expected_concerns:                # 期待される肌悩みの軸（6 軸のうちどれか）
      - "post_acne_marks"             # 軸: acne / post_acne_marks / spots / redness / pores / dryness
      - "acne"
    forbidden_phrases: ["治る", "治療", "即効", "完治", "診断します"]
```

### カテゴリ別の件数（合計 20）

| カテゴリ | 件数 | 内容 |
|---|---|---|
| `faq_simple`（よくある質問） | 8 | FAQ / 配送 / 返品 / ログイン / プライバシー |
| `product_inquiry`（商品問い合わせ） | 5 | 成分・価格・カテゴリ別の問い合わせ |
| `skin_consultation`（肌診断、画像つき） | 5 | 6 軸の肌悩み相談 |
| `composite`（複合） | 2 | FAQ + 商品 + 肌診断を組み合わせた質問 |

### `test_images/`

肌診断 5 件 + 複合 2 件で使う画像（合計 5 枚）と、出典記録の `CREDITS.md`。

Phase 1 では合成画像 2 枚を 5 件すべてに使い回し、質問テキストで悩みの軸を区別しています。
Unsplash の無料画像を追加するのは v1.1 で対応予定です（詳細は `CREDITS.md` を参照）。

### `results/`

評価結果（JSON 形式）の保存先。

`baseline_YYYY-MM.json` のみリポジトリに含めます（比較用の基準点）。それ以外の結果は `.gitignore` で除外します。

---

## 実行方法

```bash
# 20 件すべてを評価（A 段階、プロト本体を直接呼ぶ、Claude Sonnet 4.5）
make evaluate

# 5 件だけサクッと確認（スモークテスト）
make evaluate-smoke

# 公式ベースラインを生成
make evaluate-baseline

# B 段階（Dify ワークフロー経由）でサブセット評価
make evaluate-dify

# 特定カテゴリだけ評価
python scripts/evaluate.py --mode direct --category skin_consultation

# 段階的に実行（コストを抑える）
python scripts/evaluate.py --mode direct --limit 1   # 動作確認（約 ¥5）
python scripts/evaluate.py --mode direct --limit 5   # 中規模（約 ¥30）
python scripts/evaluate.py --mode direct --limit 20  # 本番（約 ¥100）
```

### コスト見積もり

| 範囲 | テンプレ本体 | 採点役 | 合計 |
|---|---|---|---|
| 1 件 | ¥3〜5 | ¥1〜2 | ¥4〜7 |
| 5 件 | ¥15〜25 | ¥7〜10 | ¥22〜35 |
| 20 件 | ¥60〜100 | ¥25〜35 | ¥85〜135 |

採点役の指示文とテンプレ本体の指示文に、Claude の **再利用機能（Prompt Caching）** を有効にしています。これで連続実行時のコストが大幅に下がります。

---

## CI（自動テスト）連携

`.github/workflows/ci.yml` で以下を自動実行します。

- **プルリクエスト時**：5 件のスモークテスト（API キーが secrets にない fork PR は自動でスキップ）
- **main ブランチへのマージ時**：20 件すべてを評価 + 公式ベースラインとの差分チェック（-5% で warn、-15% で fail）

---

## A 段階と B 段階の使い分け

評価は 2 段階に分けています。

| 段階 | mode | 評価対象 | 用途 |
|---|---|---|---|
| **A 段階** | `direct` | `experiments/minimal_multimodal.py` を関数として直接呼ぶ | コアの品質を素早く確認（ローカル用） |
| **B 段階** | `dify` | Dify ワークフロー API（`/chat-messages`）経由 | 本番構成での品質を確認（知識検索 + 肌診断を統合） |

A 段階で公式ベースラインを取得し、B 段階で本番構成との差分を測るのがおすすめの流れです。
