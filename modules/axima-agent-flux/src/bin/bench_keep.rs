//! KEEP-Bench 三维证据保留测试（对标 arXiv:2610.26827）
//!
//! KEEP-Bench 测三种「下游问答会答对、但证据其实丢失」的情况：
//!   1. 合理指代消解 (coreference) — "它/该公司" 指代谁
//!   2. 明确限定条件 (qualification) — "仅在X情况下" 的限定
//!   3. 少数观点 (minority view) — 少数但重要的反对意见
//!
//! 本 benchmark 测：压缩后这些证据是否逐字保留。
//! KEEP-Bench 论文数据：最强模型仅 66.8% 保留全部证据。

use axima_flux::{Compressor, CompressConfig, Message};

fn main() {
    // 构造三种证据类型的对话
    let mut messages = vec![
        Message::new("system", "你是研究助手，分析公司进入市场的情况。", 0),
    ];

    // 1. 指代消解：明确写出全称+指代
    messages.push(Message::new("user",
        "Nova Mart 于 1991 年进入 Verdia 州。Pineview Park 位于 Verdia。", 1));
    messages.push(Message::new("assistant",
        "记录：Nova Mart 在 Verdia 的进入年份是 1991 年，Pineview Park 属于 Verdia 州。", 1));

    // 2. 限定条件：明确写出限定
    messages.push(Message::new("user",
        "注意：Nova Mart 进入 Sylvaria 是在 1985 年，但仅在获得当地许可后才正式运营。", 2));
    messages.push(Message::new("assistant",
        "关键限定：1985 年进入 Sylvaria，条件是获得当地许可。", 2));

    // 3. 少数观点：少数但重要的反对意见
    messages.push(Message::new("user",
        "多数分析师认为市场向好，但少数专家指出 1991 年的数据存在统计口径问题。", 3));
    messages.push(Message::new("assistant",
        "少数观点：1991 年数据有统计口径问题，这条不能被多数意见覆盖。", 3));

    // 大量噪音
    let noise = "我们讨论了这个市场，数据看起来不错，之前也分析过，结论基本一致，继续观察。";
    let mut turn = 4;
    for _ in 0..80 {
        messages.push(Message::new("user", noise, turn));
        turn += 1;
    }

    let compressor = Compressor::new(CompressConfig {
        max_sentences: 20,
        recency_weight: 0.1,
        keep_system_verbatim: true,
        max_ledger_entries: None,
    });
    let result = compressor.compress(&messages);

    // 核验三类证据
    let evidence = [
        ("指代消解", vec!["Nova Mart", "1991", "Verdia", "Pineview Park"]),
        ("限定条件", vec!["1985", "Sylvaria", "许可"]),
        ("少数观点", vec!["少数", "1991", "统计口径"]),
    ];

    println!("=== KEEP-Bench 三维证据保留测试 ===\n");
    println!("对标 arXiv:2610.26827，论文最强模型保留率 66.8%\n");

    let mut total_kept = 0;
    let mut total_items = 0;
    for (category, items) in &evidence {
        let mut kept = 0;
        let mut details = Vec::new();
        for item in items {
            if result.summary.contains(item) {
                kept += 1;
            } else {
                details.push(*item);
            }
        }
        total_kept += kept;
        total_items += items.len();
        println!("[{}] {}/{} ({:.0}%)", category, kept, items.len(),
                 100.0 * kept as f64 / items.len() as f64);
        if !details.is_empty() {
            println!("  丢失: {:?}", details);
        }
    }

    println!("\n总体证据保留: {}/{} ({:.1}%)", total_kept, total_items,
             100.0 * total_kept as f64 / total_items as f64);
    println!("论文参考: 最强模型 66.8%");
    println!("\n压缩: {} -> {} 字符 ({:.1}x)",
             result.stats.original_chars, result.stats.compressed_chars,
             result.stats.compression_ratio());
}
