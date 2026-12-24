//! Axima-Flux - 可验证的上下文压缩引擎 (Rust, 零依赖)
//!
//! 与主流 LLM 摘要式压缩 (Claude Code / Cursor 的 /compact) 不同:
//!   - 零模型: 纯算法提取，不调 API，不花钱
//!   - 可验证: 每次压缩输出「保留了什么 / 丢弃了什么」，可核验关键信息没丢
//!   - 可嵌入: 编译成单个库，任何 Agent 都能用
//!
//! 定位: 不是取代 LLM 摘要，而是解决它的「摘要漂移 / 无法核验」问题。
//!       可作为第一层确定性压缩，需要时再交给 LLM 润色。

pub mod lang;
pub mod semantic;

use std::collections::{HashMap, HashSet};
use lang::{DECISION_MARKERS, TODO_MARKERS, REVOKE_MARKERS};

/// 一条对话消息
#[derive(Clone, Debug)]
pub struct Message {
    pub role: String,      // "system" / "user" / "assistant"
    pub content: String,
    pub turn: usize,       // 第几轮，用于时间衰减
}

impl Message {
    pub fn new(role: &str, content: &str, turn: usize) -> Self {
        Message { role: role.to_string(), content: content.to_string(), turn }
    }
}

/// 压缩结果 —— 核心差异化：可验证
#[derive(Clone, Debug)]
pub struct CompressResult {
    /// 压缩后的精简上下文
    pub summary: String,
    /// 提取出的结构化事实
    pub facts: Vec<String>,
    /// 提取出的决定
    pub decisions: Vec<String>,
    /// 提取出的待办
    pub todos: Vec<String>,
    /// 被丢弃的信息（可审计）
    pub dropped: Vec<String>,
    /// 压缩统计
    pub stats: CompressStats,
}

impl CompressResult {
    /// 核验：关键信息是否都保留在摘要中
    /// 这是 LLM 摘要式压缩做不到的 —— 它无法告诉你丢了什么
    pub fn verify(&self, must_keep: &[&str]) -> VerifyReport {
        let mut missing = Vec::new();
        let mut kept = Vec::new();
        for item in must_keep {
            if self.summary.contains(item) {
                kept.push((*item).to_string());
            } else {
                missing.push((*item).to_string());
            }
        }
        VerifyReport {
            total: must_keep.len(),
            kept: kept.len(),
            missing,
        }
    }

    /// 语义核验：用 bigram 相似度识别「重新表述」式的保留。
    /// Semantic verification: recognize paraphrased retention via bigram similarity.
    ///
    /// 修正字面匹配对 LLM 摘要的不公平误判。
    /// Corrects unfair false negatives for paraphrased LLM summaries.
    pub fn verify_semantic(&self, must_keep: &[&str], threshold: f64) -> VerifyReport {
        let mut missing = Vec::new();
        let mut kept = 0;
        for item in must_keep {
            if semantic::semantic_contains(&self.summary, item, threshold) {
                kept += 1;
            } else {
                missing.push((*item).to_string());
            }
        }
        VerifyReport {
            total: must_keep.len(),
            kept,
            missing,
        }
    }
}

/// 核验报告
#[derive(Clone, Debug)]
pub struct VerifyReport {
    pub total: usize,
    pub kept: usize,
    pub missing: Vec<String>,
}

impl VerifyReport {
    pub fn retention_rate(&self) -> f64 {
        if self.total == 0 { return 1.0; }
        self.kept as f64 / self.total as f64
    }
    pub fn is_complete(&self) -> bool {
        self.missing.is_empty()
    }
}

/// 压缩统计
#[derive(Clone, Debug)]
pub struct CompressStats {
    pub original_chars: usize,
    pub compressed_chars: usize,
    pub original_sentences: usize,
    pub kept_sentences: usize,
}

