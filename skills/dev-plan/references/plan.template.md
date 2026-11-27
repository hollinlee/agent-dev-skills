---
task_id: "<task-id>"
title: "<short human-readable title>"
status: "draft"
allowed_files:
  - "src/example/feature.ts"
must_reuse:
  - "src/styles/tokens.css#--color-primary"
  - "src/config/appConfig.ts#featureFlags"
cleanup_targets:
  - "file:src/example/legacyFeature.ts"
  - "symbol:src/example/helpers.ts::deprecatedFormatHelper"
fast_checks:
  - "npm run typecheck"
---

# 变更方案：<Title>

## 1. 目标与外部行为变化
- **当前行为**：...
- **目标行为**：...
- **用户可感知变化**：...

## 2. 单一真相源复用（防硬编码与防重复造轮子）
- **样式 Token / `DESIGN.md` 对齐**：...
- **全局配置中心**：...
- **复用的公共组件 / 工具函数**：...

## 3. 废弃逻辑与死代码清理清单
- 说明本次改动替代了哪些旧代码、废弃样式或无用导出（须与上方 YAML 中的 `cleanup_targets` 一一对应）。

## 4. 关键设计权衡与明确边界（Out of Scope）
- **核心权衡**：...
- **本次不做（Out of Scope）**：...
