# Hackathon 问题与解法复习

2026-11-29。来源：21 个 session 记录、GitHub issue、git log、`docs/design-notes.md`、`docs/handoffs/part-*.md`、`docs/adr/`。只收真的遇到过、记录里看得到原因或解法的问题。每题 5 栏：问题是什么 → 怎么发现的 → 原因 → 最后怎么解决 → 学到什么。

**编号**：每题标题前有一个编号，例如 `[HERMES-3]`。MODEL = 模型与免费额度，HERMES = Hermes 框架，TEST = 测试与检查，ENV = 电脑环境，FLOW = 工作流程。要找某个问题，搜这个编号就行。

**核对**：2026-11-29 已由 subagent 逐条回原始记录核对：57 题中 21 题完全确认，36 题有部分不符，已改正。

## 模型与免费额度

### [MODEL-1] OpenRouter 免费每分钟 20 次，evaluator 一起发被 429（issue #28，commit 16a49e9，2026-11-29，54cef769）
- 问题是什么：BoldDesk 有 28 条 claim，12 条没被检查，Tidio 的页面没读成。
- 怎么发现的：第一次真实 run，OpenRouter 回了 100 多次 HTTP 429 "free-models-per-min"。
- 原因：每条 claim 开一个 evaluator agent，全部同时发请求，超过每分钟 20 次。
- 最后怎么解决：`llm_pace.py` 做 sliding window（`LLM_REQUESTS_PER_MINUTE`），429 有 Retry-After 就等再发，同时最多 3 个 evaluator（`MAX_EVALUATORS`）。
- 学到什么：免费额度要当成设计限制，主动限速，不能等失败再重试。

### [MODEL-2] OpenRouter 每天 50 次用完，当天不能再跑真实 run，改靠 Groq（2026-11-29，54cef769）
- 问题是什么：一次真实 run 就用完一天额度，`tests/test_smoke_real_providers.py` 也报 `OpenRouter: HTTP 429`。
- 怎么发现的：第一次真实 run 的 server log 有 15 次 free-models-per-day 429（Limit 50），当天不能再跑；稍后接 Groq key 时，smoke test 里 OpenRouter 又回 HTTP 429。
- 原因：免费方案一天只有 50 次，早上 8 点（马来西亚时间）才重置。
- 最后怎么解决：申请并设好 Groq key（约 1,000 次/天，来自网络搜索，未验证）。Groq 本来就是第一个 provider（顺序 2026-11-22 就定了），Groq 失败才换 OpenRouter。
- 学到什么：免费 provider 要有备援；先问清每天和每分钟的上限。

### [MODEL-3] Groq 每分钟 8,000 token，整页价格页被拒（HTTP 413）（issue #36，commit d63c949，2026-11-29，54cef769）
- 问题是什么：Tidio、Intercom 的价格读不到，3 家只核实了 YourGPT 的 $39。
- 怎么发现的：server log 有 `HTTP 413: Request too large ... Limit 8000, Requested 8592`。
- 原因：整页价格页变成 8,100 到 12,500 token，单个请求就超限，限速（#28）也救不了。
- 最后怎么解决：页面太长时只把价格句子（加邻句、标题）交给 AI，最多 12,000 字符，数字保持原样。Tidio 从 28,540 降到 8,260 字符，价格句都还在。
- 学到什么：输入要先瘦身再送模型，并用真实存下来的页面验证价格句没被剪掉。

### [MODEL-4] 一次 run 跑了 18 分钟，价格几乎全是 unknown（issue #37，commit 6ba2a3d，2026-11-29，54cef769 / 53ab8e8c）
- 问题是什么：第一次 run 跑了 1,084 秒（约 18 分钟）撞到时间上限，3 条 claim 全是 unknown；诊断时重跑一次（584 秒），只得 2 条 claim，也全是 unknown。
- 怎么发现的：用 `diagnosing-bugs` 加 `[DEBUG-37]` 计时：查价格 584 秒，其中排队等 Groq 365 秒，AI 真正回答只有 11 秒。60 个请求里 32 个 429、5 个 400、1 个 413。
- 原因：每个请求约 6,000 token（提示词、工具说明、页面、整段对话每次重送），Groq 每分钟 8,000，所以一分钟只能发 1 个。每日 200,000 token 也已用 194,304。
- 最后怎么解决：用户选方案 A：缩小每次请求（不行再换 Cerebras）。已做：裁剪页面（#36）、打印 429 等待、去掉 reasoning effort。另外量到 Hermes 固定提示词太大：主 agent 3.5k 降到 1.6k，evaluator 3.8k 降到 0.6k（commit b620585，已推到分支 ticket-37）。之后想用真实 run 计时验证，但两个免费模型当天都没额度，所以够不够用还没验证。issue 里没写最终选哪个方案。
- 学到什么：先量时间花在哪再优化；免费 TPM 下，context 大小就是速度。Groq 免费一天大约只够跑一次完整 run。

### [MODEL-5] 一家公司产生 28 条 claim，拖垮免费额度（issue #30、#22，2026-11-29，54cef769）
- 问题是什么：BoldDesk 28 条 claim，矩阵很长，模型调用也多。
- 怎么发现的：第一次真实 run 的数据。
- 原因：每个方案最多 5 个 feature，乘 4 个方案，再加价格和包含用量，每条 claim 一个 evaluator。
- 最后怎么解决：#22 一次 run 最多比 3 家竞品（已合并）。#30 仍开着，选项是少 feature、只给最便宜或最热门方案、feature 只用代码检查。
- 学到什么：claim 数量是免费额度问题的上游原因，每多一条都是实际成本。

## Hermes 框架

### [HERMES-1] Hermes 的 tool_search 把我们的工具藏起来，找竞品一直失败（commit d4eba81，2026-11-29，54cef769）
- 问题是什么：第一次真实 run，找竞品试了 6 次都交不出名单，页面显示 "No competitors could be proposed"。
- 怎么发现的：看 `.hermes-home/logs/errors.log`，有 `tool_call 'calls' is not valid JSON`。
- 原因：`tool_search` 把我们的工具放在 `tool_call` 转接后面，模型要把参数写成一整串 JSON。免费 Nemotron 写长 JSON 会出错（log 里是 Expecting ',' delimiter: line 1 column 4153）。之前的测试用 fake AI，从不写错。
- 最后怎么解决：启动 Hermes 时关掉 `tool_search`，让模型直接看到我们的工具；先写会失败的测试再修。修后 33 秒找到 5 家竞品。
- 学到什么：弱的免费模型不擅长"间接调用"，工具要直接给它看。

