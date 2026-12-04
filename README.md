# 舟山锚地供油指数 Skill

为 Codex / Cursor 等 AI Agent 提供舟山锚地供油指数（MIO）实时查询能力。

## 安装方式

在 Codex 桌面版中粘贴以下内容即可安装：

```
https://raw.githubusercontent.com/qianlingbo/zhoushan-anchorage-skill/main/SKILL.md
```

或者手动复制 `SKILL.md` 到 `~/.agents/skills/zhoushan-anchorage/SKILL.md`，
并保留 `scripts/query.py` 相对于 `SKILL.md` 的路径。

## 查询示例

```bash
python3 scripts/query.py                    # 全部锚地概览
python3 scripts/query.py 虾峙门外锚地        # 查特定锚地
python3 scripts/query.py 虾峙门外锚地 14:00 # 当天北京时间 14:00 对应的窗口
```

## 数据来源

- 舟山海洋气象台：https://www.zs121.com.cn/Portarea/Portarea
- 官网展示：https://www.zsagent01.com/

## 支持的锚地

- 条帚门锚地
- 虾峙门外锚地
- 马峙锚地
- 秀山东锚地

## License

MIT
