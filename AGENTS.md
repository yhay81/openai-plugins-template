# このリポジトリでの作業

- 使う人が迷わないように、日本語で簡潔に書く。実データ、顧客資料、鍵、トークンを例に使わない。
- 追加は [作成手順](docs/authoring.md) に従う。依頼が下書きまでなら配布一覧に登録しない。
- 登録済みプラグインを変更したら版を上げ、正常時と入力不足の例を確認する。新しい外部接続や操作権限はレビュー対象に明記する。
- `python3 tools/marketplace.py check` と `python3 -m unittest discover -s tests -v` を実行する。配布前には `python3 tools/marketplace.py build` で ZIP の内容も確認する。
- GitHub への反映と [ChatGPT の管理設定](docs/distribution.md) は別の操作として扱う。配布用ブランチの更新で日次同期が走る場合がある。
