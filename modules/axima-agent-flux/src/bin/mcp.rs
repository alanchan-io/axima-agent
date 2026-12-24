//! Axima-Flux MCP Server (stdio, JSON-RPC 2.0)
//!
//! 暴露一个工具 `compress_context`：
//!   { messages: [{role, content, turn}], verify?: [...] }
//! 返回压缩结果 + 验证报告。
//!
//! 任何支持 MCP 的 Agent（Claude Code / Cursor / ChatGPT 等）都可接入。

use axima_flux::{CompressConfig, Compressor, Message};
use std::io::{self, BufRead, Write};

fn main() {
    let stdin = io::stdin();
    let mut stdout = io::stdout();

    for line in stdin.lock().lines() {
        let line = match line {
            Ok(l) => l,
            Err(_) => continue,
        };
        if line.trim().is_empty() {
            continue;
        }

        let response = handle_line(&line);
        // 通知类消息无响应，不输出空行（否则会打乱客户端的响应读取）
        // Notifications have no response; do not emit an empty line,
        // which would desynchronize the client's response reader.
        if response.trim().is_empty() {
            continue;
        }
        let json = format!("{}\n", response);
        let _ = stdout.write_all(json.as_bytes());
        let _ = stdout.flush();
    }
}

fn handle_line(line: &str) -> String {
    // 提取 method
    let method = match extract_field(line, "method") {
        Some(m) => m,
        None => return rpc_error("null", -32600, "invalid request"),
    };
    let id = extract_id(line).unwrap_or_else(null_id);

    match method.as_str() {
        "initialize" => rpc_result(&id,
            "{\"protocolVersion\":\"2024-11-05\",\"capabilities\":{\"tools\":{}},\"serverInfo\":{\"name\":\"axima-flux\",\"version\":\"0.1.0\"}}"),
        "tools/list" => rpc_result(&id, TOOLS_LIST),
        "tools/call" => handle_tool_call(line, &id),
        // 通知无响应；ping 是请求，必须返回 {} 结果。
        // Notifications have no response; ping is a request and must return {}.
        "notifications/initialized" => String::new(),
        "ping" => rpc_result(&id, "{}"),
        _ => rpc_error(&id, -32601, "method not found"),
    }
}

fn handle_tool_call(line: &str, id: &str) -> String {
    let name = extract_field(line, "name").unwrap_or_default();
    if name != "compress_context" {
        return rpc_error(id, -32602, "unknown tool");
    }

    // 从 arguments 中提取 messages（复用 CLI 的解析逻辑，简化版）
    let args = extract_object(line, "arguments").unwrap_or_default();
    let messages = parse_messages(&args);
    if messages.is_empty() {
        return rpc_result(id, "{\"content\":[{\"type\":\"text\",\"text\":\"no messages provided\"}]}");
    }

    let cfg = CompressConfig::default();
    let result = Compressor::new(cfg).compress(&messages);

    // summary 已含分类结构，不再重复列出；只补充统计和审计信息
    let mut text = format!(
        "压缩完成: {} -> {} 字符 ({:.1}x)\n\n{}\n\n提取: {} 决定 / {} 待办 / {} 事实",
        result.stats.original_chars,
        result.stats.compressed_chars,
        result.stats.compression_ratio(),
        result.summary,
        result.decisions.len(),
        result.todos.len(),
        result.facts.len(),
    );
    if !result.dropped.is_empty() {
        text.push_str(&format!("\n\n丢弃 {} 条（可审计）", result.dropped.len()));
    }

    let escaped = json_escape(&text);
    rpc_result(id, &format!("{{\"content\":[{{\"type\":\"text\",\"text\":{}}}]}}", escaped))
}

const TOOLS_LIST: &str = r#"{"tools":[{"name":"compress_context","description":"Compress a long conversation into a verifiable summary. Extracts decisions, todos and structured details verbatim. Zero model, zero cost, auditable.","inputSchema":{"type":"object","properties":{"messages":{"type":"array","description":"Array of {role, content, turn} messages","items":{"type":"object","properties":{"role":{"type":"string"},"content":{"type":"string"},"turn":{"type":"integer"}}}}},"required":["messages"]}}]}"#;

// ---------- 极简 JSON 工具函数 ----------

fn extract_field(json: &str, key: &str) -> Option<String> {
    let k = format!("\"{}\"", key);
    let idx = json.find(&k)?;
    let rest = &json[idx..];
    let colon = rest.find(':')?;
    let after = rest[colon + 1..].trim_start();
    if after.starts_with('"') {
        let mut out = String::new();
        let mut esc = false;
        for ch in after[1..].chars() {
            if esc { out.push(ch); esc = false; continue; }
            if ch == '\\' { esc = true; continue; }
            if ch == '"' { break; }
            out.push(ch);
        }
        Some(out)
    } else {
        None
    }
}

fn extract_id(json: &str) -> Option<String> {
    let idx = json.find("\"id\"")?;
    let rest = &json[idx..];
    let colon = rest.find(':')?;
    let after = rest[colon + 1..].trim_start();
    if after.starts_with('"') {
        // 字符串 id 必须带回引号，否则拼出的 JSON 非法。
        // String ids must keep their quotes, otherwise the assembled JSON is invalid.
        let end = after[1..].find('"')?;
        Some(format!("\"{}\"", &after[1..1 + end]))
    } else {
        let num: String = after.chars().take_while(|c| c.is_ascii_digit()).collect();
        if num.is_empty() { None } else { Some(num) }
    }
}

