"""Cell order of an agent notebook. (cell id, file under src/agent/, kind)

kind: 'code' = one code cell with the file's text; 'o1' = the file is written to /kaggle/working/o1/<name> by a generated cell.
Skipped in local unit tests: SKIP_LOCAL (need Kaggle inputs or the real model server).
"""
SETUP = [
    ("gga-config", "config.py"),
    ("gga-flags", "flags.py"),          # before launch: flags can size the server (chunk)
    ("gga-launch", "launch.py"),
    ("gga-backend", "backend.py"),
]
AGENT = [
    ("gga-agent-imports", "imports.py"),
    ("gga-agent-controller", "controller.py"),
    ("gga-agent-prompts", "prompts.py"),
    ("gga-agent-commands", "commands.py"),
    ("gga-agent-levers", "levers.py"),
    ("gga-agent-perception", "perception.py"),
    ("gga-agent-core", "agent.py"),
]
O1_FILES = ["o1_perception.py", "o1_actions.py", "o1_pickers.py", "o1_agent.py"]   # written in this order
TAIL = [
    ("gga-agent-start", "start.py"),
    ("gga-serve", "serve.py"),
]
SKIP_LOCAL = {"gga-config", "gga-launch", "gga-serve"}
