//! 用语义核验公平评估 LLM 摘要（解决字面匹配误判）
//! 读取 llm_summary.txt，对比算法摘要，两者都用语义核验

use axima_flux::semantic::semantic_verify;
use axima_flux::{Compressor, CompressConfig, Message};
use std::fs;

fn main() {
    let items = [
        "决定用 Rust", "决定采用 B+ 树", "记得下周要完成项目文档",
        "下一步需要实现查询接口", "决定支持向量搜索", "必须用增量编译",
    ];

    // 算法摘要
    let mut messages = vec![
        Message::new("system", "你是一个编程助手，帮用户开发项目。", 0),
        Message::new("user", "我决定用 Rust 语言来实现这个系统。", 1),
        Message::new("user", "最终决定采用 B+ 树作为索引结构。", 2),
        Message::new("user", "记得下周要完成项目文档。", 3),
        Message::new("user", "下一步需要实现查询接口。", 4),
        Message::new("assistant", "决定支持向量搜索功能，这是核心需求。", 5),
    ];
    let noise = [
        "我们决定先看看这个方案，但后面又改主意了。",
        "这个需要再考虑一下，暂时不确定。",
        "其实之前也说过类似的话。",
        "方案A的参数需要调整。",
        "我决定今天先不处理这个问题。",
    ];
    let mut turn = 6;
    for i in 0..10 {
        messages.push(Message::new("user", noise[i % noise.len()], turn));
        turn += 1;
    }
    messages.push(Message::new("user", "最后决定：必须用增量编译来加快速度。", turn));

    let algo = Compressor::new(CompressConfig::default()).compress(&messages);
    let algo_report = semantic_verify(&algo.summary, &items, 0.3);

    println!("=== 语义核验（零模型, threshold=0.3）===\n");
    println!("[算法压缩]");
    println!("  字面保留: {}/{}  语义保留: {}/{} ({:.0}%)",
             algo_report.literal_kept, algo_report.total,
             algo_report.semantic_kept, algo_report.total,
             algo_report.semantic_rate() * 100.0);

    // LLM 摘要
    match fs::read_to_string("llm_summary.txt") {
        Ok(llm) => {
            let llm_report = semantic_verify(&llm, &items, 0.3);
            println!("\n[LLM 摘要 qwen3.5:4b]");
            println!("  字面保留: {}/{}  语义保留: {}/{} ({:.0}%)",
                     llm_report.literal_kept, llm_report.total,
                     llm_report.semantic_kept, llm_report.total,
                     llm_report.semantic_rate() * 100.0);
            if !llm_report.missing.is_empty() {
                println!("  语义丢失: {:?}", llm_report.missing);
            }
        }
        Err(_) => println!("\n[LLM 摘要] 未找到 llm_summary.txt，跳过"),
    }

    println!("\n说明：语义核验用字符 bigram Jaccard 相似度，能识别「采用 Rust」≈「决定用 Rust」");
    println!("      这修正了之前字面匹配 0/6 对 LLM 的不公平误判。");
}
