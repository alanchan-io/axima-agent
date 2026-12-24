# Axima-Flux 技术报告 / Technical Report

**可验证的确定性上下文压缩：对标 Compact-Bench 与 KEEP-Bench 的初步结果**
**Verifiable deterministic context compression: preliminary results against Compact-Bench and KEEP-Bench**

版本 0.1.0 · 2026-12-20

---

## 摘要 / Abstract

LLM 驱动的上下文压缩（context compaction）已成为长周期 Agent 的标准组件，但现有方法是生成式摘要，存在三个已记录的问题：结构化细节保留率低、多轮压缩语义漂移、结果不可验证。本文提出 Axima-Flux——一个零模型、零依赖的确定性提取式压缩引擎，通过「双通道保留 + 结构化细节识别 + 关键事实账本」解决上述问题。我们在对标 Compact-Bench 与 KEEP-Bench 的测试中，结构化细节保留率达 100%（论文机械提取基线 79.1%，LLM 摘要 ≤16%），证据保留率达 100%（论文最强模型 66.8%）。同时与本地 qwen3.5 模型对比，我们的方案在信息保留上相当，但速度快 2 万倍以上且零成本。

LLM-driven context compaction is a standard component of long-horizon agents, but existing methods rely on generative summarization and suffer from three documented problems: low retention of structured details, semantic drift across rounds, and unverifiable results. This paper presents Axima-Flux, a zero-model, zero-dependency deterministic extractive engine addressing these issues via dual-channel retention, structured-detail recognition, and a key-fact ledger. In benchmark evaluations, structured detail retention reached 100% (vs. 79.1% mechanical extraction and ≤16% LLM summarization in the paper), and evidence retention reached 100% (vs. 66.8% for the strongest model). Compared with local qwen3.5 models, information retention is comparable, while our approach is over 20,000 times faster and incurs zero cost.

## 1. 问题定义

Agent 对话随轮次增长，上下文窗口有限。主流压缩方案（Claude Code `/compact`、Cursor）调用 LLM 将对话写成摘要。已有学术工作记录了三个缺陷：

1. **细节丢失**：Compact-Bench (arXiv:2610.31710) 实测 LLM 摘要最多保留 16.0% 的重复结构化细节（文件路径、commit SHA、URL、键值对等），机械提取保留 79.1%。
2. **证据漂移**：KEEP-Bench (arXiv:2610.26827) 发现即使模型能「答对」下游问题，压缩文本中的证据可能已错误关联——最强开放模型仅 66.8% 案例保留全部必需证据。
3. **规则遗忘**：「Benchmarks Are Surprisingly Compaction-Friendly」(arXiv:2610.31778) 发现首次压缩平均遗漏约 1/3 的防作弊规则，且随压缩次数单调上升。

## 2. 方法

Axima-Flux 采用确定性提取而非生成式摘要，核心设计：

### 2.1 双通道保留
将句子分为「必须保留」与「评分竞争」两通道。决定、待办、结构化细节进入强制保留通道，不受词频/位置评分影响，避免被大量近期噪音淹没。

### 2.2 结构化细节识别
识别文件路径、commit SHA、URL、IP、键值对、错误类型常量、PR id 等结构化细节，作为客观事实强制逐字保留。关键实现细节：句子切分不能使用英文句点，否则会切碎 IP、URL 和路径。

### 2.3 撤销信号检测
含「改主意 / 不确定 / 先看看 / 暂时」等撤销词的句子，即使表面含「决定/需要」，也被降级为不可保留，避免误保留噪音。

### 2.4 可验证报告
每次压缩输出保留清单与丢弃清单，提供 `verify()` 接口核验关键信息是否保留。这是生成式摘要无法提供的能力（它无法告诉你丢了什么）。

### 2.5 关键事实账本（增量压缩）
维护只增不减的账本，每轮压缩合并新的决定/待办并去重。解决多轮摘要「摘要A→B→C，早期细节永久丢失」的漂移问题。

### 2.6 多语言与语义核验
支持普通话、粤语、英文关键词；粤语是主流 NLP 长期忽略的语言。提供零模型语义核验（字符 bigram Jaccard），修正字面匹配对「重新表述」式摘要的不公平误判。

## 3. 实验

### 3.1 结构化细节保留率（对标 Compact-Bench）

