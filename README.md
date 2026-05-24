# QuickLaunchCMD

A Windows desktop application for quickly launching multiple development environments with a single click. Programs open in separate tabs within Windows Terminal.

## Features

- **Multi-program Launch**: Select and launch multiple programs simultaneously
- **Windows Terminal Integration**: Opens each program in a separate tab within Windows Terminal
- **Easy Configuration**: Simple JSON-based configuration file
- **Customizable**: Add, edit, or remove programs from the configuration
- **GUI Interface**: User-friendly tkinter-based interface with checkboxes

## Requirements

- Windows 10/11
- Python 3.x
- Windows Terminal (for multi-tab launch)
- tkinter (included with Python)

## Installation

1. Clone or download this repository
2. Ensure Python 3.x is installed
3. Install dependencies (if any):
   ```bash
   pip install -r requirements.txt
   ```

## Configuration

Edit the `data.json` file to add your programs. Each program entry should have:

```json
{
  "name": "Program Name",
  "dossier": "C:\\path\\to\\directory",
  "cmd": "command to execute"
}
```

### Configuration Fields

| Field     | Description                       |
| --------- | --------------------------------- |
| `name`    | Display name in the application   |
| `dossier` | Working directory for the command |
| `cmd`     | Command to execute                |

## Usage

1. Run the application:

   ```bash
   python runInterface.py
   ```

2. Or use the compiled executable:

   ```
   build\runInterface\runInterface.exe
   ```

3. Select the programs you want to launch using checkboxes
4. Click the "Lancer" (Launch) button
5. All selected programs will open in Windows Terminal tabs

## Building from Source

To create the executable yourself:

```bash
pyinstaller runInterface.spec
```

## Project Structure

```
QuickLaunchCMD/
├── data.json              # Program configurations
├── runInterface.py        # Main application source
├── runInterface.spec     # PyInstaller specification
├── README.md             # This file
└── build/                # Build output directory
    └── runInterface/
        └── runInterface.exe
```

## Default Programs

The application comes with sample configurations for:

- IAM (.NET)
- Designer (.NET)
- Tomcat (Java)
- Portal (.NET)
- DMS (.NET)

## Notes

- The application requires Windows Terminal to be installed for the multi-tab feature
- Commands are executed in the specified working directory
- Each selected program opens in a new tab with its own title

## License

This project is for personal use.