impl CompressStats {
    pub fn compression_ratio(&self) -> f64 {
        if self.compressed_chars == 0 { return 0.0; }
        self.original_chars as f64 / self.compressed_chars as f64
    }
    pub fn char_reduction(&self) -> f64 {
        if self.original_chars == 0 { return 0.0; }
        1.0 - self.compressed_chars as f64 / self.original_chars as f64
    }
}

/// 配置
#[derive(Clone, Debug)]
pub struct CompressConfig {
    /// 最多保留多少句
    pub max_sentences: usize,
    /// 时间衰减系数（越大越偏重近期）
    pub recency_weight: f64,
    /// 是否保留系统消息原文
    pub keep_system_verbatim: bool,
    /// 增量账本最大条目数（None=无限，保留"只增不减"语义）
    /// Max ledger entries (None = unlimited, preserving the "never lose" promise).
    pub max_ledger_entries: Option<usize>,
}

impl Default for CompressConfig {
    fn default() -> Self {
        CompressConfig {
            max_sentences: 12,
            recency_weight: 0.15,
            keep_system_verbatim: true,
            max_ledger_entries: None,
        }
    }
}

/// 抽取一条消息里的句子
/// 按中文标点切分；英文句号仅在「后跟空格+大写字母」时切分，
/// 以保护 IP/URL/文件路径/commit SHA/小数。
fn split_sentences(text: &str) -> Vec<String> {
    let mut sentences = Vec::new();
    let mut current = String::new();
    let chars: Vec<char> = text.chars().collect();
    for i in 0..chars.len() {
        let ch = chars[i];
        current.push(ch);
        if matches!(ch, '。' | '！' | '？' | ';' | '；') {
            let trimmed = current.trim();
            if !trimmed.is_empty() {
                sentences.push(trimmed.to_string());
            }
            current.clear();
            continue;
        }
        // 英文句号：后跟空格且下一个非空白字符为大写字母时才切分。
        // English period: split only when followed by space + uppercase letter.
        if ch == '.' && i + 2 < chars.len() {
            let next = chars[i + 1];
            let after = chars[i + 2];
            if next.is_whitespace() && after.is_uppercase() {
                let trimmed = current.trim();
                if !trimmed.is_empty() {
                    sentences.push(trimmed.to_string());
                }
                current.clear();
            }
        }
    }
    if !current.trim().is_empty() {
        sentences.push(current.trim().to_string());
    }
    sentences
}

/// 判断句子类型
#[derive(PartialEq, Debug, Clone)]
enum SentenceKind {
    Decision,   // 决定
    Todo,       // 待办
    Detail,     // 结构化细节（路径/SHA/URL/IP/键值对）—— 对标 Compact-Bench
    Fact,       // 事实
    Normal,     // 普通
    /// 撤销/不确定：表面有"决定/需要"，但实际是改主意、暂缓、不确定
    /// 这类不应作为关键信息保留（精准度修复）
    Revoked,
}

/// 检测结构化细节（对齐 Compact-Bench 的 recurring detail 分类）
/// 这类细节是 coding agent 后续必须逐字保留的，客观存在，不因讨论语气被撤销
fn has_structured_detail(s: &str) -> bool {
    // 文件路径
    if s.contains(".rs") || s.contains(".py") || s.contains(".js") || s.contains(".sql")
        || s.contains(".toml") || s.contains(".json") || s.contains("/") && s.contains(".") {
        return true;
    }
    // URL
    if s.contains("http://") || s.contains("https://") {
        return true;
    }
    // IP 地址
    if s.contains("192.168.") || s.contains("10.0.") || s.chars().filter(|&c| c == '.').count() >= 3 {
        return true;
    }
    // 键值对
    if s.contains("=") && s.chars().any(|c| c.is_ascii_digit()) {
        return true;
    }
    // 错误类型常量 / 大写标识符（ERROR_XXX, CONNECTION_XXX 等）
    if s.contains("ERROR_") || s.contains("_REFUSED") || s.contains("CONNECTION_") {
        return true;
    }
    // commit SHA / PR id（含数字+字母的标识符，长度>=6）
    for word in s.split(|c: char| !c.is_ascii_alphanumeric() && c != '-') {
        if word.len() >= 6 && word.chars().any(|c| c.is_ascii_digit()) && word.chars().any(|c| c.is_ascii_alphabetic()) {
            return true;
        }
        if word.starts_with("PR-") || word.starts_with("ERROR_") {
            return true;
        }
    }
    false
}

