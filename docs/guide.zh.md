# Handloop 指南：你手写的部分怎么做

写于 2026-12-11。Handloop 是一个修 bug 的代码 Agent：给它一个小 Python 仓库和一段问题描述，它自己读代码、找 bug、改代码、跑测试，最后说改了什么。评测用 30 道题，每道题有 Agent 看不到的隐藏测试，用它判断 bug 是否真的修好了。

**分工**：调模型的 `chat()`、Agent 循环 `run()` 和它的四样功能由你手写，不用 AI 写这两个文件；卡住了来问。工具、题目、评分程序、LangGraph 对照组、测试和文档是 AI 助手写的。详见 `AGENTS.md`。

**环境**：在 `D:\CS\Code\handloop` 下，用 `D:\Software\Anaconda\envs\llms` 里的 Python（下面写成 `python`）。Ollama 要开着，模型是 `qwen3:8b`。

| 步 | 你写什么 | 写完怎么验 | 评测命令 |
| --- | --- | --- | --- |
| 2 | `chat()`、`run()` 的基本循环和步数上限 | `tests/test_ollama.py`、`tests/test_loop.py`，11 个 | `--label step2` |
| 3 | 报错交回模型、重复调用检测、结束前检查 | `tests/test_loop_step3.py`，11 个 | `--label step3 --feedback-errors --detect-repeats --finish-check` |
| 4 | 上下文压缩 | `tests/test_loop_step4.py`，5 个 | 见第 4 步 |
| 5 | 不写代码：看结果、读失败的轨迹、写 README 的对比表 | — | `summary` |

每个函数具体要做什么，写在函数的说明（docstring）里。这里讲思路。

### 实验怎么跑得快

评测命令加 `--no-think`（关掉模型的思考）时，90 次运行大约 5 分钟；开着思考大约 1 小时。所以：

- **写代码和做消融时都加 `--no-think`**。改一处、跑一遍、几分钟就看到结果。关掉思考时 LangGraph 版只修好 40%，还有很大的提升空间，正好看得出每样功能值多少。
- **最后再开着思考各跑一遍**，看"让模型多想"和"让 Harness 多管"各自值多少、各花多少时间。
- 只想试几道题：`--tasks s01 m02 --runs 1`。

---

## 第 2 步：最小的循环

### 先看懂：工具调用在接口上长什么样

模型自己不执行工具。它只在回复里写"我想调哪个工具、参数是什么"，由你的程序去执行，再把结果作为一条新消息发回去。来回几次，直到模型不再要工具，直接回答。

**发给 Ollama 的**（`POST http://localhost:11434/api/chat`）：

```json
{
  "model": "qwen3:8b",
  "messages": [
    {"role": "system", "content": "You fix bugs in a small Python repository. ..."},
    {"role": "user", "content": "Fix this issue:\n\nmedian() gives the wrong answer ..."}
  ],
  "tools": [{"type": "function", "function": {"name": "read_file", "description": "...", "parameters": {...}}}],
  "stream": false,
  "think": true,
  "options": {"temperature": 0, "num_ctx": 16384}
}
```

`num_ctx` 是上下文长度。Ollama 默认只有 4096，超了会悄悄丢掉前面的内容，所以要显式设。

**Ollama 回的**（只列要用的字段）：

```json
{
  "message": {
    "role": "assistant",
    "content": "",
    "thinking": "...",
    "tool_calls": [{"function": {"name": "read_file", "arguments": {"path": "stats.py"}}}]
  },
  "prompt_eval_count": 1234,
  "eval_count": 56
}
```

**执行完工具，下一次请求的 messages 末尾要多出**：模型那条原样放回去，再为每个调用加一条工具结果：

```json
{"role": "assistant", "content": "", "tool_calls": [...]},
{"role": "tool", "tool_name": "read_file", "content": "def mean(xs): ..."}
```

`message` 里没有 `tool_calls` 时，`content` 就是最终回答。

### 要写的两个函数

1. **`chat(messages, tools, ...)`**：把上面的请求发出去，把回复的 JSON 变成 dict 返回。HTTP 出错时抛 `RuntimeError`。用标准库 `urllib.request` 就够。
2. **`run(prompt, ...)`**：
   - 历史从两条开始：system、user；
   - 调 `chat(历史, tool_specs)`，把回复里的 `message` 原样加进历史；
   - 没有 `tool_calls` 就结束，返回答案；
   - 有的话，按顺序用 `call_tool(名字, 参数)` 执行每一个，每个结果加一条 `tool` 消息，再回到上一步；
   - 模型调用满 `max_steps` 次还没结束，就停下，`stop_reason` 是 `"max_steps"`。

这一步**不处理工具报错**：`call_tool` 抛异常就让它抛出去，`run()` 跟着失败。小模型经常把 `edit_file` 的 `old_text` 抄错，所以这一版会有不少运行中途崩掉。第 3 步改完再跑，就能量出改之前和改之后的差别。

### 怎么验证

1. `python -m pytest tests/test_ollama.py tests/test_loop.py`：现在全部失败，写对了全部通过。
2. `python -m handloop s01`：用真实模型修第 1 道题，打印每一步，最后打分。这条命令打开了全部功能。`run()` 的参数表已经写在函数签名里，第 2 步时后面几步的参数先收下、不用管。
3. `python eval/run_eval.py run --label step2_nothink --no-think`：30 道题，每题 3 次，约 5 分钟。

### 面试里要能答的

- function calling 在接口上到底是什么？（模型只输出调用的名字和参数，执行的是你的程序）
- 为什么模型那条带 `tool_calls` 的消息要原样放回历史？
- `max_steps` 数的是什么？为什么需要它？
- 一次回复里有两个工具调用，你怎么处理的？