### [HERMES-2] Hermes 默认要求 reasoning effort，每个 agent 白浪费一次请求（commit 6ba2a3d，2026-11-29，54cef769 / 53ab8e8c）
- 问题是什么：每个 agent 的第一个请求都被 Groq 拒绝（400），再重发。
- 怎么发现的：Hermes log 有 `openai/gpt-oss-120b rejects reasoning effort medium`，再到 `turn_recovery.py` 确认。
- 原因：Hermes 对每个模型都发 `reasoning_effort medium`，这个模型不接受。
- 最后怎么解决：在写入的 Hermes `config.yaml` 加 `supports_reasoning: false`，一开始就不送。
- 学到什么：免费额度紧时每个多余请求都有代价，要看框架默认发了什么。

### [HERMES-3] 429 等待在后台看不到，run 看起来像卡死（commit 6ba2a3d，2026-11-29，54cef769 / 53ab8e8c）
- 问题是什么：run 在排队等 Groq 时没有任何输出。
- 怎么发现的：真实 run 时看起来像卡住、没有错误输出；#37 的诊断写下"429 等待在 server log 里看不到"；之后写红灯测试，stderr 是空的。
- 原因：Hermes 在 root logger 上放了自己的 handler，Python 默认的 fallback 打印器就不再输出（AI 在红灯后的推断，没有另外验证；改用我们自己的 stderr handler 后测试转绿）。
- 最后怎么解决：`app.py` 加 `_print_our_log`，把 `pricing_agent` 的 log 写到 stderr。
- 学到什么：用了框架之后，别假设 logging 默认可见；限流等待要让人看得到。

### [HERMES-4] Hermes 固定提示词太大，CLAUDE.md 漏进 evaluator（session 53ab8e8c；commit b620585；issue #37 为背景；2026-11-29）
- 问题是什么：每个请求的固定部分约 3.5k token，我们自己的提示词只有 285。
- 怎么发现的：用假 run 抓请求，再用 `o200k_base` 数 token。
- 原因：Hermes 自带通用段落（"Mid-turn user steering" 1,018、runtime environment 797）；子 agent 的提示词会读父 agent 工作目录里的 context 文件，包括本 repo 的`CLAUDE.md`（约 1.2k；Docker image 里没有它，只有本地真实 run 会漏）；delegate 不能选工具，evaluator 多拿约 860 token 用不到的工具。
- 最后怎么解决：`_trim_hermes_prompts()` 去掉通用段落、挡住 `CLAUDE.md`；evaluator 只留 `check_support` 和 `relay_question`。主 agent 3.5k 降到 1.6k，evaluator 3.8k 降到 0.6k。已 commit：b620585（2026-11-29，ticket-37 分支）。
- 学到什么：先量再剪。

### [HERMES-5] Hermes 后台 delegation 上限是 10，多的 evaluator 被拒绝（design-notes "As built in ticket #28"，2026-11-29）
- 问题是什么：evaluator 超过 10 个会被 Hermes 拒绝。
- 怎么发现的：做 #28 时在 Hermes 代码里看到。
- 原因：Hermes 自带 background-delegation 上限 10。
- 最后怎么解决：`_ensure_hermes` 把上限提到 100，改由我们自己的 `MAX_EVALUATORS` 控制。
- 学到什么：改 Hermes 内部行为要登记，更新 Hermes 时要重新检查。

### [HERMES-6] Hermes 不能当 git 依赖装；新 worktree 也没有它（bf44dc1f 2026-11-22；7569af26 2026-11-29）
- 问题是什么：`hermes-agent @ git+...@a3b993b9` 让 `uv sync`去 clone 整个 repo，跑了很久被手动中止；改成 tarball 网址后才报错（不支持 build wheel）；新开的 worktree 没有 `vendor/hermes-agent`。
- 怎么发现的：build log 有 `RuntimeError: Building wheels or sdists for hermes-agent is not ... use an editable install instead`。
- 原因：Hermes 只支持从源码 editable 安装；git 历史很大（clone 到 825 MB 仍未完成；pyproject 注释写超过 1 GB，没量到）；`vendor/` 在 `.gitignore`，每个 worktree 要自己取。
- 最后怎么解决：`scripts/fetch_hermes.py` 下载固定 commit 到 `vendor/hermes-agent`，`uv sync` 从那里装；CI 和 Dockerfile 也先跑它；每开 worktree 先跑它。
- 学到什么：框架不出 wheel，就 vendor 固定 commit，并写进 Setup。

### [HERMES-7] 要不要单独跑 Hermes server：改成跑在 app 里（ADR 0005，2026-11-23）
- 问题是什么：spec 原本让 web app 调用独立的 Hermes server。
- 怎么发现的：#4、#8、#9、#14 已经按 app 内运行做出来了。
- 原因：一个进程比两个进程更适合内存小的免费 host（ADR 原文，没有测量）；`delegate_task` 不会阻塞。
- 最后怎么解决：Hermes 在 FastAPI 进程里跑，进度写进 Postgres，再用 SSE 推给浏览器。
- 学到什么：代价是拿不到 Hermes 自己的 `/approval`、`/clarify`。

### [HERMES-8] spec 里的 delegate_task steer/continue 用不上（part-9 决定 4，commit f76799f，2026-11-23）
- 问题是什么：spec 说要数 steer/continue，但模型从没看到 `delegate_task`。
- 怎么发现的：#4 之后发现是我们的代码自己开 evaluator。
- 原因：steer / continue 根本不会发生。
- 最后怎么解决：改成在我们的代码里按 claim 数 send-back（最多 1 次），更新 spec #1 和 ticket #6。
- 学到什么：spec 写的机制要对照实际架构重新核对。

### [HERMES-9] Hermes `clarify` 自动加 "(Recommended)"，违反"不推荐"规则（part-8/9/10，commit 7963682）
- 问题是什么：第一个选项被标 "(Recommended)"，可能和 ADR 0002（agent 不推荐价格）冲突。
- 怎么发现的：2026-11-22 批次评审后写 part-8 handoff 时记下，列在 #12 的待办里。
- 原因：Hermes `clarify`的说明写：模型把推荐的选项放第一个，UI 会标 "(Recommended)"，并自动加 "Other" 一行。
- 最后怎么解决：去掉它，所有选项平等，外加 "Other"。
- 学到什么：框架的默认行为也要对照产品规则。