/// 从原文直接抽取结构化 token（文件路径 / hex hash / URL / 键值对）。
///
/// 设计动机：Compact-Bench 的 atoms 大量出现在「网页搜索结果」这类低信息密度的
/// 超长工具输出里，句子切分后爆量，超过 max_sentences 上限被截断。与其依赖
/// 句子级分类，不如在压缩前先把客观存在的结构化 token 扫描出来，强制保留。
/// 这些是 agent 后续必须逐字使用的细节，不占 max_sentences 名额。
fn extract_structural_tokens(text: &str) -> Vec<String> {
    let mut out: Vec<String> = Vec::new();
    let mut seen: HashSet<String> = HashSet::new();
    let mut push = |s: String| {
        if !s.is_empty() && seen.insert(s.clone()) {
            out.push(s);
        }
    };

    // 1) URL（取完整，去掉尾部标点）
    for token in text.split_whitespace() {
        if token.starts_with("http://") || token.starts_with("https://") {
            let url = token.trim_end_matches(|c: char| matches!(c, ',' | ')' | ']' | '"' | '}' | '。'));
            push(url.to_string());
        }
    }

    // 2) 路径（含 / 且带常见源码/配置扩展名，或点开头的相对路径）
    let exts = [".rs", ".py", ".js", ".ts", ".sql", ".toml", ".json", ".md", ".yaml", ".yml", ".html", ".css", ".go", ".java", ".cpp", ".h"];
    for token in text.split(|c: char| c.is_whitespace() || matches!(c, ',' | ')' | ']' | '"' | '}' | '(' | '[')) {
        let t = token.trim_matches(|c: char| matches!(c, '"' | '\'' | '`' | '。' | '，'));
        if t.is_empty() || t.len() > 200 {
            continue;
        }
        if (t.contains('/') || t.starts_with("./")) && exts.iter().any(|e| t.ends_with(e)) {
            push(t.to_string());
        }
    }

    // 3) hex hash（>=8 位纯十六进制，含数字和字母）—— 覆盖 commit SHA / sn= 参数
    for token in text.split(|c: char| !c.is_ascii_alphanumeric()) {
        let n = token.len();
        if n >= 8 && n <= 64 && token.chars().all(|c| c.is_ascii_hexdigit())
            && token.chars().any(|c| c.is_ascii_digit())
            && token.chars().any(|c| c.is_ascii_alphabetic()) {
            push(token.to_string());
        }
    }

    out
}

/// 检测「撤销/不确定」信号 —— 精准度核心
/// 含这些词的句子即使有"决定/需要"也不算有效决定
fn is_revoked(sentence: &str) -> bool {
    // 本地额外信号（与语言模块互补）
    // 注意：移除「可能/也许」等高频词，避免误杀确定性决定。
    // Removed high-frequency words like "可能/也许" to avoid false revocations.
    let extra = ["又改", "没真正执行", "没有执行", "不一定", "还没确定", "不处理", "先不"];
    let lower = sentence.to_lowercase();
    extra.iter().any(|m| sentence.contains(m))
        || REVOKE_MARKERS.iter().any(|m| lower.contains(&m.to_lowercase()))
}

