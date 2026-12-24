---
contract_version: 2
task_id: "<task-id>"
title: "<short human-readable title>"
status: draft
allowed_files: []
must_reuse: []
cleanup_targets: []
acceptance: []
fast_checks: []
---

# <Title>

## 目标与边界
从调用方或用户视角写出完成后的行为、必须保持的不变量和明确排除项。

## 证据与取舍
引用可复现的现状、失败样例或基线。说明哪个实验能区分候选方案，哪些结果会推翻当前选择。

## 实施与验证
按能单独验证的变化拆分。将每条 acceptance 对应到输入、检查方法和预期结果，写明哪些旧路径可安全移除。修复重复缺陷时注明最早能拦截它的位置、旧错反例与正常对照。
