# S09 本地验收

Windows、Python 3.13.12。已核对本地 main 的阶段记录。测试使用构造的 ZIP / plist、模拟 HTTP 响应、临时目录和本地裸 Git 仓库。正式配置中有 0 个 App。

| 编号 | 测试方法 | 已核对内容 |
| --- | --- | --- |
| T01–T03 | test_multiple_releases_retry_and_replace | 首轮选最新正式版，后续连发全收，未变附件跳过下载 |
| T04 | test_asset_filter | 同一 Release 按应用规则选择附件，零匹配及多匹配有报告 |
| T05–T06 | test_two_tags_and_preview、test_missed_hosted_releases_and_retry | 两个应用标签指向同一提交，模拟补查后两个应用都在订阅中，一个应用升级并保留旧版本 |
| T07–T08 | test_order_backfill_and_duplicate、test_two_tags_and_preview | 补录及相同 IPA 重跑 |
| T09–T11 | test_order_backfill_and_duplicate、test_conflict_identity_and_review | 同版本多 Build、相同 Build 不同摘要、锁定 Bundle ID |
| T12 | test_multiple_releases_retry_and_replace、test_one_upstream_rate_limited | 超时重试及单一上游限流时保留其他应用的更新 |
| T13 | test_icon_fallback、test_formats_hash_and_icons | 手动图标、损坏图标、两个 plist 格式及主包识别 |
| T14 | test_contention_retry_and_no_change、test_missed_hosted_releases_and_retry | 真实本地 Git 非快进冲突触发重算，预览和重跑不增加提交，补收遗漏的发行 |
| T15 | test_rollback、test_validation_preserves_outputs | 注入中断恢复上一批文件，构建校验错误保留上次订阅 |
| T16 | test_category_limit_and_empty、test_empty_and_disabled | 总源、分类开关、50 / 51 项、空分类和防意外清空 |
| T17–T19 | test_devices_and_determinism、test_preview_history_and_rebuild | 两端及 Classic 的模拟安装入口、逐字节复建和重复生成历史 |
| T20 | test_gone_and_transient、test_backfill_below_unavailable_record | HTTP 410 后保留归档并标失效，超时保留原数据，补录低版本仍保持有效默认项 |

## 实际命令和结果

- `python -m unittest discover -s tests -v` 通过 31 项。S09 回归发现归档头部存在失效版本时，补录的旧版可能排到有效新版前面。已修复插入顺序，并新增回归测试。
- `python -m tools.config`、`python -m tools.verify_source apps.json` 均通过，正式源应用数为 0。`python -m tools.sync --offline --dry-run` 返回 No changes。
- 将 config、templates、assets 和两套模拟应用复制到临时项目，执行 `python -m tools.sync --root <临时目录> --offline`、`python -m tools.verify_source <临时目录>/apps.json`，核验 2 个应用。随后执行 `python -m tools.simulate_client <临时目录>/apps.json --client all --os 15.0`。两个应用均得到 SideStore / Classic 选择 1.0、LiveContainer 选择首项 1.1 的结果。
- 四份工作流使用 PyYAML BaseLoader 解析。检查 validate 为 contents: read，三个写入任务为 contents: write，定时、手动和 Release 触发器分别配置。推送及机器人触发行为仍需远端事件验证。
- `git ls-files` 清单中虚构数据位于 tests/fixtures，正式订阅为空，未跟踪 IPA 或临时缓存。对非测试项目文件检查了常见 GitHub 令牌及私钥标记。当前仓库没有配置远端。

## 上线审阅

审阅 config/source.json 的仓库、分支、标识和地址；核对正式 apps 目录的元数据、权限和分发授权；检查 apps.json、README.md、CHANGELOG.md、docs/usage.md 及 .github/workflows 中的写权限与触发条件。分类源当前关闭。

S10 尚需维护者确认仓库归属及可见性、首批 App 或空源首发、可分发的附件，以及推送、发布和自动写回的授权范围。待确认后核对远端分支与保护规则，先只读验证、手动预览，再依据授权做真实收录。R01（在线 Actions）、R02（真实附件与摘要）、R03（设备安装、升级和旧版下载）均待验；需记录 SideStore、LiveContainer 和 iOS 版本。
