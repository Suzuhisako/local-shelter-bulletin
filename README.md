# 災害時地域リソース掲示板

対象エリア向けの、インターネット不要・オフライン対応の地域災害メモ（ローカル掲示板）です。**Python 3 標準ライブラリ**と **SQLite（WALモード）** のみで構築されているため、クラウドサービスや外部通信に依存せず、同じWi-Fiルーター／LAN内の端末同士で情報を共有できます。

## 主な特徴
- **追加パッケージ不要:** Python 3 の標準ライブラリ（`http.server`, `sqlite3`, `json`, `re`）のみで動作します。
- **ローカルWi-Fi共有:** 同じネットワーク上のPCやスマートフォンから `http://<local-ip>:8080` でアクセスできます。
- **カテゴリ・地区フィルター:** カテゴリ（ガソリン／給水／店舗・食料／道路状況）と自分の地区（自由が丘、中目黒、洗足 など）で投稿を絞り込めます。
- **安全性・個人情報（PII）フィルター:** メモ欄に含まれるURL、メールアドレス、`@アカウント名`、電話番号などの長い数字列を自動でブロックします。
- **自動期限切れ:** カテゴリごとの有効期限（4〜6時間）が過ぎた投稿は自動的に削除されます。
- **WAL対応の安全なバックアップ:** `backup_shelter_db.py` は SQLite のオンラインバックアップAPIを使用しているため、サーバーを起動したままSDカードやUSBメモリへ整合性のある `.db` スナップショットを保存できます。

## クイックスタート

1. **サーバーを起動する**
   ```powershell
   python .\shelter_hub.py
   ```
   ホストPCではコンソールに表示される `http://localhost:8080` を、同じWi-Fiに接続したスマートフォンでは `http://<local-ip>:8080` をブラウザで開いてください。（※初回起動時に Windows ファイアウォールの確認が出た場合は「プライベートネットワーク」で許可してください。）

2. **データベースをバックアップする（別のターミナルで実行）**
   `G:\` の部分を実際のSDカードまたはUSBメモリのドライブ文字に置き換えて実行します。
   ```powershell
   python .\backup_shelter_db.py G:\
   ```
   スナップショットは `<ドライブ>:\shelterHub_backups\shelter_board_YYYYMMDD_HHMMSS.db` に保存されます。

## ファイル構成
- `shelter_hub.py` — HTTPサーバー、SQLite管理、バリデーション、モバイル対応Web UI
- `backup_shelter_db.py` — SDカード／USBメモリ用の安全なSQLiteバックアップスクリプト
- `shelter_board.db` — 実行時に自動生成されるデータベース（`.gitignore` によりGit管理外）

## バックアップからの復元
1. `shelter_hub.py` が起動している場合は停止します（`Ctrl + C`）。
2. SDカードまたはUSBメモリの `shelterHub_backups\` フォルダから、復元したいスナップショット（例：`shelter_board_20261220_161933.db`）を `localShelter` フォルダにコピーします。
3. コピーしたファイル名を `shelter_board.db` に変更します（既存の `shelter_board.db` を上書きし、古い `shelter_board.db-wal` や `shelter_board.db-shm` が残っている場合は削除してください）。
4. サーバーを再起動します。
   ```powershell
   python .\shelter_hub.py
   ```
   復元したスナップショットがそのまま読み込まれ、新しい投稿が入るとWALファイルも自動で再生成されます。

## バックアップとスナップショット検証

`backup_shelter_db.py` は、リポジトリ外の保存先にタイムスタンプ付きのスナップショット（`shelter_board_*.db`）を作成します。稼働中の SQLite ファイル（`shelter_board.db`、`-wal`、`-shm`）は `.gitignore` によって Git の管理対象外になります。

- **保存先の例（Windows の SD カード）:** `G:\shelterHub_backups`（ご利用の環境に合わせて存在するパスやドライブ文字に変更してください）。
- **読み取り専用での検証:** バックアップファイルの中身確認や `PRAGMA integrity_check` を実行する際は、SQLite の URI 読み取り専用モード（`file:<path>?mode=ro`）で開いてください。これにより、リムーバブルメディア上でのファイルロックや WAL/SHM サイドカーファイルの生成を防げます。

## トラブルシューティング

### バックアップ先ドライブ（例: `G:\shelterHub_backups`）が見つからない
- SD カードや外付けドライブが接続・マウントされているか確認してください。
- ご利用の環境でドライブ文字が異なる場合（または macOS / Linux の場合）は、`backup_shelter_db.py` 内の保存先パスを存在するディレクトリに書き換えてから再実行してください。

### SQLite のロックファイル（`-wal` / `-shm`）や「database is locked」が出る
- `shelter_board.db` と一緒に生成される `shelter_board.db-wal` / `shelter_board.db-shm` は、稼働中の SQLite が使用する一時ファイルです。アプリ（`shelter_hub.py`）の起動中は**手動で削除せず**そのままにしてください（`.gitignore` により Git には含まれません）。
- バックアップファイル（`G:\shelterHub_backups\shelter_board_*.db` など）の中身を確認したり `PRAGMA integrity_check` を実行したりする際は、余計なロックやサイドカーファイルを作らないよう、必ず読み取り専用モード（`file:<path>?mode=ro`）で開いてください。

### ポート `8080` にアクセスできない / `http://localhost:8080/` が開かない
- PowerShell でリスナーと応答を確認してください。
  ```powershell
  Get-NetTCPConnection -LocalPort 8080 -State Listen -ErrorAction SilentlyContinue |
      Select-Object LocalAddress, LocalPort, State, OwningProcess

  Invoke-WebRequest -Uri "[http://127.0.0.1:8080/](http://127.0.0.1:8080/)" -UseBasicParsing -TimeoutSec 5 |
      Select-Object StatusCode, StatusDescription

## 注意事項
- `shelter_board.db` および `-wal` / `-shm` ファイルは GitHub にコミット・アップロードしないでください。
