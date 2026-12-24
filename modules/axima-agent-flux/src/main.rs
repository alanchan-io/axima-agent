use axima_flux::{Compressor, CompressConfig, Message};

fn main() {
    // 模拟一段真实的 Agent 长对话
    let mut messages = vec![
        Message::new("system", "你是一个编程助手，要帮用户完成项目。", 0),
        Message::new("user", "我想做一个数据库引擎。已经决定用 Rust 语言实现。", 1),
        Message::new("assistant", "好的。我们讨论了很多方案，比如 SQLite、RocksDB。其实这些方案我们之前都评估过了，效果一般，走了不少弯路。", 2),
        Message::new("user", "明天要写测试用例。另外需要记得处理持久化。", 3),
        Message::new("assistant", "收到。最终决定用 B+ 树做索引结构。下一步实现查询接口。", 4),
    ];

    // 加入大量"噪音"对话（模拟长对话）
    for i in 5..60 {
        messages.push(Message::new(
            "user",
            &format!("第{}轮：我们看看方案{}，这个方案好像不错，但再想想。", i, i),
            i,
        ));
        messages.push(Message::new(
            "assistant",
            &format!("嗯，方案{}的细节是参数很多，暂时放一放，继续讨论。", i),
            i,
        ));
    }

    // 在末尾放关键信息（测试时间衰减是否能抓到）
    messages.push(Message::new("user", "最后强调：决定支持向量搜索，这是核心需求。", 61));
    messages.push(Message::new("user", "记得下周要写文档。", 62));

    let compressor = Compressor::new(CompressConfig::default());
    let result = compressor.compress(&messages);

    println!("=== 上下文压缩引擎 Demo ===\n");
    println!("--- 压缩统计 ---");
    println!("  原始字符:  {}", result.stats.original_chars);
    println!("  压缩后:    {}", result.stats.compressed_chars);
    println!("  压缩率:    {:.1}x", result.stats.compression_ratio());
    println!("  减少:      {:.1}%", result.stats.char_reduction() * 100.0);
    println!("  句子:      {} -> {}", result.stats.original_sentences, result.stats.kept_sentences);

    println!("\n--- 提取的决定 ---");
    for d in &result.decisions {
        println!("  + {}", d);
    }
    println!("\n--- 提取的待办 ---");
    for t in &result.todos {
        println!("  + {}", t);
    }

    println!("\n--- 压缩后的摘要 ---");
    for line in result.summary.lines() {
        println!("  {}", line);
    }

    println!("\n--- 可验证报告（核心差异化）---");
    let report = result.verify(&[
        "决定用 Rust",
        "支持向量搜索",
        "记得下周要写文档",
        "完全不存在的关键词XYZ",
    ]);
    println!("  核验 {} 项关键信息，保留 {} 项", report.total, report.kept);
    println!("  保留率: {:.0}%", report.retention_rate() * 100.0);
    if !report.missing.is_empty() {
        println!("  丢失:");
        for m in &report.missing {
            println!("    - {}", m);
        }
    }
    println!("\n  这就是 LLM 摘要式压缩做不到的：明确告诉你丢了什么。");
}
