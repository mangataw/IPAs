# 使用与维护

从首页复制订阅地址，在 SideStore 或 LiveContainer 的来源页面添加并刷新。网页详情按版本列出下载、最低系统、Build 和摘要。客户端安装与刷新以设备实测为准。

客户端也可打开 `sidestore://source?url=<编码后的源地址>` 或 `livecontainer://source?url=<编码后的源地址>`。将首页 HTTPS 地址作为 URL 参数进行百分号编码。

## 收录与构建

1. 将对应模板复制到 `apps/<id>/app.json`。填写基本资料、实际权限和来源匹配规则，详见[字段说明](source-format.md)。手动图标放在同目录 icon.png。
2. 使用 Python 3.13，从项目根目录运行下表命令。附加 `--dry-run` 可预览整套文件差异。维护者应串行运行写入命令。
3. 检查归档、订阅和网页差异；确认后将它们一起提交。GitHub 发行附件使用稳定的版本下载链接。

| 操作 | 命令 |
| --- | --- |
| 配置检查 | `python -m tools.config` |
| 离线重建 | `python -m tools.sync --offline` |
| 全量检查、补收 | `python -m tools.sync` |
| 单个上游和历史标签 | `python -m tools.sync --app ID --upstream-tag TAG` |
| 强制复查 | `python -m tools.sync --app ID --force` |
| 自维护发行 | `python -m tools.sync --tag TAG` |
| 固定直链 | `python -m tools.sync --direct ID` |

中断后使用同一写入命令重跑，程序先从 cache/pending.json 恢复上一套文件，再重新构建。恢复前请保留该文件。上游扫描错误按应用或标签报告，成功项目仍可进入本次产物。网络超时后重跑即可补查。确认旧链接永久失效后，归档状态可标为 unavailable，网页仍保留记录。移除最后一个有效应用会触发防清空检查，须由维护者核对既有订阅。

## GitHub Actions

validate 工作流以只读权限运行。上线确认后，维护者可将仓库变量 IPAS_AUTOWRITE 设为 true 以启用三个写入工作流。请核对默认分支与 config/source.json 的 branch 一致。写入工作流使用同一个并发组，在写回前重新读取目标分支；推送遇到并发提交时重新收录和校验。定时任务在 UTC 00:20 和 12:20 运行，补查匹配的自维护发行。每次写入任务自行完成构建，机器人提交无需触发后续构建。
