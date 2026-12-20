# Axima Lab

实验孵化场 / Incubator for experiments.

所有「刚有灵感、还没确定成熟」的草稿与一次性验证脚本先丢这里
（例如刚构思的新压缩法、新索引结构）。通过 `axima-bench` 验证、确定好用
才「毕业」拆成正式专案。

Drafts and one-off validation scripts go here first. Only after passing
`axima-bench` verification do they "graduate" into official modules.

## 目录结构 / Structure

```
axima-lab/
  ideas/         灵感草稿 / idea drafts
  experiments/   一次性验证脚本 / one-off validation scripts
  graduated/     已毕业（链接到正式模块）/ graduated (links to official modules)
  README.md
```

## 生命周期 / Lifecycle

```
想法 → ideas/ → experiments/ → axima-bench 验证 → 通过 → graduated/ → 正式模块
                                              → 未通过 → 归档或放弃
```

## 毕业标准 / Graduation criteria

1. 有可运行的实现
2. 有测试（pytest/unittest）
3. 通过 axima-bench 评测（对比 baseline 有提升）
4. 有 README 说明用途与接口

## 相关 / Related

- axima-bench: https://github.com/alanchan-io/Axima-BENCH
- axima-spec: https://github.com/alanchan-io/Axima-SPEC
