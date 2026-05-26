# Test Image Credits

評価ハーネスで使用する肌画像のライセンスと出自を記録。

## 合成画像（synthetic）

| Filename | 出自 | License |
|---|---|---|
| `synthetic_face.jpg` | MakiNest AI 内部生成（PIL で楕円 + テクスチャ合成） | パブリックドメイン相当（生成物） |
| `synthetic_face_v2.jpg` | MakiNest AI 内部生成（v2、annotate テスト用） | パブリックドメイン相当（生成物） |

これらは AI 生成画像ではなく、PIL/Pillow で図形ベースで合成した「肌っぽいテクスチャ」。
個人特定性ゼロ、肖像権の懸念なし。

## Unsplash 画像（Zenn 1 記事の実機検証で使用）

Unsplash License は商用利用可・改変可・帰属任意（推奨）。
MIT License 配下で再配布する場合、Unsplash License と両立する（MIT は画像ファイルに対する追加要件なし）。

| Filename | Photographer | URL | License | 用途 |
|---|---|---|---|---|
| `unsplash_back_spots.jpg` | Olga Thelavart (@olga_o) | https://unsplash.com/photos/k4ManxEQAnE | Unsplash License | Zenn 1 Chapter 5 シミ検出デモ（背中の褐色色素沈着） |
| `unsplash_face_freckles.jpg` | MUTHIA ASHIFA SALSABELLA | https://unsplash.com/photos/NXEi84bhtq0 | Unsplash License | Zenn 1 Chapter 4 6 軸肌診断デモ（顔のそばかす・赤み） |

### v1.1 で追加検討

| Filename | Photographer | URL | License |
|---|---|---|---|
| _TBD: skin_pores_01.jpg_ | (TBD) | (TBD) | Unsplash License |
| _TBD: skin_redness_01.jpg_ | (TBD) | (TBD) | Unsplash License |
| _TBD: skin_dryness_01.jpg_ | (TBD) | (TBD) | Unsplash License |

## 回避ルール（追加調達時）

- 顔全体 NG（肖像権・個人識別リスク）
- 目・口が映る画像 NG
- 頬・鼻・額のクローズアップに限定
