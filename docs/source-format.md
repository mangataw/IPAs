# 配置和客户端订阅约定

## 本地输入

从 `templates/app-{github,release,direct}.json` 复制到 `apps/<id>/app.json`，替换示例值。运行 `python -m tools.config` 可离线检查配置、三个模板及正式应用。测试数据由测试显式从 `tests/fixtures/apps` 读取。

| 配置 | 必填项、默认值及用法 |
| --- | --- |
| 全局 | 源名、源标识、仓库、分支、公开资源根地址、仓库相对默认图标及分类源开关均需填写。暂用 main 和 IPAs，分类订阅默认关闭。 |
| 分类 | 每项填写稳定 id、名称和独立源标识。启用分类订阅时按 id 生成文件。 |
| 应用 | id 与目录同名，填写 name、developer、description、category。三个布尔值显式填写，模板默认启用展示及同步、开源属性为 false，请按实际情况修改。 |
| 身份和图标 | 首次核验后写入 bundleIdentifier。优先使用目录内手动 icon.png，其次使用自动提取图标、可选 iconURL、全局 defaultIcon。 |
| github | 必填 repository、assetPattern。附件名和可选 tagPattern 采用 Python 正则整串匹配。省略标签规则时接受任意标签，includePrereleases 默认 false。 |
| release | 必填 tagPrefix，例如 player-v。它是字面前缀，版本和可选 Build 紧随其后。 |
| direct | 必填 url，使用匿名可访问的固定版本 HTTPS 地址。 |

## S04 输出字段

直链导入前在当前分支配置中填写固定地址，然后运行 `python -m tools.import_release --direct APP_ID --dry-run`。移除预览参数即可归档。自维护发行使用 `--tag TAG` 代替 `--direct APP_ID`。构建前请在 app.json 补全真实 appPermissions。

每个 Bundle ID 一个应用。源提供 name、identifier、sourceURL、apps。应用提供 name、bundleIdentifier、developerName、localizedDescription 和公开 HTTPS iconURL。两处版本列表及旧字段共用一次选版结果。版本字符串取自 CFBundleShortVersionString，构建号取自 CFBundleVersion，保留原始字符串。size 为 IPA 实际字节数，date 使用带时区的 ISO 8601 发布日期。内部记录的日期回退来源、SHA-256、附件身份和收录时间只写入归档。

| 客户端及核对版本 | 读取入口及项目映射 |
| --- | --- |
| SideStore，develop 提交 452e5f9 | 优先读 releaseChannels 中的 stable 轨道。每个轨道为含 track 和 releases 数组的对象。没有可用轨道时读取 versions，再回退到应用兼容字段。取首个设备支持的版本。版本对象可读字符串 buildVersion。普通 IPA 省略 marketplaceID。 |
| LiveContainer，提交 5c4900e | 从 versions 中成功构造的首项取 downloadURL，无版本项时使用应用级旧字段。该版从 buildNumber 解码构建号，不按 minOSVersion 改选。beta 是应用级布尔值。源页超过 50 项时需搜索。 |
| AltStore Classic，官方 Make a Source 文档 | 按默认版在前的顺序提供 versions，逐项写 version、date、downloadURL、size、可选 localizedDescription 和 minOSVersion。按设备支持范围选版。应用级 appPermissions 包含 entitlements 字符串数组与 privacy 键值表，由实际权限填写，包含相关扩展权限。 |

S04 应让 stable.releases 与 versions 的首个正式版指向同一份 IPA。已知的构建号按上述两个拼写分别适配，扁平数组内可同时提供两个字段。应用级 version、versionDate、versionDescription、downloadURL、size 镜像默认项。归档保留各版最低系统和可用状态。预发布必须单独标记，默认不抢占正式版。权限资料缺失时在构建前提示维护者核对，只有确认为空时才填写空权限集合。

SideStore 已与官方源内 0.6.2 条目交叉核对了版本数组、日期、图标和旧字段。其使用指南提醒删除工具误加的市场字段。这里的 buildVersion 位于版本对象中，普通 IPA 无需市场标识。[官方源](https://apps.sidestore.io/) · [SideStore 使用指南](https://docs.sidestore.io/docs/advanced/app-sources) · [应用解码](https://github.com/SideStore/SideStore/blob/452e5f97796e8feae1725e7b15f4b1b0923c8a08/AltStore/Core/Model/StoreApp.swift) · [轨道](https://github.com/SideStore/SideStore/blob/452e5f97796e8feae1725e7b15f4b1b0923c8a08/AltStore/Core/Model/ReleaseTrack.swift) · [版本](https://github.com/SideStore/SideStore/blob/452e5f97796e8feae1725e7b15f4b1b0923c8a08/AltStore/Core/Model/AppVersion.swift)

LiveContainer 的依据为含解码模型、旧字段回退和安装按钮逻辑的同一份源码。Classic 字段以官方在线文档的 Classic 部分为准。[LiveContainer 源码](https://github.com/LiveContainer/LiveContainer/blob/5c4900e1f20d802c043646f55c93c66dcd131db0/LiveContainerSwiftUI/Views/LCAltStoreSourcesView.swift) · [源页指南](https://livecontainer.github.io/docs/guides/sources) · [AltStore 字段说明](https://faq.altstore.io/developers/make-a-source)

S10 需记录实际客户端和 iOS 版本，验证同版本换 Build 的刷新提示、旧系统的安装入口、权限核验、图标渲染和历史版本可见性。S01 的两个虚构应用各有两个模拟版本，下载地址和摘要仅供离线测试。