### [HERMES-10] 并行调用的工具名单写死在 Hermes 程序里（f6bea5c8，2026-11-23）
- 问题是什么：想让主 agent 同时调用多个读取工具，以为改设置就行。
- 怎么发现的：读 `vendor/hermes-agent/agent/tool_dispatch_helpers.py`。
- 原因：`_PARALLEL_SAFE_TOOLS` 写死在程序码里，只有只读工具能放进去；我们的 `read_page` 会写数据库并扣 100 次额度，要先加锁。
- 最后怎么解决：用户同意；做法是 app 启动时把我们的工具名加进名单（Hermes 升级时要再检查）。实现 commit 是 035716b（#11，2026-11-23）。
- 学到什么：碰这类名单就是改 vendor 行为，要登记。

## 测试与检查

### [TEST-1] 全用 fake 测试，第一次接真实模型才爆一堆问题（session 54cef769，issue #28/#29/#30/#31/#36/#37，commit d4eba81，2026-11-29）
- 问题是什么：第一次真实 run（2026-11-29）暴露 tool_search 藏工具和 #28、#29、#30、#31；之后用 Groq 的真实 run 又暴露 #36、#37。
- 怎么发现的：2026-11-29 接上 OpenRouter 和本机 NLI 后的第一次真实 run。
- 原因：`fake_llm` / `fake_nli` 不会有 429、token 上限、写错 JSON。
- 最后怎么解决：除 tool_search（直接修，commit d4eba81）外，每个 bug 开 issue，用"Run seam + 假 LLM 模拟 429"这类测试固定下来。
- 学到什么：尽早接真实 provider；fake 全绿不代表真模型也行。

### [TEST-2] NLI 把应该为真的 claim 判成"原文不支持"（issue #29，commit 6c968a9，2026-11-29，未解决）
- 问题是什么：4 条 BoldDesk claim（如 "Extra AI credits at $40 per 1,000"）被标 unknown，理由 "Source does not support the claim"。
- 怎么发现的：第一次真实 run。
- 原因：还不知道：可能 NLI 对 "It includes ..." 句式太严，也可能是模型给的 claim 或 quote 错了。
- 最后怎么解决：没解决。issue 说要看保存的 quote 和 NLI 分数，用 golden set（#15）判断。较早 commit 6c968a9 曾把 support threshold 提到 0.8。
- 学到什么：NLI 有没有用要用 golden set 实测，不能先假设。

### [TEST-3] 公司目录只有 12 家，proposal 全靠网页搜索（issue #31，2026-11-29，未解决）
- 问题是什么：每次 `search_knowledge_base` 都没命中，5 家竞品全来自网页搜索。
- 怎么发现的：第一次真实 run；查 `data/knowledge_base/seed.json`。
- 原因：seed 本来就只有 12 家（ticket #10）。
- 最后怎么解决：没解决，issue 写"demo 前再决定要不要扩充"。
- 学到什么：测试用的小数据在真实场景覆盖不够，会走到完全不同的路径。

### [TEST-4] follow-up 回复里的 unit price 被换成"不推荐价格"提示（issue #35，2026-11-29，未解决）
- 问题是什么：回复引用算出来的 unit price（如 $0.049 per conversation）时被当成"建议价格"换掉。
- 怎么发现的：做 #23 时发现。
- 原因：`no_price.suggests_a_price` 会标记任何没有 claim 陈述的金额，而 unit price 是算出来的。
- 最后怎么解决：没解决。想法是把算出的 unit prices 当作允许的金额传进去。
- 学到什么：新增计算值时，要回头检查"不推荐价格"的守卫。

### [TEST-5] e2e：弹窗开着时背后的页面算 hidden（commit a6e9139，2026-11-23 3e45d93f；part-10）
- 问题是什么：131 个测试过、1 个 e2e 失败（`tests/test_e2e.py:142`，找不到 "Verified" 的 listitem）。
- 怎么发现的：`scripts/check.py`；单独跑看到 `Locator expected to be visible`。
- 原因：Radix Dialog 打开时把页面其余部分标 `aria-hidden`，测试没关弹窗。app 本身没错。
- 最后怎么解决：测试里加 `page.keyboard.press("Escape")` 并确认弹窗已关；另有一个独立问题（commit ae1c887，2026-11-29，#22 的完整 check：负载高时两条 claim 都还在检查，locator 命中两行），后来又加"等 feature 的检查完成再选价格行"。
- 学到什么：e2e 里弹窗会让背景变 hidden，读背景前先关弹窗，也要等 UI 稳定。

### [TEST-6] e2e：加了 review cards 后 locator 命中 2 个元素；#24 时同一个 e2e 单跑过、整批才失败（#25 commit 123255d；#24，2026-11-29，7569af26）
- 问题是什么：`get_by_text("Your pick on its review card")` 命中 2 个（strict mode violation）；Checking the quote on the saved page… 的 locator 命中 2 个 listitem，加 $49 过滤后又找不到元素；另外 #24 时同一个 e2e 测试和 test_run.py 一起跑时失败一次，单独跑和整个 test_e2e.py 重跑都过。
- 怎么发现的：Playwright 的 AssertionError（`tests/test_e2e.py:164`、`:221`）。
- 原因：新 review card 让页面出现重复文字，旧的等待规则也没配合 fake NLI 的 quote。#24 时整批才失败的那次，记录里没查出根因，判断是 flaky。
- 最后怎么解决：改 locator 和 fake NLI 的等待规则；flaky 的重跑后通过。
- 学到什么：新 UI 加了同样文字，要同步收窄 e2e 的 locator；先单独复跑再下结论，根因仍未查。

### [TEST-7] Windows 上 Postgres 测试无限挂住（bf44dc1f，2026-11-22，commit da3e71a）
- 问题是什么：`tests/test_run.py` 跑 5 分钟没输出，`timeout` 返回 EXIT 124。
- 怎么发现的：跑测试时加 -o`faulthandler_timeout=60`，traceback 停在 `pg_ctl start`。
- 原因：Windows 上 Postgres 启动后一直占着测试的 output pipe，`capture_output=True` 会一直等。
- 最后怎么解决：`tests/conftest.py` 里 `pg_ctl` 的 stdout/stderr 改成 DEVNULL；另外手动用`taskkill` 清掉卡住的 postgres.exe（一次性命令，没写进测试）。
- 学到什么：测试里启动常驻服务别捕获它的 stdout/stderr。

### [TEST-8] CI 第一次装依赖失败，第二次 Linux 上 Postgres 起不来（PR #17，commit f1423fd、bfa36a9，2026-11-22，bf44dc1f）
- 问题是什么：第一次 CI 在 install 就失败；第二次 8 个 Python 测试没法跑。
- 怎么发现的：看 CI 结果；`gh run view --log-failed`。
- 原因：一个 database 包没有 Android build，而 uv 要求解析 Android 平台；Linux 上 Postgres 默认放的系统夹没有写入权限（助手判断，写的是 "likely reason"）。
- 最后怎么解决：排除 Android，CI 用 `UV_FROZEN=1` 严格按 `uv.lock` 装；Linux 改放测试自己的临时夹，启动失败时打印 Postgres log。第三次 CI 通过（2m41s）。
- 学到什么：CI 要锁定依赖；测试里起服务失败时，把服务的 log 打出来。

