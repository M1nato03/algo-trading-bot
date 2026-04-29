import os
import requests
import time
from pathlib import Path

# We will save the model directly to this local folder to bypass the HF cache entirely
MODEL_DIR = Path(__file__).parent.resolve() / "finbert_model"
MODEL_DIR.mkdir(exist_ok=True)

# The essential files needed for FinBERT
FILES_TO_DOWNLOAD = {
    "config.json": "https://huggingface.co/ProsusAI/finbert/resolve/main/config.json",
    "pytorch_model.bin": "https://huggingface.co/ProsusAI/finbert/resolve/main/pytorch_model.bin",
    "vocab.txt": "https://huggingface.co/ProsusAI/finbert/resolve/main/vocab.txt"
}

def download_file(url, dest_path):
    # Resume support
    headers = {}
    if dest_path.exists():
        file_size = dest_path.stat().st_size
        headers['Range'] = f'bytes={file_size}-'
        print(f"Resuming {dest_path.name} from {file_size} bytes...")
    else:
        print(f"Downloading {dest_path.name}...")

    try:
        with requests.get(url, stream=True, headers=headers, timeout=15) as r:
            if r.status_code == 416: # Range not satisfiable (file already fully downloaded)
                print(f"OK: {dest_path.name} is already fully downloaded.")
                return True
            r.raise_for_status()
            
            # Use append mode 'ab' if resuming, otherwise 'wb'
            mode = 'ab' if 'Range' in headers and r.status_code == 206 else 'wb'
            
            with open(dest_path, mode) as f:
                for chunk in r.iter_content(chunk_size=1024 * 1024): # 1MB chunks
                    if chunk:
                        f.write(chunk)
                        print(".", end="", flush=True)
            print(f"\nOK: Successfully downloaded {dest_path.name}")
            return True
            
    except Exception as e:
        print(f"\nERROR: Error downloading {dest_path.name}: {e}")
        return False

def main():
    print("="*50)
    print("FINBERT DIRECT DOWNLOADER (Cache Bypass)")
    print("="*50)
    print("This script aggressively downloads the model weights directly to your disk,")
    print("bypassing the buggy HuggingFace cache system and locks.\n")
    
    success = True
    for filename, url in FILES_TO_DOWNLOAD.items():
        dest_path = MODEL_DIR / filename
        # Basic aggressive retry loop
        max_retries = 5
        for attempt in range(max_retries):
            if download_file(url, dest_path):
                break
            print(f"Retrying in 5 seconds... (Attempt {attempt+2}/{max_retries})")
            time.sleep(5)
        else:
            print(f"Failed to download {filename} after {max_retries} attempts.")
            success = False

    if success:
        print("\nALL FILES DOWNLOADED SUCCESSFULLY!")
        print(f"Model saved to: {MODEL_DIR}")
        print("Now you can update your scorer script to load from this folder.")

if __name__ == "__main__":
    main()
