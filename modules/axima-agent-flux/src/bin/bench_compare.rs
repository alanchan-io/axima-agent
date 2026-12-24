//! 算法侧基准 —— 与 compare_llm.py 用完全相同的对话和核验标准
//! 输出可直接与 LLM 摘要对比

use axima_flux::{Compressor, CompressConfig, Message};
use std::time::Instant;

fn main() {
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
        "其实之前也说过类似的话，但没有真正执行。",
        "方案A的参数需要调整，方案B也有类似问题。",
        "我决定今天先不处理这个问题，明天再说。",
    ];
    let mut turn = 6;
    for i in 0..200 {
        messages.push(Message::new("user", noise[i % noise.len()], turn));
        turn += 1;
    }
    messages.push(Message::new("user", "最后决定：必须用增量编译来加快速度。", turn));

    let original_len: usize = messages.iter().map(|m| m.content.chars().count()).sum();

    let start = Instant::now();
    let compressor = Compressor::new(CompressConfig::default());
    let result = compressor.compress(&messages);
    let elapsed = start.elapsed();

    let key_facts = [
        "决定用 Rust", "决定采用 B+ 树", "记得下周要完成项目文档",
        "下一步需要实现查询接口", "决定支持向量搜索", "必须用增量编译",
    ];
    let noise_hits = ["决定先看看这个方案", "决定今天先不处理"];

    let mut kept = 0;
    for k in &key_facts {
        if result.summary.contains(k) {
            kept += 1;
            println!("    [保留] {}", k);
        } else {
            println!("    [丢失] {}", k);
        }
    }
    let mut noise_kept = 0;
    for n in &noise_hits {
        if result.summary.contains(n) {
            noise_kept += 1;
            println!("    [噪音] {}", n);
        }
    }

    println!("=== 算法压缩（Rust, 可验证）===");
    println!("  摘要长度:     {} 字符", result.stats.compressed_chars);
    println!("  压缩率:       {:.1}x", result.stats.compression_ratio());
    println!("  关键信息保留: {}/{} ({:.0}%)", kept, key_facts.len(), 100.0 * kept as f64 / key_facts.len() as f64);
    println!("  噪音误保留:   {}/{}", noise_kept, noise_hits.len());
    println!("  耗时:         {:.4}s", elapsed.as_secs_f64());
    println!("  是否调模型:   否（零成本）");
}