### [TEST-9] fake LLM 把 Hermes 的探测请求当聊天请求（bf44dc1f，2026-11-22）
- 问题是什么：backend 6 个测试里 4 个过、2 个失败。
- 怎么发现的：用 fake LLM 的 debug 测试约 12 秒就给出`verified` 价格，说明产品代码是对的。
- 原因：Hermes 会先探测 endpoint，body 里没有 `messages`，被 `tests/conftest.py` 的 fake LLM 当成聊天请求记录。
- 最后怎么解决：fake LLM 遇到没有 `messages` 的请求就回 `{}`、不记录。
- 学到什么：fake 服务要容忍框架自己的探测请求。

### [TEST-10] 完整 check 失败两次：lint 超过 110 字（几秒），重跑后约 16 分钟才在 test_checkpoint 失败（7569af26、54cef769，2026-11-29，ticket #23）
- 问题是什么：#23 的 check 在 ruff 失败，两个文件各有一行超过 110 字（几秒就结束）；重跑后跑了约 16 分钟（966 秒），才在`tests/test_checkpoint.py` 失败。
- 怎么发现的：看 `check23.log`，再手动跑 `uv run ruff check .`。
- 原因：第一次修漏了 docstring 里的一行；`checkpoint.review` 新加了 `unit_prices`，而旧测试拿整个 dict 做相等比较。
- 最后怎么解决：补修后重跑；`test_checkpoint.py` 改成能容忍新字段。
- 学到什么：完整 check 前先单独跑 `ruff check`；对整个 dict 做相等比较，加字段就会连带失败。

### [TEST-11] formatter 先改过文件，文字替换脚本一直找不到原文（ticket #26，7569af26，2026-11-29）
- 问题是什么：review 修复脚本在第一个断言就停了，什么都没改。
- 怎么发现的：脚本里的 `assert a in s` 失败。
- 原因：ruff / biome 已经把 `currency.py`、`UnitPrices.tsx` 重新排版，原文对不上。
- 最后怎么解决：重读当前文件，`currency.py`用 Edit 逐段替换，`UnitPrices.tsx`读当前内容后用小脚本改。
- 学到什么：format 之后再改文字，先读现在的内容。

### [TEST-12] labels.py 和 currency.py 各有一份重复的符号表（ticket #26，7d8187e3，2026-11-29）
- 问题是什么：`$ → USD` 这类符号表有两份。
- 怎么发现的：review 后在 handoff 里被列为"和原计划不一样"。
- 原因：#26 的 currency.py 自己写了一份符号表；前一个 session 看到重复但没处理，因为两边写法不同（labels.py 小写、缺 RM）。当初为什么没复用，记录里没写。
- 最后怎么解决：先写失败的测试（`us$` 小写没被认出），再修，移除重复的 Map，`tests/test_currency.py` 9 passed。
- 学到什么：TDD 不会自动防重复，review 时要主动找，refactor 时去掉。

### [TEST-13] pre-commit lint 扫到 worktree 里没做完的代码（f6bea5c8，2026-11-22）
- 问题是什么：commit 把 NLI 门槛改成 0.8 时，pre-commit lint 失败（Exit code 1）。
- 怎么发现的：commit 命令返回 Exit code 1，看 lint 输出。
- 原因：`.claude/worktrees/` 里 subagent 还没做完的代码也被 lint 扫到。
- 最后怎么解决：把 `.claude/worktrees/` 加进 `.gitignore`。
- 学到什么：subagent 的 worktree 放在项目目录里时，要先从 lint 和 git 排除。

### [TEST-14] code-review 抓到：claim 只存内存，重启后 run 永远卡在 running（ticket #2，bf44dc1f，2026-11-22）
- 问题是什么：claim 只在内存，run 结束才一次写进 Postgres；host 睡眠或重启后 run 停在 `running`。
- 怎么发现的：`code-review` 的 Standards 和 Spec 两个 reviewer 都指出。
- 原因：写入时机不对，违反 "all state goes in Postgres" 和 "restarting keeps the run"。
- 最后怎么解决：先写红灯测试；每个 claim 找到就写 Postgres，启动时把没结束的 run 标成 `failed` 并写原因。
- 学到什么：ticket 做完先跑 `code-review`，能抓到测试没覆盖的重启场景。

### [TEST-15] 点"打开原网页"不一定高亮引用（ticket #34，2026-11-29，54cef769）
- 问题是什么：点引用链接后，原网页没有高亮那句话。
- 怎么发现的：用户自己点了引用链接（每月 $99），发现原网页没有高亮，用文字回报。
- 原因（助手的一般性解释，未针对这次失败诊断）：靠浏览器的 text fragment（`#:~:text=`），原网页文字稍有不同、页面用 JavaScript 画出来、或句子被拆开都会失败，那是别人的网站。
- 最后怎么解决：#34 提高成功率，仍链接公司官网，不保证 100%（已合并）。
- 学到什么：第三方页面的功能没法 100% 保证。助手建议过用我们保存的页面当后备（方案 A），用户选了 B。

## 电脑环境

### [ENV-1] 16 GB 内存不够：check、dev server、NLI、Chrome 被 Claude Code 自动关掉（2026-11-22 到 11-29，54cef769 / 7569af26 / f6bea5c8 / 7d8187e3）
- 问题是什么：完整 `scripts/check.py`（约 15 分钟）跑到一半被停；Vite dev server、Postgres、NLI 也被关；一次真实 run 因此没跑成。Docker image build 有几次因内存紧张没跑或被停，交给 CI；但 11-26 和 11-29 在本机 build 成功过。
- 怎么发现的：Claude Code 通知"电脑内存快不够用"；用 `Get-CimInstance` 查，空闲内存只有 2 到 4 GB（共 15.7 GB）。
- 原因：不是硬盘，是内存。大户是 claude 约 2 GB、Chrome、VS Code、Edge、`OracleServiceXE`、Docker，加上 NLI 要 1.5 到 2 GB。另一个 session 也在同时跑完整 check，两边抢内存。
- 最后怎么解决：停掉 Oracle 和 Chrome（空闲从 3.0 GB 到 5.5 GB），关 Edge 和多余的 Claude 窗口；同一时间只跑一样大东西；测试分段在前台跑；没改 Dockerfile 的 ticket 跳过 Docker image build。
- 学到什么：跑真实 run 或完整 check 前先看空闲内存（要 4 到 6 GB）；一次只跑一个；被系统关掉的任务别自己重启，先问。