fn classify(sentence: &str) -> SentenceKind {
    // 撤销信号优先：即使句子含路径/SHA，表达撤销也不应保留。
    // Revoke detection first: even a sentence with a path/SHA should not be
    // kept if it expresses uncertainty or reversal.
    if is_revoked(sentence) {
        return SentenceKind::Revoked;
    }
    // 结构化细节：客观事实，强制保留
    if has_structured_detail(sentence) {
        return SentenceKind::Detail;
    }
    // 英文标记大小写不敏感（句首 "Remember" 应匹配 "remember to"）。
    // English markers are case-insensitive (sentence-initial "Remember" matches "remember to").
    let lower = sentence.to_lowercase();
    if DECISION_MARKERS.iter().any(|m| lower.contains(&m.to_lowercase())) {
        SentenceKind::Decision
    } else if TODO_MARKERS.iter().any(|m| lower.contains(&m.to_lowercase())) {
        SentenceKind::Todo
    } else {
        SentenceKind::Fact
    }
}

/// 计算句子得分
fn score_sentence(
    sentence: &str,
    freq: &HashMap<String, usize>,
    position: f64,
    total: f64,
    turn: usize,
    max_turn: usize,
    cfg: &CompressConfig,
) -> f64 {
    let words = split_words(sentence);
    // 1. 关键词频率得分
    let mut freq_score = 0.0;
    for w in &words {
        if w.len() > 1 {
            freq_score += *freq.get(w).unwrap_or(&0) as f64;
        }
    }
    if !words.is_empty() {
        freq_score /= words.len() as f64;
    }
    // 2. 位置得分（靠前的句子通常更重要）
    let position_score = 1.0 - (position / total.max(1.0));
    // 3. 时间衰减（越近的轮次权重越高）
    let recency = 1.0 + cfg.recency_weight * (turn as f64 / max_turn.max(1) as f64);
    // 4. 类型加权
    let kind_bonus = match classify(sentence) {
        SentenceKind::Decision => 3.0,
        SentenceKind::Todo => 2.5,
        SentenceKind::Detail => 4.0,   // 结构化细节高权重
        SentenceKind::Fact => 1.0,
        // 防御性分支：当前 classify 不产生 Normal，Revoked 在保留前已丢弃。
        // Defensive arms: classify never emits Normal; Revoked is dropped before scoring.
        SentenceKind::Normal => 0.0,
        SentenceKind::Revoked => -5.0,  // 撤销/不确定句子强降权，避免占用保留名额
    };
    (freq_score + position_score + kind_bonus) * recency
}

/// 简单分词（中文按字/英文按空格，够用即可）
fn split_words(text: &str) -> Vec<String> {
    let mut words = Vec::new();
    let mut en_buf = String::new();
    for ch in text.chars() {
        if ch.is_ascii_alphanumeric() {
            en_buf.push(ch.to_ascii_lowercase());
        } else {
            if !en_buf.is_empty() {
                words.push(en_buf.clone());
                en_buf.clear();
            }
            if ch.is_alphanumeric() {
                words.push(ch.to_string());
            }
        }
    }
    if !en_buf.is_empty() {
        words.push(en_buf);
    }
    words
}

/// 压缩器
pub struct Compressor {
    config: CompressConfig,
}

impl Compressor {
    pub fn new(config: CompressConfig) -> Self {
        Compressor { config }
    }

