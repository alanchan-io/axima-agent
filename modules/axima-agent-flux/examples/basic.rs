//! 示例 1：最基本的压缩与验证 / Example 1: Basic compression and verification
//! 运行命令 / Run: cargo run --release --example basic

use axima_flux::{CompressConfig, Compressor, Message};

fn main() {
    // 1. 准备对话历史
    let messages = vec![
        Message::new("system", "你是一个编程助手。", 0),
        Message::new("user", "我决定用 Rust 语言实现这个系统。", 1),
        Message::new("user", "最终决定采用 B+ 树作为索引结构。", 2),
        Message::new("user", "记得下周要完成项目文档。", 3),
        Message::new("user", "下一步需要实现查询接口。", 4),
        // 大量重复讨论（噪音）
        Message::new("user", "我们讨论了很多方案，参数很多，暂时放一放。", 5),
        Message::new("user", "这个方案之前也说过，效果一般，走了弯路。", 6),
        Message::new("user", "我们决定先看看这个方案，但后来改主意了。", 7),
        // 关键信息在末尾
        Message::new("user", "最后决定：必须用增量编译来加快速度。", 8),
    ];

    // 2. 压缩
    let compressor = Compressor::new(CompressConfig::default());
    let result = compressor.compress(&messages);

    // 3. 查看结果
    println!("=== 压缩摘要 ===");
    println!("{}", result.summary);
    println!("\n=== 结构化提取 ===");
    println!("决定: {:?}", result.decisions);
    println!("待办: {:?}", result.todos);
    println!("事实: {:?}", result.facts);

    // 4. 验证关键信息（核心差异化）
    let report = result.verify(&[
        "决定用 Rust",
        "决定采用 B+ 树",
        "记得下周要完成项目文档",
        "必须用增量编译",
    ]);
    println!("\n=== 验证报告 ===");
    println!("保留 {}/{} ({:.0}%)", report.kept, report.total, report.retention_rate() * 100.0);
    if !report.is_complete() {
        println!("丢失: {:?}", report.missing);
    } else {
        println!("所有关键信息都保留了！");
    }

    // 5. 统计
    println!("\n=== 统计 ===");
    println!("{} -> {} 字符 ({:.1}x 压缩)",
             result.stats.original_chars,
             result.stats.compressed_chars,
             result.stats.compression_ratio());
}
