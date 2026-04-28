# Zoho WorkDrive File Scanner

This script scans your entire Zoho WorkDrive folder structure and generates an Excel report with all file paths.

## Setup

1. Install the required dependencies:
```bash
pip install -r requirements.txt
```

## Usage

Simply run the script:
```bash
python zoho_workdrive_scanner.py
```

The script will:
1. Read credentials from the `.env` file
2. Connect to Zoho WorkDrive API
3. Recursively scan all folders starting from `ZOHO_PARENT_FOLDER_ID`
4. Generate an Excel file named `zoho_workdrive_files.xlsx`

## Output

The Excel file will contain three columns:
- **Path**: Full directory path (e.g., `india/karnataka/hi.pdf`)
- **Name**: File name only
- **ID**: Zoho file ID

## Features

- ✓ Recursive folder traversal
- ✓ Automatic token refresh if access token expires
- ✓ Progress tracking during scan
- ✓ Handles pagination for large folders
- ✓ Exports to Excel format

## Notes

- If the access token expires during scanning, the script will automatically refresh it using the refresh token
- The new access token will be saved back to the `.env` file
