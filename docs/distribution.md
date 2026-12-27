# チームへの配布と更新

配布方法は、リポジトリの URL とメンバーが使う環境で選びます。

| 利用環境 | おすすめの配布方法 | 更新 |
| --- | --- | --- |
| ChatGPT と `github.com` | [管理者が GitHub から取り込む](#github-sync) | 日次同期または手動同期 |
| ChatGPT と `*.ghe.com`・自社運用の GitHub Enterprise Server | [管理者がプラグイン単体の ZIP を登録する](#zip) | 版ごとにアップロード |
| Git を使える Codex CLI 利用者 | [各端末から直接導入する](#cli) | Git から取得 |

[GitHub Enterprise Cloud](https://docs.github.com/en/enterprise-cloud@latest/admin/overview/about-github-for-enterprises) には複数のホストがあります。[OpenAI が同期対象として明記しているのは github.com の公開・非公開リポジトリ](https://help.openai.com/en/articles/20001504-importing-and-syncing-plugin-marketplaces-from-github)です。社内のコードを ChatGPT に取り込めるか、先に組織の規程を確認してください。

## 配布前に確認すること

- **公開範囲**　チーム用のリポジトリには Private を推奨します。[Internal は他の組織を含む Enterprise 全体から閲覧できます](https://docs.github.com/en/enterprise-cloud@latest/repositories/creating-and-managing-repositories/about-repositories#about-internal-repositories)。配布物に秘密情報や顧客資料を含めないでください。
- **少人数での試験**　まず許可された端末か検証用ワークスペースで、[会議メモの例](../examples/meeting-notes.md)を試します。**スキルだけのプラグインは、既定の導入先を特定のロールに絞っても、他の対象メンバーが利用できる場合があります。** [ロールによる制御の範囲](https://help.openai.com/en/articles/11509118-admin-controls-security-and-compliance-for-plugins-and-apps)
- **外部接続**　必要なアプリの利用許可と接続先の認証を別途確認します。MCP サーバーを直接定義すると HTTPS でも **Desktop only** になる場合があります。Web が必要なら実際に一般メンバーの権限で動作を確かめます。[対応環境とアプリ参照](https://learn.chatgpt.com/docs/enterprise/plugin-management#desktop-only-plugins)

<a id="github-sync"></a>

## GitHub から ChatGPT に同期する

初回も日次同期も、有効な項目は個別承認なしで取り込まれ、新規項目は原則 **Available** になります。**取り込む前に** [配布ブランチの保護](#review)を設定し、[カタログ](../.agents/plugins/marketplace.json)に配布できるものだけが載っていることを確認します。

1. ワークスペース管理者がカタログとすべての参照先を読める GitHub アカウントを用意します。必要に応じて組織の承認を受け、[SSO](https://docs.github.com/en/enterprise-cloud@latest/authentication/authenticating-with-single-sign-on/about-authentication-with-single-sign-on) を済ませます。
2. [Admin Console](https://admin.openai.com/) で配布先を選び、**Plugins → Add → Import marketplace** を開きます。
3. **Source** に `https://github.com/ORG/REPO` を入力します。ブランチやフォルダの URL は含めません。この構成では **Path** は空欄です。**Branch, tag, or commit** は継続配布なら `main`、特定の版だけを試すならコミット ID を指定します。
4. GitHub へのアクセスを承認し、**Import results** を項目ごとに確認します。任意導入は **Available**、既定での導入は **Installed** を選びます。カタログの `policy` はワークスペースに反映されません。
5. メンバーは **Plugins → ワークスペース名** で対象を探し、必要ならインストールして新しいチャットで試します。

<a id="zip"></a>

## ZIP を ChatGPT に登録する

承認済みの版をチェックアウトし、リポジトリのルートで実行します。

```sh
python3 tools/marketplace.py build
```

GitHub.com と `*.ghe.com` では、Actions の **Verify plugins** で成功した main の実行結果からも取得できます。1件ならその ZIP、複数なら `plugins.zip` を展開した中の個別 ZIP を使います。照合用の `SHA256SUMS` もダウンロードできます。GitHub Enterprise Server では利用できるランナーに合わせ、ローカルでの生成を基本にしてください。

アップロード権限のある管理者が **Plugins → Add → Upload plugin** で `dist/meeting-notes-0.1.0.zip` などを選び、配布先を確認します。ZIP の直下に `plugin.json` があることを確かめてください。更新時は同じプラグインの **Upload new version** を使います。GitHub 同期で管理中のものは GitHub 側から更新します。[ZIP の登録と更新](https://help.openai.com/en/articles/20001256-plugins-in-chatgpt)

<a id="cli"></a>

## Codex CLI に直接導入する

各メンバーにリポジトリの読み取り権限が必要です。`HOST/ORG/REPO` は実際の Git ホスト名、組織名、リポジトリ名に置き換えます。URL にトークンは入れません。最初に `git ls-remote` でコミット ID が返ることを確認します。

```sh
repo='https://HOST/ORG/REPO.git'
GIT_TERMINAL_PROMPT=0 git ls-remote "$repo" HEAD
codex plugin marketplace add "$repo" --ref main
codex plugin add meeting-notes@team-plugins
codex plugin list -m team-plugins --json
```

`@` の右側はカタログの `name` です。名前を変更した場合はコマンドにも反映します。導入後は新しいセッションで試します。今すぐ更新するには `codex plugin marketplace upgrade team-plugins` を実行し、再度一覧で版を確認します。[CLI リファレンス](https://learn.chatgpt.com/docs/developer-commands#codex-plugin)

<a id="review"></a>

## 配布ブランチの保護と更新

以下はチーム運用の推奨設定です。

1. `main` の `.github/CODEOWNERS` に次の行を入れます。`@ORG/plugin-maintainers` はリポジトリに書き込み権限のある実在のユーザーか、書き込み権限が直接付与された可視のチームに置き換えます。

   ```text
   * @ORG/plugin-maintainers
   ```

2. GitHub の **Settings → Rules → Rulesets** で `main` を対象に、プルリクエスト、コードオーナーの承認、変更後の再承認、CI の `verify` の成功を必須にします。ファイルを置くだけでは承認は必須になりません。[CODEOWNERS](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-code-owners)・[ブランチのルール](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/available-rules-for-rulesets)
3. 変更したプラグインの版を上げ、CI の結果と同梱ファイルを確認します。マージ後は日次同期を待つか **Plugins → Marketplaces → 対象 → Sync now** を選び、同期結果と一般メンバー側の動作を確認します。

| 場面 | 管理者の対応 |
| --- | --- |
| 同期完了後に一部が更新されない | 結果の項目別エラーを確認します。無効な更新では前の正常版が残ります。修正して再同期します。 |
| 配布後に不具合が判明 | 必要に応じて利用を停止し、正常だった内容に戻して版を上げ、同じ経路で再配布します。 |
| 管理者が交代 | 同期には登録した管理者の GitHub 接続を使います。新管理者が同じ Source・Path・ブランチ等を指定して再登録します。 |
| ひとつのプラグインを廃止 | カタログから消しても配布済みのコピーは残ります。管理画面で対象の利用を停止します。**マーケットプレイス全体を削除すると、そこから取り込んだ全プラグインが削除されます。** |

[OpenAI の同期・引き継ぎ・削除の手順](https://learn.chatgpt.com/docs/enterprise/plugin-management)