### [ENV-2] C 盘几乎满，uv sync 被内存不足中止，FYP 的 .git 占 120 GB，git prune 卡在 y/n（2026-11-22，bf44dc1f / f6bea5c8，part-8/9）
- 问题是什么：C 盘只剩 1.1 到 3.8 GB，`uv sync`一直装不完，被 Claude Code 因内存太低停掉（C 盘同时只剩 3.8 到 4.2 GB）；用户跑 `git prune` 画面一直问问题，空间没出来。
- 怎么发现的：`df -h`、`Get-PSDrive C`；`git count-objects -vH` 看到大量 `garbage found: tmp_pack_...`；`Get-CimInstance Win32_Process` 查到 14 个 `Code.exe` 还开着。
- 原因：`Desktop\FYP\.git` 约 120 GB：约 49 GB 写到一半的临时文件，加约 57 GB 没有 commit 用到的旧 object（原文推测是有人 git add 大文件后又撤掉）。`prune` 要删 256 个空文件夹，最可能是 VS Code 占着删不掉（也可能是 Windows Defender，没有确认），git 每个都问 y/n。
- 最后怎么解决：只清垃圾、不删整个 `.git`（FYP 有 3 个 commit 还没 push），跑 `cmd /c "git -C ...\FYP prune --expire=now < NUL"`（`< NUL` 让询问自动答 no）；`uv sync` 用 `UV_CONCURRENT_DOWNLOADS=2 UV_CONCURRENT_BUILDS=1 UV_CONCURRENT_INSTALLS=1` 一个包一个包装。磁盘后来释放到约 98 GB。
- 学到什么：大 `.git` 先用 `count-objects` 看清楚再动手；Windows 上删之前先关 VS Code；不替用户删文件，只给建议。

### [ENV-3] Windows 换行符 CRLF 让前端 lint 失败（commit 274d9f6，2026-11-22，f6bea5c8）
- 问题是什么：合并 #10 后完整 check 停在前端 lint，后面的测试根本没跑；git 一直警告 `CRLF will be replaced by LF`，很多文件看起来被改过。
- 怎么发现的：重跑 check 看 log，4 个前端文件 lint 报错（biome）。
- 原因：这台笔电 `core.autocrlf=true`，在每行末尾加了 CRLF；不是 code 问题。`git diff --ignore-cr-at-eol` 是空的。
- 最后怎么解决：4 个文件转回 LF，新增 `.gitattributes` 统一 LF；新 worktree 要手动转一次。
- 学到什么：Windows 上要明确固定换行符；check 中途停住时，要确认后面的测试有没有真的跑到。

### [ENV-4] 引号出问题（PowerShell 和 Bash 都有）：`gh --jq`、heredoc、多行修改（3e45d93f 2026-11-23；7569af26 2026-11-29；part-9/10）
- 问题是什么：`gh api ... --jq` 邀请 collaborator 失败；在 Bash tool 里用一行 shell 改文件，引号没配对，修复完全没套用；另一次 Bash 里 grep -E 转义出错：`grep: Invalid back reference`。
- 怎么发现的：命令报错（Exit code 1），assistant 看到 "none of the fixes went in"。
- 原因：多层引号和 heredoc 容易出错：gh --jq 那次确认是 PowerShell，另外两次是 Bash tool 里的引号和转义。`/retro`数到 63 条命令出错（54cef769，2026-11-26），大多是 PowerShell here-string 和 gh --jq 的引号问题。
- 最后怎么解决：改用 Bash tool 重跑；多行修改写成脚本文件（如 `fix24.py`）再执行；规则写进 `CLAUDE.md` 的 Gotchas。
- 学到什么：`gh ... --jq`、heredoc 一律用 Bash tool；多行改文字用脚本文件。

### [ENV-5] 测试需要 PG_BIN，没设时 agent 要自己找 Postgres（3e45d93f，2026-11-23）
- 问题是什么：要跑全套检查，环境变量 `PG_BIN` 没设，找不到 Postgres。
- 怎么发现的：查环境变量，输出 `no PG_BIN`。
- 原因：本机用的是放在 repo 外的 portable build（set `PG_BIN` to your Postgres bin folder），路径只写在 handoff 里。
- 最后怎么解决：从 `docs/handoffs/part-8.md` 找到路径，设好后 check 跑得起来（131 passed、1 failed，失败的是缺关弹窗的 e2e，见 TEST-5）；后来在 `.claude/settings.local.json` 设 `PG_BIN`。
- 学到什么：本机路径要写进 handoff 或设置；新 session 先读 handoff。

### [ENV-6] Vite 端口被占用；`--host 0.0.0.0` 被 auto mode 拒绝（3e45d93f，2026-11-23）
- 问题是什么：截图脚本开 dev server 时 `Error: Port 5180 is already in use`；加 `--host 0.0.0.0` 又被拒绝（"Undermining Oversight"）。
- 怎么发现的：脚本 Traceback 和 dev server 的 task output；工具返回 "denied by the Claude Code auto mode classifier"。
- 原因：5180 已被占用（占用者没查到）；`--host 0.0.0.0` 被拒的详细原因没给，推测是怕把 server 开到局域网。
- 最后怎么解决：改用 `npm run dev -- --port 5191 --strictPort`，只在本机开，截图成功。
- 学到什么：多个 session 同时开 dev server 要用 `--strictPort` 再手动换空闲端口（strictPort 让端口被占时直接报错）；本地截图不用对外开放。

### [ENV-7] 装完 gh 后 terminal 说找不到 gh；GitHub token 登录失败（2026-11-01，d0e7f985）
- 问题是什么：winget 装完 GitHub CLI，登录时报 `gh : The term 'gh' is not recognized`；后来 `HTTP 401: Bad credentials`，再后来 `403` 碰不到 repo。
- 怎么发现的：terminal 输出，Exit code 128。
- 原因：`gh` 其实装好了，terminal 开得比安装早，PATH 没刷新；第一次 token 很可能没贴对（助手判断）；第二次 token 很可能创建时没选中这个 repo（助手判断）。
- 最后怎么解决：重开 terminal；用户改 token 设置、只选这个 repo（记录没写是编辑还是重建），助手验证 repo 能读能 push；用户 revoke 了可疑的 Microsoft-Corporation app；助手用 git credential-manager github logout 清掉旧账号。旧的 GitHub CLI 授权有没有撤销，记录没确认。
- 学到什么：装完 CLI 先重开 terminal；token 限定到单一 repo；一个命令失败后，后面的报错常是连锁反应。