---

## 第 3 步：报错交回模型、重复调用检测、结束前检查

三样功能都用参数开关，默认关，这样评测能分别量出每一样的作用。

**报错交回模型（`feedback_errors`）**：`call_tool` 抛异常时，不让整个运行崩掉，而是把 `"Error: " + 异常信息` 作为这次调用的 tool 消息交回去，让模型自己改。工具的报错信息是专门写给模型看的，比如"old_text 没找到，要照 read_file 的结果原样抄，包括缩进"。想一想：哪些错误应该交回模型，哪些应该让程序直接停？（比如 Ollama 连不上，交回模型没有用）

**重复调用检测（`detect_repeats`）**：和上一个工具调用名字、参数都一样，就不执行，回一条以 `Repeated call:` 开头的消息。只比"上一个"，不比全部历史，因为改完代码以后再跑一次测试是正常的。

**结束前检查（`check_done`）**：这一样是看了基线的失败以后加的。LangGraph 版关掉思考跑的 90 次里（12-11），54 次说"修好了"其实没修好；其中 30 次改完代码一次测试都没跑，21 次一个文件都没改成。提示词里明明写了"改完要跑测试"，模型不照做。所以不能只靠提示词，要让 Harness 把关：模型说"做完了"时，循环先调用 `check_done()`。它返回 `None` 就接受；返回一段文字（比如"你改了文件但还没跑测试"），就把这段文字作为一条 user 消息发回去，让模型接着干。最多打回 2 次，防止来回不停。

`check_done` 是调用方给的函数，循环不需要知道它查什么。这个项目里查三件事（`handloop/tools.py` 的 `finish_check`，助手写的）：改过文件没有；最后一次修改之后跑过测试没有；测试过了没有。这和 Claude Code 的 stop hook 是同一个想法：结束的条件由程序检查，不由模型自己说了算。

验证：`python -m pytest tests/test_loop_step3.py`。然后做消融，都加 `--no-think`，每个约 5 分钟：

| 标签 | 开哪些 | 看什么 |
| --- | --- | --- |
| `step2_nothink` | 都不开 | 中途崩掉多少次 |
| `step3_errors` | `--feedback-errors` | 崩溃是不是没了，修好率涨多少 |
| `step3_errors_repeats` | 再加 `--detect-repeats` | 重复调用本来多不多；不多就照实写"没用上" |
| `step3_all` | 再加 `--finish-check` | "说做完其实没修好"降了多少；打回了多少次；每次运行多花几步 |

面试要能答：为什么报错要交回模型而不是重试？重复检测会不会误伤正常的调用？结束前检查为什么放在 Harness 里而不是写进提示词？它拦不住哪种失败？（可见测试过了、隐藏测试不过的那种，因为 Agent 看不到隐藏测试。）

---

## 第 4 步：上下文压缩（`context_budget`）

上一次回复的 `prompt_eval_count`（这次请求的提示有多少 token）超过预算时，把旧的工具结果换成一行 `[earlier output of read_file removed to save space]`，最近 2 条保留原文。模型自己那几条带 `tool_calls` 的消息不动，所以它仍然知道自己调过什么工具、参数是什么。这就是美团面经那题（"压缩丢了工具调用历史，模型重复调用工具，怎么办"）的一种答法。

验证：`python -m pytest tests/test_loop_step4.py`。

**实验怎么做**：这些题的文件都很短，正常跑提示一般只有几千 token，压缩几乎不会触发。所以要人为制造紧张的预算，比较三种设置（第 3 步的三样功能都开着）：

| 标签 | 设置 | 看什么 |
| --- | --- | --- |
| `step4_none` | 不压缩 | 基准 |
| `step4_budget3000` | `--context-budget 3000` | 输入 token 降多少，修好率掉多少，重复调用有没有变多 |
| `step4_budget1500` | `--context-budget 1500` | 压得更狠时会怎样 |

结论要老实写：如果压缩只省了 token、没有影响修好率，就这么写。

---

## 第 5 步：整理结果

1. `python eval/run_eval.py summary results/baseline_nothink.json results/step2_nothink.json results/step3_all.json`：同时列出每道题在几个版本里修好了几次，标出不一样的题。
2. 挑三到五个失败的运行，在 `results/*.json` 里读它的 `calls`、`diff`、`hidden_output`，写清它为什么失败：没找到 bug 所在的文件？改了但改错？测试过了就以为修好了？
3. 在 README 里写对比表，每个数字注明日期和设置。

**能讲的故事**：同一个模型、同样的工具，只改 Harness（循环和它的功能），修好率变了多少；哪样功能最有用；哪些失败是 Harness 解决不了、要换模型或改提示的；开思考和加检查，哪个更划算。

---

## 评测是怎么判对错的（助手写的，你要能讲）

- 每道题有三样：Agent 看得到的仓库（带一组可见测试）、Agent 看不到的隐藏测试、一个参考修法。
- 每次运行都在临时目录里放一份新的仓库副本，Agent 只能在里面读写。
- 打分时先把可见测试恢复成原样，再跑可见测试和隐藏测试，全部通过才算修好。所以改测试骗不到分，还会被记成"改了测试"。
- 30 道题分四类：`single`（单文件，可见测试能复现 bug）、`no_visible_test`（可见测试测不到 bug，只能看描述）、`multi_file`（症状在一个文件，bug 在另一个文件）、`tricky`（最显然的修法不够，隐藏测试会抓到）。
- `python eval/check_tasks.py` 在评测前检查每道题：bug 没修时不能算修好；参考修法必须算修好；改测试、以及 tricky 题里那个"看起来对"的错误修法，都不能算修好。这和 GADE 里查评分器的思路一样。