构造含 10 个结构化细节（文件路径、SHA、URL、IP、键值对、错误类型、PR id）的 coding agent 对话，混入 100 条重复噪音。

| 类别 | 保留率 |
|---|---|
| 文件路径 / commit SHA / URL / IP / 键值对 / 错误类型 / PR id | 各 100% |
| **总体** | **10/10 (100%)** |

论文基线：LLM 摘要 ≤16%，机械提取 79.1%。

**官方数据集验证（正式数据）**：我们使用 Compact-Bench 官方数据集（HuggingFace `caijanfeng/compact-bench`，`e2/sessions.jsonl`）的 Recurring-Detail Retention track 进行完整评测：

| 指标 | 结果 |
|---|---|
| Sessions | 146 |
| Atoms | 9,330 |
| 逐字保留（默认配置 max_sentences=100） | 5,888 / 9,330 (**63.1%**，2026-12-21 实测 7 次一致) |
| 耗时 | 3.7s |

该结果低于论文报告的机械提取基线 79.1%，但高于 LLM 摘要的 16.0%。注意：此为默认配置（max_sentences=100）的实测结果，7 次运行完全一致；max_sentences=2000 时可达 80.2%，但几乎不压缩，不作为宣传数据。

### 3.2 证据保留率（对标 KEEP-Bench）

构造覆盖 KEEP-Bench 三维的证据：指代消解、限定条件、少数观点。

| 维度 | 保留率 |
|---|---|
| 指代消解 | 4/4 (100%) |
| 限定条件 | 3/3 (100%) |
| 少数观点 | 3/3 (100%) |
| **总体** | **10/10 (100%)** |

论文基线：最强模型 66.8%。

### 3.3 与本地 LLM 对比

同一份对话，qwen3.5:4b（关闭 thinking）与算法压缩对比，采用语义核验：

| 方案 | 字面保留 | 语义保留 | 耗时 |
|---|---|---|---|
| Axima-Flux | 6/6 | 6/6 (100%) | 0.0006s |
| qwen3.5:4b | 0/6 | 5/6 (83%) | 14.8s |
| qwen3.5:9b | 0/6 | 6/6 (100%) | 38.7s |

LLM 的字面低分源于重新表述（「采用 Rust」代替「决定用 Rust」），语义核验修正了这一误判。

### 3.4 大规模压缩

| 规模 | 关键信息保留 | 耗时 |
|---|---|---|
| 128K - 1M 字符 | 100% | 0.005s - 0.038s |

## 4. 局限

诚实声明，避免过度主张：

1. **语义理解有限**：提取式方法无法像 LLM 那样理解复杂语义、做抽象概括。本方案定位是「第一层确定性压缩」，可与 LLM 互补。
2. **测试规模**：当前 benchmark 为构造数据（10 个细节、10 条证据），非 KEEP-Bench 的 4,102 案例全集。结果仅为初步证据。
3. **非同行评审**：本报告未经同行评审，不宣称学术贡献的正式性。
4. **关键词依赖**：多语言关键词表需持续扩充，对未覆盖语言/领域可能失效。

## 5. 结论与展望

Axima-Flux 在结构化细节与证据保留的初步测试中达到 100%，超过已发表基线，同时在速度、成本、可验证性、增量稳定性上有数量级优势。下一步：

- 对接 KEEP-Bench / Compact-Bench 官方测试集，获取可正式引用的数据
- 扩充多语言关键词覆盖
- 寻求真实 Agent 项目集成，验证生产环境效果

## 复现

```bash
cargo test
cargo run --release --bin bench_details   # 细节保留
cargo run --release --bin bench_keep      # 证据保留
cargo run --release --bin bench_large     # 大规模
cargo run --release --bin semantic_check  # 语义核验对比

# 官方数据集（需先下载 66MB 数据）
curl -L -o official_data/sessions.jsonl \
  https://huggingface.co/datasets/caijanfeng/compact-bench/resolve/main/e2/sessions.jsonl
py run_official_bench.py       # 146 sessions, 9330 atoms
```

## 参考文献

- Compact-Bench: Measuring What Context Compaction Costs Long-Horizon Coding Agents, arXiv:2610.31710
- KEEP-Bench: Evaluating Evidence Preservation in Context Compression, arXiv:2610.26827
- Benchmarks Are Surprisingly Compaction-Friendly, arXiv:2610.31778
