# BLG Viper — 青いヘビのピクセルアニメーションカーソル

[中文](../README.md) · [English](README.en.md) · **日本語** · [한국어](README.ko.md)

青とピンクの BLG ユニフォームを着た、ちびキャラの Viper と小さな青いヘビをテーマにした非公式ファン作品です。**全18種類、各4フレーム、32×32・48×48・64×64** のサイズを収録しています。イラスト制作には AI を使用し、切り出しとクリック位置の調整・確認を行いました。

![アニメーションプレビュー](preview.gif)

## ダウンロード

**[v1.0 全OS対応 ZIP をダウンロード](https://github.com/ccvcpy/blg-viper-cursors/releases/download/v1.0/blg_viper_blue_snake_PixelCursors_AllOS_Release.zip)** · [リリースページ](https://github.com/ccvcpy/blg-viper-cursors/releases/tag/v1.0)

上記の ZIP をダウンロードしてください。GitHub が自動生成する「Source code」は、インストール用パッケージではなく制作・再ビルド用のソースです。

## Windows 10 / 11

1. ZIP を展開し、`Windows_一键图形安装器_blg_viper_blue_snake_Setup.exe` を起動します。
2. **安装 48×48 · 推荐**（48×48 をインストール・推奨）をクリックします。**安装 64×64 · 大号** は大きめ、**安装 32×32 · 迷你** は小さめです。
3. 初回インストール時に、現在のカーソルが自動でバックアップされます。元に戻すにはインストーラーを開き、**还原安装前的旧指针**（インストール前のカーソルに戻す）を選択してください。**恢复 Windows 默认** は Windows 標準に戻すボタンです。

代替方法：`Windows_绿包备用/win_48px/` 内の `Install_48px.bat` を実行します。

インストーラーの表示言語は現在中国語です。Windows には17種類のシステムカーソルを適用します。追加の「つかむ／ドラッグ」状態は、プレビューと macOS/Linux で利用できます。Windows には対応する共通のシステムカーソル枠がありません。

## macOS

1. [Mousecape](https://github.com/alexzielenski/Mousecape/releases) をインストールします。
2. `File → Import Cape…` から `macOS_Mousecape/` 内の `.cape` を読み込みます。
3. 読み込んだテーマを右クリックし、**Apply** を選択します。

1×・2× Retina 画像を収録しています。ファイル形式は確認済みですが、Mac 実機での動作確認は行っていません。

## Linux

展開したパッケージ内で、次を実行します。

```bash
bash Linux_Xcursor/install.sh
```

デスクトップのカーソル設定で **BLG-Viper-Blue-Snake** を選択します。32/48/64/96 サイズの Xcursor を収録しています。対応状況はデスクトップ環境によって異なります。ファイル形式は確認済みですが、Linux デスクトップ実機での動作確認は行っていません。

## プレビューと再ビルド

ZIP にはブラウザー用オフライン試用ページ、1080p GIF、クリック位置の確認画像も同梱しています。ソースをダウンロードした場合は `docs/playground.html` をブラウザーで開いてください。[確認画像](hotspots.png)の水色の円が実際のクリック位置です。

再ビルドには Python 3.10 以上、Pillow、NumPy が必要です。リポジトリのルートで次を実行します。

```bash
python -m pip install -r requirements.txt
python scripts/build_cursor_pack.py --config cursor_config.json
python scripts/calibrate_cursor_pack.py
python scripts/export_showcase_gif.py --config cursor_config.json
python scripts/build_windows_installer.py --config cursor_config.json
```

Windows 実行ファイルの生成には、Windows の .NET Framework C# コンパイラーが必要です。完成品は `dist/`、プレビューは `preview/` に出力されます。6枚の元画像を収録しているため、再生成せずにビルドできます。

## クレジット

人物の肖像、BLG の商標、参考イラストに関する権利は各権利者に帰属します。美術素材全体について、別途オープンライセンスは宣言していません。
