import os
import requests
import time
from dotenv import load_dotenv
import pandas as pd
from pathlib import Path

# Load environment variables
load_dotenv()

# Zoho configuration
ZOHO_ACCESS_TOKEN = os.getenv("ZOHO_ACCESS_TOKEN")
ZOHO_API_DOMAIN = os.getenv("ZOHO_API_DOMAIN")
ZOHO_PARENT_FOLDER_ID = os.getenv("ZOHO_PARENT_FOLDER_ID")
ZOHO_TEAM_ID = os.getenv("ZOHO_TEAM_ID")
ZOHO_REFRESH_TOKEN = os.getenv("ZOHO_REFRESH_TOKEN")
ZOHO_CLIENT_ID = os.getenv("ZOHO_CLIENT_ID")
ZOHO_CLIENT_SECRET = os.getenv("ZOHO_CLIENT_SECRET")

# Store file paths
all_files = []


def refresh_access_token():
    """Refresh Zoho OAuth access token"""

    refresh_url = "https://accounts.zoho.com/oauth/v2/token"

    payload = {
        "refresh_token": ZOHO_REFRESH_TOKEN,
        "client_id": ZOHO_CLIENT_ID,
        "client_secret": ZOHO_CLIENT_SECRET,
        "grant_type": "refresh_token",
    }

    try:
        response = requests.post(refresh_url, data=payload)
        data = response.json()

        if "access_token" not in data:
            print("Token refresh failed:", data)
            return None, None

        new_token = data["access_token"]
        expires_in = int(data.get("expires_in", 3600))

        # Update .env file
        env_path = Path(".env")
        if env_path.exists():
            with open(env_path, "r") as f:
                lines = f.readlines()

            with open(env_path, "w") as f:
                for line in lines:
                    if line.startswith("ZOHO_ACCESS_TOKEN="):
                        f.write(f"ZOHO_ACCESS_TOKEN={new_token}\n")
                    else:
                        f.write(line)

        return new_token, expires_in

    except Exception as e:
        print("Error refreshing token:", e)
        return None, None


def initialize_token_state():
    """Create mutable token state so all recursive calls share refreshed token"""

    token, expires_in = refresh_access_token()
    if not token:
        return None

    # Refresh a bit before actual expiry to avoid mid-request failures.
    return {
        "access_token": token,
        "expires_at": time.time() + max(expires_in - 120, 60),
    }


def ensure_valid_token(token_state, force_refresh=False):
    """Return a valid access token, refreshing when needed."""

    if token_state is None:
        return None

    if force_refresh or time.time() >= token_state.get("expires_at", 0):
        print("Refreshing access token...")
        token, expires_in = refresh_access_token()
        if not token:
            return None

        token_state["access_token"] = token
        token_state["expires_at"] = time.time() + max(expires_in - 120, 60)

    return token_state["access_token"]


def get_folder_contents(folder_id, token_state):
    """Fetch all items inside a folder (with pagination)"""

    url = f"{ZOHO_API_DOMAIN}/workdrive/api/v1/files/{folder_id}/files"

    headers = {"X-Team-Id": ZOHO_TEAM_ID}

    all_items = []
    offset = 0
    limit = 50

    while True:

        params = {
            "page[offset]": offset,
            "page[limit]": limit,
        }

        try:
            access_token = ensure_valid_token(token_state)
            if not access_token:
                print("Unable to get a valid access token")
                return all_items

            headers["Authorization"] = f"Zoho-oauthtoken {access_token}"
            response = requests.get(url, headers=headers, params=params)

            # Handle token expiration
            if response.status_code in [401, 500]:
                try:
                    err = response.json()
                    if "errors" in err and err["errors"][0]["id"] == "F7003":
                        print("Access token expired. Refreshing...")

                        new_token = ensure_valid_token(token_state, force_refresh=True)
                        if not new_token:
                            return all_items

                        headers["Authorization"] = f"Zoho-oauthtoken {new_token}"
                        response = requests.get(url, headers=headers, params=params)

                except Exception:
                    pass

            response.raise_for_status()
            data = response.json()

            items = data.get("data", [])

            if not items:
                break

            all_items.extend(items)

            print(f"   fetched {len(items)} items (total {len(all_items)})")

            if len(items) < limit:
                break

            offset += limit

        except Exception as e:
            print("Error fetching folder:", e)
            break

    return all_items


def traverse_folder(folder_id, current_path, token_state):
    """Recursively scan folders"""

    print("\nScanning:", current_path if current_path else "Root")

    items = get_folder_contents(folder_id, token_state)

    if not items:
        print("  No items found")
        return

    for item in items:

        attrs = item.get("attributes", {})
        name = attrs.get("name", "Unknown")
        item_id = item.get("id")

        item_type = str(attrs.get("type") or item.get("type") or "").lower()
        is_folder_attr = attrs.get("is_folder")
        is_folder = is_folder_attr if is_folder_attr is not None else item_type.startswith("folder")

        full_path = f"{current_path}/{name}" if current_path else name

        if is_folder:
            print(f"  → Enter folder: {name}")
            traverse_folder(item_id, full_path, token_state)

        else:
            all_files.append(
                {
                    "Path": full_path,
                    "Name": name,
                    "ID": item_id,
                }
            )
            print(f"   file: {full_path}")


def main():

    print("=" * 60)
    print("Zoho WorkDrive Scanner")
    print("=" * 60)

    print("\nRefreshing access token...")

    token_state = initialize_token_state()

    if not token_state:
        print("ERROR: could not refresh token")
        return

    print("✓ Token refreshed\n")

    print("Starting folder scan:", ZOHO_PARENT_FOLDER_ID)

    traverse_folder(ZOHO_PARENT_FOLDER_ID, "", token_state)

    if all_files:

        df = pd.DataFrame(all_files)

        output_file = "zoho_workdrive_files.xlsx"

        df.to_excel(output_file, index=False)

        print("\n" + "=" * 60)
        print("Scan complete")
        print("Files found:", len(all_files))
        print("Excel generated:", output_file)
        print("=" * 60)

    else:
        print("\nNo files found.")


if __name__ == "__main__":
    main()