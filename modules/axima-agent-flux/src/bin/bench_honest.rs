//! 更诚实的测试：不用独特标记，用自然语言的决定/待办，
//! 混入相似但不重要的句子，测试真实提取能力。

use axima_flux::{Compressor, CompressConfig, Message};

fn main() {
    println!("=== 诚实测试：自然语言关键信息提取 ===\n");
    println!("说明：关键信息是自然语言的决定/待办，混在大量相似噪音中。\n");

    // 真实场景：关键信息 + 大量相似但无关的噪音
    let mut messages = vec![
        Message::new("system", "你是一个编程助手，帮用户开发项目。", 0),
        // 真正的关键信息
        Message::new("user", "我决定用 Rust 语言来实现这个系统。", 1),
        Message::new("user", "最终决定采用 B+ 树作为索引结构。", 2),
        Message::new("user", "记得下周要完成项目文档。", 3),
        Message::new("user", "下一步需要实现查询接口。", 4),
        Message::new("assistant", "决定支持向量搜索功能，这是核心需求。", 5),
    ];

    // 大量相似但无关的噪音（也有"决定""需要"等词，但内容不重要）
    let noise_templates = [
        "我们决定先看看这个方案，但后面又改主意了。",
        "这个需要再考虑一下，暂时不确定。",
        "其实之前也说过类似的话，但没有真正执行。",
        "方案A的参数需要调整，方案B也有类似问题。",
        "我决定今天先不处理这个问题，明天再说。",
    ];
    let mut turn = 6;
    for i in 0..200 {
        messages.push(Message::new("user", noise_templates[i % noise_templates.len()], turn));
        turn += 1;
    }

    // 真正的关键信息放在末尾（测试时间衰减）
    messages.push(Message::new("user", "最后决定：必须用增量编译来加快速度。", turn));

    let cfg = CompressConfig {
        max_sentences: 12,
        recency_weight: 0.15,
        keep_system_verbatim: true,
        max_ledger_entries: None,
    };
    let compressor = Compressor::new(cfg);
    let result = compressor.compress(&messages);

    // 核验：这些是关键信息，应该被保留
    let must_keep = [
        "决定用 Rust",
        "决定采用 B+ 树",
        "记得下周要完成项目文档",
        "下一步需要实现查询接口",
        "决定支持向量搜索",
        "必须用增量编译",
    ];
    let report = result.verify(&must_keep);

    println!("--- 压缩统计 ---");
    println!("  原始字符: {} -> 压缩后: {} 字符", result.stats.original_chars, result.stats.compressed_chars);
    println!("  压缩率: {:.1}x", result.stats.compression_ratio());

    println!("\n--- 关键信息提取结果（自然语言，无标记）---");
    println!("  保留 {}/{} ({:.0}%)", report.kept, report.total, report.retention_rate() * 100.0);
    if !report.missing.is_empty() {
        println!("  丢失:");
        for m in &report.missing {
            println!("    - {}", m);
        }
    }

    println!("\n--- 提取出的决定 ---");
    for d in &result.decisions {
        println!("  + {}", d);
    }
    println!("\n--- 提取出的待办 ---");
    for t in &result.todos {
        println!("  + {}", t);
    }

    println!("\n--- 诚实结论 ---");
    if report.retention_rate() < 1.0 {
        println!("  真实提取率 {:.0}%，未达到 100%。", report.retention_rate() * 100.0);
        println!("  原因：纯关键词规则无法区分「决定用Rust」和「决定先看看方案」的语义重要性。");
        println!("  这正是 LLM 摘要式压缩的优势 —— 但代价是要调模型、要花钱、会漂移。");
    } else {
        println!("  真实提取率 100%。");
    }
}