### [ENV-8] 手机看不到 localhost 的 prototype；artifact 显示 iOS 太旧（f6bea5c8，2026-11-23）
- 问题是什么：用户在手机上打不开电脑的 `localhost`；改成 artifact 后显示 "This browser isn't supported, Update iOS"。
- 怎么发现的：用户贴手机截图。
- 原因：手机打不开电脑的 `localhost`；artifact 的浏览器检查是 claude.ai 自己做的，iOS 太旧会挡所有 artifact，页面本身没问题。
- 最后怎么解决：手机连同一 Wi-Fi 打开 `http://192.168.68.103:5180/...`（Windows 防火墙要允许 Node.js），或 `npm run dev -- --host 0.0.0.0`，或发截图，或更新 iOS。记录里没看到用户最后选哪个。
- 学到什么：给手机看 prototype 要用局域网 IP；artifact 对 iOS 版本有要求。

### [ENV-9] Groq 注册显示 "Something went wrong"，无痕窗口才成功（54cef769，2026-11-29）
- 问题是什么：console.groq.com 注册失败，显示 "Something went wrong. Try again later or contact your admin for help"。
- 怎么发现的：用户给截图，助手查 Groq 社区论坛。
- 原因：没有确认；论坛上常见是邮箱类型被拒。用户在无痕窗口成功了，推测是旧 cookie 或插件干扰。
- 最后怎么解决：用户在 incognito mode 注册成功，把 key 放进 `.env`，Groq 测试回 "ok"。
- 学到什么：注册异常先试无痕窗口和 Gmail。

## 工作流程

### [FLOW-1] 并行 ticket 合并时冲突（f6bea5c8 2026-11-22；cf808f96 与 3e45d93f 2026-11-23；commit 5a840df、b381dd6、f76799f、05f9181）
- 问题是什么：#9 和 #4、#10 改到同一批文件；ticket-6 合并 `main-kyve9g` 时 `CitationPanel.tsx`、`SupportCheck.tsx` 冲突；`ui-redesign` 合并时 `web/src/App.tsx`、`EvidenceMatrix.tsx` 冲突；合并后还出现 `Cannot find module 'lucide-react'`。
- 怎么发现的：`git merge` 报 `CONFLICT (content)`，文件里有 `<<<<<<<` 标记。
- 原因：多个 branch 从旧版本分出去并行开发，各自在同一文件加新东西；合并带进了新依赖。
- 最后怎么解决：#10 的冲突是"两边各加了新东西"，两边都保留；UI 冲突则保留新外观并加入新功能；另派一个 subagent 依序合并 #9、#3、#8、#14；合并后 `npm ci` 再重跑完整 check。
- 学到什么：合并交给同一个熟悉改动的 subagent 依序做；合并后装新依赖并重跑完整 check。

### [FLOW-2] 多个 session 同时跑测试，要先问（7d8187e3，2026-11-29）
- 问题是什么：#26 session 要跑 pytest，另一个 session 也在同一台电脑上跑测试，怕互相干扰。
- 怎么发现的：`SendMessage` 列出 16 个 peer session，其中 "Testing plan and ticket setup" 在忙。
- 原因：多个 Claude session 共用同一台电脑；信里提到各自避开 port 8010、54329、8765。记录没写具体怎么互相干扰（推测是内存、Postgres）。
- 最后怎么解决：先发消息问，对方回 "Go ahead"；自己依序跑 test_currency.py、test_labels.py、test_e2e.py；对方只跑小的`tests/test_llm_pace.py`，并要求 #26 在 e2e 跑完后通知它，由它 review 和 merge ticket-26。
- 学到什么：共用机器时，跑重测试前先问 peer，跑完回报。

### [FLOW-3] d7 在等用户本人批准，Module 2 一开始没开工（54cef769，2026-11-29）
- 问题是什么：交给 `devpost-hackthon-d7` 的 Module 2（#23 到 #25）一直没动。
- 怎么发现的：用户问进度，主 session 查 git 发现没有 ticket-2x 分支，peer 列表显示 d7 为 idle。
- 原因：d7 收到消息后马上回覆了，但按项目规则要用户本人在它的窗口批准才开工（02:55 它就问了"可以开始吗？"）。主 session 一开始误以为是 idle session 不读消息（当时的猜测）。
- 最后怎么解决：用户去它的窗口触发；主 session 用 `SendMessage` 转达 go-ahead；d7 随后完成 #23、#24、#25。
- 学到什么：主 session 转达的 go-ahead 不能代替用户批准，要查清对方在等什么，不要只看 idle 状态；改别人负责的共享文件（如 `runs.py`）前先问归属。

### [FLOW-4] 另一个 session 说"用户已同意"，那不算用户本人批准（7569af26，2026-11-29）
- 问题是什么：另一个 session 通知说用户已同意开始 #23 到 #25。
- 怎么发现的：收到 "Another Claude session sent a message"。
- 原因：跨 session 的消息不是用户本人的批准。
- 最后怎么解决：回覆等用户在这个窗口确认，用户回 "开始。" 才动工。
- 学到什么：commit、开工这类批准要用户本人给；多 session 之间只传信息。

### [FLOW-5] Claude Code 5 小时用量上限打断 subagent（f6bea5c8 2026-11-22/23；7569af26、54cef769 2026-11-29）
- 问题是什么：多次出现 "You've hit your 5-hour limit"；正在跑的 helper 停下来，另有一次内存不足，Postgres 和 NLI 也被关（不是用量上限造成的）。
- 怎么发现的：系统通知 `5-hour limit`，一段时间后通知已重置。
- 原因：多个 subagent 同时在跑时用量上限到了（用户问话时有 3 个 subagent 在跑；记录没分析为何这么快用完）。Claude Code hooks 没有"用量到 99%"的触发点；subagent 也收不到限额通知。
- 最后怎么解决：重置后叫 helper 从停下的地方继续（工作已存好）；规则改成收到"快用完"通知时不开新工作，用剩余额度写 `docs/handoffs/part-N.md`（每个 subagent 的 ticket、worktree 路径、branch、进度）并存进 memory。
- 学到什么：这是 Claude Code 自己的额度，不是 agent 运行时的模型额度；快用完前要 commit 并写 handoff。

