# Nova Example Commands

Here is a list of example commands demonstrating Nova's core capabilities, automation routing, and security levels.

---

## 1. Safe Automation Commands (Level 1)

These commands execute instantly.

- **Open Chrome**
  - *Trigger*: `"Nova, open Chrome"`
  - *Extracted Action*: `open_application` with `app_name: "chrome"`
- **Open Eclipse**
  - *Trigger*: `"Nova, open Eclipse"`
  - *Extracted Action*: `open_application` with `app_name: "eclipse"`
- **Create folder test**
  - *Trigger*: `"Nova, create folder test"`
  - *Extracted Action*: `create_folder` with `folder_path: "test"`
- **Show system telemetry**
  - *Trigger*: `"Nova, show CPU usage"`
  - *Extracted Action*: `get_system_status`

---

## 2. Memory & Preferences Commands (Level 1)

These commands persist data in PostgreSQL.

- **Remember Project Path**
  - *Trigger*: `"Nova, remember my project path is /home/user/projects/resQ"`
  - *Extracted Action*: `remember_path` with `name: "my project"`, `path: "/home/user/projects/resQ"`
- **Open Saved Project**
  - *Trigger*: `"Nova, open my project"`
  - *Extracted Action*: `open_project` with `name: "my project"`
  - *Effect*: Resolves key `project_my_project` and launches VS Code in that folder.

---

## 3. Protected Terminal & Developer Commands (Level 2)

These commands request confirmation before running.

- **Run Maven Build**
  - *Trigger*: `"Nova, run mvn clean install"`
  - *Extracted Action*: `run_terminal_command` with `command: "mvn clean install"`
  - *Effect*: Asks: *"This action is Protected and requires confirmation. Do you want to proceed with executing: 'run mvn clean install'?"*
- **Check Repository Status**
  - *Trigger*: `"Nova, git status"` (via git plugin)
  - *Extracted Action*: `git_status` with `repo_path: "."`

---

## 4. Critical Commands (Level 3)

These commands require explicit authorization.

- **Shutdown System**
  - *Trigger*: `"Nova, shutdown the system"`
  - *Extracted Action*: `run_terminal_command` with `command: "shutdown now"` (or equivalent shutdown call)
  - *Effect*: Halts execution and requires double-confirmation before sending power commands.
