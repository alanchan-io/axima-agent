//! 语义核验（零模型）—— 解决字面匹配对 LLM 摘要不公平的问题
//!
//! 之前用 summary.contains(item) 核验，LLM 把「决定用 Rust」改写成「采用 Rust」
//! 就会误判为丢失。本模块用字符级 n-gram 相似度 + 关键词重叠做近似语义核验。

use std::collections::HashSet;

/// 字符级 bigram 集合（中文/英文都适用）
fn bigrams(text: &str) -> HashSet<String> {
    let chars: Vec<char> = text.chars().filter(|c| !c.is_whitespace()).collect();
    let mut set = HashSet::new();
    for i in 0..chars.len().saturating_sub(1) {
        set.insert(format!("{}{}", chars[i], chars[i + 1]));
    }
    if chars.len() == 1 {
        set.insert(chars[0].to_string());
    }
    set
}

/// Jaccard 相似度
pub fn jaccard(a: &str, b: &str) -> f64 {
    let sa = bigrams(a);
    let sb = bigrams(b);
    if sa.is_empty() || sb.is_empty() {
        return 0.0;
    }
    let intersection = sa.intersection(&sb).count();
    let union = sa.union(&sb).count();
    intersection as f64 / union as f64
}

/// 语义包含检测：summary 中是否存在与 item 语义相近的片段
/// 用滑动窗口切分 summary，计算每个窗口与 item 的相似度
pub fn semantic_contains(summary: &str, item: &str, threshold: f64) -> bool {
    if summary.contains(item) {
        return true; // 字面匹配优先
    }
    let item_chars: Vec<char> = item.chars().collect();
    let window = item_chars.len().max(4);
    let summary_chars: Vec<char> = summary.chars().collect();
    for start in 0..summary_chars.len().saturating_sub(window / 2) {
        let end = (start + window).min(summary_chars.len());
        let fragment: String = summary_chars[start..end].iter().collect();
        if jaccard(&fragment, item) >= threshold {
            return true;
        }
    }
    false
}

/// 语义核验报告
#[derive(Clone, Debug)]
pub struct SemanticReport {
    pub total: usize,
    pub literal_kept: usize,
    pub semantic_kept: usize,
    pub missing: Vec<String>,
}

impl SemanticReport {
    pub fn literal_rate(&self) -> f64 {
        if self.total == 0 { return 1.0; }
        self.literal_kept as f64 / self.total as f64
    }
    pub fn semantic_rate(&self) -> f64 {
        if self.total == 0 { return 1.0; }
        self.semantic_kept as f64 / self.total as f64
    }
}

/// 对多条关键信息做语义核验
pub fn semantic_verify(summary: &str, items: &[&str], threshold: f64) -> SemanticReport {
    let mut literal = 0;
    let mut semantic = 0;
    let mut missing = Vec::new();
    for item in items {
        if summary.contains(item) {
            literal += 1;
            semantic += 1;
        } else if semantic_contains(summary, item, threshold) {
            semantic += 1;
        } else {
            missing.push((*item).to_string());
        }
    }
    SemanticReport {
        total: items.len(),
        literal_kept: literal,
        semantic_kept: semantic,
        missing,
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_jaccard_identical() {
        assert_eq!(jaccard("决定用Rust", "决定用Rust"), 1.0);
    }

    #[test]
    fn test_jaccard_different() {
        let sim = jaccard("决定用Rust", "完全无关的内容");
        assert!(sim < 0.3, "similarity should be low: {}", sim);
    }

    #[test]
    fn test_semantic_rewrite() {
        // LLM 把「决定用 Rust」改写成「采用 Rust 语言」—— 字面不匹配但语义相近
        let summary = "技术选型：采用 Rust 语言来实现系统。";
        let report = semantic_verify(summary, &["决定用 Rust"], 0.3);
        assert!(report.semantic_kept >= 1, "should detect semantic equivalence");
    }

    #[test]
    fn test_semantic_missing() {
        let summary = "技术选型：采用 Rust 语言来实现系统。";
        let report = semantic_verify(summary, &["必须用增量编译"], 0.3);
        assert_eq!(report.semantic_kept, 0);
    }
}
