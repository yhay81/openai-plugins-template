# ChatGPT と Codex のチーム用プラグイン

チームで使う業務手順を、メンバーが選んでインストールできる形にまとめます。最初から動く「会議メモの整理」を使い、外部サービスや API キーなしで試せます。

[実際の入出力例](examples/meeting-notes.md)　·　[プラグインの作り方](docs/authoring.md)　·　[管理者向けの配布手順](docs/distribution.md)

## どこから始めるか

| やりたいこと | 最初の操作 |
| --- | --- |
| メンバーとして利用する | ChatGPT の **Plugins → ワークスペース名** から選び、新しいチャットで使う |
| チームの配布場所を作る | GitHub の **Use this template → Create a new repository** でチーム用の Private リポジトリを作る |
| 新しい業務手順を追加する | [下書きを作り、テストして登録する](docs/authoring.md) |
| 管理者として配る | [GitHub 同期](docs/distribution.md#github-sync)・[ZIP 登録](docs/distribution.md#zip)・[Codex CLI](docs/distribution.md#cli) から選ぶ |

## サンプルを試す

リポジトリを取得し、ルートで実行します。検査と ZIP 生成には Python 3.11 以上を使います。追加パッケージは不要です。

```sh
python3 tools/marketplace.py check
python3 tools/marketplace.py build
```

**ChatGPT** では、ZIP のアップロードが許可されていれば、Web の **Plugins → Add ZIP file** から `dist/meeting-notes-0.1.0.zip` を選んで試せます。チームへの配布は[管理者向け手順](docs/distribution.md)を参照してください。

**Codex CLI** では、ローカルのカタログから導入できます。次の操作は端末の設定にこのカタログとプラグインを追加します。

```sh
codex plugin marketplace add .
codex plugin add meeting-notes@team-plugins
codex plugin list -m team-plugins --json
```

新しいチャットで「会議メモの整理」を選んで、次の例を送ります。

> 会議メモを整理してください。説明会は月曜に開催することで決定。広報チームが金曜までに案内文を作成する。会場の予約も進めることになった。オンライン配信を併用するかは来週の会議で再検討。

開催日が決定事項に、案内文と会場予約が作業一覧に、オンライン配信が未決事項に入ることを確認します。[出力例と追加のテスト](examples/meeting-notes.md)

試用後に削除する場合は `codex plugin remove meeting-notes@team-plugins`、続けて `codex plugin marketplace remove team-plugins` を実行します。

## チーム用に仕立てる

1. 作成したリポジトリで、カタログの名前を決めます。名前はインストール時の ID に使うため、配布後は固定します。
   ```sh
   python3 tools/marketplace.py init design-team --display-name "Design Team"
   ```
2. [最初のプラグインを作成](docs/authoring.md)します。`new` で下書きを作り、`register` したものだけが[配布一覧](.agents/plugins/marketplace.json)と ZIP 生成の対象になります。
3. サンプルを配らない場合は、別のプラグインを登録後、`python3 tools/marketplace.py unregister meeting-notes` を実行します。ファイルは残ります。
4. [配布するブランチのレビュー設定](docs/distribution.md#review)を済ませ、対象リポジトリと利用者の範囲を管理者が確認します。GitHub 同期は登録済みの新規項目も自動で取り込みます。

> [!IMPORTANT]
> GitHub の閲覧権限と ChatGPT での利用範囲は別です。プラグインには、配布先で共有できる内容だけを含めてください。認証情報、顧客資料、個人メモは置かないでください。

## ファイルの役割

| 場所 | 内容 |
| --- | --- |
| [`.agents/plugins/marketplace.json`](.agents/plugins/marketplace.json) | 配布するプラグインの一覧と参照先 |
| [`plugins/meeting-notes/plugin.json`](plugins/meeting-notes/plugin.json) | Agent Plugins 1.0 形式の名前、版、作者と表示設定 |
| [`skills/action-items/SKILL.md`](plugins/meeting-notes/skills/action-items/SKILL.md) | モデルがスキルを使う条件と実行手順 |
| [`tools/marketplace.py`](tools/marketplace.py) | 下書き、登録、検査、ZIP と SHA256SUMS の生成 |
| [`.github/workflows/verify.yml`](.github/workflows/verify.yml) | PR の版チェック、テスト、main の配布ファイル生成 |

このテンプレートの対象は、同じリポジトリに本体を置き、スキルを1つ以上含むプラグインです。[OpenAI のパッケージ仕様](https://developers.openai.com/plugins/build/plugins)・[クライアントごとの対応状況](https://learn.chatgpt.com/docs/plugins)