### [FLOW-6] 对话太长，context 用完，靠 summary 和 handoff 接续（decf33f7 2026-11-01/04；7569af26 2026-11-29）
- 问题是什么：规划 session 在 11-01 和 #26 在 11-29 都因 context 用完被接续。
- 怎么发现的：session 开头出现 "This session is being continued from a previous conversation that ran out of context"。
- 原因：对话太长超出 context。
- 最后怎么解决：靠 summary 继续；用 `handoff` skill 写 `handoff-founder-competitor-agent.md`（11-04）和 `handoff-ticket-26.md`（11-29），列进度、未完成事项和规则。两份都是用户要求写的，放在 Temp 目录，不在 repo。
- 学到什么：停下前把"停在哪、下一步、规则"写进 handoff，下一个 AI 一读就能接。

### [FLOW-7] 把 session 搬去 Cloud 失败（39a6e462，2026-11-15）
- 问题是什么：想让后续工作在 Cloud 上做、用手机操控；用工具搬了两次都失败，新开的 Cloud session 也建不起来。
- 怎么发现的：工具返回失败；用户说 Cloud 那边"好像卡住了"，assistant 只看得到本机的 session。
- 原因：两次搬 session 都失败：有一个 hook 每次都改请求，auto mode 因此没法检查（no verdict）。后来建不起来的原因没确认；助手猜是 Claude GitHub app 没权限读新的 private repo（标明"没验证过"）。
- 最后怎么解决：把 skills 复制进 `.claude/skills/`、handoff 放进 `docs/handoffs/part-3.md`（Cloud 读不到本机 Temp），再请用户手动点 "Continue in cloud"，并给出 Remote Control 作备选。后来用户按助手的猜测去 GitHub 设置检查 Claude app 的 repo 权限，回 done，助手重新请求 Cloud session；记录里看不到最后是否成功。
- 学到什么：Cloud 读不到本机的 skills、Temp 文件和个人设置，要放进 repo；搬 session 这一步工具做不了，要用户点。

### [FLOW-8] 一个 ticket 一个 PR 太重，改成按 batch（bf44dc1f；part-8；2026-11-22；docs/testing-plan.md）
- 问题是什么：每个 ticket 一个 PR 的流程太慢。
- 怎么发现的：PR #17 合并后，用户说"不用每一次都做 pull request，有点慢"（bf44dc1f，2026-11-22 13:30）。
- 原因：每个 ticket 开 PR 再等 CI，用户觉得慢。
- 最后怎么解决：每个 ticket 本地 `tdd`、跑 check、commit、push，一个 batch 一个 PR；每次 merge 后重跑完整 check（含 e2e）。
- 学到什么：完整 check 约 14 到 15 分钟（part-10、CLAUDE.md），合并后一定要重跑。

### [FLOW-9] 有一次 commit 跳过了 pre-commit hook（part-10 handoff 2026-11-23；session 3e45d93f，commit 486e5ce）
- 问题是什么：part 10 里有一次 commit 跳过 pre-commit hook（CODEOWNERS，在没装依赖的 throwaway worktree 里）。
- 怎么发现的：part-10 handoff 自述。
- 原因：handoff 只写了"没装依赖的临时 worktree"；为什么跳过 hook 记录没写，可能是 hook 跑不起来（未证实）。
- 最后怎么解决：CI 通过；规定以后不再这样，要先问用户。并行工作用 `SendMessage` brief（branch base、决定、"不要 merge，告诉我 commit"）效果好。
- 学到什么：不要为了方便跳过检查；并行时 brief 要写清楚边界。

### [FLOW-10] agent 找东西太慢：retro 找出 5 个导航问题（54cef769，2026-11-26，commit 053f7d0）
- 问题是什么：做 ticket 的 subagent 改第一行代码前要读 16 到 52 次文件；`runs.py` 在 10 个 session 被读 27 次。
- 怎么发现的：用 `/retro` 读最近 50 个 session。
- 原因：没有代码地图；`vendor/hermes-agent` 在 `.gitignore`，从 repo 根目录 Grep 会跳过；`CLAUDE.md` 写 "Current stage: 1" 已过时；`PG_BIN` 只写在 handoff。
- 最后怎么解决：写 `docs/code-map.md` 并在 `CLAUDE.md` 加指针；设 `PG_BIN`；规定 heredoc 和 `gh --jq` 用 Bash tool；修 doc-check 找到的过时文档。
- 学到什么：给 agent 一张"哪个文件管什么"的地图，比让它每次重新摸索省很多时间。

### [FLOW-11] 交接文件写错规则：说"每次运行都要人工检查"（b2f40f6d，2026-11-04）
- 问题是什么：助手说比赛要求每次运行都要有人工检查，但官方规则没这样写。
- 怎么发现的：用户反问"你确定吗？去看比赛文件"，助手读了官方两个页面才发现。
- 原因：`handoff-founder-competitor-agent-2.md` 第 23 行写 "requires a human check on every run"，没核对官方规则就照说。
- 最后怎么解决：改成官方原文 "at least one human checkpoint"（要在 "any decision or external action" 之前）；`CLAUDE.md:15` 本来就对。
- 学到什么：handoff 里的规则转述要对照官方原文；官方规则才是 source of truth。

### [FLOW-12] 文档之间互相矛盾：debate 是 "chosen" 还是 "optional"（483ebe18 2026-11-02；fff937c6 2026-11-21）
- 问题是什么：`docs/features.md` 写 debate（Module 3）是 chosen，workflow 图和 handoff 写 optional。
- 怎么发现的：跑 `doc-check`，找到 13 个问题（3 严重、5 中等、5 轻微），没改任何文件。
- 原因：features.md（2026-11-15）写 chosen，后来 progress-board（2026-11-17）改成 optional，features.md 没跟着更新。
- 最后怎么解决：用 `grill-with-docs` 一题一题问；用户决定第一版不放 debate，human checkpoint 由 evidence matrix 那一步满足（features.md、GLOSSARY.md、ADR 0003 都有记）。
- 学到什么：文档多了要定期跑 `doc-check`。11-02 助手回答（据我所知，未实测）：`/doctor` 和 `/skill-doctor` 不检查 spec 文件。

### [FLOW-13] `docs/testing-plan.md` 在 repo 里找不到（fff937c6，2026-11-21）
- 问题是什么：用户贴的 testing 指示依赖这个文件，但所有 branch 都没有，所以没做 ticket 和 `ci.yml`。
- 怎么发现的：助手搜 repo 和所有 branch 都无此文件。
- 原因：文件当初写在 Claude desktop 的 scratch workspace，没进 repo。
- 最后怎么解决：在 `~/.claude/projects` 的记录里也搜到了同一个路径，但路径是用户在 session 中途直接给的；助手复制进 repo，并在`CLAUDE.md` 加一行指针。
- 学到什么：重要计划文件要放进 repo，不要留在 scratch 目录。

