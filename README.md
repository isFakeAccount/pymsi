<p align="center">
    <img alt="pymsi logo" src="https://raw.githubusercontent.com/nightlark/pymsi/refs/heads/main/docs/logos/pymsi_logo_with_text_transparent_600px_lossy.webp" width="400px">
</p>

# pymsi

[![Version](https://img.shields.io/badge/version-0.0.0rc3-blue)](https://github.com/isFakeAccount/pymsi)
[![Python](https://img.shields.io/badge/python-3.11+-blue)](https://github.com/isFakeAccount/pymsi)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](https://github.com/isFakeAccount/pymsi/tree/main/LICENSES)
[![CI](https://github.com/isFakeAccount/pymsi/actions/workflows/ci.yml/badge.svg)](https://github.com/isFakeAccount/pymsi/actions)

This repository is a fork of [nightlark/pymsi](https://github.com/nightlark/pymsi), maintained independently of the upstream project.

A pure Python library for reading and manipulating Windows Installer (MSI) files. Based on the rust msi crate and msitools utilities.

## Getting Started

For a demo of what pymsi can do, check out the [online MSI viewer and file extractor](https://pymsi.readthedocs.io/en/latest/msi_viewer.html) on our ReadTheDocs site. It's like lessmsi, but runs fully client-side in your browser.

For more in-depth documentation on pymsi usage and the API, see the [documentation](https://pymsi.readthedocs.io/en/latest/) (very early WIP).

### Installation

This fork is not published on PyPI. Install it directly from GitHub:

```sh
pip install git+https://github.com/isFakeAccount/pymsi.git
```

It is recommended to either install it in a virtual environment, or use a tool such as pipx or uv to avoid potential conflicts with other Python modules on the same system.

### Usage

To use pymsi as a library that gets called from other code:

```python
import pymsi
```

To use pymsi as a command line tool:

```bash
pymsi <command> [path_to_msi_file] [output_folder]
```

Use the help command to see a list of supported commands:

```bash
Available commands:
  tables - List all tables in the MSI file
  dump - Dump the contents of the MSI file
  test - Check if the file is a valid MSI file
  suminfo - Print summary information
  customactions (ca) - Decode custom actions and static invocation sites
  analyze - Summarize installer behavior for review
  extract - Extract files from the MSI file
  help - Show this help message
```

## Getting Involved

For questions or support, please create a new discussion on [GitHub Discussions](https://github.com/nightlark/pymsi/discussions/categories/q-a),
or [open an issue](https://github.com/nightlark/pymsi/issues/new/choose) for bug reports and feature requests.

## Contributing

Contributions are welcome. Bug fixes or minor changes are preferred via a
pull request to the [pymsi GitHub repository](https://github.com/nightlark/pymsi).
For more information on contributing see the [CONTRIBUTING](./CONTRIBUTING.md) file.

## License

This fork is released under the MIT license, copyright Yoshikage Kira (see
[LICENSES/MIT-Yoshikage-Kira.txt](./LICENSES/MIT-Yoshikage-Kira.txt)). The
original upstream project, [nightlark/pymsi](https://github.com/nightlark/pymsi),
is MIT licensed by Lawrence Livermore National Security, LLC (see
[LICENSES/MIT-LLNL.txt](./LICENSES/MIT-LLNL.txt) and the upstream
[NOTICE](./NOTICE) file). All new contributions must be made under these
licenses.

SPDX-License-Identifier: MIT

LLNL-CODE-862419
