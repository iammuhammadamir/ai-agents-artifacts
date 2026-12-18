# ai-agents-artifacts

Reusable pieces for AI coding agents.

## Skills

| Skill | What it does |
|---|---|
| [paper-reader](skills/paper-reader/SKILL.md) | Rewrites a research paper in plain words and builds a local HTML site with explainers and comments. |

### Install a skill in Claude Code

```
git clone https://github.com/iammuhammadamir/ai-agents-artifacts.git
cp -r ai-agents-artifacts/skills/paper-reader ~/.claude/skills/
```

`paper-reader` needs Python 3, `pandoc` and poppler (`brew install pandoc poppler` on a Mac).