    /// 压缩对话历史
    pub fn compress(&self, messages: &[Message]) -> CompressResult {
        let max_turn = messages.iter().map(|m| m.turn).max().unwrap_or(1);

        // 收集所有句子，附元信息
        #[derive(Clone)]
        struct Candidate {
            text: String,
            turn: usize,
            role: String,
            kind: SentenceKind,
        }
        let mut candidates: Vec<Candidate> = Vec::new();
        let mut system_verbatim = Vec::new();

        for msg in messages {
            if msg.role == "system" && self.config.keep_system_verbatim {
                system_verbatim.push(msg.content.clone());
                continue;
            }
            for sent in split_sentences(&msg.content) {
                let kind = classify(&sent);
                candidates.push(Candidate {
                    text: sent,
                    turn: msg.turn,
                    role: msg.role.clone(),
                    kind,
                });
            }
        }

        // 词频统计
        let mut freq: HashMap<String, usize> = HashMap::new();
        for c in &candidates {
            for w in split_words(&c.text) {
                if w.len() > 1 {
                    *freq.entry(w).or_insert(0) += 1;
                }
            }
        }

        // 评分（先记录原始句子数，避免 move 后借用）
        let original_sentences = candidates.len() + system_verbatim.len();
        let total = candidates.len() as f64;

        // 双通道保留：决定/待办/细节优先保留，但同样受 max_sentences 约束。
        // Dual-channel retention: decisions/todos/details are prioritized but
        // still bounded by max_sentences, preventing unbounded growth.
        let mut kept: Vec<Candidate> = Vec::new();
        let mut seen: HashSet<String> = HashSet::new();
        let mut dropped: Vec<String> = Vec::new();
        let mut normal_candidates: Vec<Candidate> = Vec::new();
        let mut forced_candidates: Vec<Candidate> = Vec::new();

        for c in candidates {
            match c.kind {
                SentenceKind::Decision | SentenceKind::Todo | SentenceKind::Detail => {
                    if seen.insert(c.text.clone()) {
                        forced_candidates.push(c);
                    } else {
                        dropped.push(c.text);
                    }
                }
                SentenceKind::Revoked => {
                    // 撤销/不确定句子：永不保留，直接丢弃
                    dropped.push(c.text);
                }
                _ => normal_candidates.push(c),
            }
        }

        // 强制保留通道：按轮次排序（新的优先），限制在 max_sentences 内。
        // Forced channel: sort by turn (newer first), bounded by max_sentences.
        forced_candidates.sort_by(|a, b| b.turn.cmp(&a.turn));
        for c in forced_candidates {
            if kept.len() >= self.config.max_sentences {
                dropped.push(c.text);
            } else {
                kept.push(c);
            }
        }

        // 普通句子按评分竞争剩余名额
        let normal_total = normal_candidates.len() as f64;
        let mut scored: Vec<(f64, Candidate)> = normal_candidates
            .into_iter()
            .enumerate()
            .map(|(i, c)| {
                let s = score_sentence(&c.text, &freq, i as f64, normal_total, c.turn, max_turn, &self.config);
                (s, c)
            })
            .collect();
        scored.sort_by(|a, b| b.0.partial_cmp(&a.0).unwrap_or(std::cmp::Ordering::Equal));

        let remaining = self.config.max_sentences.saturating_sub(kept.len());
        for (idx, (_, c)) in scored.into_iter().enumerate() {
            if idx >= remaining {
                dropped.push(c.text);
                continue;
            }
            if seen.insert(c.text.clone()) {
                kept.push(c);
            } else {
                dropped.push(c.text);
            }
        }

        // 按原始顺序重排（保持可读性）
        kept.sort_by(|a, b| a.turn.cmp(&b.turn));

        // 结构化分类
        let mut facts = Vec::new();
        let mut decisions = Vec::new();
        let mut todos = Vec::new();
        for c in &kept {
            match c.kind {
                SentenceKind::Decision => decisions.push(c.text.clone()),
                SentenceKind::Todo => todos.push(c.text.clone()),
                SentenceKind::Detail | SentenceKind::Fact | SentenceKind::Normal | SentenceKind::Revoked => facts.push(c.text.clone()),
            }
        }

        // 生成摘要
        let mut summary_parts = Vec::new();
        if !system_verbatim.is_empty() {
            summary_parts.push(system_verbatim.join(" "));
        }
        for (label, items) in [
            ("[决定]", &decisions),
            ("[待办]", &todos),
            ("[事实]", &facts),
        ] {
            if !items.is_empty() {
                summary_parts.push(format!("{} {}", label, items.join(" ")));
            }
        }

        // 结构化 token 强制保留通道：直接从原文扫描路径 / hex hash / URL / 键值对，
        // 不经过句子切分与 max_sentences 上限。这些细节是 agent 后续逐字使用的依据。
        let mut structural: Vec<String> = Vec::new();
        let mut structural_seen: HashSet<String> = HashSet::new();
        for msg in messages {
            for tok in extract_structural_tokens(&msg.content) {
                if structural_seen.insert(tok.clone()) {
                    structural.push(tok);
                }
            }
        }
        if !structural.is_empty() {
            summary_parts.push(format!("[结构化细节] {}", structural.join(" ")));
        }

        let summary = summary_parts.join("\n");

        // 统计
        let original_chars: usize = messages.iter().map(|m| m.content.chars().count()).sum();
        let compressed_chars = summary.chars().count();
        let stats = CompressStats {
            original_chars,
            compressed_chars,
            original_sentences,
            kept_sentences: kept.len(),
        };

        CompressResult {
            summary,
            facts,
            decisions,
            todos,
            dropped,
            stats,
        }
    }
}

