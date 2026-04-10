# AISP: AI Interpretable Structured Process

AISP（AI Interpretable Structured Process）は、  
**「AI の推論プロセスを、構造化されたプログラムとして明示的に表現し、実行ログまで完全に追跡できる」** ことを目的としたミニ言語 & 仮想マシンです。

通常の LLM ベース AI は内部状態がブラックボックスになりがちですが、  
AISP は以下の 4 層構造で、推論をすべて観察可能にします。

1. 自然言語入力（人間にとって自然）
2. AISP 言語（人間が読めるミニ DSL）
3. JSON 風 IR（機械処理しやすい中間表現）
4. 低レベル命令トークン ＋ 仮想マシン（VM）実行ログ

これにより、「AI が何をしようとしたのか」「どのようにその結論に至ったのか」を、  
1 ステップずつ**完全にトレース可能**な「説明可能 AI（XAI）」の土台として使えます。

---

## 1. AISP を AI としてどう使うか

### 1.1 全体イメージ

AISP を使った AI システムは、ざっくり言うとこう動きます。

```text
[ユーザーの自然言語指示]
        │
        ▼
[NL→AISP 変換 (ルール or LLM)]
        │   例: "x を 1 にして3回表示"
        │       → AISP: set x 1 / loop 3 / print x / end
        ▼
[AISP パーサ]
        │
        ▼
[AST / JSON IR]
        │
        ▼
[トークン列コンパイル]
        │
        ▼
[AISP 仮想マシン VM]
        │
        └─ ステップごとの詳細ログ（環境, スタック, 分岐結果…）
```

- 人間は「AISP コード」を読めば、AI の意図（ロジック）を理解できます。
- 開発者は JSON IR やトークン列を見れば���より低レベルな制御フローを確認できます。
- VM のログを見ると、「どの命令がどの状態を作り出したのか」が 1 ステップずつ分かります。

### 1.2 AISP が「説明可能 AI」として持つ特徴

1. **明示的なプランニング**
   - 自然言語の曖昧な指示を、`set`, `print`, `if`, `loop`, `call` といった明確な命令列に落とし込む。
   - AISP コード自体が「AI の計画（プラン）」になっている。

2. **決定論的な実行**
   - AISP コード → IR → トークン列 → VM の実行は完全に決定論的。
   - 同じ入力からは常に同じログと出力が得られるため、「なぜ？」を何度でも再現できる。

3. **完全なトレース**
   - 各命令の実行前後で、環境（変数）・スタック・PC（プログラムカウンタ）を記録。
   - `if` の条件評価結果や、`loop` の残り回数などもログに残る。

4. **段階的な可視化**
   - 「自然言語 → AISP → IR → トークン → 実行ログ」という多層構造のおかげで、
   - 人間の理解レベルに合わせて「どの層」を見るかを選べる。

例えば将来的には、「LLM が生成した AISP コードを表示しつつ、その実行ログを GUI で可視化する」と���ったことも可能になります。

---

## 2. AISP 言語仕様（人間���書くレベル）

AISP は Bash に似た、**最小限で読みやすい手続き型ミニ言語**です。

### 2.1 基本構文

サポートされる命令は以下です。

- 変数代入: `set <var> <value>`
- 出力: `print <value | var>`
- 関数呼び出し: `call <function>`
- 条件分岐: `if <condition> ... end`
- ループ: `loop <count> ... end`

#### 値（value）

`<value>` には以下のものが使えます。

- 整数リテラル: `0`, `1`, `42` など
- 真偽値: `true`, `false`
- 文字列リテラル: `"hello"`, `"x is two"` など（ダブルクォート）
- 変数参照: `x`, `msg` など（※ パーサ内部では変数���どうか判定）

---

### 2.2 set

```aisp
set x 10
set flag true
set msg "hello"
```

- 右側は AISP の値（整数、bool、文字列、もしくは変数）として解釈されます。
- 実行時には `env["x"] = 10` のように VM の変数環境に保存されます。

---

### 2.3 print

```aisp
print x        # 変数 x の中身を出力
print "done"   # 文字列を出力
```

- `print` はスタックベース VM 上では「値をプッシュ → PRINT 命令」で実装されます。
- 実装では標準出力（ターミナル）に表示します。

---

### 2.4 if

```aisp
# 形式1: 変数 == 値
if x == 2
  print "x is two"
end

# 形式2: 真偽値
if true
  print "always"
end

# 形式3: 変数の truthy/falsy 判定
if flag
  print "flag is truthy"
end
```

サポートされる条件:

- `if <var> == <value>`
- `if true` / `if false`
- `if <var>`（変数の truthy/falsy 判定）

ネストも可能です。

```aisp
if flag
  if x == 1
    print "flag and x==1"
  end
end
```

---

### 2.5 loop

```aisp
loop 3
  print "hello"
end
```

- `loop <count>` は `count` 回だけブロック内を繰り返します。
- `<count>` は整数リテラルか、整数を保持する変数が使えます。

```aisp
set n 5
loop n
  print "looping"
end
```

---

### 2.6 call（デモ用）

```aisp
call noop
```

- 現在の実装ではデモとして `call noop` のみサポート（何もしない）。
- 将来的にはユーザ定義関数や外部システムへのフックとして拡張可能です。

---

## 3. AISP の内部構造（AI としての解釈）

AISP システムは、**言語処理系＋仮想マシン＋ロガー** で構成されています。

### 3.1 パイプライン

1. **AISP コード**（ユーザー or NL→AISP 変換）
2. **パーサ**（`aisp/parser.py`）
   - コードを行単位で読み、`SetStmt`, `IfStmt`, `LoopStmt` などの AST を構築。
