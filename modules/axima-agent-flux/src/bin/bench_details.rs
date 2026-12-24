//! Recurring-Detail Retention Benchmark
//! 复现 Compact-Bench (arXiv:2610.31710) 的核心指标：
//! 测量压缩后「结构化细节」的逐字保留率（文件路径、commit SHA、URL、
//! 数字ID、键值对、错误信息）—— 这些是 coding agent 后续必须用到的细节。
//!
//! Compact-Bench 论文数据：LLM 摘要 <=16%，机械提取 79.1%
//! 本 benchmark 验证我们算法的同类指标，产出可引用数据。

use axima_flux::{Compressor, CompressConfig, Message};

/// 结构化细节类型（对齐 Compact-Bench 的分类）
#[derive(Clone, Debug)]
struct Detail {
    value: String,
    category: &'static str,
}

fn main() {
    // 模拟 coding agent 对话：大量结构化细节 + 重复讨论
    // 这些细节是 agent 后续工作必须逐字保留的
    let details = vec![
        Detail { value: "src/main.rs".into(), category: "文件路径" },
        Detail { value: "a3f5c9d2e1b7".into(), category: "commit SHA" },
        Detail { value: "https://api.example.com/v2/users".into(), category: "URL" },
        Detail { value: "PR-1847".into(), category: "PR id" },
        Detail { value: "timeout=30000".into(), category: "键值对" },
        Detail { value: "ERROR_CONNECTION_REFUSED".into(), category: "错误类型" },
        Detail { value: "192.168.1.42".into(), category: "IP" },
        Detail { value: "port=8080".into(), category: "键值对" },
        Detail { value: "db_schema_v3.sql".into(), category: "文件路径" },
        Detail { value: "b7e2a91f4c8d".into(), category: "commit SHA" },
    ];

    let mut messages = vec![
        Message::new("system", "你是 coding agent，帮用户修 bug。", 0),
    ];
    let mut turn = 1;
    // 每个细节出现在一轮对话里，周围有重复噪音
    for d in &details {
        messages.push(Message::new(
            "user",
            &format!("请检查 {}，相关的标识是 {}，我们之前讨论过很多次了。", d.value, d.value),
            turn,
        ));
        messages.push(Message::new(
            "assistant",
            &format!("好的，关于 {} 我已经记录。这个方案参数很多，暂时放一放，继续看下一个。", d.value),
            turn,
        ));
        turn += 1;
    }
    // 大量重复噪音
    let noise = "我们讨论了这个方案，参数很多，配置复杂，之前也评估过，效果一般，走了弯路。";
    for _ in 0..100 {
        messages.push(Message::new("user", noise, turn));
        turn += 1;
    }

    let compressor = Compressor::new(CompressConfig {
        max_sentences: 30,
        recency_weight: 0.1,
        keep_system_verbatim: true,
        max_ledger_entries: None,
    });
    let result = compressor.compress(&messages);

    // 逐字核验细节保留率
    let mut kept = 0;
    let mut by_category: std::collections::BTreeMap<&str, (usize, usize)> = std::collections::BTreeMap::new();
    for d in &details {
        let is_kept = result.summary.contains(&d.value);
        if is_kept { kept += 1; }
        let entry = by_category.entry(d.category).or_insert((0, 0));
        entry.1 += 1;
        if is_kept { entry.0 += 1; }
    }

    println!("=== Recurring-Detail Retention Benchmark ===");
    println!("对齐 Compact-Bench (arXiv:2610.31710) 核心指标\n");
    println!("细节总数: {}", details.len());
    println!("逐字保留: {}/{} ({:.1}%)", kept, details.len(), 100.0 * kept as f64 / details.len() as f64);
    println!("\n按类别:");
    for (cat, (k, n)) in &by_category {
        println!("  {:<12} {}/{} ({:.0}%)", cat, k, n, 100.0 * *k as f64 / *n as f64);
    }
    println!("\n参考数据 (Compact-Bench 论文):");
    println!("  LLM 摘要:   <=16.0%");
    println!("  机械提取:    79.1%");
    println!("\n压缩统计: {} -> {} 字符 ({:.1}x)",
             result.stats.original_chars, result.stats.compressed_chars,
             result.stats.compression_ratio());
}