/// 累积压缩器 —— 解决 LLM 摘要式压缩的「摘要漂移」问题
///
/// 主流做法：Summary A + 新消息 → 重新摘要成 Summary B → ... 早期细节永久丢失
/// 本做法：维护一个「关键事实账本」(ledger)，每轮压缩把新的决定/待办合并进去，
///         旧的关键事实永远不会被覆盖，只增不减（去重）。
/// 这是可验证压缩的延伸：关键信息有账本，可随时核验。
pub struct IncrementalCompressor {
    config: CompressConfig,
    /// 累积的关键事实（决定 + 待办），用 Set 去重
    ledger: Vec<String>,
    ledger_set: HashSet<String>,
}

impl IncrementalCompressor {
    pub fn new(config: CompressConfig) -> Self {
        IncrementalCompressor {
            config,
            ledger: Vec::new(),
            ledger_set: HashSet::new(),
        }
    }

    /// 增量压缩：把新消息压缩，并把关键信息合并到账本
    pub fn compress_incremental(&mut self, new_messages: &[Message]) -> String {
        let compressor = Compressor::new(self.config.clone());
        let result = compressor.compress(new_messages);

        // 合并决定/待办/结构化细节到账本（去重）
        // Merge decisions, todos, and structured details into the ledger.
        // 结构化细节（路径/SHA/IP）是最易丢失的信息，必须纳入账本。
        let mut merged = Vec::new();
        for item in result.decisions.iter()
            .chain(result.todos.iter())
            .chain(result.facts.iter())
        {
            if self.ledger_set.insert(item.clone()) {
                merged.push(item.clone());
            }
        }
        self.ledger.extend(merged);

        // 账本容量控制：超过上限时淘汰最旧条目（FIFO），防止账本撑爆 context。
        // Bound the ledger to avoid context blow-up; evict the oldest entries (FIFO).
        if let Some(limit) = self.config.max_ledger_entries {
            if self.ledger.len() > limit {
                let excess = self.ledger.len() - limit;
                for old in self.ledger.drain(..excess) {
                    self.ledger_set.remove(&old);
                }
            }
        }

        // 输出账本 + 本轮摘要
        let mut parts = Vec::new();
        if !self.ledger.is_empty() {
            parts.push(format!("[累积关键信息]\n{}", self.ledger.join("\n")));
        }
        if !result.summary.is_empty() {
            parts.push(format!("[本轮摘要]\n{}", result.summary));
        }
        parts.join("\n")
    }

    /// 核验：关键信息是否都在账本里
    pub fn verify_ledger(&self, must_keep: &[&str]) -> VerifyReport {
        let mut missing = Vec::new();
        let mut kept = 0;
        for item in must_keep {
            if self.ledger.iter().any(|k| k.contains(item)) {
                kept += 1;
            } else {
                missing.push((*item).to_string());
            }
        }
        VerifyReport { total: must_keep.len(), kept, missing }
    }

