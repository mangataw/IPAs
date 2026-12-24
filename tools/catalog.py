from collections import defaultdict
from urllib.parse import quote

from tools.config import read


def documents(root, apps, source, feed):
    url = source["baseURL"] + "/apps.json"
    home = [f"# {source['name']}", "", f"订阅地址：<{url}>", "",
            "[添加订阅与维护说明](docs/usage.md) · [更新记录](CHANGELOG.md)", ""]
    current = {entry["bundleIdentifier"]:entry for entry in feed["apps"]}
    months = defaultdict(list)
    outputs = {}
    for app in apps:
        key = app["id"]
        directory = root / "apps" / key
        entry = current.get(app.get("bundleIdentifier"))
        page = [f"# {app['name']}", "", app["description"], ""]
        home.append(f"- [{app['name']}](apps/{key}/README.md)")
        if entry:
            link = f"[下载 {entry['version']}]({entry['downloadURL']})"
            home[-1] += " · " + link
            page += [link, ""]
        archive = directory / "versions.json"
        for row in read(archive) if archive.exists() else []:
            title = f"{row['version']} (Build {row['build']})"
            link = f"[下载 IPA](<{row['downloadURL']}>)" if row["status"] == "available" else row["status"]
            page.extend([f"## {title}", "", f"{link} · 最低系统 {row.get('minOSVersion','未知')} · {row['size']} 字节",
                         "", f"SHA-256：`{row['sha256']}`", "", row.get("notes",""), ""])
            month = row["firstSeen"][:7]
            from datetime import date
            date.fromisoformat(month+"-01")
            action = {"upgrade":"升级","backfill":"历史补录","conflict":"冲突","review":"待确认"}.get(row.get("action"),"收录")
            months[month].append((row["firstSeen"],f"- {row['firstSeen'][:10]} {action} [{app['name']} {title}](../../apps/{key}/README.md)"))
        outputs[f"apps/{key}/README.md"] = page
    outputs["README.md"] = home
    index = ["# 更新记录",""]
    for month in sorted(months,reverse=True):
        index.append(f"- [{month}](docs/history/{month}.md)")
        outputs[f"docs/history/{month}.md"] = [f"# {month}","",*[line for _,line in sorted(months[month],reverse=True)]]
    outputs["CHANGELOG.md"] = index
    return {name:("\n".join(lines).rstrip()+"\n").encode() for name,lines in outputs.items()}