3. **IR 変換**（`aisp/ir.py`）
   - AST を JSON ライクな中間表現に変換。
   - 例: `{"op": "set", "args": ["x", {"type": "literal", "value": 10, ...}]}`。
4. **トークンコンパイル**（`aisp/tokenizer.py`）
   - IR を低レベル命令トークン列（`Token(opcode, args, debug)`）に変換。
   - 条件分岐やループは `JUMP_IF_FALSE`, `BEGIN_LOOP`, `JUMP_IF_LOOP` などで表現。
5. **VM 実行**（`aisp/vm.py`）
   - プログラムカウンタ `pc` を進めながらトークンを順次実行。
   - スタックと変数環境 `env` を更新。
   - 各ステップの状態を `LogEntry` として記録。

---

### 3.2 ログ（reasoning trace）

各命令ステップで、以下の情報を必ず記録します。

- `step`: 0 から始まる実行ステップ番号
- `pc_before` / `pc_after`: 命令実行前後の PC
- `instr`: 実行したトークン（`opcode`, `args`, `debug`）
- `stack_before` / `stack_after`: スタックの状態
- `env_before` / `env_after`: 変数環境（全変数）の状態
- `note`: エラーや補足情報（未使用でも OK）
- `error`: そのステップでエラーが発生したかどうか

このログを順番に追うことで、**AI の推論プロセスを命令単位で再生**できます。

---

## 4. AISP を使った簡単な AI プログラム例

### 4.1 例: 値をセットして、3 回表示し、条件チェック

```aisp
set x 1
loop 3
  print x
  set x 2
end
if x == 2
  print "x is two"
end
```

このプログラムは:

1. `x` に 1 をセット
2. `loop 3` ブロックを 3 回まわす
   - 各回で現在の `x` を出力
   - その後 `x` を 2 に更新
3. ループ終了後、`x == 2` であれば `"x is two"` を出力

### 4.2 内部で何が起こっているか（ざっくり）

- IR レベルでは `set / loop / if / print` が JSON 命令列に展開されます。
- トークンレベルでは、おおよそ次のような命令が並びます（概念的）:

```text
PUSH_CONST 1       ; set x 1
SET_VAR x

PUSH_CONST 3       ; loop 3
BEGIN_LOOP loop0

LOAD_VAR x         ; print x
PRINT

PUSH_CONST 2       ; set x 2
SET_VAR x

LOOP_ITER loop0
JUMP_IF_LOOP target=loop_body_start, loop_id=0

LOAD_VAR x         ; if x == 2
PUSH_CONST 2
OP_EQ
JUMP_IF_FALSE target=if_end

PUSH_CONST "x is two"
PRINT
```

- VM ログを見れば、「どの PC でどの命令が動き、`env["x"]` とスタックがどう変化したか」が逐一分かります。

---

## 5. 自然言語から AISP への変換（NL → AISP）

`aisp/nl.py` には、**非常にシンプルなルールベース変換**が実装されています。

例:

```python
from aisp import nl_to_aisp

nl = "print hello 3 times"
aisp_code = nl_to_aisp(nl)

# aisp_code:
# set msg "hello"
# loop 3
#   print msg
# end
```

このように、将来的には LLM / ルールエンジンなどを使って自然言語から AISP を生成し、  
AISP システムに実行させることで、「構造化された推論プラン＋完全な実行トレース」を得ることができます。

---

## 6. セットアップと実行方法

### 6.1 前提

- Python 3.10+（Anaconda でなくても OK）
- プロジェクト構成例:

```text
AISPプロジェクト/
  AISPvenv/        # venv（任意）
  aisp/
    __init__.py
    ast.py
    parser.py
    ir.py
    tokenizer.py
    vm.py
    nl.py
    utils.py
  run_aisp.py
  run_aisp_nl.py
```

### 6.2 仮想環境の有効化

```bash
cd AISPプロジェクト
source AISPvenv/bin/activate
# プロンプトが (AISPvenv) ... になればOK
```

### 6.3 AISP プログラムを実行する

`run_aisp.py` の例:

```python
from aisp import parse_aisp, ast_to_ir, compile_ir, AISPVM, pretty_print_ir, pretty_print_logs

if __name__ == "__main__":
    aisp_code = """
set x 1
loop 3
  print x
  set x 2
end
if x == 2
  print "x is two"
end
"""

    print("=== AISP Code ===")
    print(aisp_code)

    program = parse_aisp(aisp_code)
    ir = ast_to_ir(program)

    print("\n=== IR (JSON) ===")
    pretty_print_ir(ir)

    tokens = compile_ir(ir)

    print("\n=== Tokens ===")
    for i, t in enumerate(tokens):
        print(i, t)

    print("\n=== Execution Output & Logs ===")
    vm = AISPVM(tokens)
    vm.run()

    print("\n=== Detailed Logs ===")
    pretty_print_logs(vm.logs)
```

実行:

```bash
python run_aisp.py
```

---

## 7. 今後の拡張アイデア

- 条件演算子の拡張 (`>`, `<`, `>=`, `<=`, `!=` など)
- 関数定義＆呼び出し (`def`, `return`) の追加
- AISP コードや VM ログを GUI で可視化するツールの作成
- LLM を使った高度な NL→AISP 変換（プランニング＋行動生成）
- ログを JSON 形式で保存して、後から分析・可視化できるようにする

AISP はあくまで「小さく・分かりやすく・完全トレース可能な AI reasoning の模型」です。  
このシステムを土台として、自分好みの「説明可能 AI エンジン」を育てていくことができます。