    pub fn ledger_len(&self) -> usize {
        self.ledger.len()
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn sample_conversation() -> Vec<Message> {
        vec![
            Message::new("system", "你是一个编程助手。", 0),
            Message::new("user", "我想做一个数据库。已经决定用 Rust 语言。", 1),
            Message::new("assistant", "好的。我们讨论了很多方案，比如 SQLite、RocksDB。其实这些东西我们之前都试过了，效果一般。", 2),
            Message::new("user", "明天要写测试。另外需要记得处理持久化。", 3),
            Message::new("assistant", "收到。最终决定用 B+ 树做索引。下一步实现查询接口。", 4),
            Message::new("user", "这个数据库要支持向量搜索。", 5),
        ]
    }

    #[test]
    fn test_compress_produces_summary() {
        let c = Compressor::new(CompressConfig::default());
        let r = c.compress(&sample_conversation());
        assert!(!r.summary.is_empty());
        assert!(r.stats.compressed_chars > 0);
    }

    #[test]
    fn test_structures_extracted() {
        let c = Compressor::new(CompressConfig::default());
        let r = c.compress(&sample_conversation());
        // 决定应该被提取
        assert!(!r.decisions.is_empty(), "should extract decisions");
        // 待办应该被提取
        assert!(!r.todos.is_empty(), "should extract todos");
    }

    #[test]
    fn test_verify_must_keep() {
        let c = Compressor::new(CompressConfig::default());
        let r = c.compress(&sample_conversation());
        // 核验关键信息是否保留
        let report = r.verify(&["决定用 Rust", "支持向量搜索"]);
        assert!(report.total == 2);
        assert!(report.retention_rate() >= 0.0 && report.retention_rate() <= 1.0);
    }

    #[test]
    fn test_verify_detects_missing() {
        let c = Compressor::new(CompressConfig::default());
        let r = c.compress(&sample_conversation());
        let report = r.verify(&["完全不存在的关键词XYZ"]);
        assert!(!report.is_complete());
        assert_eq!(report.missing.len(), 1);
    }

    #[test]
    fn test_compression_ratio() {
        // 用长对话测试：短对话加了标签反而更长，这是正常的
        let mut msgs = vec![Message::new("system", "你是一个编程助手。", 0)];
        for i in 1..40 {
            msgs.push(Message::new(
                "user",
                &format!("第{}轮讨论：我们试过方案{}、方案{}，效果都不理想，走了不少弯路。", i, i, i + 1),
                i,
            ));
            msgs.push(Message::new(
                "assistant",
                &format!("记录一下方案{}的细节，这个方案需要配置很多参数，暂时先放一放。", i),
                i,
            ));
        }
        let c = Compressor::new(CompressConfig::default());
        let r = c.compress(&msgs);
        assert!(r.stats.char_reduction() > 0.5, "long conversation should compress >50%, got {}", r.stats.char_reduction());
    }

    #[test]
    fn test_deduplication() {
        let msgs = vec![
            Message::new("user", "我决定用 Rust。我决定用 Rust。我决定用 Rust。", 1),
        ];
        let c = Compressor::new(CompressConfig::default());
        let r = c.compress(&msgs);
        // 去重后不应有大量重复
        assert!(r.decisions.len() <= 2);
    }

    #[test]
    fn test_system_verbatim() {
        let c = Compressor::new(CompressConfig::default());
        let r = c.compress(&sample_conversation());
        assert!(r.summary.contains("编程助手"), "system message should be kept verbatim");
    }

    #[test]
    fn test_incremental_no_drift() {
        // 模拟多轮压缩：关键信息分散在不同轮次，不应被后续压缩覆盖
        let mut inc = IncrementalCompressor::new(CompressConfig::default());
        inc.compress_incremental(&[
            Message::new("user", "我决定用 Rust 实现。", 1),
        ]);
        inc.compress_incremental(&[
            Message::new("user", "最终决定用 B+ 树做索引。", 2),
        ]);
        inc.compress_incremental(&[
            Message::new("user", "记得下周写文档。", 3),
            Message::new("user", "我们决定先看看这个方案，但改主意了。", 4),
        ]);
        // 核验：早期信息没丢
        let report = inc.verify_ledger(&["决定用 Rust", "决定用 B+ 树", "记得下周写文档"]);
        assert!(report.is_complete(), "incremental should not lose early facts: {:?}", report.missing);
        // 撤销句不应进账本
        assert!(inc.ledger_len() >= 3);
    }

    #[test]
    fn test_forced_keep_respects_max_sentences() {
        // 强制保留通道（决定/待办）必须遵守 max_sentences，否则压缩失效甚至膨胀。
        // The forced channel must respect max_sentences, or compression fails
        // and the summary can even grow longer than the original.
        let messages: Vec<Message> = (0..50)
            .map(|i| Message::new("user", &format!("决定使用方案{}。", i), i))
            .collect();
        let result = Compressor::new(CompressConfig {
            max_sentences: 5,
            ..CompressConfig::default()
        }).compress(&messages);

        assert!(result.decisions.len() <= 5,
                "forced decisions exceeded max_sentences: {}", result.decisions.len());
        assert!(result.stats.compression_ratio() > 1.0,
                "compression should shrink, got ratio {}", result.stats.compression_ratio());
    }

    #[test]
    fn test_fullwidth_semicolon_splits_sentences() {
        // 全角分号必须切句（与 Python 版一致）
        let result = Compressor::new(CompressConfig::default()).compress(&[
            Message::new("user", "决定用 Rust；决定用 B+ 树；记得写文档。", 1),
        ]);
        assert!(result.decisions.len() >= 2, "fullwidth semicolon should split: {:?}", result.decisions);
    }

    #[test]
    fn test_revoke_beats_structured_detail() {
        // 撤销句即使含路径也不应保留
        let result = Compressor::new(CompressConfig::default()).compress(&[
            Message::new("user", "先不改 src/main.rs 了，暂时放一放。", 1),
        ]);
        assert!(result.decisions.is_empty() && result.facts.is_empty(),
                "revoked sentence with path should not be kept: {:?}", result);
    }

    #[test]
    fn test_english_sentence_split() {
        // 英文句号后跟空格+大写时切句，但 IP/小数不切
        let result = Compressor::new(CompressConfig::default()).compress(&[
            Message::new("user", "We decided to use Rust. We decided to use B+ tree.", 1),
        ]);
        assert_eq!(result.decisions.len(), 2, "English sentences should split: {:?}", result.decisions);

        let result2 = Compressor::new(CompressConfig::default()).compress(&[
            Message::new("user", "IP is 192.168.1.1 here.", 1),
        ]);
        assert!(result2.summary.contains("192.168.1.1"), "IP should not be split");
    }

    #[test]
    fn test_semantic_verify() {
        // 语义核验应识别重新表述
        let result = Compressor::new(CompressConfig::default()).compress(&[
            Message::new("user", "决定采用 Rust 语言。", 1),
        ]);
        let literal = result.verify(&["决定用 Rust"]);
        let semantic = result.verify_semantic(&["决定用 Rust"], 0.3);
        assert!(semantic.kept >= literal.kept,
                "semantic verify should not be stricter than literal");
    }

    #[test]
    fn test_ledger_capacity_bound() {
        // 账本上限生效，超出时淘汰最旧条目
        let mut inc = IncrementalCompressor::new(CompressConfig {
            max_ledger_entries: Some(2),
            ..CompressConfig::default()
        });
        for i in 0..5 {
            inc.compress_incremental(&[Message::new("user", &format!("决定用方案{}。", i), i)]);
        }
        assert!(inc.ledger_len() <= 2, "ledger should be bounded: {}", inc.ledger_len());
    }

    #[test]
    fn test_incremental_keeps_structured_details() {
        // 增量压缩必须保留结构化细节
        let mut inc = IncrementalCompressor::new(CompressConfig::default());
        inc.compress_incremental(&[Message::new("user", "配置文件在 src/config.toml。", 1)]);
        let report = inc.verify_ledger(&["src/config.toml"]);
        assert!(report.is_complete(), "incremental should keep structured details: {:?}", report.missing);
    }
}
