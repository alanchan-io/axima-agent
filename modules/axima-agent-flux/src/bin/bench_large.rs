//! 大规模上下文压缩测试
//! 生成不同规模的对话（128K/256K/512K/1M 字符），嵌入独特关键信息，
//! 测试压缩率、关键信息保留率、耗时。诚实报告，包括失败点。

use axima_flux::{Compressor, CompressConfig, Message};
use std::time::Instant;

/// 生成指定规模的对话，在开头/中间/结尾嵌入关键信息
fn generate_conversation(target_chars: usize) -> (Vec<Message>, Vec<String>) {
    let mut messages = Vec::new();
    let mut key_facts = Vec::new();

    messages.push(Message::new("system", "你是一个编程助手。", 0));

    // 嵌入关键信息（用独特标记方便核验）
    let markers = [
        "KEYFACT_ALPHA_决定用Rust实现引擎",
        "KEYFACT_BRAVO_决定支持向量搜索",
        "KEYFACT_CHARLIE_记得下周要写文档",
        "KEYFACT_DELTA_下一步实现查询接口",
        "KEYFACT_ECHO_最终选择B加树做索引",
    ];

    let mut turn = 1;
    let mut current_chars = 0usize;
    // 噪音模板（重复的长文本，模拟真实对话里的冗余）
    let noise = "我们讨论了方案，这个方案参数很多，配置复杂，暂时先放一放，继续看下一个方案，其实这些方案之前都评估过，效果一般，走了不少弯路。";

    let markers_inserted = std::cell::Cell::new(0);

    while current_chars < target_chars {
        // 每隔一段插入一个关键信息（分布在对话各处）
        let idx = markers_inserted.get();
        if idx < markers.len() && current_chars > (target_chars / (markers.len() + 1)) * idx {
            messages.push(Message::new("user", markers[idx], turn));
            key_facts.push(markers[idx].to_string());
            markers_inserted.set(idx + 1);
            current_chars += markers[idx].len();
            turn += 1;
        }

        // 追加噪音
        let msg = Message::new("user", noise, turn);
        current_chars += noise.len();
        messages.push(msg);
        turn += 1;
    }

    // 确保最后也插入几个关键信息
    for m in markers.iter().skip(markers_inserted.get()) {
        messages.push(Message::new("user", m, turn));
        key_facts.push(m.to_string());
        turn += 1;
    }

    (messages, key_facts)
}

fn test_scale(target_chars: usize, max_sentences: usize) {
    let (messages, key_facts) = generate_conversation(target_chars);
    let actual_chars: usize = messages.iter().map(|m| m.content.chars().count()).sum();

    let cfg = CompressConfig {
        max_sentences,
        recency_weight: 0.15,
        keep_system_verbatim: true,
        max_ledger_entries: None,
    };
    let compressor = Compressor::new(cfg);

    let start = Instant::now();
    let result = compressor.compress(&messages);
    let elapsed = start.elapsed();

    // 核验关键信息保留率（用 verify）
    let key_refs: Vec<&str> = key_facts.iter().map(|s| s.as_str()).collect();
    let report = result.verify(&key_refs);

    let scale_label = format!("{:.0}K", target_chars as f64 / 1000.0);
    println!("=== {} 规模 (max_sentences={}) ===", scale_label, max_sentences);
    println!("  实际输入:       {} 字符 ({} 条消息)", actual_chars, messages.len());
    println!("  压缩后:         {} 字符", result.stats.compressed_chars);
    println!("  压缩率:         {:.1}x  (减少 {:.1}%)",
             result.stats.compression_ratio(),
             result.stats.char_reduction() * 100.0);
    println!("  关键信息保留:   {}/{}  ({:.0}%)",
             report.kept, report.total, report.retention_rate() * 100.0);
    if !report.missing.is_empty() {
        println!("  丢失的关键信息: {}", report.missing.len());
        for m in report.missing.iter().take(3) {
            println!("    - {}", m);
        }
    }
    println!("  耗时:           {:.3}s", elapsed.as_secs_f64());
    println!();
}

fn main() {
    println!("=== 上下文压缩引擎 - 大规模测试 ===\n");
    println!("说明：关键信息用 KEYFACT_ 标记嵌入在对话各处，压缩后核验是否保留。\n");

    // 测试不同规模，128K/256K/512K/1M 字符
    for scale in [128_000usize, 256_000, 512_000, 1_000_000] {
        test_scale(scale, 12);
    }

    // 额外测试：增加 max_sentences 能否提升保留率
    println!("--- 测试 max_sentences 对保留率的影响 (512K 规模) ---");
    for max_sent in [12usize, 24, 48, 100] {
        test_scale(512_000, max_sent);
    }
}
