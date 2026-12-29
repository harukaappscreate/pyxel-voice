# Pyxel Voice

**文字を入れると、[Pyxel](https://github.com/kitao/pyxel) が、標準の音だけでしゃべります。**

### ▶ [ブラウザでしゃべらせる](https://harukaappscreate.github.io/pyxel-voice/)（右上に「日本語」ボタンがあります）

[![文を入れると、Pyxel の画面の小さなロボットがしゃべり、MML が出てくる](images/talk.gif)](https://harukaappscreate.github.io/pyxel-voice/)

英語も、日本語も、漢字も読めます。できあがるのは、チャンネル0〜3で鳴らす4本の MML です。数秒の短い文なら、公式の [MML Studio](https://kitao.dev/pyxel/mml-studio/) で開くリンクも作れます。声は Pyxel の三角波だけでできていて、録音は入っていません。

> **個人が作った非公式のものです。Pyxel とその作者や、下の作品の作者とは関係ありません。** 無保証です。

**ほかの人の作品をもとにしています。**

- **yusei-games さんの [mml-voice](https://github.com/yusei-games/mml-voice)**：MML だけで日本語をしゃべれることを見せてくれた作品です。音の作り方と、ロボットの声は、ここから来ています。[japanese.py](pyxel_voice/japanese.py) の行の約半分は、mml-voice のものです。
- **HTS Voice「Mei」**：[MMDAgent](http://www.mmdagent.jp/) Project Team（名古屋工業大学）の、女性の声です。ここの日本語の声は、これをまねています。声のファイルの読み方は、[jbonsai](https://github.com/jpreprocess/jbonsai) と hts_engine API にならっています。
- **Ampixa Labs の [sanoTTS](https://github.com/Ampixa/sanoTTS)**：英語を声にするプログラムです。ここの英語の声は、sanoTTS が出そうとしている声をまねています。

ここで新しく作ったのは、もとの声を三角波4本に直すところ、ロボットの声の「ー」「〜」「っ」や小さい字の音、漢字と上げ下げ、英語と日本語がまざった文、そしてページです。

くわしい説明（しくみ、測った結果、確かめたことと、まだのこと）は、英語の [README.md](README.md) にあります。

## 聞いてみる

[hello.wav](samples/hello.wav)、[alice.wav](samples/alice.wav)、[numbers.wav](samples/numbers.wav)（英語）、[neko.wav](samples/neko.wav)、[hashi.wav](samples/hashi.wav)、[nobasu.wav](samples/nobasu.wav)（日本語）、[mixed.wav](samples/mixed.wav)（両方）、[robot.wav](samples/robot.wav)（もう1つの日本語の声、ロボット）。
同じ名前の `.mml` が、その音の MML です。

## 文の書き方

| 書き方 | どうなるか |
|---|---|
| ー | 1文字分、伸ばす |
| 〜 | 2文字分、声を揺らしながら伸ばす。英語でも `Hello〜` と書ける |
| ？ | 語尾を上げる |
| 春香《はるか》 | 《》の中の読みで読む |
| 10:30、10時〜12時、3.5 | 日本語のとなりなら日本語で、そうでなければ英語で読む |
| 青空文庫の文 | 印が付いたまま貼れる |

- ロボットの声は、かなだけの文を、書いてあるとおりに読みます。文の途中の助詞「は」は「わ」と書いてください。Mei は、辞書があれば、かなの文も調べて読みます。
- 漢字の読みは、まちがえることがあります。そのときは《》で読みを付けてください。

## ゲームで使う

```
pip install pyxel                  # ロボットの声で、かなだけなら、これで足ります
pip install numpy                  # 日本語の声 Mei を使うとき
pip install jpreprocess==0.2.0     # 漢字を読むとき、かなに上げ下げを付けるとき
pip install "sanotts==0.7.1"       # 英語をしゃべるとき
```

```python
import pyxel
from pyxel_voice import Style, Voice

pyxel.init(160, 120)
voice = Voice(Style(pitch=2, speed=1.1))
voice.say("Hello! 橋を渡ろう〜。")
```

日本語の声は、何も書かなければ Mei です。`Style(japanese="robot")` で、ロボットの声になります。

声を出しているあいだは、4つのチャンネルが全部うまります。曲や効果音は、しゃべり終わってから鳴らしてください。

## まだ確かめていないこと

- Safari とスマートフォン（ページは、Chromium 系のブラウザで確かめました）
- Windows と macOS での Python のプログラム
- 人が聞いた感想（聞き取りやすさの数字は、音声認識に聞かせたものです）

## ライセンス

プログラムは [MIT](LICENSE) です（`pyxel_voice/hts.py` は BSD-3-Clause、声「Mei」は CC BY 3.0）。使っている物の条件は [THIRD_PARTY.md](THIRD_PARTY.md)（英語）にあります。
**英語の声を売る物に使うときは、先に Ampixa Labs に確かめてください。**

**Mei の声を使った物を公開するときは、もとの声の名前を書いてください。**

```
声：HTS Voice "Mei"、© 2009-2013 名古屋工業大学 MMDAgent Project Team、
CC BY 3.0（https://creativecommons.org/licenses/by/3.0/）、MML に変換
```
