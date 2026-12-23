# GITFETCH

**Git Repository Intelligence System**

A command-line application for repository inspection and system information.

<p align="center">
  <img src="https://img.shields.io/badge/RELEASE-1.0.0-CC6A32?style=flat-square">
  <img src="https://img.shields.io/badge/PLATFORM-WINDOWS-555555?style=flat-square">
  <img src="https://img.shields.io/badge/LANGUAGE-PYTHON-555555?style=flat-square">
  <img src="https://img.shields.io/badge/LICENSE-MIT-555555?style=flat-square">
</p>

---

## 01. Overview

GitFetch is a lightweight command-line system designed to consolidate Git repository metadata and local system information into a structured terminal interface.

The application provides a centralized view of repository state, version control metadata, and development environment specifications.

GitFetch is developed with a modular architecture, prioritizing maintainability, operational simplicity, and future platform expansion.

## 02. Core Capabilities

### Repository Intelligence

- Repository detection and identification.
- Active branch inspection.
- Commit metadata and history.
- Remote repository configuration.
- Working tree status.
- Staged and untracked file inspection.
- Repository tag information.

### System Information

- Operating system identification.
- Processor information.
- System architecture.
- Memory utilization.
- Python runtime information.
- Available system metrics.

### Execution Modes

| Mode | Function |
|---|---|
| `git` | Repository information |
| `system` | System specifications |
| `full` | Combined information |

## 03. Technical Architecture

GitFetch uses a modular Python architecture with separated responsibilities.

```text
GitFetch/
│
├── main.py
├── config.py
├── requirements.txt
│
├── core/
│   ├── git.py
│   └── repository.py
│
├── display/
│   ├── banner.py
│   ├── colors.py
│   └── renderer.py
│
├── utils/
│   └── system.py
│
├── docs/
└── tests/
```

### Technology Stack

| Component | Technology |
|---|---|
| Runtime | Python 3 |
| Version Control Integration | GitPython |
| Terminal Rendering | Rich |
| System Metrics | psutil |
| Argument Processing | argparse |

## 04. Installation

### Requirements

- Windows 10 or Windows 11.
- Python 3.
- Git for Windows.
- Internet connection for dependency installation.

### Deployment

Clone the repository:

```bash
git clone https://github.com/CybisKauan/GitFetch.git
cd GitFetch
```

Create a virtual environment:

```bash
python -m venv .venv
```

Activate the environment:

```powershell
.venv\Scripts\Activate.ps1
```

Install dependencies:

```bash
pip install -r requirements.txt
```

## 05. Execution

GitFetch operates through command-line arguments.

**Repository inspection**

```bash
python main.py --mode git
```

**System inspection**

```bash
python main.py --mode system
```

**Combined inspection**

```bash
python main.py --mode full
```

**Command reference**

```bash
python main.py --help
```

## 06. Platform Support

| Platform | Availability |
|---|---|
| Windows 10 | Initial release target |
| Windows 11 | Initial release target |
| Linux | Planned — v2.0.0 |
| macOS | Planned — v2.0.0 |

The initial release is developed for Windows environments. Cross-platform compatibility is part of the subsequent development roadmap.

## 07. Development Roadmap

### Release 1.0.0 — Initial Implementation

- Windows support.
- Git repository inspection.
- System information collection.
- Three execution modes.
- Modular architecture.

### Release 2.0.0 — Cross-Platform Expansion

- Linux compatibility.
- macOS compatibility.
- Platform-specific validation.
- Cross-platform improvements.

### Release 2.1.0 — Brazilian Localization

- Complete Portuguese localization.
- Dedicated Brazilian branch.
- Localized documentation.
- Brazilian support and donation infrastructure.

### Release 3.0.0 — Interactive Environment

- Persistent terminal interface.
- Git Dashboard.
- Git Graph.
- System Monitor.
- Interface themes.
- Update Checker.
- Quick Commands.

All roadmap items are planned and subject to implementation and validation.

## 08. Project Documentation

Technical documentation is maintained separately from the application source code.

| Document | Description |
|---|---|
| [Architecture](docs/architecture.md) | Application architecture |
| [System Design](docs/system-design.md) | Execution and component design |
| [Development](docs/development.md) | Development environment |
| [Contributing](docs/contributing.md) | Contribution standards |
| [Installation](docs/installation.md) | Installation procedure |
| [Usage](docs/usage.md) | Command-line usage |
| [Testing](docs/testing.md) | Testing specifications |
| [Security](docs/security.md) | Security standards |
| [Roadmap](docs/roadmap.md) | Planned development |
| [Changelog](docs/changelog.md) | Version history |

## 09. Contribution Policy

Contributions are accepted through the repository's standard GitHub workflow.

All submissions should:

- Follow the established project architecture.
- Preserve existing functionality.
- Include appropriate testing.
- Maintain documentation consistency.
- Follow the contribution guidelines.

Repository: https://github.com/CybisKauan/GitFetch

## 10. Financial Support

GitFetch is an independently maintained open-source project.

Voluntary financial contributions support maintenance, development, testing, and future improvements.

**Support channels:**

- Ko-fi: [Support GitFetch](https://ko-fi.com/YOUR_KOFI_USERNAME)
- Brazilian payment options: Planned for v2.1.0.

Financial support is optional and does not restrict access to the software.

## 11. License

GitFetch is distributed under the MIT License.

Refer to the [LICENSE](LICENSE) file for the complete terms.

---

**GITFETCH ENGINEERING**

Project maintained by Kauan Cybis.

Repository: https://github.com/CybisKauan/GitFetch

*Technical documentation — GitFetch 1.0.0*