//! 多语言关键词支持：普通话 / 粤语 / 英文
//!
//! 粤语是中国南方 + 海外华人社群的主要语言，主流 NLP 几乎忽略它。
//! 本模块让压缩引擎能识别粤语的决定/待办/撤销信号。

/// 决定类关键词（三语）
pub const DECISION_MARKERS: &[&str] = &[
    // 普通话
    "决定", "确定用", "选择", "最终", "采用", "结论",
    // 粤语
    "决定咗", "揀咗", "决定用", "最终决定", "落实", "敲定",
    // 英文
    "decided", "agreed", "we will use", "chosen", "resolved",
];

/// 待办类关键词（三语）
pub const TODO_MARKERS: &[&str] = &[
    // 普通话
    "要做", "需要", "待办", "下一步", "记得", "稍后", "明天",
    // 粤语
    "要做", "需要", "記得", "跟住要", "跟住做", "聽日", "迟啲", "晚啲",
    // 英文
    "TODO", "will ", "need to", "remember to", "next step", "tomorrow",
];

/// 撤销/不确定关键词（三语）
pub const REVOKE_MARKERS: &[&str] = &[
    // 普通话
    "改主意", "不确定", "先看看", "再考虑", "再想想", "暂时", "放一放", "暂缓", "再说", "待定", "尚未",
    // 粤语
    "改主意", "未肯定", "唔确定", "睇下先", "考虑下", "谂下先", "暂时", "摆低先", "迟啲先", "未定",
    // 英文
    "maybe", "perhaps", "not sure", "tbd", "on hold", "reconsider",
    // 模糊表述（无实质行动）/ vague statements without concrete action
    "之前也说过", "类似的话", "说过类似", "说过很多次", "回头再说",
];

/// 检测文本主要使用哪种语言（用于统计/报告）
pub fn detect_language(text: &str) -> &'static str {
    let cantonese_chars = ["嘅", "唔", "咗", "啲", "喺", "睇", "谂", "喎", "啩", "嘢", "係", "唔係", "跟住", "聽日"];
    let mut canto_count = 0;
    let mut en_count = 0;
    let mut zh_count = 0;
    for ch in text.chars() {
        if cantonese_chars.contains(&ch.to_string().as_str()) {
            canto_count += 1;
        } else if ch.is_ascii_alphabetic() {
            en_count += 1;
        } else if ch.is_alphanumeric() {
            zh_count += 1;
        }
    }
    if canto_count >= 2 {
        "粤语"
    } else if en_count > zh_count * 2 {
        "英文"
    } else {
        "普通话"
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_cantonese_detection() {
        assert_eq!(detect_language("我决定咗用呢个方案，唔使再谂"), "粤语");
    }

    #[test]
    fn test_english_detection() {
        assert_eq!(detect_language("we decided to use rust and need to write tests"), "英文");
    }

    #[test]
    fn test_mandarin_detection() {
        assert_eq!(detect_language("我们决定用这个方案，明天写测试"), "普通话");
    }

    #[test]
    fn test_cantonese_markers() {
        assert!(DECISION_MARKERS.iter().any(|m| "我决定咗用 Rust".contains(m)));
        assert!(REVOKE_MARKERS.iter().any(|m| "呢个睇下先".contains(m)));
    }
}
