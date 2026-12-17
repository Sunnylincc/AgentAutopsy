# AgentAutopsy

[English](README.md) · [示例报告](examples/report.html) · [MIT 许可证](LICENSE)

本地只读工具，帮助你核对 Claude Code、Codex、OpenClaw 常见目录中留下的配置、Skill 清单、指令和记忆文件。扫描时无需联网、API 密钥或第三方依赖。

## 用模拟数据试跑

需要 Python 3.11 或更高版本。请在可信目录中运行。

```sh
git clone https://github.com/Sunnylincc/AgentAutopsy.git
cd AgentAutopsy
python -m agentautopsy diff examples/before examples/after --format html --redact > report.html
```

在浏览器中打开本地的 `report.html`。示例展示了一份新增配置、三份内容有变动的文件和一份移除的指令文件。报告中的时间是文件修改时间，无法证明是谁修改了文件，也无法证明某个工具曾运行或传输数据。

## 检查自己的电脑

在 AgentAutopsy 可信源码目录中执行命令，传入包含配置目录的用户主目录或项目根目录。不要进入陌生项目启动 Python。请把报告保存到被检查目录之外。

```sh
python -m agentautopsy scan "$HOME" --redact
python -m agentautopsy scan /path/to/project --format json
python -m agentautopsy diff /path/to/old /path/to/new --format html > changes.html
```

- `scan` 按 UTC 修改时间排列文件，并汇总 MCP 配置项和钩子组。请人工核对 HTTP 地址、请求头设置和自动触发操作。配置数量可能包含重复或停用项目。
- `diff` 比较两份目录副本的相对路径和内容指纹，仅时间变化不算内容修改。
- `--redact` 隐藏 Skill 名称和 SHA-256 指纹。时间、大小和配置类型仍然可见，分享前请检查。
- 退出码 0 表示完成指定检查，2 表示输入错误或超出条目限制，3 表示检查不完整。

工具读取指定文件计算指纹，解析部分 JSON 和 TOML 配置，不输出原文或配置值，不读取聊天日志，不执行待检脚本。只检查[列出的路径](README.md#coverage-and-privacy)，不覆盖自定义目录、所有嵌套配置或系统活动。请使用稳定的本地副本，读取可能影响访问时间。若需审查 Skill 内部指令及代码，可搭配 [AgentImmune](https://github.com/Sunnylincc/AgentImmune)。
