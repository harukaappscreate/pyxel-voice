# Pyxel Voice

**文字を入れると、[Pyxel](https://github.com/kitao/pyxel) が、標準の音だけでしゃべります。**

### ▶ [ブラウザでしゃべらせる](https://harukaappscreate.github.io/pyxel-voice/)（右上に「日本語」ボタンがあります）

[![文を入れると、Pyxel の画面の小さなロボットがしゃべり、MML が出てくる](images/talk.gif)](https://harukaappscreate.github.io/pyxel-voice/)

英語も、日本語も、漢字も読めます。できあがるのは、チャンネル0〜3で鳴らす4本の MML です。声は Pyxel の三角波だけでできていて、録音は入っていません。

> **個人が作った非公式のものです。Pyxel とその作者、yusei-games さん、Ampixa Labs とは関係ありません。** 無保証です。

**2つの作品をもとにしています。**

- **yusei-games さんの [mml-voice](https://github.com/yusei-games/mml-voice)**：MML だけで日本語をしゃべれることを見せてくれた作品です。ここの日本語の声は、そのプログラムをもとにしています。[japanese.py](pyxel_voice/japanese.py) の行の約半分は、mml-voice のものです。
- **Ampixa Labs の [sanoTTS](https://github.com/Ampixa/sanoTTS)**：英語を声にするプログラムです。ここの英語の声は、sanoTTS が出そうとしている声をまねています。

ここで新しく作ったのは、sanoTTS の声を三角波4本に直すところ、「ー」「〜」「っ」や小さい字の音、漢字と上げ下げ、英語と日本語がまざった文、そしてページです。

くわしい説明（しくみ、測った結果、確かめたことと、まだのこと）は、英語の [README.md](README.md) にあります。

## 聞いてみる

[hello.wav](samples/hello.wav)、[alice.wav](samples/alice.wav)、[numbers.wav](samples/numbers.wav)（英語）、[neko.wav](samples/neko.wav)、[hashi.wav](samples/hashi.wav)、[nobasu.wav](samples/nobasu.wav)（日本語）、[mixed.wav](samples/mixed.wav)（両方）。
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

- かなだけの文は、書いてあるとおりに読みます。文の途中の助詞「は」は「わ」と書いてください。
- 漢字の読みは、まちがえることがあります。そのときは《》で読みを付けてください。

## ゲームで使う

```
pip install pyxel                  # かなだけなら、これで足ります
pip install "sanotts==0.7.1"       # 英語をしゃべるとき
pip install jpreprocess==0.2.0     # 漢字を読むとき
```

```python
import pyxel
from pyxel_voice import Style, Voice

pyxel.init(160, 120)
voice = Voice(Style(pitch=2, speed=1.1))
voice.say("Hello! 橋を渡ろう〜。")
```

声を出しているあいだは、4つのチャンネルが全部うまります。曲や効果音は、しゃべり終わってから鳴らしてください。

## まだ確かめていないこと

- 本物のブラウザで、ページの英語が鳴るか（日本語は Chromium で確かめました）
- Safari、スマートフォン、Windows、macOS
- 人が聞いた感想（聞き取りやすさの数字は、音声認識に聞かせたものです）

## ライセンス

プログラムは [MIT](LICENSE) です。使っている物の条件は [THIRD_PARTY.md](THIRD_PARTY.md)（英語）にあります。
**英語の声を売る物に使うときは、先に Ampixa Labs に確かめてください。**