fn null_id() -> String { "null".to_string() }

fn extract_object(json: &str, key: &str) -> Option<String> {
    let k = format!("\"{}\"", key);
    let idx = json.find(&k)?;
    let rest = &json[idx..];
    let brace = rest.find('{')?;
    let mut depth = 0;
    let mut end = brace;
    for (i, ch) in rest[brace..].char_indices() {
        match ch {
            '{' => depth += 1,
            '}' => {
                depth -= 1;
                if depth == 0 {
                    end = brace + i + 1;
                    break;
                }
            }
            _ => {}
        }
    }
    Some(rest[brace..end].to_string())
}

fn parse_messages(json: &str) -> Vec<Message> {
    let mut messages = Vec::new();
    let mut pos = 0;
    while let Some(idx) = find_from(json, "\"role\"", pos) {
        let role = extract_value(json, idx);
        let content_idx = match find_from(json, "\"content\"", idx) {
            Some(i) => i, None => break,
        };
        let content = extract_value(json, content_idx);
        let turn_idx = find_from(json, "\"turn\"", idx).unwrap_or(content_idx);
        let turn = extract_number(json, turn_idx).unwrap_or(messages.len());
        messages.push(Message::new(&role, &content, turn));
        pos = content_idx + "\"content\"".len() + content.len() + 4;
    }
    messages
}

fn find_from(h: &str, n: &str, from: usize) -> Option<usize> {
    if from > h.len() { return None; }
    h[from..].find(n).map(|i| i + from)
}

fn extract_value(json: &str, key_idx: usize) -> String {
    let rest = &json[key_idx..];
    let first = match rest.find('"') { Some(x) => x, None => return String::new() };
    let second = match rest[first + 1..].find('"') { Some(x) => x + first + 1, None => return String::new() };
    let after_key = &rest[second + 1..];
    let colon = match after_key.find(':') { Some(x) => x, None => return String::new() };
    let after_colon = &after_key[colon + 1..].trim_start();
    let value_quote = match after_colon.find('"') { Some(x) => x, None => return String::new() };
    let value_start = key_idx + second + 1 + colon + 1 + (after_colon.len() - after_colon.trim_start().len()) + value_quote;
    extract_string(json, value_start)
}

fn extract_string(json: &str, quote_idx: usize) -> String {
    let rest = &json[quote_idx..];
    let start = match rest.find('"') { Some(i) => i + 1, None => return String::new() };
    let chars: Vec<char> = rest[start..].chars().collect();
    let mut out = String::new();
    let mut i = 0;
    while i < chars.len() {
        let ch = chars[i];
        if ch == '"' { break; }
        if ch != '\\' {
            out.push(ch);
            i += 1;
            continue;
        }
        // 转义序列 / escape sequence
        i += 1;
        if i >= chars.len() { break; }
        match chars[i] {
            'n' => out.push('\n'),
            'r' => out.push('\r'),
            't' => out.push('\t'),
            'b' => out.push('\u{0008}'),
            'f' => out.push('\u{000C}'),
            '"' => out.push('"'),
            '\\' => out.push('\\'),
            '/' => out.push('/'),
            'u' => {
                // \uXXXX，含代理对 / \uXXXX, including surrogate pairs
                if i + 4 < chars.len() {
                    let hex: String = chars[i + 1..i + 5].iter().collect();
                    if let Ok(cp) = u32::from_str_radix(&hex, 16) {
                        if (0xD800..=0xDBFF).contains(&cp) && i + 10 < chars.len() {
                            // 高代理：读取低代理 / high surrogate: read low surrogate
                            let next: String = chars[i + 7..i + 11].iter().collect();
                            if chars[i + 6] == '\\' && chars[i + 5] == 'u' {
                                if let Ok(lo) = u32::from_str_radix(&next, 16) {
                                    let combined = 0x10000 + ((cp - 0xD800) << 10) + (lo - 0xDC00);
                                    if let Some(c) = char::from_u32(combined) {
                                        out.push(c);
                                    }
                                    i += 10;
                                }
                            }
                        } else if let Some(c) = char::from_u32(cp) {
                            out.push(c);
                        }
                        i += 4;
                    }
                }
            }
            other => out.push(other),
        }
        i += 1;
    }
    out
}

fn extract_number(json: &str, idx: usize) -> Option<usize> {
    let rest = &json[idx..];
    let colon = rest.find(':')?;
    let after = rest[colon + 1..].trim_start();
    let digits: String = after.chars().take_while(|c| c.is_ascii_digit()).collect();
    if digits.is_empty() { None } else { digits.parse().ok() }
}

fn rpc_result(id: &str, result: &str) -> String {
    format!("{{\"jsonrpc\":\"2.0\",\"id\":{},\"result\":{}}}", id, result)
}

fn rpc_error(id: &str, code: i32, msg: &str) -> String {
    format!("{{\"jsonrpc\":\"2.0\",\"id\":{},\"error\":{{\"code\":{},\"message\":\"{}\"}}}}", id, code, msg)
}

fn json_escape(s: &str) -> String {
    let mut out = String::from("\"");
    for ch in s.chars() {
        match ch {
            '"' => out.push_str("\\\""),
            '\\' => out.push_str("\\\\"),
            '\n' => out.push_str("\\n"),
            other => out.push(other),
        }
    }
    out.push('"');
    out
}