### [FLOW-14] 同一个 session 同时在 desktop app 和 VS Code 开着（fff937c6，2026-11-21）
- 问题是什么：两边显示同一个 session ID，担心 conflict。
- 怎么发现的：用户发现 VS Code 与 Desktop App 在跑同一个 session 并发问。
- 原因：两边都写同一个对话记录档，又都能改同一个 repo；同时改 `GLOSSARY.md` 之类的文件，后存的会盖掉前存的。
- 最后怎么解决：一次只开一边（留 VS Code），用 handoff 在新 session 继续。
- 学到什么：同一个 session 不要两边同时开。

### [FLOW-15] 回复太长、太跳、爱用比喻；改了 output style 又没有热重载（decf33f7 2026-11-04；a4ad3775 2026-11-04）
- 问题是什么：用户说回复太长、"看不懂"、"很跳脱"；改完 `eli5.md` 后当前 session 仍用旧版。
- 怎么发现的：用户多次指出，如"你前面那句话已经讲出重点，为什么还用比喻"；又问是否已 hot reload，助手查证后说没有。
- 原因：`~/.claude/output-styles/eli5.md` 没有"限制长度、不比喻、不重复、保留上下文一行"的规则；重新设定 ELI5 时系统说这个 session 已经在用它，所以没重载。
- 最后怎么解决：把规则写进 `eli5.md`，建 `RULES.md`把项目规则集中在一个文件，CLAUDE.md 只链接；改完写 handoff，开新 session。
- 学到什么：风格问题要写进 output style 文件，一次改一个具体问题；output style 改动要开新 session 才生效。

### [FLOW-16] prototype 页面按钮点不动，要用真实点击才测得出（b2f40f6d，2026-11-05）
- 问题是什么：`prototypes/founder-flow-prototype.html` 里点"销售 agent"没反应，顶部"继续找"反而变蓝像按错。
- 怎么发现的：用户指出 bug；助手第一次只用脚本测，没抓到，用户再反映后才用浏览器真实点击重现；点"开始搜索"时看到 `Uncaught TypeError: Cannot read properties of undefined (reading 'type') at sameStep`。
- 原因：步骤按钮一次只开放下一步，页面内的按钮不会带动步骤；第二次修法改了步骤结构，旧代码没同步，让`sameStep` 读到 undefined。
- 最后怎么解决：删掉顶部那排步骤按钮，每个操作只留一个按钮（蓝色即下一步），修 `sameStep`；之后用真实点击逐段走完整流程。
- 学到什么：UI 要用真实点击验证，只靠代码或 dispatch 测不出（memory：Check UI with real clicks）。

### [FLOW-17] 项目里找不到 grill-with-docs 等 skill（bf44dc1f，2026-11-21/22）
- 问题是什么：用户期待有 `grill-with-docs`，但没有加载。
- 怎么发现的：用户问为什么没有；助手查 `~/.claude/skills` 与 `.claude/skills`，没有 `grill-with-docs`、`grilling`、`domain-modeling`。
- 原因：旧 handoff 里的名字是 plugin 形式（`anthropic-skills:grill-with-docs`）；助手推测原来来自 plugin，现已没装（未查证）。
- 最后怎么解决：从 Matt Pocock 的 GitHub skills repo 下载放进 `~/.claude/skills`（装完要重开 session），再跑 `setup-matt-pocock-skills`。
- 学到什么：skill 的来源要记下来；换环境或重装 plugin 后先核对 skill 清单。

### [FLOW-18] 调研发现"附来源的 AI 竞品表"已有现成产品 Competely（483ebe18，2026-11-01 到 11-02）
- 问题是什么：原定卖点"带来源的竞品比较"已有人做，约 $5 到 $99。
- 怎么发现的：相似产品调研，细看了 Competely 的 Cursor vs Windsurf 样本，Notion vs Asana 只用关键词搜了。
- 原因：这个方向本来就有对手；样本里：把宣传当事实，部分会犯；隐藏矛盾，会犯（Windsurf 与 Codeium 当两家公司）；默认表格没有状态标签。
- 最后怎么解决：问题陈述加一句"核对工作仍落在 founder 身上"，卖点收窄到 claim 标签加人工审核。
- 学到什么：只细看了 1 份样本，证据不够硬，竞品结论要标 unverified。

---

## ADR 决定摘要
- ADR 0001（proposed）：用 evidence matrix + review cards，不做 knowledge graph；避开团队没做过 agentic RAG/graph 的风险，并让 human checkpoint 成为主流程的一部分。
- ADR 0002（accepted）：agent 永远不推荐价格，只给竞品价格和证据；避开违反"创始人保留决定权"的规则。
- ADR 0003（proposed，第一版不做，2026-11-21）：创始人当裁判、两个 AI agent 正反辩论；暂不做，避开"模拟客户"愿付价格可能指向错误方向的问题。
- ADR 0004（accepted，2026-11-29）：被 bot check 挡住的页面改用 scraping API 重试并公开声明；选 Scrapfly 而不是 ScrapingBee，因为后者只有一次性 1,000 credits（约 13 页），之后收费，违反"所有服务免费"规则。
- ADR 0005（accepted，2026-11-23）：Hermes 跑在 FastAPI app 里，进度写 Postgres 再用 SSE 推送；一个进程比两个进程更适合免费 host 的小内存。

## 最重要的 5 个教训

1. **尽早接真模型。** 测试全用 fake AI 时全部是绿的，一接真模型就爆出 tool_search、429、413、18 分钟超时（#28 到 #37）。fake 抓不到真模型会犯的错。
2. **免费额度是设计限制，不是意外。** 用 token 量来量，不是只数请求。要主动限速、先裁剪输入、备好第二个 provider。Groq 免费一天大约只够跑一次完整 run。
3. **框架的默认值要亲自看。** Hermes 默认藏工具（tool_search）、默认要 reasoning effort、默认吃掉 logging、固定提示词占 3.5k token、`clarify` 自动加 "(Recommended)"。先量、先看 log 和源码，再改。
4. **同一台电脑一次只跑一件重事。** 16 GB 内存和快满的 C 盘让 check、Postgres、NLI、dev server 反复被关。跑之前先看空闲内存、先问其他 session、先单独跑 `ruff check`。被关的任务别自己重启。
5. **交接要写进 repo，规则要对照原文。** handoff 要记每个 subagent 的 worktree 和 branch，计划文件别留在 scratch 目录，官方规则要读原文再转述。跨 session 的消息不算用户批准，用户本人在窗口里确认才算。

## 还没解决
- #29 NLI 误判真 claim；#30 一家公司 28 条 claim；#31 公司目录只有 12 家；#35 unit price 被当成建议价格。
- #37 最后选哪个方案（来源没写）；flaky e2e 的根因没查。
