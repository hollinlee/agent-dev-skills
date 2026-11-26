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

# Plan: <Title>

## 1. Goal & External Behavior Changes
- **Current behavior**: ...
- **Target behavior**: ...
- **User-visible impact**: ...

## 2. Single-Source-of-Truth Reuse (Anti-Hardcoding & Anti-Duplication)
- **Style / Theme Tokens**: ...
- **Central Configuration**: ...
- **Shared Utilities / Components**: ...

## 3. Deprecation & Dead-Code Cleanup
- Explain what old code, legacy styles, or unused exports are superseded and listed in `cleanup_targets` above.

## 4. Key Trade-offs & Explicit Out of Scope
- **Design trade-off**: ...
- **Out of scope**: ...
