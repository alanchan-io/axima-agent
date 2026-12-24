//! Axima-Flux CLI
//! 用法:
//!   echo '{"messages":[{"role":"user","content":"...","turn":1}],"verify":["关键点"]}' | cli
//! 或:
//!   cli input.json
//!
//! 输入 JSON: { messages: [{role, content, turn}], verify?: [strings], max_sentences?: number }
//! 输出 JSON: { summary, facts, decisions, todos, dropped, stats, verify_report }

use axima_flux::{CompressConfig, Compressor, Message};
use std::io::{self, Read};

fn main() {
    // 读取输入（文件或 stdin）
    let mut input = String::new();
    let args: Vec<String> = std::env::args().collect();
    if args.len() > 1 {
        input = std::fs::read_to_string(&args[1]).expect("failed to read file");
    } else {
        io::stdin().read_to_string(&mut input).expect("failed to read stdin");
    }

    // 极简 JSON 解析（零依赖，处理我们的固定格式）
    let messages = parse_messages(&input);
    if messages.is_empty() {
        eprintln!("no messages found in input");
        std::process::exit(1);
    }

    let max_sentences = parse_number(&input, "max_sentences").unwrap_or(12);
    let verify_items = parse_verify_array(&input);

    let cfg = CompressConfig {
        max_sentences,
        recency_weight: 0.15,
        keep_system_verbatim: true,
        max_ledger_entries: None,
    };
    let result = Compressor::new(cfg).compress(&messages);

    // 输出 JSON
    println!("{{");
    println!("  \"summary\": {},", json_escape(&result.summary));
    println!("  \"decisions\": {},", json_array(&result.decisions));
    println!("  \"todos\": {},", json_array(&result.todos));
    println!("  \"facts\": {},", json_array(&result.facts));
    println!("  \"dropped_count\": {},", result.dropped.len());
    println!("  \"original_chars\": {},", result.stats.original_chars);
    println!("  \"compressed_chars\": {},", result.stats.compressed_chars);
    println!("  \"compression_ratio\": {:.2}", result.stats.compression_ratio());
    if !verify_items.is_empty() {
        let report = result.verify(&verify_items.iter().map(|s| s.as_str()).collect::<Vec<_>>());
        println!("  ,");
        println!("  \"verify\": {{");
        println!("    \"total\": {},", report.total);
        println!("    \"kept\": {},", report.kept);
        println!("    \"retention_rate\": {:.2},", report.retention_rate());
        println!("    \"missing\": {}", json_array(&report.missing));
        println!("  }}");
    }
    println!("}}");
}

/// 从 "key": "value" 中提取 value（key_idx 指向 key 的起始引号）
fn extract_value_after_key(input: &str, key_idx: usize) -> String {
    let rest = &input[key_idx..];
    // 找 key 结束引号，再找冒号，再找 value 起始引号
    let key_end = match rest.find('"').and_then(|p| rest[p + 1..].find('"')) {
        Some(p) => p + 1 + 1, // 第二个引号后
        None => return String::new(),
    };
    let after_key = &rest[key_end..];
    let colon = match after_key.find(':') {
        Some(c) => c,
        None => return String::new(),
    };
    let after_colon = &after_key[colon + 1..];
    let value_quote = match after_colon.find('"') {
        Some(q) => q,
        None => return String::new(),
    };
    let value_start = key_idx + key_end + colon + 1 + value_quote;
    extract_string(input, value_start)
}

fn parse_messages(input: &str) -> Vec<Message> {
    let mut messages = Vec::new();
    let mut pos = 0;
    while let Some(idx) = find_from(input, "\"role\"", pos) {
        let role = extract_value_after_key(input, idx);
        let content_idx = match find_from(input, "\"content\"", idx) {
            Some(i) => i,
            None => break,
        };
        let content = extract_value_after_key(input, content_idx);
        let turn_idx = find_from(input, "\"turn\"", idx).unwrap_or(content_idx);
        let turn = extract_number_after(input, turn_idx).unwrap_or(messages.len());
        messages.push(Message::new(&role, &content, turn));
        // 前进到 content 值结束引号之后（字符安全，考虑转义）
        let rest = &input[content_idx..];
        let key_end = match rest.find('"').and_then(|p| rest[p + 1..].find('"')) {
            Some(p) => p + 2,
            None => break,
        };
        let after_key = &rest[key_end..];
        let colon = match after_key.find(':') { Some(c) => c, None => break };
        let after_colon = &after_key[colon + 1..].trim_start();
        let value_quote = match after_colon.find('"') { Some(q) => q, None => break };
        let value_start_abs = content_idx + key_end + colon + 1
            + (after_colon.len() - after_colon.trim_start().len()) + value_quote;
        // 从值的起始引号找匹配的结束引号
        let value_rest = &input[value_start_abs..];
        let end_offset = find_string_end(value_rest);
        pos = value_start_abs + end_offset + 1;
    }
    messages
}

