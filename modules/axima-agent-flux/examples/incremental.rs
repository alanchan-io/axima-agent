//! 示例 2：增量压缩，解决 LLM 摘要漂移
//! Example 2: Incremental compression solving LLM summarization drift
//! 运行命令 / Run: cargo run --release --example incremental

use axima_flux::{CompressConfig, IncrementalCompressor, Message};

fn main() {
    println!("=== 增量压缩演示 ===\n");
    println!("场景：多轮对话，每轮压缩一次。普通 LLM 摘要会逐轮漂移，早期细节永久丢失。\n");

    let mut inc = IncrementalCompressor::new(CompressConfig::default());

    // 第 1 轮：早期决定
    inc.compress_incremental(&[
        Message::new("user", "我决定用 Rust 实现引擎。", 1),
    ]);
    println!("[第1轮] 已加入：决定用 Rust");

    // 第 2 轮：另一个决定
    inc.compress_incremental(&[
        Message::new("user", "最终决定用 B+ 树做索引。", 2),
    ]);
    println!("[第2轮] 已加入：决定用 B+ 树");

    // 第 3 轮：待办 + 撤销句（应被过滤）
    inc.compress_incremental(&[
        Message::new("user", "记得下周写文档。", 3),
        Message::new("user", "我们决定先看看方案，但改主意了。", 4),
    ]);
    println!("[第3轮] 已加入：记得写文档；撤销句被过滤");

    // 第 4 轮：更多内容
    inc.compress_incremental(&[
        Message::new("user", "下一步实现查询接口。", 5),
    ]);
    println!("[第4轮] 已加入：实现查询接口\n");

    // 验证：早期信息有没有丢
    let report = inc.verify_ledger(&[
        "决定用 Rust",
        "决定用 B+ 树",
        "记得下周写文档",
        "实现查询接口",
    ]);
    println!("=== 账本验证 ===");
    println!("保留 {}/{} ({:.0}%)", report.kept, report.total, report.retention_rate() * 100.0);
    println!("账本条目数: {}", inc.ledger_len());
    if report.is_complete() {
        println!("✓ 早期信息多轮后仍然保留，无漂移！");
    }
}
