# 新 API 评估报告 / New API Evaluation Report

生成时间 / Generated: 2026-12-21
对比：我的 Agent（新付费 API）vs Claude Code（经 CC Switch 本地 4b）

## 配置 / Configuration

- 我的 Agent 后端：`api` — `https://api.pateway.ai/v1`，模型 `deepseek-v4.1-flash-1214`
- Claude Code：经 CC Switch 代理，本地 `qwen3.5:4b`
- 注意：两者模型不同，对比反映「架构+模型」综合表现，非同模型公平对比

## 结果 / Results

| 场景 | 我的 Agent (新 API) | +压缩 | Claude Code (本地 4b) |
|---|---|---|---|
| 日常 / Daily | 0.800 (3.1s) | 0.800 (1.5s) | 0.300 (100.3s) |
| 代码 / Coding | 0.300 (7.5s) | 0.300 (7.1s) | 0.400 (52.4s) |
| 办公 / Office | 1.000 (3.6s) | 1.000 (2.7s) | 1.000 (142.6s) |

## 结论 / Conclusions

1. **速度碾压**：新 API 1.5-7.5s，比本地 4b（52-142s）快 10-50 倍。
   The new API is 10-50x faster than local 4b.
2. **压缩几乎零成本**：加 Axima-Flux 后速度不升反降（日常 3.1s→1.5s），
   因为压缩后 prompt 更短。质量保持 0.8-1.0。
   Compression reduces prompt size; quality preserved.
3. **代码场景暴露问题**：deepseek-v4.1-flash 输出不存在的工具参数
   （`include_dir`/`recurse`/`max_depth`），导致工具循环空转、质量 0.3。
   已修复：run_tool 加参数校验，返回纠正提示让模型自我修正。
   The new model hallucinated tool parameters; parameter validation added.

## 局限 / Limitations

- 不同模型对比，非公平同模型测试
- 代码场景的参数幻觉问题刚修复，需重跑验证效果
- 本地 4b 输出波动大

原始数据 / Raw data: `agent/full_eval_results.json`