/// 找到从起始引号开始的 JSON 字符串的结束引号偏移（字节索引，字符安全）
/// Return the byte offset of the closing quote, staying on char boundaries.
fn find_string_end(s: &str) -> usize {
    let mut escaped = false;
    let mut first = true;
    for (byte_idx, ch) in s.char_indices() {
        if first {
            first = false;
            continue;
        }
        if escaped {
            escaped = false;
            continue;
        }
        if ch == '\\' {
            escaped = true;
            continue;
        }
        if ch == '"' {
            return byte_idx;
        }
    }
    s.len().saturating_sub(1)
}

fn parse_verify_array(input: &str) -> Vec<String> {
    let mut result = Vec::new();
    let key = "\"verify\"";
    let mut pos = 0;
    while let Some(idx) = find_from(input, key, pos) {
        let arr_start = match find_from(input, "[", idx) {
            Some(i) => i,
            None => break,
        };
        let arr_end = match find_from(input, "]", arr_start) {
            Some(i) => i,
            None => break,
        };
        let arr = &input[arr_start + 1..arr_end];
        let mut p = 0;
        while let Some(s) = find_from(arr, "\"", p) {
            let rest = &arr[s..];
            // 找匹配的结束引号（跳过转义）
            let mut end = 1;
            let rb = rest.as_bytes();
            while end < rb.len() {
                if rb[end] == b'"' {
                    break;
                }
                if rb[end] == b'\\' {
                    end += 1;
                }
                end += 1;
            }
            let val = extract_string(arr, s);
            if !val.is_empty() {
                result.push(val);
            }
            p = s + end + 1;
        }
        pos = arr_end;
    }
    result
}

fn parse_number(input: &str, key: &str) -> Option<usize> {
    let k = format!("\"{}\"", key);
    let idx = find_from(input, &k, 0)?;
    extract_number_after(input, idx)
}

fn find_from(haystack: &str, needle: &str, from: usize) -> Option<usize> {
    if from > haystack.len() { return None; }
    haystack[from..].find(needle).map(|i| i + from)
}

fn extract_string(input: &str, quote_idx: usize) -> String {
    let rest = &input[quote_idx..];
    let start = match rest.find('"') {
        Some(i) => i + 1,
        None => return String::new(),
    };
    let chars: Vec<char> = rest[start..].chars().collect();
    let mut result = String::new();
    let mut i = 0;
    while i < chars.len() {
        let ch = chars[i];
        if ch == '"' { break; }
        if ch != '\\' {
            result.push(ch);
            i += 1;
            continue;
        }
        i += 1;
        if i >= chars.len() { break; }
        match chars[i] {
            'n' => result.push('\n'),
            'r' => result.push('\r'),
            't' => result.push('\t'),
            'b' => result.push('\u{0008}'),
            'f' => result.push('\u{000C}'),
            '"' => result.push('"'),
            '\\' => result.push('\\'),
            '/' => result.push('/'),
            'u' => {
                if i + 4 < chars.len() {
                    let hex: String = chars[i + 1..i + 5].iter().collect();
                    if let Ok(cp) = u32::from_str_radix(&hex, 16) {
                        if let Some(c) = char::from_u32(cp) {
                            result.push(c);
                        }
                    }
                    i += 4;
                }
            }
            other => result.push(other),
        }
        i += 1;
    }
    result
}

fn extract_number_after(input: &str, idx: usize) -> Option<usize> {
    let rest = &input[idx..];
    let colon = rest.find(':')?;
    let after = rest[colon + 1..].trim_start();
    let digits: String = after.chars().take_while(|c| c.is_ascii_digit()).collect();
    if digits.is_empty() { None } else { digits.parse().ok() }
}

fn json_escape(s: &str) -> String {
    let mut out = String::from("\"");
    for ch in s.chars() {
        match ch {
            '"' => out.push_str("\\\""),
            '\\' => out.push_str("\\\\"),
            '\n' => out.push_str("\\n"),
            '\r' => out.push_str("\\r"),
            '\t' => out.push_str("\\t"),
            other => out.push(other),
        }
    }
    out.push('"');
    out
}

fn json_array(items: &[String]) -> String {
    let parts: Vec<String> = items.iter().map(|s| json_escape(s)).collect();
    format!("[{}]", parts.join(","))
}
